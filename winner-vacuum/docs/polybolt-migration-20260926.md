# PolyBolt migration: RTDS price topics to `ws-live-v2` (2026-09-26)

Status: **code ready, NOT deployed.** Default behaviour is unchanged (`PM_PRICE_FEED` unset means `rtds`).
Trigger: [venue-check-20260926](venue-check-20260926.md). Polymarket calls the RTDS price topics "legacy". They plan to remove them one month after SDK 0.11.0 (roughly mid-October 2026). The `activity` topic stays on RTDS. `comments` is being retired.

## 1. Verdict

**PolyBolt cannot fully replace RTDS for us.** It carries the settlement series exactly. It does not carry the series our estimator averages.

| rtds_state field | RTDS source | PolyBolt source | Result |
|---|---|---|---|
| `twap` (strike, settle tick, snipe) | `crypto_prices_twap_sixty` | `price.crypto.twap` (window 60 only) | ✅ **Bit-identical.** 1,242 of 1,242 stamps over two live runs (btc/eth/sol), exact decimal equality. Arrives **0.25 s earlier** (p50). |
| `point` (per-second Chainlink, used by `window_mean`, `latest`, `point_at`) | `crypto_prices_chainlink` | **None.** `price.crypto` is **Pyth**, not Chainlink (docs mapping table, and every frame carries `"source":"pyth"`) | ❌ Must be **derived** (§4) |
| `crypto_prices_twap_thirty` | RTDS | None (docs: "30-second TWAP has no replacement") | Unused. Every twapedge bot sets `pmTeTwapWindow: "60"`. |

The only other bit-exact source of the per-second Chainlink points would be Chainlink Data Streams itself. Our `cryptoMarketConfig` source name is `…-usd-twap-60s-streams`. Access needs credentials from Chainlink; I have not verified that access is self-serve. **Recommendation:** derive the points (implemented, §4). Treat Data Streams as the fallback if the derived-point error turns out to matter in live P&L.

## 2. Protocol (docs.polymarket.com + asyncapi.json, verified live)

* URL: `wss://ws-live-v2.polymarket.com/ws`. The spec is at `https://ws-live-v2.polymarket.com/asyncapi.json` ("Replaces the legacy Real-Time Data Service").
* Auth goes first, on the open socket. It uses CLOB L2 API creds. Ours are derived read-only (`GET /auth/derive-api-key`) from the bot key:
  * Send `{"op":"auth","rid":"a1","auth":{"apiKey":…,"secret":…,"passphrase":…}}`.
  * Success reply: `{"op":"authed","rid":"a1"}`.
  * Error codes: `auth_required`, `auth_invalid`, `auth_unavailable`. After 8 auth frames the server closes with 4008.
* Subscribe frame: `{"op":"subscribe","rid":"s1","subscriptions":[{"channel":"price.crypto.twap","filter":{"symbol":"btcusd","window_seconds":60}}, {"channel":"price.crypto","filter":{"symbol":"btcusd"}}]}`.
  * Symbols are lowercase with no slash (`btcusd`).
  * Each subscription gets one `{"op":"subscribed"}` ack, then **one snapshot holding the previous 2 minutes** (120 × 1 s points).
* Data envelope: `{"v":1,"channel","seq","ts","snapshot"?,"dropped"?,"payload"}`.
  * Live payload: `{"symbol":"btcusd","timestamp":ms,"value":float,"full_accuracy_value":"84056.781189081691324416","source":"chainlink","window_seconds":60}`.
  * `full_accuracy_value` is a **decimal string. Do NOT apply the RTDS E18 scaling.**
  * `seq` is dense per connection and channel, and resets on reconnect.
  * `dropped` counts frames the server dropped because we were a slow consumer.
* Liveness: the server pings every 25 s. The standard client auto-pongs; two missed pongs close with 4002. Optional `{"op":"ping"}` gets `pong`. No text `PING` is needed.
* Limits: 64 (channel, filter) pairs per connection, 20 subscribe frames/s, 64 KB frames. Breaches close with 4008.
* Close codes:
  * 4001: auth failed.
  * 4002: slow consumer or pong timeout. Back off.
  * 4003: server draining. Reconnect after a uniform 0-10 s wait.
  * 4008: policy violation, i.e. a client bug.
  * 1006: back off with full jitter, 1 s to 30 s.
* Symbols:
  * TWAP: btc, eth, sol, xrp, doge, hype, bnb. **zec also works** even though the docs do not list it.
  * Pyth: btc, eth, sol, xrp, doge, bnb. No Pyth for hype or zec.

## 3. Live capture, 11 min, all 8 coins, PolyBolt and RTDS in parallel (2026-09-26 ~17:10 UTC)

| Metric | Measurement |
|---|---|
| TWAP value | 271-272 of 271-272 exact per coin, max \|d\| **0.000** bps, all 8 coins |
| TWAP arrival, PolyBolt minus RTDS | p10/p50/p90 **−0.36 / −0.25 / −0.15 s** (PolyBolt is always earlier) |
| TWAP latency (recv − stamp) | PolyBolt p50 **1.22 s**, p90 1.55 · RTDS p50 1.47, p90 1.84 |
| TWAP holes over 11 min | PolyBolt 1 · RTDS 1-2 per coin |
| Chainlink point latency (RTDS) | p50 1.40 s, p90 1.77 s |
| Pyth latency (PolyBolt) | p50 **0.14 s** |
| Pyth level − Chainlink level | btc +0.07 (sd 0.24) · eth +0.46 (0.23) · sol +0.18 (0.35) · bnb +0.24 · doge +0.38 · xrp +0.55 bps. **Not a drop-in: the offset is the size of the signal.** |
| Pyth 1 s changes vs Chainlink | corr 0.3-0.6, best at Pyth lagged 1 s |
| Pyth 5 s changes vs Chainlink | corr **0.84-0.95**. Pyth leads the Chainlink stamps by about 1 s. |

**Settlement identity re-confirmed.** `TWAP(t) = mean(point[t−62 … t−3])` holds to 1e-12 bps.

**⭐ New venue quirk: stamp jitter.** This is true for all coins and for BOTH feeds, not only PolyBolt.
* ~20% of TWAP ticks are stamped **one second early**: the value stamped t is the window ending t−2 (offset +1) instead of t−3.
* A run of +1 offsets always ends with a **duplicated value**: the next stamp repeats the same window at offset 0.
* Offset −1 was never observed.
* This is probably part of the "1 in ~52" reconstruction miss in the §33 correction of the memory notes. Worth a separate look (not done here).

## 4. Point reconstruction (`core/polybolt.py: solve_points`)

**Idea.** Consecutive TWAP ticks give exact 60-second point differences: `p(k) − p(k−60) = 60·(TWAP(k+3) − TWAP(k+2))`.

**What is left unknown.** A 60-periodic, zero-sum null space. It is invisible to every 60 s mean, so a full-window mean is exact regardless.

**How the solver pins it.** Least squares over the last 180 s:
* **Hard-ish rows:** each TWAP tick equals its 60 s window mean.
* **Stamp-jitter handling:**
  * Drop duplicated values.
  * Force the tick before a duplicate to offset +1.
  * A 2-state Viterbi places the silent 0→+1 switches.
  * This alone cut per-point error 0.39 → 0.19 bps on sol.
* **Soft prior rows** on Pyth changes, lagged 1 s:
  * 1 s changes at weight 1/0.3.
  * 5 s changes at weight 3.
  * A zero-change prior when Pyth is absent (hype, zec).
* **Level.** Levels are never compared across sources; the TWAP fixes the level exactly.

**Cost and freshness.**
* The solve takes ~10 ms. It runs in `asyncio.to_thread` on every new TWAP tick.
* Points are exposed up to (latest TWAP stamp − 3). That is **~2.5-3 s staler than RTDS** (derived lat_ewma 4.2 s vs 1.3-1.7 s).
* Optional `PM_PB_EXTEND=N` fills up to N seconds past that edge from Pyth changes.

**Per-point error, derived vs real Chainlink** (offline replay on the 11 min capture):

| Coin | Error |
|---|---|
| btc | 0.07 bps mean |
| eth | 0.10 bps mean |
| sol | 0.16 bps mean |
| hype (no Pyth) | **0.93** bps mean |

### Test results

**Estimator, offline replay.** `window_mean(E−62, E−3)` evaluated at tl before the tick. ~590 targets per coin; values in bps.

| tl | btc: legacy err / pb err / \|pb−legacy\| (p95, max) | eth | sol |
|---|---|---|---|
| 5 | 0.008 / 0.020 / 0.017 (0.056, 0.20) | 0.016 / 0.038 / 0.030 (0.12, 0.28) | 0.038 / 0.082 / 0.059 (0.21, 0.38) |
| 10 | 0.021 / 0.039 / 0.030 (0.091, 0.37) | 0.044 / 0.077 / 0.051 (0.18, 0.52) | 0.108 / 0.172 / 0.104 (0.35, 0.68) |
| 20 | 0.065 / 0.088 / 0.053 (0.16, 0.70) | 0.145 / 0.195 / 0.089 (0.34, 0.96) | 0.336 / 0.429 / 0.190 (0.67, 1.29) |
| 30 | 0.122 / 0.149 / 0.076 (0.22, 1.04) | 0.293 / 0.347 / 0.124 (0.45, 1.44) | 0.651 / 0.761 / 0.271 (0.93, 1.90) |

With `PM_PB_EXTEND=3`:

| tl | btc \|pb−legacy\| mean / max | eth | sol |
|---|---|---|---|
| 10 | 0.026 / 0.11 | 0.034 / 0.28 | 0.047 / 0.49 |
| 30 | 0.066 / 0.29 | 0.081 / 0.61 | 0.124 / 1.10 |

**Side calls against a pseudo-strike** (TWAP tick at E−300), 353 targets × 4 tl per coin, strict mode:

| Coin | pb agrees with legacy | legacy right | pb right |
|---|---|---|---|
| btc | 1392/1412 | 1367 | 1355 |
| eth | 1392/1416 | 1351 | 1335 |
| sol | 1411/1416 | 1411 | 1412 |

* With `EXTEND=3` the gap mostly closes: btc 1367 vs 1360, eth 1351 vs 1347, sol 1411 vs 1413.
* Almost every disagreement sits at |est| < 0.1 bps, below the live gate.
* ⚠️ Caveats: 11 min, one calm regime, heavily overlapping targets. This is an engineering check, not a P&L estimate.

**Live harness (`every-tick-single/tools/polybolt_harness.py`, 420 s, btc/eth/sol, strict mode).**
* 0 mismatches, 0 dropped frames, 1 session.
* `twap_at` |pb − legacy| = **0.0000** bps on every stamp (414/413/415).
* `point_at`, derived vs real, 60-70 s behind the edge: mean 0.064 / 0.101 / 0.097 bps, max 0.63 / 0.57 / 1.65.
* `window_mean` |pb − legacy|, mean (max):

  | tl | btc | eth | sol |
  |---|---|---|---|
  | 3 | 0.008 (0.16) | 0.014 (0.26) | 0.025 (0.49) |
  | 10 | 0.021 (0.43) | 0.038 (0.65) | 0.067 (1.20) |
  | 30 | 0.057 (1.20) | 0.107 (1.75) | 0.179 (3.19) |

* In `both` mode the sink's points equalled legacy exactly (8,178 comparisons).
* With `EXTEND=3`, tl=30 max drops to 0.40 / 0.47 / 0.91.
* During that run the harness's own RTDS socket **stalled** (`rtds stalled`, a real event). The `both` fallback wrote derived points for the gap, as designed.

Final 10-minute run, with side agreement: see §7.

## 5. What was implemented

| File | Change |
|---|---|
| `every-tick-single/src/core/polybolt.py` (new) | `run_price_feed(topics)` is a drop-in for `run_rtds` and dispatches on `PM_PRICE_FEED`. It also contains `PolyBoltFeed` (auth, subscribe, snapshot seeding, seq-gap and `dropped` logging, close-code-aware backoff, data watchdog 15 s, per-symbol watchdog that resubscribes, which also back-fills 2 min from the snapshot), `solve_points` (§4), `_LegacyTee` for `both`, and `pb_stats()` |
| `every-tick-single/src/core/rtds.py` | `run_rtds(topics, state=None)`. Default `state` is the global `rtds_state`, so behaviour is unchanged |
| `winner-vacuum/src/twapedge.py` | `run_rtds(...)` → `run_price_feed(...)`. `PF_TE_HB` gets `**pb_stats()`, which is `{}` in rtds mode, so the heartbeat is byte-identical |
| `every-tick-single/src/multi_recorder.py` | `run_rtds(RTDS_TOPICS)` → `run_price_feed(RTDS_TOPICS)` |
| `winner-vacuum/chart/templates/secret.yaml`, `every-tick-single/chart/templates/secret.yaml` | `PM_PRICE_FEED: {{ .Values.bot.pmPriceFeed \| default "rtds" }}` |
| `every-tick-single/tools/polybolt_harness.py` (new) | Live read-only A/B harness |

**`PM_PRICE_FEED` modes:**
* `rtds`: exactly `run_rtds(topics)`.
* `polybolt`:
  * TWAP comes from PolyBolt.
  * Points are derived.
  * `lat_ewma` = now − newest derived stamp.
  * If `twap_thirty` is requested, the feed stays on RTDS and logs an error.
* `both`: both sockets run.
  * **TWAP:** PolyBolt is preferred. RTDS writes a stamp only if the PolyBolt TWAP for that symbol is older than `PM_PB_STALE_S` (5 s).
  * **Points:** real Chainlink ticks from RTDS always win. Derived points are written per symbol only while RTDS points are stale (> 5 s).
  * **Watchdog:** the RTDS stall detector watches its own shadow state, so PolyBolt traffic cannot mask it.
  * **Shadow score:** `pb_shadow_bps` / `pb_shadow_max` in the heartbeat report how far the derived points are from the real ones, live.

**Other env vars:**

| Variable | Meaning | Default |
|---|---|---|
| `PM_PB_SYMBOLS` | Coins to subscribe | `$COIN` |
| `PM_PB_POINT` | `derive` or `off` | `derive` |
| `PM_PB_STALE_S` | Staleness threshold for fallback | 5 |
| `PM_PB_HORIZON` | Seconds solved per pass | 180 |
| `PM_PB_REVISE` | Trailing seconds rewritten each pass | 60 |
| `PM_PB_EXTEND` | Seconds past the edge filled from Pyth | 0 |
| `PM_POLYBOLT_URL` | Socket URL | `wss://ws-live-v2.polymarket.com/ws` |

**Credentials:** `POLYMARKET_API_KEY/_SECRET/_PASSPHRASE` if set. Otherwise they are derived read-only from `POLYMARKET_PK` (never `create`). Nothing is logged.

## 6. Risks / open items

1. **Coverage gate interaction.** In `polybolt` mode (or `both` after RTDS dies), observed seconds per window drop by ~2.5. Live `pmTeMinCoverage` is 0.5: at tl ≈ 29-30 legacy obs is ~31/60 = 0.51 and PolyBolt ~28.8/60 = 0.48. Result: the top of the whale band gets **demoted by the gate, not by the signal**. Choose one before RTDS dies:
   * lower the floor to ~0.45; or
   * set `PM_PB_EXTEND=3`, which restores obs to ~31/60 and halves the pb−legacy error in replay.

   Both are behaviour changes. They need your call; I deployed neither.
2. **hype has no Pyth.** Derived per-point error there is 0.93 bps. A Hyperliquid (hype) or Binance (all coins) change prior would likely beat Pyth: Binance 5 s changes are what the venue-tape rounds already validated. This is not built. hype is currently the worst candidate for `polybolt`.
3. **Recorders.** In `polybolt` mode the mrec `cl` column becomes the derived edge (~4 s stale, and revised later without being re-recorded). Run recorders in `both` so the tape stays real Chainlink while RTDS lives. After RTDS is removed, the tape's `cl` is **derived, not Chainlink**; annotate that date in the bug ledger. The recorder needs creds in its release (`POLYMARKET_PK` or API creds via the crypto overlay). I did not check that the mrec releases carry them.
4. **openlag.py** still calls `run_rtds` directly. That probe is stopped, so it was left alone.
5. **Stamp jitter** is modelled from 11 min of 8 coins: offsets {0, +1}, and a duplicate always closes a +1 run. If the venue changes it, `solve_points` degrades gracefully (Viterbi by residual) but loses accuracy. `pb_shadow_bps` in `both` mode is the live alarm.
6. **Calm-regime evidence only.** Re-measure `pb_shadow_bps` and window-mean agreement on a high-vol day before relying on `polybolt` alone.
7. **CPU.** ~10 ms per solve per symbol per second, in a worker thread. Negligible for single-coin pods.

## 7. Rollout plan

**Phase 0.** Deploy the code with no values change. Default is `rtds`, so this is a no-op. Check that `PF_TE_HB` is unchanged.

**Phase 1 — one recorder.** Set `pmPriceFeed: "both"` on **btc_mrec**. Recorder first: no money at risk, and it exercises auth, snapshot and reconnect in-cluster. Watch over 24 h:
* `polybolt: subscribed` and reconnect counts in the logs;
* `pb_mismatch == 0`;
* recorded `tw` identical.

**Phase 2 — one live bot.** Set `pmPriceFeed: "both"` on **one** live vacmaker (btc; deepest book, smallest derived error).
* Compare `PF_TE_HB` `pb_shadow_bps` and `pb_shadow_max` across ≥1 day including a volatile session.
* Eval/fire counts must match the other pods' pattern.
* Running `polybolt_harness.py` in-pod via `kubectl exec` gives the full A/B.

**Phase 3 — fleet.** Roll `both` to the whole fleet: vacmakers, 15m, and recorders. Per-symbol fallback then covers RTDS going dark with **no redeploy**.

**Phase 4 — before removal (~early Oct).** Decide risk 1 (coverage floor or `PM_PB_EXTEND`), then pick one:
* stay on `both` (it degrades to PolyBolt automatically); or
* switch to `polybolt` to drop the dead socket.

Do not fleet-restart a behaviour change (acknowledged-risk rule): stage it per coin.

### §7 addendum: final harness, 600 s, strict mode, 18:00-18:10 UTC

* Feed health: 0 mismatches, 0 dropped frames, 1 session.
* `twap_at` |pb − legacy| = **0.0000** bps on 586-587 stamps per coin.
* `both`-mode sink points equal legacy exactly (11.7k comparisons per coin).
* Derived-point lat_ewma: **4.37 s**, vs legacy 1.49 s.
* `point_at`, derived vs real (mean, max bps): btc 0.089 (1.22) · eth 0.111 (1.53) · sol 0.156 (2.24).

`window_mean` |pb − legacy|, mean / p95 / max (bps):

| tl | btc | eth | sol |
|---|---|---|---|
| 3 | 0.013 / 0.057 / 0.18 | 0.020 / 0.072 / 0.30 | 0.038 / 0.149 / 0.44 |
| 10 | 0.033 / 0.113 / 0.44 | 0.053 / 0.180 / 0.72 | 0.109 / 0.421 / 1.04 |
| 20 | 0.061 / 0.217 / 0.83 | 0.099 / 0.333 / 1.31 | 0.206 / 0.828 / 2.05 |
| 30 | 0.089 / 0.297 / 1.22 | 0.143 / 0.486 / 1.88 | 0.300 / 1.211 / 3.07 |

**Side call vs the tick 300 s earlier** (a pseudo-strike), 288 targets × 5 tl per coin:
* PolyBolt agrees with legacy on **4,306 / 4,320 (99.68%)**.
* Right vs truth, legacy vs PolyBolt:

  | Coin | Legacy right | PolyBolt right |
  |---|---|---|
  | btc | 1422 | 1417 |
  | eth | 1414 | 1409 |
  | sol | 1434 | 1432 |

* All 14 disagreements occur at tl ≥ 10.
* So in strict mode the derived feed costs ~0.3 pp of side accuracy in this calm 10 min, concentrated in near-ties.
