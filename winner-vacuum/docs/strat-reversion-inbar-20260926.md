# Reversion prior elsewhere in the bar (mid-bar, vacmaker veto, N+2), 2026-09-26

Follow-up to `strat-nextbar-direction-20260926.md`. That study found real 15-60 min mean reversion in 5m bar direction (GBM top decile 54.7% on 20 months of Binance 1m). At the pre-open ~50c entry, the PM book prices about a quarter of it, and about +1c/share survives.

**Question:** is the same signal worth more at another point in the bar's life?

**Answer: no, at all three points.**

| where | verdict | headline |
|---|---|---|
| (a) mid-bar, tl 60-240s | ⛔ dead | Once the bar is running, the prior adds nothing beyond the PM mid. Coefficient −0.53…+0.17, \|t\|≤1.5. The shuffled prior scores the same. |
| (b) vacmaker near-tie veto | ⛔ dead | Near-tie loss rate is 4.2% when the prior agrees and 5.0% when it disagrees; for LR the difference reverses sign. Removal-only is negative in 14/16 non-empty cells: −$24 … −$221 over 31 days. |
| (c) N+2 at ask ≈0.509 | ⛔ killed as a lane | +0.64c/sh (t 2.3) on 20 months. It decays to +0.31c at +1 min and −0.07c at +2 min. The 2025-chosen threshold gives t 1.55 on the 2026 holdout. The LR twin is −0.11c. Bars where someone actually bought at the ask were 50-52% accurate (−0.7…−2.6c). |

Nothing here justifies a live change.

## (a) Mid-bar entry, tl ∈ {240, 180, 120, 60}

**Data.** The PM `cur` snapshot tape covers 09-01..09-10 (`pq/snapcur`) and 09-12..09-20 (`pq-pm/5m/snap`).
- Coverage: 6 coins (hype and zec have no Binance history), 21 days, 100,770 bar×tl rows.
- Strike: the Chainlink TWAP over [ws−62, ws−3], built from the per-second forward-fill of `cl`, keyed by `cl_ts`. My own reconstruction of the resolution agrees with PM on **99.56%** of 113k rows.
- Margin: taken from the snapshot's own `cl`, so no future ticks.
- Prior: the walk-forward GBM or LR p at ws−60, from the parent study. It is out-of-sample for September.

**Test 1: day-clustered logit, y ~ logit(mid) [+ z] + logit(prior).**
- z = margin / (rv15 · √remaining).

| tl | prior coef (mid+z) | t | LR prior coef | shuffled-prior coef (placebo) |
|---|---|---|---|---|
| 240 | −0.01 | −0.07 | +0.07 | +0.06 |
| 180 | +0.14 | 0.82 | +0.29 | +0.15 |
| 120 | +0.17 | 0.73 | +0.25 | **+0.46 (t 2.38)** |
| 60 | −0.41 | −1.09 | −0.69 | +0.58 |

- The placebo reaches t 2.4, and the real prior never does.
- Per coin at tl 240 and 120, the coefficients range from −0.55 to +0.40 (SE 0.22-0.54). bnb is negative in both.
- For comparison, the pre-open excess coefficient was 0.99 (LR) / 0.58 (GBM). SE here is ~0.2, so an excess of ≥0.55 would have been detected. **Once margin exists, the market has absorbed it, or margin dominates it.**
- The prior moves the walk-forward q by only 0.13-0.49pp on average.

**Test 2: walk-forward by day (expanding), buy the side where q − ask − fee > m.**
- 48 cells: 4 tl × 4 m × 3 models (base, +prior, +shuffled).
- "+prior" minus "base" ranges from −1.6c to +0.3c. No cell shows a lift beyond the shuffled prior.
- Side-flip placebo: −3…−18c everywhere.
- **By price band:** the base model (mid+z) shows +4…+16c in the **0.50-0.70 ask band** (t 2-5) on displayed asks. The prior contributes nothing to that band either.
  - When I restrict it to bars where a taker BUY actually printed at ≤ask within 5s (≥10 sh), it becomes −0.2…−8.4c.
  - That is the known displayed-ask / taker-side adverse-selection artefact, the closed mid-bar-lead lane. It is not a lead, and it is not chased here.
- **Latency ladder** (execution at the +1/+2/+5s ask, m=1c): +0.6…+3.6c at 0s falls to −0.6…−1.9c at +5s in every tl. This is monotone decay, so not clairvoyant, but the displayed-ask EV is a race.

## (b) Prior inside vacmaker (live fill ledger, removal-only)

- Data: 2,508 fills with a prior (hype and 09-26 have none), 31 days, 88 lost fills, +$146 net.
- The live gate already excludes |est| < 0.5 bps.

**Bar-level loss rate, agree vs disagree with the prior:**

| \|est\| band | GBM agree | GBM disagree | LR agree | LR disagree |
|---|---|---|---|---|
| [0.5, 1) | 4.23% (n 567) | 4.98% (n 602) | 4.89% | 4.34% |
| [1, 2) | 2.27% | 2.09% | 2.26% | 2.10% |
| ≥2 | 4.04% | 4.08% | 3.92% | 4.21% |

- MDE for a loss-rate difference at this n is **3.4pp**. The observed difference is +0.75pp for GBM and −0.55pp for LR.
- Break-even for vetoing a near-tie fill is roughly loss rate > win/(win+loss) ≈ 4%. The disagree half sits at 5.0%, essentially at break-even, so a veto cannot pay.
- Physically, the prior predicts a drift over 5 minutes, while a near-tie's residual is the unobserved last ~3-30s of the TWAP. The drift scales down by ≥10×.

**Removal-only.** Veto the fill when |est| < E, the prior disagrees, and conf ≥ c. There are 24 cells: E ∈ {0.5, 1, 1.5} × c ∈ {0, .01, .02, .04} × {GBM, LR}; the E=0.5 cells are empty.
- ΔPnL is −$24…−$221 in 14/16 non-empty cells, with t −0.4…−2.2. The permutation p of the shuffled prior is 0.75-0.997, so the placebo does *better* than the real prior.
- The only positive cells are LR c=0.04:
  - E=1: +$29.3 (n=24 fills), which becomes +$8 ex-best-day or ex-top-fill.
  - E=1.5: +$11.8, which becomes −$9 ex-top-fill.
  - This is one or two loss bars. It is "loss and windfall are one event" again.

## (c) N+2 (decide at ws−360, PM `next2` ask ≈0.509)

- Breakeven accuracy is 52.9%. That is ask 0.5089 + fee 1.75c + label attenuation 0.25pp.

| cell (21 months, day-clustered) | acc | EV c/sh | t |
|---|---|---|---|
| GBM conf>0.04 (135 bars/day, top 7.8%) | 53.53 ±0.28 | **+0.64** | 2.31 |
| same, cutoff +1 min | 53.20 | +0.31 | 1.04 |
| same, cutoff +2 min | 52.82 | −0.07 | −0.24 |
| GBM top 20% | 53.04 | +0.15 | 0.79 |
| LR conf>0.04 | 52.78 | −0.11 | −0.28 |
| **placebo**: shuffled-label GBM, matched top 7.8% | 49.93 | −2.96 | — |
| **placebo**: side-flip | 46.47 | −6.42 | — |

**Pre-registered holdout.** Choosing the threshold on 2025 alone picks 0.05; on 2025 that cell was only +0.85 ±0.52. Its 2026 result is **+1.65 ±1.06 (t 1.55)**. At 0.04: 2025 +0.32 ±0.32 (t 1.0), 2026 +1.65 ±0.52.
- The edge exists only in 2026 (as in the parent study). The year it was selected on does not show it at t>1.

**Robustness (conf>0.04):**

| split | result |
|---|---|
| per coin (c/sh) | bnb +0.08, btc +0.54, doge +0.65, eth +1.47, sol +0.52, xrp +0.50 |
| months positive | 16/21 (worst 2025-11 −1.08, best 2026-09 +4.23) |
| ex-best-month / ex-worst-month (c/sh) | +0.56 / +0.72 |
| ex-best-day (c/sh) | +0.64 |
| LOO-coin minimum (c/sh) | +0.48 |

The signal is diffuse, not one day. It is simply small.

**Ask leg on the Sept tape** (763 conf>0.04 bars):
- Median displayed depth is 25 sh.
- Only 10% of bars printed any taker BUY at ≤ the displayed ask in [ws−360, ws−300). In those bars, PM accuracy was 50.0-51.9%, for an EV of −0.7…−2.6c (n 54-77, so noisy, but the direction is adverse selection).
- PM-direct EV over all 763 bars is +0.70c, with SE ~1.8c.

**Multiple comparisons.**
- The parent study had ~75 cells, and this study adds 48 + 24 + ~20.
- E[max|t|] ≈ 3.0-3.2 for N = 100-170 independent cells. The t = 2.31 cell does not clear it, and it is also below the new-lane bar of t ≥ 3.2.
- Power: +0.64c at a per-share SD of 50c needs ~50k PM-priced fills for t = 2.8 (~1 year at 135/day). The accuracy leg is well measured; what is unknowable offline is whether the 25 displayed shares are real when we want them.

## Files (rerunnable)

Scratch: `/private/tmp/claude-501/-Users-maxkuzmentsov-development-projects-my-hummingbot-hummingbot-infra/93fe187e-859c-45fe-85f2-f514bc14c59f/scratchpad/revin/`

| script | what it does |
|---|---|
| `r01_panel.py` | mid-bar panel → `midbar.parquet`: strike recon, latency asks, printed-trade gate |
| `r02_midbar.py` | (a) clustered logit, walk-forward EV, placebos, latency |
| `r02b_bands.py` | (a) per ask band and per coin |
| `r03_ledger.py` | (b) removal-only on `../ledger/fills.parquet`, with permutation and flip placebos |
| `r04_g1panels.py` | (c) latency panels; then `../nextbar/s04_wf.py panel_g1_x{1,2} gbm none` and `panel_g1_x0 gbm shuf` |
| `r05_n2.py` | (c) holdout, ladder, robustness, printed-trade ask leg |
| `r06_placebo_q.py` | (c) matched-quantile placebo, E[max\|t\|] |
