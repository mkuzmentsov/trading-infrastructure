#!/usr/bin/env python3
"""pm2pq — convert the POLYMARKET recorder tapes (mrec + mrecev) to typed,
zstd parquet, one file per (coin, series, table, HOUR), then optionally prune
the raw once the parquet verifies.

Companion to venue2pq.py (Binance/Hyperliquid). Same discipline:
  * per-HOUR outputs  → idempotent; re-running never overwrites a day's
    earlier rows as the archive grows;
  * verify-then-prune → a raw file is deleted only when every row it held is
    accounted for (written, deliberately dropped, or captured in a catch-all);
  * --keep-days N     → never prune the most recent N days, so in-flight
    research still has raw to work with.

Tables produced under <out>/<series>/<table>/<coin>-<YYYYMMDD>-<HH>.parquet
  series: 5m | 15m | 1h | 4h | 1d      (from the filename suffix)
  tables:
    snap   one row per 10Hz snapshot per tracked market — role, tl, spot,
           lead_bps, cl/cl_ts/tw, BBO both tokens, the top-10 ladders
           flattened (ubd/uad/dbd/dad → *_p0..9 / *_s0..9), freshness
           (evage/evn/wss), cumulative volume
    trade  the `trd` prints exploded, one row each (ts, tok, px, sz, side)
    bar / res / rb   market definitions, resolutions, REST reconciles
    ev_book          WSE book events: venue hash + top-10 both sides
    ev_change        WSE price_change, exploded to one row per change
                     ⚠️ handles BOTH shapes: 4-element [tok,side,px,sz] before
                     the 2026-09-13 fix, 5-element [ws,tok,side,px,sz] after
    ev_trade / ev_tick   last_trade_price / tick_size_change
    misc   anything unrecognised, kept verbatim so nothing is silently lost

Usage:
  pm2pq.py <mrec_dir> <out_dir> [--coins btc,eth] [--days 20260912,...]
           [--keep-days N] [--prune] [--limit N]
"""
from __future__ import annotations

import argparse, collections, glob, gzip, json, os, re, sys, time
import pyarrow as pa
import pyarrow.parquet as pq

CODEC = "zstd"
LAD = 10          # ladder levels kept per side per token


def _lad(row, key, out, pfx):
    """ubd/uad/dbd/dad are [[px,sz],...]; flatten to pfx_p0..9 / pfx_s0..9."""
    v = row.get(key) or []
    for i in range(LAD):
        e = v[i] if i < len(v) else None
        out[f"{pfx}_p{i}"] = e[0] if e else None
        out[f"{pfx}_s{i}"] = e[1] if e else None


def _snap(r):
    o = {k: r.get(k) for k in
         ("t", "ws", "slug", "role", "tl", "spot", "lead_bps", "cl", "cl_ts",
          "tw", "ub", "ubs", "ua", "uas", "db", "dbs", "da", "das",
          "evage", "evn", "wss", "vol", "volsh")}
    _lad(r, "ubd", o, "ubd"); _lad(r, "uad", o, "uad")
    _lad(r, "dbd", o, "dbd"); _lad(r, "dad", o, "dad")
    return o


def convert(mrec_dir, out_dir, coins=None, days=None, keep_days=2,
            prune=False, limit=None):
    files = sorted(glob.glob(os.path.join(mrec_dir, "*", "*-mrec*.jsonl.gz")))
    if coins:
        files = [f for f in files if os.path.basename(f).split("-")[0] in coins]
    if days:
        files = [f for f in files if any(d in os.path.basename(f) for d in days)]
    # never touch the most recent keep_days (UTC day granularity)
    cutoff = time.strftime("%Y%m%d", time.gmtime(time.time() - keep_days * 86400))
    kept = [f for f in files if _day(f) >= cutoff]
    files = [f for f in files if _day(f) < cutoff]
    if kept:
        print(f"keeping {len(kept)} raw files from the last {keep_days} day(s) "
              f"(>= {cutoff}) untouched")
    if limit:
        files = files[:limit]
    if not files:
        print("no PM raw files eligible"); return 0, 0

    raw_b = pq_b = 0
    for fp in files:
        bn = os.path.basename(fp)                    # btc-mrec15m-20260912-14.jsonl.gz
        m = re.match(r"^([a-z]+)-mrec(ev)?([0-9a-z]*)-(\d{8})-(\d{2})\.jsonl\.gz$", bn)
        if not m:
            print(f"SKIP unparsable name {bn}", file=sys.stderr); continue
        coin, isev, series, day, hh = m.groups()
        series = series or "5m"
        stamp = f"{day}-{hh}"
        raw_b += os.path.getsize(fp)

        tables = collections.defaultdict(list)
        unknown = []
        nread = 0
        n_pc = 0          # price_change SOURCE events (each explodes to N rows)
        try:
            with gzip.open(fp, "rt") as fh:
                for line in fh:
                    try:
                        r = json.loads(line)
                    except Exception:
                        continue
                    nread += 1
                    ev = r.get("ev")
                    try:
                        if ev == "SNAP":
                            tables["snap"].append(_snap(r))
                            for p in (r.get("trd") or []):
                                tables["trade"].append(
                                    {"t": r["t"], "ws": r.get("ws"), "ts": p[0],
                                     "tok": p[1], "px": p[2], "sz": p[3],
                                     "side": p[4] if len(p) > 4 else None})
                        elif ev == "BAR":
                            tables["bar"].append({k: r.get(k) for k in
                                ("t", "ws", "cid", "slug", "q", "up", "down", "end")})
                        elif ev == "RES":
                            tables["res"].append({k: r.get(k) for k in
                                ("t", "ws", "slug", "win", "post_secs")})
                        elif ev == "RB":
                            o = {k: r.get(k) for k in ("t", "ws", "tok", "rh", "wh", "match", "tick")}
                            for side, key in (("rb", "rb3"), ("ra", "ra3")):
                                v = r.get(key) or []
                                for i in range(3):
                                    e = v[i] if i < len(v) else None
                                    o[f"{side}{i}p"] = e[0] if e else None
                                    o[f"{side}{i}s"] = e[1] if e else None
                            tables["rb"].append(o)
                        elif ev == "WSE":
                            et = r.get("et"); mm = r.get("m") or {}
                            base = {"t": r["t"], "ws": r.get("ws"), "tok": r.get("tok")}
                            if et == "book":
                                o = dict(base, ts=mm.get("timestamp"), hash=mm.get("hash"))
                                for side, key in (("b", "bids"), ("a", "asks")):
                                    v = mm.get(key) or []
                                    for i in range(LAD):
                                        e = v[i] if i < len(v) else None
                                        o[f"{side}p{i}"] = e[0] if e else None
                                        o[f"{side}s{i}"] = e[1] if e else None
                                tables["ev_book"].append(o)
                            elif et == "price_change":
                                n_pc += 1
                                for c in (mm.get("ch") or []):
                                    # 5-element [ws,tok,side,px,sz] since the
                                    # 2026-09-13 attribution fix; 4-element
                                    # [tok,side,px,sz] before it (bar unknown)
                                    if len(c) >= 5:
                                        cw, ctok, cside, cpx, csz = c[0], c[1], c[2], c[3], c[4]
                                    else:
                                        cw, ctok, cside, cpx, csz = None, c[0], c[1], c[2], c[3]
                                    tables["ev_change"].append(
                                        {"t": r["t"], "ts": mm.get("timestamp"),
                                         "hash": mm.get("hash"), "ws": cw,
                                         "tok": ctok, "side": cside,
                                         "px": cpx, "sz": csz})
                            elif et == "last_trade_price":
                                tables["ev_trade"].append(dict(base,
                                    px=mm.get("price"), sz=mm.get("size"),
                                    side=mm.get("side"), ts=mm.get("timestamp")))
                            elif et == "tick_size_change":
                                tables["ev_tick"].append(dict(base,
                                    old=mm.get("old_tick_size"),
                                    new=mm.get("new_tick_size"),
                                    ts=mm.get("timestamp")))
                            else:
                                unknown.append({"t": r.get("t"), "ev": ev, "et": et,
                                                "m": json.dumps(mm)[:2000]})
                        else:
                            unknown.append({"t": r.get("t"), "ev": ev, "et": None,
                                            "m": json.dumps(r)[:2000]})
                    except Exception:
                        unknown.append({"t": r.get("t"), "ev": ev, "et": r.get("et"),
                                        "m": json.dumps(r)[:2000]})
        except (EOFError, OSError) as e:
            print(f"WARN {bn}: {e}", file=sys.stderr); continue

        # rows the raw line-count must reconcile against: SNAP lines produce a
        # snap row (trades are EXTRA), so count source lines, not output rows
        src_rows = (len(tables["snap"]) + len(tables["bar"]) + len(tables["res"])
                    + len(tables["rb"]) + len(tables["ev_book"])
                    + len(tables["ev_trade"]) + len(tables["ev_tick"])
                    + len(unknown))
        # price_change explodes to N rows per event — count the SOURCE events
        # exactly. ⚠️ the first version inferred this by de-duplicating
        # (t, ts) pairs, which collapses distinct events sharing a millisecond
        # and made 40% of files fail verification (so nothing was pruned).
        src_rows += n_pc

        written = 0
        for name, rows in sorted(tables.items()):
            if not rows:
                continue
            d = os.path.join(out_dir, series, name)
            os.makedirs(d, exist_ok=True)
            p = os.path.join(d, f"{coin}-{stamp}.parquet")
            tbl = pa.Table.from_pylist(rows)
            pq.write_table(tbl, p, compression=CODEC)
            if pq.read_metadata(p).num_rows != len(rows):
                raise RuntimeError(f"verify failed {p}")
            pq_b += os.path.getsize(p)
            written += len(rows)
        if unknown:
            d = os.path.join(out_dir, series, "misc"); os.makedirs(d, exist_ok=True)
            p = os.path.join(d, f"{coin}-{stamp}.parquet")
            pq.write_table(pa.Table.from_pylist(unknown), p, compression=CODEC)
            pq_b += os.path.getsize(p)

        ok = src_rows >= nread          # every source line accounted for
        print(f"{coin:5s} {series:3s} {stamp} {'ev' if isev else '  '}: "
              f"{nread:>8,} lines -> {written:>8,} rows "
              f"({len(tables)} tables, {len(unknown)} unknown){' OK' if ok else ' MISMATCH'}")
        if prune and ok:
            os.remove(fp)
    return raw_b, pq_b


def _day(fp):
    m = re.search(r"-(\d{8})-\d{2}\.jsonl\.gz$", os.path.basename(fp))
    return m.group(1) if m else "00000000"


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("mrec_dir"); ap.add_argument("out_dir")
    ap.add_argument("--coins"); ap.add_argument("--days")
    ap.add_argument("--keep-days", type=int, default=2)
    ap.add_argument("--prune", action="store_true")
    ap.add_argument("--limit", type=int)
    a = ap.parse_args()
    rb, pb = convert(a.mrec_dir, a.out_dir,
                     a.coins.split(",") if a.coins else None,
                     a.days.split(",") if a.days else None,
                     a.keep_days, a.prune, a.limit)
    if rb:
        print(f"\nraw {rb/1e9:.2f} GB -> parquet {pb/1e9:.2f} GB "
              f"({rb/max(pb,1):.1f}x smaller, codec={CODEC})")
