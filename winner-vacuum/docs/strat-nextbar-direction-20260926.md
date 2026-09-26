# Next-bar direction at ~50c (5m up/down), 2026-09-26

**Question (user):** can we predict, at a steady rate, the outcome of the next 5m bar (N+1, N+2, …) well enough to buy it at ~50c?

**Answer: not shown to be profitable. There is a small, real signal, but the market already prices part of it, and what is left after the fee is about +1c/share at best. That depends on 9 days of PM prices and unverified fills.**
- Binance 1m tape shows real **15-60 min mean reversion** that predicts the sign of the next 5m bar. Over 20 walk-forward months (1.09M bar-coins): pooled OOS accuracy 51.9% (AUC 0.527). The top ~12% most-confident bars reach **54.7% ±0.25**. Label-shuffle placebo: 50.1% (top decile 49.8%). The latency ladder decays monotonically, so the signal is not clairvoyant.
- **The PM pre-open book already tilts with the model.** The next-bar mid moves 0.22-0.26 × (model p−0.5) (t≈20). The ask on the predicted side averages **0.518** in the confident bins, against 0.507 unconditionally. Together with the 1.75c fee, breakeven is ≈53.6%.
- Best cell: GBM, decision at ws−60 (T=360), conf>0.04. That is ~174 bars/day across 6 coins. EV **+0.95c/share ±0.25** if the ask stays at 0.518. The EV is positive in 17/21 months and 5/6 coins (bnb −0.18c). 2025: +0.55c, 2026: +1.69c. The logistic model's equivalent cell is **+0.01c** (t=0.03).
- Checked directly on the 9 PM days, every model-vs-ask cell has |t|≤2.23 (15 cells). No cell is significant on its own.
- N+2 (decide one bar earlier, T=660): the market barely tilts (slope 0.04, ask ≈0.509), but the signal is weaker. Best EV is +0.68c ±0.28 (t 2.5), which does not survive ~75 cells tried.

Do not deploy. The earliest next step is read-only: collect more pre-open books with a trade-tape fill check, to pin down the ask leg (see §7).

## 1. Setup

- Label: bar [ws, ws+300) is UP iff P(ws+240) ≥ P(ws−60), where P = OHLC4 of the Binance spot 1m kline starting at that second. This proxies Chainlink TWAP-60, and each source is differenced only against itself.
  - Agreement with actual PM resolutions (20.8k + 12.5k bars, 09-01..09-10 and 09-12..09-20): **94.8-96.2% per coin** (close-only proxy: 87-88%).
  - The disagreements are near-ties, so accuracy against the real label is only **0.2-0.3pp lower** than against the proxy (measured on the Sept overlap). This is subtracted in every EV below.
- Data: data.binance.vision 1m klines 2024-07-01 → 2026-09-25 for btc, eth, sol, xrp, doge and bnb (1.18M minutes each, no gaps). hype and zec were not tested (no long history).
- Decision times (feature cutoff C; only klines fully closed by C are used):
  - `g0`: C = ws−60. This is the "next bar", with the strike window entirely in the future. Book = PM `next1` at tl=360.
  - `g1`: C = ws−360, one bar earlier. This is the "N+2 at end of N−1" case. Book = `next2` at tl=660.
  - Latency ladder: C shifted 1, 2 and 5 more minutes.
- Features (34): log returns over 1-1440 min, close vs minute-average, realised vol 5/15/60/240 plus a ratio, taker-buy imbalance 1/5/15/60, volume and trade-count z-scores, 5m streak, position in the 60m range, btc returns 1/5/15/60, time of day, day of week.
- Models: logistic (C=0.1) and LightGBM (200 trees, 15 leaves, min_child 5000), pooled across coins with no coin id, plus per-coin logistic.
- Walk-forward by month: expanding train, 1-day embargo, test months 2025-01..2026-09.
- Standard errors are clustered by day.

## 2. Statistical result (Binance-proxy label, 633 OOS days)

| model / cutoff | acc all | AUC | top 20% | top 10% | top 5% | top 1% |
|---|---|---|---|---|---|---|
| LR g0 | 51.70 | 0.524 | 53.50 | 54.03 ±.25 | 54.29 | 54.23 |
| LR per-coin g0 | 51.72 | 0.524 | 53.74 | 54.30 | 54.66 | 55.02 |
| **GBM g0** | 51.89 | 0.527 | 53.90 | **54.70 ±.26** | 55.37 | 56.99 ±.73 |
| GBM g0 +1 min | 51.75 | 0.525 | 53.78 | 54.08 | 54.51 | 55.59 |
| GBM g0 +2 min | 51.71 | 0.524 | 53.44 | 53.86 | 53.97 | 54.66 |
| LR g0 +1/+2/+5 min | 51.67/51.62/51.48 | | | 53.41/53.07/52.84 | | |
| GBM g1 (N+2) | 51.50 | 0.521 | 53.04 | 53.37 | 53.84 | 54.39 |
| **placebo** LR shuffled | 50.02 | 0.5005 | 50.02 | 49.57 | 49.09 | 47.43 |
| **placebo** GBM shuffled | 50.07 | 0.5002 | 50.04 | 49.82 | 49.37 | 48.62 |

Top 10% ≈ 29 bars/day per coin (≈173/day for all 6 coins).

- Calibration is good. Model p in 0.54-0.56 realises 0.541 (GBM).
- Every one of the 21 test months has top-decile accuracy >50% (GBM range 52.4-56.8%).
- Drivers, by univariate correlation with the outcome: pos60 −0.038, r30 −0.030, r15 −0.029, r60 −0.029, btc_r15 −0.028, streak −0.026. This is **reversal**: a coin that rose over the last 15-60 min tends to settle the next bar DOWN.
- Volatility, time-of-day and day-of-week carry almost nothing (|corr| < 0.005).

## 3. Does PM already know it? (09-12..09-20, 12.6k bars, PM-resolved)

The PM `snap` tape has the `next1` and `next2` books. For each bar I took the first snapshot at or after the decision time.

- Unconditional pre-open ask: 0.507 at tl=360 and 0.509 at tl=660. For comparison, 0.519 at tl=310 and 0.55 at tl=302, once the strike is mostly observed; that seam is priced (openlag doc).
- **At T=360, the market's mid moves with the model:**
  - corr(model p, mid) = 0.45.
  - Slope of (mid−0.5) on (p−0.5) = 0.26 for LR and 0.22 for GBM (t≈20).
- **At T=660 the tilt is small:** corr 0.16, slope 0.036.
- Logit of the PM outcome on logit(model) and logit(mid), day-clustered, 9 days:
  - LR model coefficient 0.99 (z=2.65); mid 0.35 (n.s.).
  - GBM model coefficient 0.58 (z=1.77).
  - So the market under-reacts (it prices about a quarter of the model's move) but does not ignore it.
- Ask on the predicted side, by confidence bin (T=360, GBM): 0.509 / 0.512 / 0.513 / 0.516 / 0.517 / 0.520 for conf bins 0-1 / 1-2 / 2-3 / 3-4 / 4-5 / >5 %. Only 59-62% of confident bars show a predicted-side ask ≤0.51.

## 4. Economics (headline)

EV per share = (20-month accuracy − 0.2-0.3pp label attenuation) − (Sept mean ask for that bin) − 0.07·a·(1−a).

The accuracy leg comes from 633 days. The ask leg is measured with little noise but covers only 9 days.

| cell | bars/day (6 coins) | acc | ask | EV c/sh (20 mo) | EV c/sh (last 7 mo) |
|---|---|---|---|---|---|
| GBM T=360 conf 0.04-0.05 | 98 | 53.99 | 0.5173 | +0.33 | +1.07 |
| GBM T=360 conf >0.05 | 76 | 55.62 | 0.5196 | +1.72 | +2.04 |
| **GBM T=360 conf >0.04 (pooled)** | **174** | **54.70 ±.25** | **0.518** | **+0.95 ±0.25 (t 3.75)** | ~+1.7 |
| LR T=360 conf >0.03 | 237 | 53.80 | 0.5175 | +0.01 (t 0.03) | +1.05 (2026) |
| GBM T=660 conf >0.04 (N+2) | 135 | 53.53 | 0.509 | +0.68 ±0.28 (t 2.46) | +1.7 (2026) |
| any cell, conf <0.03 | — | ≤52.7 | 0.509-0.514 | −0.6 … −2.5 | |

Robustness for the GBM T=360 conf>0.04 cell:

| split | result |
|---|---|
| per coin (c/sh) | bnb −0.18, btc +0.92, doge +1.03, eth +1.99, sol +0.77, xrp +1.12 |
| per year (c/sh) | 2025 +0.55, 2026 +1.69 |
| months positive | 17/21 (worst 2025-02 −1.33, best 2026-05 +2.96) |
| ex-best / ex-worst month (c/sh) | +0.89 / +1.13 |
| days positive | 62% |

Direct test on PM prices and outcomes. "Buy the side where model p − ask − fee > margin", 9 days:

| model | margin | net c/sh | trades/day | t |
|---|---|---|---|---|
| LR | 0 | +2.16 | 235 | 1.65 |
| LR | 1c | +2.99 | 75 | 2.23 |
| GBM | 0 | +0.09 | — | 0.07 |
| GBM | 1c | +3.52 | 140 | 1.98 |
| g1 at T=660 | any | −2.2 … +2.3 | — | — |

- Side-flipped placebo: −3 … −8c everywhere.
- Shuffled-p null (within coin-day, 300 draws): mean t −1.2 … −4.1. It is strongly negative because a random picker pays the market's tilt. All model cells beat this null (P<0.01), but none clears zero at t≥3.

## 5. Multiple comparisons and power

- About 75 cells were evaluated: 5 cutoffs × 3 model variants × 6 confidence bins × 2 periods, plus 15 direct-PM cells and 12 s07 cells. Bonferroni at 5% two-sided needs |t|>3.4.
  - The GBM conf>0.04 accuracy-leg t of 3.75 clears it narrowly.
  - Its logistic twin does not.
  - Every direct-PM cell fails.
- Power:
  - A +1c/share edge with a per-share SD of ~50c needs ≈20k PM-priced bars to reach t=2.8. That is **~4 months** at 174/day.
  - The 9-day direct test (≈1.2k bars per cell) could only detect ≥+4c. The direct-PM null is **underpowered, not a refutation**.
  - The long-history accuracy is well measured. The unknown is the ask leg and whether it fills.

## 6. Why this is not a green light

1. **The ask leg rests on 9 days (09-12..09-20).** EV reaches zero at ask ≈0.527 for the best cell and at 0.5175 for the logistic cell. A 1c wider tilt, or makers reacting to the same reversal, erases it.
2. **Fills are unverified.** Median displayed pre-open ask depth is ~30 shares.
   - Only 1,480 of 12,470 bars printed any trade in [ws−360, ws−300). 1,172 bars had ≥10 shares taker-bought at ≤0.52.
   - The venue history is full of ghost quotes (§72) and informed makers at cheap asks (taker-side adverse selection). Displayed asks fill 25-72%.
   - If our fills are the bars where the maker knew better, the ~1c evaporates.
3. **The label is a proxy.** It is 95% Binance/PM agreement; the attenuation was measured at only 0.2-0.3pp, on 9 days.
4. **The edge grew in 2026** (+1.7c vs +0.55c in 2025). This is either a regime or noise. The earlier year is barely positive.
5. **bnb is negative.** One coin in six fails.

## 7. What would settle it (read-only)

- Keep the mrec `next1`/`next2` pre-open books recording for ≥4 more weeks. Re-measure E[ask | conf bin], and gate each ask by whether a trade actually printed at or below it within 5s. This is the tape-gating rule.
- With ~30 PM days, the ask leg becomes as precise as the accuracy leg.
- Nothing in this document justifies a live order.

## 8. Files (rerunnable)

Scratch: `/private/tmp/claude-501/-Users-maxkuzmentsov-development-projects-my-hummingbot-hummingbot-infra/93fe187e-859c-45fe-85f2-f514bc14c59f/scratchpad/nextbar/`

| script | what it does |
|---|---|
| `s01_build_1m.py` | zips → `{coin}_1m.parquet` |
| `s02_label_check.py` | proxy vs PM agreement |
| `s03_panel.py` | panels `panel_g{0,1}_x{0,1,2,5}.parquet` |
| `s04_wf.py <panel> <lr\|gbm> <none\|shuf> [pc]` | walk-forward → `pred_*.parquet` |
| `s05_eval.py` | accuracy, AUC, calibration, confidence cuts |
| `s06_pmjoin.py` | PM pre-open books + resolutions → `pm_preopen.parquet` |
| `s07_vs_pm.py <tag> <T>` | market-tilt regressions and direct EV |
| `s08_edge_vs_ask.py` | model-vs-ask selection with permutation null |
| `s09_combined_ev.py` | 20-month accuracy × Sept ask EV |
| `s10_robust.py` | per coin / month / year, ex-best/worst |

**Follow-up (same day):** `strat-reversion-inbar-20260926.md`. The same prior is worthless mid-bar and as a vacmaker veto. N+2 is killed as a lane: t 2.3, gone at +2 min latency, t 1.55 on the 2026 holdout.
