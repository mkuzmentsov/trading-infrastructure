"""PolyBolt — Polymarket's replacement for the RTDS reference-price topics.

Polymarket announced on 2026-09-15 that the RTDS price topics are "legacy"
(removal ~1 month after SDK 0.11.0, est. mid-October 2026). This module feeds
the SAME `rtds_state` object (core/rtds.py) from the new socket so that
twapedge.py / multi_recorder.py / openlag.py read it unchanged.

Selected by env `PM_PRICE_FEED` through `run_price_feed(topics)`:

  rtds      (default) — exactly `run_rtds(topics)`; this module is not touched.
  polybolt  — PolyBolt only.
  both      — both sockets connected. TWAP: PolyBolt preferred (bit-identical
              values, ~0.25s earlier), RTDS written only for a symbol whose
              PolyBolt TWAP is stale. Points: the REAL Chainlink ticks from RTDS
              while they flow; per symbol, when RTDS points go stale
              (> PM_PB_STALE_S) the PolyBolt-derived points take over.

What PolyBolt carries (measured 2026-09-26, docs/polybolt-migration-20260926.md)
  * `price.crypto.twap` (window 60 only) — Chainlink TWAP-60, the settlement
    series. Values are BIT-IDENTICAL to RTDS `crypto_prices_twap_sixty`
    (842/842 ticks on btc/eth/sol, exact decimal equality).
  * `price.crypto` — PYTH, NOT Chainlink. There is no Chainlink point channel.

So the per-second Chainlink POINT stream (`rtds_state.point`, which the bot's
window_mean reconstruction averages) must be DERIVED. The TWAP tick stamped t
is the mean of the Chainlink points over [t-62, t-3] (identity holds to 1e-12
bps), so consecutive TWAP ticks give 60-second point differences exactly:
    p(k) - p(k-60) = 60 * (TWAP(k+3) - TWAP(k+2)).
That leaves a 60-periodic, zero-sum null space (invisible to every 60-second
mean) which is pinned by a soft prior on the 1-second CHANGES of Pyth (lagged
1s: Pyth leads the Chainlink stamps by ~1s). Levels are never compared across
sources — the TWAP fixes the level exactly. Two venue quirks are handled:
  * stamp jitter: ~20% of TWAP ticks are stamped +-1s off their window (seen
    as a duplicated value); each tick's window offset is chosen in {-1,0,+1}
    by residual after a first solve (iteratively re-weighted least squares).
  * derived points only exist up to (latest TWAP stamp - 3), i.e. they are
    ~2.5-3s staler than the RTDS relay. Nothing is extrapolated past that edge
    (PM_PB_POINT=derive) — the bot's own forward-fill handles the rest exactly
    as it does for relay gaps.

Env
  PM_PRICE_FEED    rtds | polybolt | both                  (default rtds)
  PM_POLYBOLT_URL  wss://ws-live-v2.polymarket.com/ws
  PM_PB_SYMBOLS    comma list of coins, e.g. "btc,eth" (default: $COIN, or all)
  PM_PB_POINT      derive | off                            (default derive)
  PM_PB_STALE_S    per-symbol staleness for fallback       (default 5)
  PM_PB_HORIZON    seconds of points solved per pass       (default 180)
  PM_PB_REVISE     trailing seconds of derived points rewritten each pass (60)
  PM_PB_EXTEND     seconds past the TWAP edge filled from Pyth changes (0 = off)
  Credentials: POLYMARKET_API_KEY/_SECRET/_PASSPHRASE, else derived READ-ONLY
  (GET /auth/derive-api-key) from POLYMARKET_PK via py_clob_client_v2.
"""
from __future__ import annotations

import asyncio
import json
import os
import random
import time

import websockets

from config import log
from core.rtds import RTDSState, rtds_state, run_rtds

PB_URL = os.getenv("PM_POLYBOLT_URL", "wss://ws-live-v2.polymarket.com/ws")
PRICE_FEED = os.getenv("PM_PRICE_FEED", "rtds").strip().lower() or "rtds"
POINT_MODE = os.getenv("PM_PB_POINT", "derive").strip().lower()
STALE_S = float(os.getenv("PM_PB_STALE_S", "5"))
HORIZON = int(os.getenv("PM_PB_HORIZON", "180"))
REVISE = int(os.getenv("PM_PB_REVISE", "60"))
# seconds past the TWAP-determined edge to fill from Pyth changes (0 = strict)
EXTEND = int(os.getenv("PM_PB_EXTEND", "0"))
DATA_WATCHDOG_S = 15.0        # no data frame at all → reconnect
SYM_WATCHDOG_S = 20.0         # one symbol silent while others flow → resubscribe
ALL_COINS = ("btc", "eth", "sol", "xrp", "doge", "bnb", "hype", "zec")
# price.crypto (Pyth) list per docs; hype/zec have none → smoothness prior only
PYTH_COINS = {"btc", "eth", "sol", "xrp", "doge", "bnb"}
PYTH_LAG = 1                  # Pyth(t-1) best matches Chainlink(t) on 1s & 5s changes
TWAP_W = 60                   # PolyBolt has ONLY the 60s window
WIN_LO, WIN_HI = 62, 3        # TWAP(t) = mean(point[t-62 .. t-3])
# extra prior scales: ((seconds, weight), ...) on Pyth h-second changes
PRIOR_MULTI: tuple = ((5, 3.0),)


def _coins() -> list[str]:
    raw = os.getenv("PM_PB_SYMBOLS", "").strip()
    if raw:
        return [c.strip().lower().split("/")[0].removesuffix("usd")
                for c in raw.split(",") if c.strip()]
    coin = os.getenv("COIN", "").strip().lower()
    return [coin] if coin else list(ALL_COINS)


def _pb_to_rtds(sym: str) -> str:
    """'btcusd' → 'btc/usd' (the key every rtds_state reader uses)."""
    s = (sym or "").lower()
    return s[:-3] + "/usd" if s.endswith("usd") and "/" not in s else s


def _creds() -> dict:
    k = os.getenv("POLYMARKET_API_KEY", "")
    if k:
        return {"apiKey": k, "secret": os.getenv("POLYMARKET_API_SECRET", ""),
                "passphrase": os.getenv("POLYMARKET_API_PASSPHRASE", "")}
    pk = os.getenv("POLYMARKET_PK", "")
    if not pk:
        raise RuntimeError("polybolt: no CLOB creds (POLYMARKET_API_* or POLYMARKET_PK)")
    from py_clob_client_v2 import ClobClient
    cl = ClobClient(host="https://clob.polymarket.com", key=pk, chain_id=137,
                    signature_type=int(os.getenv("POLYMARKET_SIGNATURE_TYPE", "0") or 0),
                    funder=os.getenv("POLYMARKET_FUNDER", "") or None)
    c = cl.derive_api_key()       # GET, read-only: never mints a new key
    return {"apiKey": c.api_key, "secret": c.api_secret, "passphrase": c.api_passphrase}


# ── point reconstruction ────────────────────────────────────────────────────
def solve_points(twap: dict[int, float], pyth: dict[int, float] | None, last: int,
                 horizon: int = HORIZON, iters: int = 2,
                 extend: int = 0) -> dict[int, float] | None:
    """Least-squares Chainlink points over [last-2-horizon+1, last-2] from the
    TWAP-60 ticks (hard-ish constraints, window offset chosen per tick) and a
    soft prior on Pyth 1s changes (or zero-change when Pyth is missing).

    Returns {second: price} for seconds <= last-3 (the determined region), or
    None when there is not enough TWAP history (needs > 60 ticks).
    `extend` > 0 additionally returns up to that many seconds PAST the edge,
    carried forward by Pyth changes only (no TWAP constrains them) — only for
    seconds whose lagged Pyth tick has already arrived.
    """
    import numpy as np
    hi = last - 2                       # +1 so a tick with offset +1 still fits
    ext_hi = hi
    if extend > 0 and pyth:
        top = max(pyth) + PYTH_LAG
        while ext_hi < min(last - WIN_HI + extend, top) \
                and pyth.get(ext_hi + 1 - PYTH_LAG) is not None \
                and pyth.get(ext_hi - PYTH_LAG) is not None:
            ext_hi += 1
    lo = hi - horizon + 1
    hi = max(hi, ext_hi)
    n = hi - lo + 1
    ref = twap.get(last)
    if ref is None or ref <= 0:
        return None
    # ── TWAP ticks. Stamp jitter (measured 2026-09-26, 8 coins): the tick
    # stamped t is the window ending t-3 (offset 0) or t-2 (offset +1), never
    # anything else. A run of +1 always ends with a DUPLICATED value (the next
    # stamp repeats the same window at offset 0). So: drop the duplicate,
    # force its predecessor to +1, and let a 2-state Viterbi place the silent
    # 0→+1 switches (a skipped window) by residual.
    ts, forced, after_dup = [], set(), set()
    for t in range(lo + WIN_LO, last + 1):
        v = twap.get(t)
        if v is None:
            continue
        if twap.get(t - 1) == v:
            forced.add(t - 1)
            after_dup.add(t + 1)
            continue
        ts.append(t)
    if len(ts) < 45:
        return None
    sc = 1e4 / ref                      # work in bps of ref (well conditioned)
    y = np.array([(twap[t] - ref) * sc for t in ts])
    # prior rows: x[k]-x[k-1] = d_k (Pyth change, lagged), else 0 (random walk)
    pr_i, pr_d, pr_w = [], [], []
    for k in range(lo + 1, hi + 1):
        d = None
        if pyth:
            a, b = pyth.get(k - PYTH_LAG), pyth.get(k - 1 - PYTH_LAG)
            if a is not None and b is not None:
                d = (a - b) * sc
        pr_i.append(k - lo)
        pr_d.append(0.0 if d is None else d)
        pr_w.append(1 / 0.3 if d is not None else 1 / 0.6)
    pr_j = [i - 1 for i in pr_i]
    if pyth and PRIOR_MULTI:
        # multi-scale rows: x[k]-x[k-h] = Pyth h-second change (5s changes
        # correlate 0.84-0.95 with Chainlink vs 0.3-0.6 for 1s changes)
        for h, w in PRIOR_MULTI:
            for k in range(lo + h, hi + 1):
                a, b = pyth.get(k - PYTH_LAG), pyth.get(k - h - PYTH_LAG)
                if a is not None and b is not None:
                    pr_i.append(k - lo)
                    pr_j.append(k - h - lo)
                    pr_d.append((a - b) * sc)
                    pr_w.append(w)
    offs = [1 if t in forced else 0 for t in ts]

    def _solve(w_t: float):
        rows = len(ts) + len(pr_i)
        A = np.zeros((rows, n))
        rhs = np.zeros(rows)
        r = 0
        for j, t in enumerate(ts):
            a0, a1 = t - WIN_LO + offs[j] - lo, t - WIN_HI + offs[j] - lo
            if a0 < 0 or a1 >= n:
                continue
            A[r, a0:a1 + 1] = w_t / 60.0
            rhs[r] = w_t * y[j]
            r += 1
        for i, j, d, w in zip(pr_i, pr_j, pr_d, pr_w):
            A[r, i] = w
            A[r, j] = -w
            rhs[r] = w * d
            r += 1
        return np.linalg.lstsq(A[:r], rhs[:r], rcond=None)[0]

    def _viterbi(x) -> list[int]:
        cs = np.concatenate([[0.0], np.cumsum(x)])
        big = 1e9
        em = []
        for j, t in enumerate(ts):
            e = []
            for o in (0, 1):
                a0, a1 = t - WIN_LO + o - lo, t - WIN_HI + o - lo
                if a0 < 0 or a1 >= n:
                    e.append(0.0)            # outside the horizon: uninformative
                else:
                    r_ = ((cs[a1 + 1] - cs[a0]) / 60.0 - y[j]) / 0.01
                    e.append(r_ * r_)
            if t in forced:
                e[0] = big
            em.append(e)
        # transitions: 0→0 / 1→1 free, 0→1 small (a skipped window),
        # 1→0 only across a dropped duplicate or a stamp hole
        cost = list(em[0])
        back = []
        for j in range(1, len(ts)):
            free = ts[j] in after_dup or ts[j] - ts[j - 1] > 1
            c10 = 0.0 if free else big
            c01 = 4.0
            n0 = min((cost[0], 0), (cost[1] + c10, 1))
            n1 = min((cost[0] + c01, 0), (cost[1], 1))
            back.append((n0[1], n1[1]))
            cost = [n0[0] + em[j][0], n1[0] + em[j][1]]
        st = 0 if cost[0] <= cost[1] else 1
        path = [st]
        for b in reversed(back):
            st = b[st]
            path.append(st)
        return path[::-1]

    x = _solve(20.0)                    # soft first pass: offsets still rough
    for _ in range(max(1, iters)):
        new = _viterbi(x)
        changed = new != offs
        offs = new
        x = _solve(200.0)               # TWAP rows ~0.005 bps "sigma"
        if not changed:
            break
    out = {}
    top_k = max(last - WIN_HI, ext_hi if extend > 0 else -1)
    for i in range(n):
        k = lo + i
        if k <= top_k:
            out[k] = ref + float(x[i]) / sc
    return out


class _Sym:
    __slots__ = ("twap", "pyth", "last_twap_rx", "last_pyth_rx", "solved_to")

    def __init__(self) -> None:
        self.twap: dict[int, float] = {}
        self.pyth: dict[int, float] = {}
        self.last_twap_rx = 0.0
        self.last_pyth_rx = 0.0
        self.solved_to = 0


class PolyBoltFeed:
    """One PolyBolt connection writing into `sink` (an RTDSState)."""

    def __init__(self, sink: RTDSState, coins: list[str], mode: str,
                 legacy: RTDSState | None = None) -> None:
        self.sink = sink
        self.coins = coins
        self.mode = mode                       # "polybolt" | "both"
        self.legacy = legacy                   # RTDS shadow state in "both"
        self.syms: dict[str, _Sym] = {f"{c}/usd": _Sym() for c in coins}
        self.last_data_at = 0.0
        self.session = 0
        self.mismatch = 0
        self.dropped = 0
        self.derived_n = 0
        self.shadow_n = 0             # `both`: derived-vs-real point error (bps)
        self.shadow_sum = 0.0
        self.shadow_max = 0.0
        self._creds: dict | None = None
        self._last_seq: dict[str, int] = {}
        self._solve_busy = False

    # ── subscriptions ───────────────────────────────────────────────────────
    def _subs(self, coins=None) -> list[dict]:
        coins = coins or self.coins
        s = [{"channel": "price.crypto.twap",
              "filter": {"symbol": f"{c}usd", "window_seconds": TWAP_W}} for c in coins]
        if POINT_MODE == "derive":
            s += [{"channel": "price.crypto", "filter": {"symbol": f"{c}usd"}}
                  for c in coins if c in PYTH_COINS]
        return s

    # ── ingest ──────────────────────────────────────────────────────────────
    def _legacy_point_fresh(self, sym: str, now: float) -> bool:
        if self.legacy is None:
            return False
        d = self.legacy.point.get(sym)
        return bool(d) and now - max(d) <= STALE_S

    def _put_twap(self, sym: str, ts: int, v: float, now: float) -> None:
        st = self.syms.setdefault(sym, _Sym())
        st.twap[ts] = v
        if len(st.twap) > 900:
            for k in [k for k in st.twap if k < ts - 600]:
                st.twap.pop(k, None)
        old = self.sink.twap.get(sym, {}).get(ts)
        if old is not None and abs(old - v) > 1e-9 * max(abs(v), 1.0):
            self.mismatch += 1
            if self.mismatch <= 20 or self.mismatch % 500 == 0:
                log.warning("polybolt: twap mismatch %s ts=%d rtds=%r pb=%r (n=%d)",
                            sym, ts, old, v, self.mismatch)
        self.sink._put(self.sink.twap, sym, ts, v)

    def ingest(self, msg: dict, now: float) -> bool:
        """Returns True if a TWAP tick arrived (→ re-solve points)."""
        ch = msg.get("channel")
        pl = msg.get("payload")
        if not ch or not isinstance(pl, dict):
            return False
        seq = msg.get("seq")
        if isinstance(seq, int):
            prev = self._last_seq.get(ch)
            if prev is not None and seq != prev + 1:
                log.warning("polybolt: %s seq gap %s→%s", ch, prev, seq)
            self._last_seq[ch] = seq
        if msg.get("dropped"):
            self.dropped += int(msg["dropped"])
            log.warning("polybolt: %s dropped=%s (slow consumer)", ch, msg["dropped"])
        items = pl.get("data") if msg.get("snapshot") else [pl]
        if not isinstance(items, list):
            return False
        sym = _pb_to_rtds(pl.get("symbol") or "")
        got_twap = False
        for it in items:
            if not isinstance(it, dict):
                continue
            s = _pb_to_rtds(it.get("symbol") or "") or sym
            ts = it.get("timestamp")
            v = it.get("full_accuracy_value")
            if v is None:
                v = it.get("value")
            if not s or ts is None or v is None:
                continue
            try:
                v = float(v)     # decimal string — NO E18 scaling on PolyBolt
                ts = float(ts)
            except (TypeError, ValueError):
                continue
            if ts > 1e12:
                ts /= 1000.0
            ts = int(round(ts))
            st = self.syms.setdefault(s, _Sym())
            if ch == "price.crypto.twap":
                self._put_twap(s, ts, v, now)
                if not msg.get("snapshot"):
                    st.last_twap_rx = now
                got_twap = True
            elif ch == "price.crypto":
                st.pyth[ts] = v
                if not msg.get("snapshot"):
                    st.last_pyth_rx = now
                if len(st.pyth) > 900:
                    for k in [k for k in st.pyth if k < ts - 600]:
                        st.pyth.pop(k, None)
        self.last_data_at = now
        # sink.age() = freshest of any feed (the RTDS stall detector in `both`
        # watches the shadow state, not the sink, so it is not masked)
        self.sink.last_msg_at = now
        return got_twap

    # ── derived points ──────────────────────────────────────────────────────
    def _snapshot(self) -> list[tuple[str, int, dict, dict]]:
        """Copy solver inputs ON the event loop (the ingest path mutates these
        dicts; iterating them from the worker thread would race)."""
        jobs = []
        for sym, st in self.syms.items():
            if not st.twap:
                continue
            last = max(st.twap)
            if last > st.solved_to:
                jobs.append((sym, last, dict(st.twap), dict(st.pyth)))
        return jobs

    @staticmethod
    def _derive(jobs) -> list[tuple[str, int, dict]]:
        out = []
        for sym, last, tw, py in jobs:
            pts = solve_points(tw, py, last, extend=EXTEND)
            if pts:
                out.append((sym, last, pts))
        return out

    def _apply(self, results, now: float) -> None:
        for sym, last, pts in results:
            if self.mode == "both" and self._legacy_point_fresh(sym, now):
                # real Chainlink ticks own the point book; keep a running
                # shadow score of the derived points (settled region, 60-70s
                # behind the edge) so a `both` rollout reports its own error
                real = self.legacy.point.get(sym, {})
                e = [abs(pts[k] - real[k]) / real[k] * 1e4
                     for k in range(last - WIN_HI - 70, last - WIN_HI - 60)
                     if k in pts and k in real]
                if e:
                    self.shadow_n += len(e)
                    self.shadow_sum += sum(e)
                    self.shadow_max = max(self.shadow_max, max(e))
                continue
            real = self.legacy.point.get(sym, {}) if self.legacy is not None else {}
            edge = max(pts)
            book = self.sink.point.get(sym, {})
            newest_before = max(book) if book else None
            for k, v in pts.items():
                if k < edge - REVISE or k in real:
                    continue
                self.sink._put(self.sink.point, sym, k, v)
            self.derived_n += 1
            if newest_before is None or edge > newest_before:
                lat = now - edge
                if 0 <= lat < 30:
                    s = self.sink
                    s.lat_ewma = 0.98 * s.lat_ewma + 0.02 * lat if s.lat_ewma else lat
                self.sink.updates += 1

    async def _solve_tick(self) -> None:
        if POINT_MODE != "derive" or self._solve_busy:
            return
        self._solve_busy = True
        try:
            for _ in range(3):              # catch ticks that land mid-solve
                jobs = self._snapshot()
                if not jobs:
                    break
                res = await asyncio.to_thread(self._derive, jobs)
                for sym, last, _tw, _py in jobs:
                    self.syms[sym].solved_to = max(self.syms[sym].solved_to, last)
                self._apply(res, time.time())
        except Exception as exc:          # never let the solver kill the feed
            log.warning("polybolt: derive failed: %s", exc)
        finally:
            self._solve_busy = False

    # ── connection loop ─────────────────────────────────────────────────────
    async def run(self) -> None:
        backoff = 1.0
        while True:
            delay = None
            try:
                if self._creds is None:
                    self._creds = await asyncio.to_thread(_creds)
                async with websockets.connect(PB_URL, open_timeout=15,
                                              ping_interval=20, ping_timeout=20,
                                              max_size=16 * 1024 * 1024) as ws:
                    await ws.send(json.dumps({"op": "auth", "rid": "a1",
                                              "auth": self._creds}))
                    ack = json.loads(await asyncio.wait_for(ws.recv(), 10))
                    if ack.get("op") != "authed":
                        if ack.get("code") in ("auth_invalid",):
                            self._creds = None
                        raise RuntimeError(f"auth failed: {ack.get('code') or ack}")
                    self._last_seq.clear()
                    await ws.send(json.dumps({"op": "subscribe", "rid": "s1",
                                              "subscriptions": self._subs()}))
                    self.session += 1
                    self.last_data_at = time.time()
                    backoff = 1.0
                    log.info("polybolt: subscribed %s (session %d, mode %s, point=%s)",
                             ",".join(self.coins), self.session, self.mode, POINT_MODE)
                    resub_at: dict[str, float] = {}
                    while True:
                        try:
                            m = await asyncio.wait_for(ws.recv(), timeout=3.0)
                        except asyncio.TimeoutError:
                            m = None
                        now = time.time()
                        if m:
                            try:
                                d = json.loads(m)
                            except Exception:
                                d = None
                            if isinstance(d, dict):
                                op = d.get("op")
                                if op == "error":
                                    log.warning("polybolt: error ack %s", d)
                                    if d.get("code") in ("auth_required",):
                                        raise RuntimeError("auth_required")
                                elif op is None and self.ingest(d, now):
                                    asyncio.create_task(self._solve_tick())
                        if now - self.last_data_at > DATA_WATCHDOG_S:
                            raise RuntimeError("polybolt stalled")
                        # per-symbol watchdog: unsubscribe+subscribe gives a
                        # fresh 2-minute snapshot, which also back-fills the gap
                        for c in self.coins:
                            st = self.syms.get(f"{c}/usd")
                            if st is None or not st.last_twap_rx:
                                continue
                            if (now - st.last_twap_rx > SYM_WATCHDOG_S
                                    and now - resub_at.get(c, 0) > 60):
                                resub_at[c] = now
                                log.warning("polybolt: %s silent %.0fs → resubscribe",
                                            c, now - st.last_twap_rx)
                                subs = self._subs([c])
                                await ws.send(json.dumps({"op": "unsubscribe",
                                                          "subscriptions": subs}))
                                await ws.send(json.dumps({"op": "subscribe",
                                                          "subscriptions": subs}))
            except websockets.ConnectionClosed as exc:
                code = getattr(exc.rcvd, "code", None) if getattr(exc, "rcvd", None) else None
                if code == 4001:
                    self._creds = None
                    delay = 30.0
                elif code == 4003:
                    delay = random.uniform(0, 10)
                elif code == 4008:
                    log.error("polybolt: policy close 4008 (bug/limits): %s", exc)
                    delay = 30.0
                log.warning("polybolt: closed code=%s %s", code, exc)
            except Exception as exc:
                log.warning("polybolt: %s", exc)
            if delay is None:
                delay = random.uniform(0, backoff)     # full jitter
                backoff = min(backoff * 2, 30.0)
            log.warning("polybolt: reconnect in %.1fs", delay)
            await asyncio.sleep(delay)


class _LegacyTee(RTDSState):
    """RTDS shadow state for `both`: keeps its own books (for per-symbol
    staleness + the stall detector in run_rtds) and forwards into the sink —
    points always (real Chainlink), TWAP only for symbols whose PolyBolt TWAP
    is stale."""

    def __init__(self, sink: RTDSState) -> None:
        super().__init__()
        self.sink = sink
        self.pb: PolyBoltFeed | None = None

    def _put(self, book: dict, sym: str, ts: int, v: float) -> None:
        super()._put(book, sym, ts, v)
        if book is self.twap:
            st = self.pb.syms.get(sym) if self.pb else None
            if st is not None and time.time() - st.last_twap_rx <= STALE_S:
                return
            self.sink._put(self.sink.twap, sym, ts, v)
        else:
            self.sink._put(self.sink.point, sym, ts, v)

    def ingest(self, msg: dict, now: float) -> None:
        n0 = self.updates
        super().ingest(msg, now)
        if self.updates != n0:                 # a real Chainlink point landed
            self.sink.lat_ewma = self.lat_ewma
            self.sink.updates += self.updates - n0
        self.sink.last_msg_at = now


def pb_stats() -> dict:
    """Small dict for heartbeat logs (empty in rtds mode)."""
    f = _FEED
    if f is None:
        return {}
    now = time.time()
    return {"feed": PRICE_FEED, "pb_sess": f.session,
            "pb_age": round(now - f.last_data_at, 1) if f.last_data_at else None,
            "pb_mismatch": f.mismatch, "pb_dropped": f.dropped,
            "pb_derived": f.derived_n,
            "pb_shadow_bps": (round(f.shadow_sum / f.shadow_n, 4) if f.shadow_n else None),
            "pb_shadow_max": round(f.shadow_max, 3)}


_FEED: PolyBoltFeed | None = None


async def run_price_feed(topics=("crypto_prices_chainlink", "crypto_prices_twap_thirty")):
    """Drop-in for `run_rtds(topics)`, dispatching on PM_PRICE_FEED."""
    global _FEED
    mode = PRICE_FEED
    if mode not in ("polybolt", "both"):
        if mode != "rtds":
            log.warning("PM_PRICE_FEED=%r unknown → rtds", mode)
        return await run_rtds(topics)
    if "crypto_prices_twap_thirty" in topics:
        # PolyBolt has no 30s window (docs: "30-second TWAP has no replacement")
        log.error("polybolt: twap_thirty requested but PolyBolt only has window 60"
                  " → staying on RTDS")
        return await run_rtds(topics)
    coins = _coins()
    if mode == "polybolt":
        _FEED = PolyBoltFeed(rtds_state, coins, "polybolt")
        log.info("price feed: POLYBOLT only (%s)", ",".join(coins))
        return await _FEED.run()
    tee = _LegacyTee(rtds_state)
    _FEED = PolyBoltFeed(rtds_state, coins, "both", legacy=tee)
    tee.pb = _FEED
    log.info("price feed: BOTH (polybolt preferred, rtds fallback; %s)", ",".join(coins))
    await asyncio.gather(run_rtds(topics, state=tee), _FEED.run())
