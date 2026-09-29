"""Polymarket operations layer — the parts an unattended trader needs that are
not venue calls: server-side risk guards, a persistent journal + queue, live
sports state, and a background watcher.

State lives in ``PM_DATA_DIR`` (default ``/data``, a PVC in k8s) so it survives
restarts and is shared by every Claude run.

Guards (enforced inside polymarket_place_order BUY and polymarket_combo_buy):
    PM_TRADING_ENABLED     "0" blocks all buys (default "1")
    PM_MAX_ORDER_USD       max $ per buy order              (default 10)
    PM_MAX_DAILY_BUY_USD   max $ of buys submitted per UTC day (default 50)
    PM_MAX_BUY_PRICE       max limit price on a buy         (default 0.99)
    <PM_DATA_DIR>/KILL     file present => buys blocked (pm_kill_switch sets it;
                           only a human clears it: kubectl exec … rm /data/KILL)
Sells are never blocked — exits must always work.

Watcher (background thread, no Claude involved):
    PM_WATCH_MODE          "log" (default) | "off". There is NO auto-buy mode:
                           it records candidates to watch.jsonl + the queue so
                           we can measure whether the inventory exists first.
    PM_WATCH_INTERVAL      seconds between sweeps (default 120; one sweep ≈ 20 gamma pages)
    PM_WATCH_MAX_ASK       ended-game winner ask threshold (default 0.97)
    PM_WATCH_JUMP          live mid move that counts as a jump (default 0.15 in 5 min)
"""

from __future__ import annotations

import json
import logging
import os
import re
import threading
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import httpx
from mcp.server.fastmcp import FastMCP

from .polymarket import _CLOB, _GAMMA, _UA, _clob_client, _creds_present, _f, _jlist

log = logging.getLogger("trading-mcp.pm_ops")
logging.getLogger("httpx").setLevel(logging.WARNING)   # watcher polls every 2 min
_lock = threading.Lock()
_CANCELLED = {"CAN", "CANC", "CANCELLED", "PST", "POSTP", "POSTPONED", "ABD", "ABANDONED", "SUSP"}


# ----- storage ---------------------------------------------------------------

def _dir() -> Path:
    d = Path(os.environ.get("PM_DATA_DIR", "/data"))
    try:
        d.mkdir(parents=True, exist_ok=True)
        (d / ".w").touch()
        return d
    except OSError:
        d = Path("/tmp/pm-data")
        d.mkdir(parents=True, exist_ok=True)
        return d


def _now() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def _append(name: str, rec: dict) -> None:
    with _lock, open(_dir() / name, "a") as fh:
        fh.write(json.dumps(rec, default=str) + "\n")


def _read_lines(name: str) -> list[dict]:
    p = _dir() / name
    if not p.exists():
        return []
    out = []
    with open(p) as fh:
        for line in fh:
            try:
                out.append(json.loads(line))
            except ValueError:
                pass
    return out


def _load_json(name: str, default: Any) -> Any:
    p = _dir() / name
    try:
        return json.loads(p.read_text())
    except (OSError, ValueError):
        return default


def _save_json(name: str, obj: Any) -> None:
    p = _dir() / name
    tmp = p.with_suffix(".tmp")
    tmp.write_text(json.dumps(obj, default=str, indent=1))
    tmp.replace(p)


# ----- guards ----------------------------------------------------------------

def _limits() -> dict[str, float]:
    return {"max_order_usd": _f(os.environ.get("PM_MAX_ORDER_USD"), 10.0),
            "max_daily_buy_usd": _f(os.environ.get("PM_MAX_DAILY_BUY_USD"), 50.0),
            "max_buy_price": _f(os.environ.get("PM_MAX_BUY_PRICE"), 0.99)}


def _today_buys() -> float:
    day = _now()[:10]
    return round(sum(_f(r.get("usd")) for r in _read_lines("orders.jsonl")
                     if r.get("side") == "BUY" and str(r.get("ts", ""))[:10] == day), 4)


def _blocked() -> str | None:
    if os.environ.get("PM_TRADING_ENABLED", "1") == "0":
        return "PM_TRADING_ENABLED=0"
    if (_dir() / "KILL").exists():
        return "kill switch on (" + (_dir() / "KILL").read_text().strip()[:200] + ")"
    return None


def guard_buy(usd: float, price: float | None) -> str | None:
    """Return a refusal reason, or None if this buy is within limits."""
    b = _blocked()
    if b:
        return f"buys blocked: {b}"
    lim = _limits()
    if usd > lim["max_order_usd"] + 1e-9:
        return f"order ${usd:.2f} > PM_MAX_ORDER_USD ${lim['max_order_usd']:.2f}"
    if price is not None and price > lim["max_buy_price"] + 1e-9:
        return f"price {price} > PM_MAX_BUY_PRICE {lim['max_buy_price']}"
    today = _today_buys()
    if today + usd > lim["max_daily_buy_usd"] + 1e-9:
        return (f"daily buy cap: ${today:.2f} already today + ${usd:.2f} > "
                f"PM_MAX_DAILY_BUY_USD ${lim['max_daily_buy_usd']:.2f}")
    return None


def record_order(side: str, usd: float, **kw: Any) -> None:
    """Every submitted order (counted at submission, filled or not)."""
    _append("orders.jsonl", dict(ts=_now(), side=side, usd=round(usd, 4), **kw))


# ----- sports feed -----------------------------------------------------------

_MKT_KEYS = ("question", "slug", "conditionId", "outcomes", "outcomePrices", "clobTokenIds",
             "umaResolutionStatus", "sportsMarketType", "closed")


def _slim_event(e: dict) -> dict:
    """Keep only game state + the main (moneyline, else first open) market.
    Raw gamma events carry every prop market — ~1,900 of them OOM the pod."""
    ms = [m for m in (e.get("markets") or []) if not m.get("closed")]
    main = next((m for m in ms if m.get("sportsMarketType") == "moneyline"), ms[0] if ms else None)
    return {"slug": e.get("slug"), "title": e.get("title"),
            "startTime": e.get("startTime") or e.get("startDate"),
            "live": e.get("live"), "ended": e.get("ended"), "score": e.get("score"),
            "period": e.get("period"), "elapsed": e.get("elapsed"),
            "open_markets": len(ms),
            "markets": [{k: main.get(k) for k in _MKT_KEYS}] if main else []}


def _sports_events(hours_back: float = 36, max_pages: int = 60,
                   active_only: bool = False) -> list[dict]:
    """Open sports events (incl. esports) whose game starts within `hours_back`
    or later, slimmed page by page. Gamma orders by listing date, not game
    time, so every page is read and filtered on startTime here.
    active_only=True keeps only live/ended games (the watcher)."""
    cutoff = time.time() - hours_back * 3600
    out: list[dict] = []
    for page in range(max_pages):
        try:
            r = httpx.get(f"{_GAMMA}/events", params={
                "tag_slug": "sports", "closed": "false", "limit": 50,
                "offset": page * 50, "order": "startDate", "ascending": "false"},
                headers=_UA, timeout=30)
            r.raise_for_status()
            batch = r.json()
        except httpx.HTTPError:
            break
        if not batch:
            break
        n = len(batch)
        for e in batch:
            if active_only and not (e.get("live") or e.get("ended")):
                continue
            st = e.get("startTime") or e.get("startDate") or ""
            try:
                ts = datetime.fromisoformat(st.replace("Z", "+00:00")).timestamp()
            except ValueError:
                ts = time.time()
            if ts >= cutoff:
                out.append(_slim_event(e))
        del batch, r
        if n < 50:
            break
    return out


def _main_market(e: dict) -> dict | None:
    ms = e.get("markets") or []
    return ms[0] if ms else None


def _books(tokens: list[str]) -> dict[str, dict]:
    out: dict[str, dict] = {}
    for i in range(0, len(tokens), 250):
        chunk = tokens[i:i + 250]
        try:
            r = httpx.post(f"{_CLOB}/books", json=[{"token_id": t} for t in chunk],
                           headers=_UA, timeout=45)
            r.raise_for_status()
        except httpx.HTTPError:
            continue
        for b in r.json():
            bids = sorted(((_f(x["price"]), _f(x["size"])) for x in b.get("bids", [])), reverse=True)
            asks = sorted(((_f(x["price"]), _f(x["size"])) for x in b.get("asks", [])))
            out[b.get("asset_id")] = {
                "bid": bids[0][0] if bids else None, "bid_size": bids[0][1] if bids else 0.0,
                "ask": asks[0][0] if asks else None, "ask_size": asks[0][1] if asks else 0.0,
                "ask_usd_to_0.97": round(sum(p * s for p, s in asks if p <= 0.97), 2)}
    return out


def _game_row(e: dict, m: dict | None) -> dict:
    period = str(e.get("period") or "")
    row = {"slug": e.get("slug"), "title": e.get("title"),
           "start": e.get("startTime") or e.get("startDate"),
           "live": bool(e.get("live")), "ended": bool(e.get("ended")),
           "score": e.get("score"), "period": period, "elapsed": e.get("elapsed"),
           # CAN/PST/… or esports "0/3" (ended without a map played = forfeit/cancel)
           "cancelled_or_postponed": period.upper() in _CANCELLED or bool(re.match(r"^0/\d", period)),
           "open_markets": e.get("open_markets")}
    if m:
        row["market"] = {"question": m.get("question"), "slug": m.get("slug"),
                         "condition_id": m.get("conditionId"),
                         "outcomes": _jlist(m.get("outcomes")),
                         "gamma_prices": [_f(p) for p in _jlist(m.get("outcomePrices"))],
                         "tokens": _jlist(m.get("clobTokenIds")),
                         "uma_status": m.get("umaResolutionStatus")}
    return row


# ----- watcher ---------------------------------------------------------------

_mid_hist: dict[str, list[tuple[float, float]]] = {}
_seen: dict[str, float] = {}
_watch_state: dict[str, Any] = {"last_sweep": None, "sweeps": 0, "errors": 0, "last_error": None}


def _queue_push(kind: str, key: str, payload: dict) -> None:
    now = time.time()
    if now - _seen.get(key, 0) < 3600:          # one item per key per hour
        return
    _seen[key] = now
    rec = {"id": uuid.uuid4().hex[:10], "ts": _now(), "kind": kind, "key": key,
           "status": "new", **payload}
    _append("watch.jsonl", rec)
    q = _load_json("queue.json", [])
    q.append(rec)
    _save_json("queue.json", q[-500:])


def _sweep() -> None:
    max_ask = _f(os.environ.get("PM_WATCH_MAX_ASK"), 0.97)
    jump = _f(os.environ.get("PM_WATCH_JUMP"), 0.15)
    evs = _sports_events(hours_back=30, active_only=True)
    rows = []
    for e in evs:
        m = _main_market(e)
        # games only: props/futures events carry no moneyline
        if m and m.get("sportsMarketType") == "moneyline" and len(_jlist(m.get("clobTokenIds"))) == 2:
            rows.append((e, m))
    toks = [t for _, m in rows for t in _jlist(m.get("clobTokenIds"))]
    books = _books(toks)
    now = time.time()
    for e, m in rows:
        g = _game_row(e, m)
        mk = g["market"]
        for i, t in enumerate(mk["tokens"]):
            b = books.get(t) or {}
            if g["ended"] and not g["cancelled_or_postponed"]:
                fav = mk["gamma_prices"][i] >= 0.5
                if fav and b.get("ask") is not None and b["ask"] <= max_ask:
                    _queue_push("ended_winner_cheap", f"end:{t}", {
                        "game": g["slug"], "score": g["score"], "period": g["period"],
                        "outcome": mk["outcomes"][i], "token_id": t, "ask": b["ask"],
                        "ask_size": b["ask_size"], "ask_usd_to_0.97": b["ask_usd_to_0.97"],
                        "gamma_price": mk["gamma_prices"][i], "uma": mk["uma_status"]})
            if g["live"] and b.get("bid") is not None and b.get("ask") is not None:
                mid = (b["bid"] + b["ask"]) / 2
                h = [x for x in _mid_hist.get(t, []) if now - x[0] <= 300]
                h.append((now, mid))
                _mid_hist[t] = h
                if len(h) >= 2 and abs(mid - h[0][1]) >= jump:
                    _queue_push("live_jump", f"jump:{t}:{int(now // 600)}", {
                        "game": g["slug"], "score": g["score"], "period": g["period"],
                        "elapsed": g["elapsed"], "outcome": mk["outcomes"][i], "token_id": t,
                        "mid_from": round(h[0][1], 4), "mid_to": round(mid, 4),
                        "bid": b["bid"], "ask": b["ask"], "ask_size": b["ask_size"]})
    for t in list(_mid_hist):
        if not _mid_hist[t] or now - _mid_hist[t][-1][0] > 900:
            _mid_hist.pop(t, None)
    _watch_state.update(last_sweep=_now(), games_checked=len(rows))
    _watch_state["sweeps"] += 1


def _watch_loop() -> None:
    interval = max(30.0, _f(os.environ.get("PM_WATCH_INTERVAL"), 120.0))
    log.info("pm watcher started (log-only, every %.0fs)", interval)
    while True:
        try:
            _sweep()
        except Exception as e:  # noqa: BLE001 — watcher must never die
            _watch_state["errors"] += 1
            _watch_state["last_error"] = f"{_now()} {e!r}"[:300]
            log.warning("pm watcher sweep failed: %r", e)
        time.sleep(interval)


# ----- tools -----------------------------------------------------------------

def register(mcp: FastMCP) -> int:
    count = 0

    @mcp.tool()
    def polymarket_get_live_games(state: str = "live_or_ended", search: str = "",
                                  limit: int = 40, with_books: bool = True) -> dict[str, Any]:
        """Live sports/esports state from Polymarket's own feed (Gamma events —
        the same source the markets settle against): score, period, elapsed,
        live, ended, plus the main (moneyline) market with REAL best bid/ask
        per outcome from the CLOB (gamma prices can be ghosts).

        state: live | ended | upcoming | live_or_ended (default) | all.
        search: substring of slug/title (e.g. 'nfl', 'cs2', 'chiefs').

        ⚠ `ended` is not `decided`: cancelled/postponed games (period CAN/PST…,
        flagged cancelled_or_postponed) usually settle 50/50. Check the score
        and flag before treating an ended game as won. After a real final,
        the winner usually has NO asks at all — nobody sells it below $1."""
        evs = _sports_events(hours_back=36)
        now = time.time()

        def keep(e: dict) -> bool:
            lv, en = bool(e.get("live")), bool(e.get("ended"))
            if state == "live":
                return lv
            if state == "ended":
                return en
            if state == "upcoming":
                return not lv and not en
            if state == "live_or_ended":
                return lv or en
            return True

        pick = [e for e in evs if keep(e)]
        if search:
            q = search.lower()
            pick = [e for e in pick if q in (e.get("slug") or "").lower()
                    or q in (e.get("title") or "").lower()]
        pick = pick[:limit]
        rows = [_game_row(e, _main_market(e)) for e in pick]
        if with_books:
            toks = [t for r in rows for t in (r.get("market") or {}).get("tokens", [])]
            bk = _books(toks)
            for r in rows:
                mk = r.get("market")
                if mk:
                    mk["books"] = [dict(outcome=o, **(bk.get(t) or {}))
                                   for o, t in zip(mk["outcomes"], mk["tokens"])]
        return {"now_utc": _now(), "scanned": len(evs), "matched": len(rows),
                "games": rows, "_elapsed_s": round(time.time() - now, 1)}

    @mcp.tool()
    def pm_guard_status() -> dict[str, Any]:
        """Server-side trading guards: whether buys are allowed, the limits,
        $ of buys submitted today (UTC), and the watcher's health."""
        lim = _limits()
        today = _today_buys()
        return {"buys_blocked": _blocked(), "limits": lim, "today_buys_usd": today,
                "today_remaining_usd": round(max(0.0, lim["max_daily_buy_usd"] - today), 2),
                "watcher": dict(_watch_state, mode=os.environ.get("PM_WATCH_MODE", "log")),
                "data_dir": str(_dir())}

    @mcp.tool()
    def pm_kill_switch(reason: str) -> dict[str, Any]:
        """STOP all new buys (place_order BUY and combo buys) until a human
        clears it. Use when something looks wrong: unexpected fills, equity
        drop, data you cannot explain. Sells keep working. Cannot be undone
        from here by design — clearing needs `kubectl exec … rm /data/KILL`."""
        (_dir() / "KILL").write_text(f"{_now()} {reason}")
        _append("journal_log.jsonl", {"ts": _now(), "text": f"KILL SWITCH: {reason}"})
        return {"buys_blocked": _blocked()}

    @mcp.tool()
    def pm_journal_write(key: str, entry: dict[str, Any]) -> dict[str, Any]:
        """Upsert one journal record (persists across runs and restarts).
        Convention: key = '<condition_id>:<outcome>' for a position/candidate
        thesis; 'state' for run-level state (e.g. high-water equity). The
        entry replaces the previous one for that key; `updated` is stamped."""
        with _lock:
            j = _load_json("journal.json", {})
            j[key] = dict(entry, updated=_now())
            _save_json("journal.json", j)
        return {"ok": True, "key": key, "keys": len(j)}

    @mcp.tool()
    def pm_journal_read(prefix: str = "", log_lines: int = 20) -> dict[str, Any]:
        """Read the journal: all records whose key starts with `prefix` (empty =
        all), plus the last `log_lines` run-log lines. Read this FIRST every run."""
        j = _load_json("journal.json", {})
        recs = {k: v for k, v in j.items() if k.startswith(prefix)}
        return {"records": recs, "count": len(recs),
                "run_log": _read_lines("journal_log.jsonl")[-log_lines:]}

    @mcp.tool()
    def pm_journal_delete(key: str) -> dict[str, Any]:
        """Remove a journal record (e.g. a position fully closed and reported)."""
        with _lock:
            j = _load_json("journal.json", {})
            gone = j.pop(key, None) is not None
            _save_json("journal.json", j)
        return {"deleted": gone}

    @mcp.tool()
    def pm_journal_log(text: str) -> dict[str, Any]:
        """Append one run-log line (e.g. the per-run summary: equity, cash,
        buys today, actions, kill-switch state). Append-only."""
        _append("journal_log.jsonl", {"ts": _now(), "text": text})
        return {"ok": True}

    @mcp.tool()
    def pm_queue_list(status: str = "new", limit: int = 50) -> dict[str, Any]:
        """Items the background watcher queued for a Claude run: ended games
        whose winner still has a real ask ≤ PM_WATCH_MAX_ASK, and big live
        price jumps. status: new | done | all. Verify every item live
        (polymarket_get_live_games / polymarket_get_books) — it may be stale."""
        q = _load_json("queue.json", [])
        if status != "all":
            q = [x for x in q if x.get("status") == status]
        return {"count": len(q), "items": q[-limit:]}

    @mcp.tool()
    def pm_queue_ack(ids: list[str], note: str = "") -> dict[str, Any]:
        """Mark queue items handled (status=done) with a short note of what was
        decided, so the next run does not re-process them."""
        with _lock:
            q = _load_json("queue.json", [])
            n = 0
            for x in q:
                if x.get("id") in ids:
                    x.update(status="done", note=note, done_ts=_now())
                    n += 1
            _save_json("queue.json", q)
        return {"acked": n}

    @mcp.tool()
    def pm_watch_stats(hours: float = 24) -> dict[str, Any]:
        """What the watcher has seen: counts and $ inventory of ended-game
        winners offered ≤ threshold, and live jumps. This is the evidence for
        whether an auto-buy lane would ever have anything to buy."""
        cut = time.time() - hours * 3600
        rows = []
        for r in _read_lines("watch.jsonl"):
            try:
                ts = datetime.fromisoformat(r["ts"].replace("Z", "+00:00")).timestamp()
            except (KeyError, ValueError):
                continue
            if ts >= cut:
                rows.append(r)
        ended = [r for r in rows if r.get("kind") == "ended_winner_cheap"]
        jumps = [r for r in rows if r.get("kind") == "live_jump"]
        return {"hours": hours, "watcher": _watch_state,
                "ended_winner_cheap": {"count": len(ended),
                                       "usd_available_to_0.97": round(sum(_f(r.get("ask_usd_to_0.97")) for r in ended), 2),
                                       "latest": ended[-10:]},
                "live_jumps": {"count": len(jumps), "latest": jumps[-10:]}}

    count += 11

    if _creds_present():
        @mcp.tool()
        def polymarket_cancel_all() -> dict[str, Any]:
            """Cancel ALL resting CLOB orders for the wallet (e.g. clear stale
            buys at the start of a run)."""
            resp = _clob_client().cancel_all()
            return resp if isinstance(resp, dict) else {"raw": str(resp)}

        count += 1

    if os.environ.get("PM_WATCH_MODE", "log") != "off":
        threading.Thread(target=_watch_loop, name="pm-watcher", daemon=True).start()

    return count
