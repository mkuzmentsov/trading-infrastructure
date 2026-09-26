# Whipsaw week diagnosis — 2026-09-26

**Question (user):** "the bot has been low performance for a week and lost money 2 days — why?"
Window 09-19..09-25 UTC: −$76.5 booked, fill loss rate 6.5% (25/383) vs 2.1% (09-10..09-18) and 3.3% (08-26..09-09).

## Verdict

**Neither clean luck nor proven decay. It is a vol regime in the price process that is fully explained, plus a
fill-side loss excess that is real against our own model but NOT against the market price, and our edge over the
market price was never established in the first place.**

* Settlement mechanics intact: recon strike error 0.000 bps on 100% of bars, close error nonzero on 0.1%.
* **Price process = vol regime, stationary.** On all 13,691 bars of the week (fill-free, EVAL at tl≈28 × SETTLE),
  the wrong-side rate is exactly what a model fit on 08-26..09-18 predicts once vol is in it:
  fire band |est| 0.5-5 bps **E 130.3 vs obs 135 (z=0.45, p=0.33)**; without vol **E 104.0 vs 135 (z=3.2, p=0.0006)**.
* **Fill ledger:** 25 losses vs **13.2-14.4 expected from our own fill model (p=0.001-0.003)**; after correcting for
  having picked the worst of 25 rolling 7-day windows, **p=0.03**. Vol adds nothing at the fill (coef −0.01; lv×week
  interaction p=0.48) — consistent with the 08-22 result (margin separates, vol ~0).
* **Against the market's own price** (null: loss prob = 1−avg_px): **E 19.3 vs 25, p=0.088.** Ex-sweeps: E 8.9 vs 11, p=0.27.
* **The model's "expected" contains an edge that was never significant**: 08-26..09-18 = 75 losses vs 86.9
  market-implied on 2,475 fills (z=−1.44). Whole month: **100 losses vs 106.8 market-implied on 2,858 fills** (0.7σ).
  CUSUM(L − Σ(1−avg_px)): ~0 through 09-03, −12.5 by 09-18 (the entire edge accrued 09-04..09-15), back to −6.8 by 09-25.
  The "2.1% baseline" of 09-10..09-18 was itself a lucky window (rolling z ≈ −1.2).

⇒ The week looks like a thin (≤1.5σ) fill edge over the market that went to zero/negative for 7 days while vol
raised the number of near-tie opportunities. Distinguishing "edge decayed" from "luck" at weekly sd ≈ 4.4 losses
needs **~6-9 more weeks** of the CUSUM. Nothing here is a mechanism change.

## Pre-registration (written before fitting)

H_luck: logistic loss model fit on fills 08-26..09-18 (log|est|, logit seen_ask, tl, coin FE, ± log vol) predicts
09-19..09-25; stationary if one-sided Poisson-binomial p ≥ 0.05. H_decay: T1 p < 0.01 AND the fill-free all-bars test
shows no matching deterioration ⇒ fill-side change. Tests: T1 fills with vol, T2 without, T3/T4 all-bars with/without,
T5 rolling-7d rank, T6 structure shifts (6 metrics × 4 live coins, descriptive, Bonferroni 0.05/42), T7 vol persistence
(actionable only if prior-day vol predicts next-day loss rate at p<0.05 over ≥20 day-clusters).
**Outcome against the rule:** T1 p=0.001 and T3 clean ⇒ the pre-registered rule reads "fill-side". The look-elsewhere
correction (not pre-registered, required because the window was chosen for losing) lifts it to p=0.03, and the
market-price null to 0.088. I report all three; none meets the 0.01 bar once the selection is paid for.

## Data

`fills.parquet` (2,869 matched FAK fills 08-26→09-26, fee charged), pod `PF_TE_WHALE_ORDER` (incl. misses),
`PF_TE_EVAL` (tl≈28, vol, ask), `PF_TE_SETTLE`, `PF_TE_VERIFY`. Live coins in the window: bnb, btc, doge, sol only
(eth/xrp dead since 09-09, hype since 09-17 — ratchet incident). Clip $24 (doge $5). Scripts:
scratchpad `wd/panel.py, t1.py … t6.py`.

## T1/T2 — fill loss model

| model (train 08-26..09-18, n=2,475, L=75) | E[L] week | obs | p |
|---|---|---|---|
| la + lask + tl + lv + coin FE | 13.22 | 25 | 0.0011 |
| same, no vol | 13.11 | 25 | 0.0004 |
| log(z=|est|/vol) + lask + tl + coin | 12.84 | 25 | 0.0003 |
| la + lask (pooled, no FE) | 14.29 | 25 | 0.0034 |
| la + lask + lv | 14.78 | 25 | 0.0047 |
| market null 1−avg_px | 19.3 | 25 | 0.088 |

Coin FE is overfit on bnb (1 train loss in 310 fills ⇒ E=0.40, obs 4); the pooled model is the honest one.
LOO (pooled model / market null): every LOO-day p 0.002-0.018 / 0.06-0.16; LOO-coin bnb 0.004/0.12, btc 0.005/0.07,
**doge 0.053/0.27**, sol 0.014/0.11. No single day carries it; doge is the largest single contributor (12 of 25 losses,
but $5 clips).
Per-day week (obs/E): 1/0.7, 3/1.5, 4/1.8, 6/2.9, 3/2.9, 5/2.1, 3/1.3 — 6 of 7 days above.
Dollars: $303 lost vs $184 model-expected vs $252 market-expected.

Vol quintiles (train cut points): train loss rate 2.2 → 4.5% across quintiles; week 1.4, 2.8, 6.6, 5.8, **14.0%**.
The interaction is not significant (p=0.48) at n=383.

## T3/T4 — all bars, fill-free (side correctness at tl≈28)

| period | bars | wrong | mean vol | median |true move| |
|---|---|---|---|---|
| 08-26..09-09 | 27,292 | 2.24% | 11.1 | 7.48 |
| 09-10..09-18 | 17,377 | 2.22% | 11.3 | 7.37 |
| 09-19..09-25 | 13,691 | 2.15% | 13.9 | 9.57 |

By |est| band the only visible move is 2-5 bps (0.81/0.53 → 1.58%) and 0-0.5 (29 → 36%), both what higher vol does.
All bars: with vol E 273.5 vs 294 (p=0.07); without vol E 236.4 (p<1e-4). Per coin in the fire band, obs/E:
bnb 20/14.9, btc 14/13.7, doge 22/17.1, eth 11/18.1, hype 16/26.3, sol 23/18.3, xrp 29/22.0.

## T5 — rolling 7-day windows (out-of-window fits)

25 windows, pooled model: z ranges −1.90 … **+3.01 (the last window)**; windows starting 09-16..09-19 read
+1.44, +0.91, +2.25, +3.01 — a two-week drift, not a single day. Look-elsewhere (3,000 sims under a model fit on all
data, max rolling z ≥ 3.01): **p = 0.030**. L − market-implied per window: −9.1 … +5.7; negative (we beat the market)
in every window starting 08-31..09-15.

## T6 — market structure (bnb/btc/doge/sol; 09-10..09-18 vs 09-19..09-25)

| metric | before | week | vol-explained? |
|---|---|---|---|
| fills/day | 59.4 (B) | 54.7 | — |
| seen_ask < 0.90 share | 5.6% | **14.1%** | mostly (EVAL takeable-ask share rises with vol: doge 0.24→0.44, btc 0.14→0.25) |
| sweep share (seen−avg ≥ 0.005) | 6.1% (train) | **14.4%** | **no**: E 33.0 vs 55, z=4.4 with vol in model |
| sweep loss rate | 16% (24/150) | 25% (14/55) | market-implied 10.4 vs 14 |
| sweep PnL | +$115 (24 d) | **−$74** | — |
| FAK hit rate | 0.84 | 0.66 | **no** (z=−8.6); but 2 episodes: 09-19 evening bnb+doge (71 misses, 3-retry bursts at ask 0.98) and 09-20 btc (33). Ex 09-19/20: 0.78 vs 0.84 (p=0.024) |
| misses on the winning side | 99.0% | 96.5% | misses cost wins, not losses |
| order latency p50 / p90 ms | 466 / 503 | 446 / 512 | unchanged |
| per coin sweep share | doge 3.9→**22.7%**, sol 7.0→14.0, btc 19.0→16.4, bnb 2.9→3.8 | | |

Loss vs market-implied by ask band, week: ≤0.80 **8/14 vs 5.0 (−$45.5)**; 0.80-0.90 7/40 vs 7.2 (+$27.8);
0.95-0.98 5/199 vs 4.7; 0.98-0.99 5/129 vs 2.3 (−$54.2). No band individually beyond p≈0.07.
Per coin week L vs market: bnb 4/3.0, btc 3/3.0, doge 12/8.5, sol 6/4.8.
No trading-code or helm change since 09-08 (only mrec/brec recorder commits).

Reading: 14 of the 25 losses came through the dislocation channel (doge/sol sweeps, cheap asks). That channel is
the loss-and-windfall single event (closed by mechanism, [[loss-and-windfall-one-event]]); this week it paid the loss
side. Its frequency rose beyond what EVAL-vol explains, i.e. PM books on doge/sol repriced more inside our ~450 ms
round trip — the whipsaw is visible in the book, not in the oracle.

## T7 — persistence (31 days)

* Daily mean vol lag-1 Spearman **0.42 (p=0.02)**; hourly lag-1 ACF 0.60, lag-24 0.32. Per coin daily: doge 0.55, xrp 0.51, others 0.23-0.30.
* Daily loss rate vs **prior-day** vol: **0.12 (p=0.54)**; vs same-day vol 0.36 (p=0.047).
* Excess over market vs prior-day vol 0.06 (p=0.75); vs prior-day excess 0.03 (p=0.88).

⇒ Vol persists, but it does not carry forward into loss rate or excess loss. A "yesterday was volatile ⇒ stand down"
switch has no predictive content (and n=31 day-clusters is under the 60 admissible anyway).

## Actionable

1. **No strategy change.** No gate, regime switch or veto is supported; vol-at-fire stays refuted, prior-day vol predicts nothing.
2. **Monitor, don't infer**: track CUSUM(L − Σ(1−avg_px)) per coin weekly. Decay is confirmed if it rises > +12 above
   its 09-18 low (≈2.5σ over ~6 weeks); until then the week is inside noise of a ≤1.5σ edge.
3. **Ops item (free, read-only first):** the 09-19 evening (bnb/doge) and 09-20 (btc) FAK-miss bursts — 3-retry
   misses at seen_ask 0.98 with |est| up to 12 bps look like a stale local book; check WS freshness in those windows.
   They cost wins, not losses.
4. Caveat for the user: the fleet's month-long fill edge over the market price is 6.8 losses on 2,858 fills (0.7σ).
   Weeks like this one are the expected cost of that thinness, not a new phenomenon.
