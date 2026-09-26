#!/usr/bin/env python3
"""Live A/B harness: legacy RTDS vs core/polybolt.py, READ-ONLY (no orders).

Runs three feeds side by side for --secs seconds:
  legacy : run_rtds(topics, state=L)                 (the current production path)
  pb     : PolyBoltFeed(P, coins, "polybolt")         (PolyBolt only, derived points)
  both   : run_price_feed(topics) with PM_PRICE_FEED=both into the global rtds_state
and every second compares, per symbol:
  twap_at     P vs L on every stamp both hold                    (expect exactly 0)
  point_at    P (derived) vs L (real Chainlink) on the same stamp
  window_mean P vs L for pseudo-bars ending E = now+tl, window [E-62, E-3]
  settle      each estimate vs the TWAP tick at E once it lands (the truth)
  both-mode   global rtds_state points must equal L while RTDS is alive.
Prints a summary (bps). Credentials: POLYMARKET_API_* env, else POLYMARKET_PK
env, else --creds-yaml (credentials.polymarketPrivateKey); nothing is printed.

  python3 every-tick-single/tools/polybolt_harness.py --secs 300 --coins btc,eth,sol \
      --creds-yaml every-tick-single/chart/bots/crypto.secret.yaml
"""
from __future__ import annotations

import argparse
import asyncio
import os
import statistics as st
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..", "src"))

ap = argparse.ArgumentParser()
ap.add_argument("--secs", type=float, default=300)
ap.add_argument("--coins", default="btc,eth,sol")
ap.add_argument("--creds-yaml", default="")
ap.add_argument("--tls", default="3,5,10,20,30")
args = ap.parse_args()

if not os.getenv("POLYMARKET_API_KEY") and not os.getenv("POLYMARKET_PK") and args.creds_yaml:
    import yaml
    c = yaml.safe_load(open(args.creds_yaml))["credentials"]
    os.environ["POLYMARKET_PK"] = c["polymarketPrivateKey"]
    os.environ["POLYMARKET_SIGNATURE_TYPE"] = str(c.get("polymarketSignatureType") or 0)
    if c.get("polymarketFunder"):
        os.environ["POLYMARKET_FUNDER"] = c["polymarketFunder"]
os.environ["PM_PRICE_FEED"] = "both"
os.environ["PM_PB_SYMBOLS"] = args.coins

import core.polybolt as pbm                      # noqa: E402  (env first)
from core.rtds import RTDSState, rtds_state, run_rtds  # noqa: E402

TOPICS = ("crypto_prices_chainlink", "crypto_prices_twap_sixty")
COINS = [c.strip() for c in args.coins.split(",") if c.strip()]
SYMS = [f"{c}/usd" for c in COINS]
TLS = [int(x) for x in args.tls.split(",")]
bps = lambda a, b: (a - b) / b * 1e4                          # noqa: E731


async def compare(L: RTDSState, P: RTDSState, t_end: float):
    tw_d = {s: [] for s in SYMS}; tw_miss = {s: [0, 0] for s in SYMS}
    pt_d = {s: [] for s in SYMS}; both_d = {s: [] for s in SYMS}
    wm = {s: {tl: [] for tl in TLS} for s in SYMS}
    pending = []                  # (sym, E, tl, legacy_est, pb_est)
    seen_tw = {s: set() for s in SYMS}; seen_pt = {s: set() for s in SYMS}
    while time.time() < t_end:
        await asyncio.sleep(1.0)
        now = time.time()
        for s in SYMS:
            lt, pt = L.twap.get(s, {}), P.twap.get(s, {})
            for k in list(pt):
                if k in seen_tw[s] or k > now - 3:
                    continue
                seen_tw[s].add(k)
                if k in lt:
                    tw_d[s].append(abs(bps(pt[k], lt[k])))
                else:
                    tw_miss[s][0] += 1
            lp, pp = L.point.get(s, {}), P.point.get(s, {})
            if pp:
                edge = max(pp)
                for k in range(edge - 70, edge - 60):        # settled region
                    if k in seen_pt[s] or k not in pp or k not in lp:
                        continue
                    seen_pt[s].add(k)
                    pt_d[s].append(abs(bps(pp[k], lp[k])))
            gp = rtds_state.point.get(s, {})
            for k in list(lp)[-20:]:
                if k in gp and now - k < 30:
                    both_d[s].append(abs(bps(gp[k], lp[k])))
            for tl in TLS:
                E = int(now) + tl
                a = L.window_mean(s, E - 62, E - 3)
                b = P.window_mean(s, E - 62, E - 3)
                if a and b:
                    wm[s][tl].append(abs(bps(b[0], a[0])))
                    pending.append((s, E, tl, a, b))
        keep = []
        for s, E, tl, a, b in pending:
            tru = L.twap.get(s, {}).get(E)
            if tru is None:
                if time.time() - E < 10:
                    keep.append((s, E, tl, a, b))
                continue
            K = L.twap.get(s, {}).get(E - 300)      # pseudo-strike: 5m-earlier tick
            side = None if K is None else ((a[0] > K) == (b[0] > K), (b[0] > K) == (tru > K),
                                           (a[0] > K) == (tru > K))
            wm[s].setdefault(("settle", tl), []).append(
                (abs(bps(a[0], tru)), abs(bps(b[0], tru)), side, a[1], b[1]))
        pending = keep
    return tw_d, tw_miss, pt_d, both_d, wm


def _fmt(xs):
    if not xs:
        return "n=0"
    xs = sorted(xs)
    return f"n={len(xs)} mean={st.mean(xs):.4f} p95={xs[int(.95 * (len(xs) - 1))]:.4f} max={xs[-1]:.4f}"


async def main():
    L = RTDSState(); P = RTDSState()
    feed = pbm.PolyBoltFeed(P, COINS, "polybolt")
    t_end = time.time() + args.secs
    tasks = [asyncio.create_task(run_rtds(TOPICS, state=L)),
             asyncio.create_task(feed.run()),
             asyncio.create_task(pbm.run_price_feed(TOPICS))]
    tw_d, tw_miss, pt_d, both_d, wm = await compare(L, P, t_end)
    for t in tasks:
        t.cancel()
    print(f"\n=== polybolt harness  {args.secs:.0f}s  coins={','.join(COINS)}  "
          f"pb sessions={feed.session} mismatch={feed.mismatch} dropped={feed.dropped} "
          f"lat_ewma legacy={L.lat_ewma:.2f}s pb(derived)={P.lat_ewma:.2f}s")
    for s in SYMS:
        print(f"\n[{s}]")
        print(f"  twap_at   |pb-legacy| bps  {_fmt(tw_d[s])}   pb-only stamps={tw_miss[s][0]}")
        print(f"  point_at  |derived-real| bps (60-70s behind edge)  {_fmt(pt_d[s])}")
        print(f"  both-mode |sink-legacy| point bps  {_fmt(both_d[s])}")
        for tl in TLS:
            print(f"  window_mean tl={tl:>2}  |pb-legacy| {_fmt(wm[s][tl])}")
            r = wm[s].get(("settle", tl), [])
            if r:
                print(f"     vs settle tick: |legacy-truth| mean={st.mean(x[0] for x in r):.4f} "
                      f"|pb-truth| mean={st.mean(x[1] for x in r):.4f} max={max(x[1] for x in r):.4f} "
                      f"side(vs tick@E-300) pb==legacy {sum(x[2][0] for x in r if x[2])}/"
                      f"{sum(1 for x in r if x[2])} pb-right {sum(x[2][1] for x in r if x[2])} "
                      f"legacy-right {sum(x[2][2] for x in r if x[2])}  obs L/P="
                      f"{st.mean(x[3] for x in r):.1f}/{st.mean(x[4] for x in r):.1f}")


if __name__ == "__main__":
    asyncio.run(main())
