# Buying bar N+1 / N+2 at ~50c: is the next-bar Polymarket price mispriced? VERDICT: NO (2026-09-26)

Scope: 5m only, 7 coins (btc eth sol xrp doge bnb hype). The question is whether the
**Polymarket price** of the next bar(s), at the moment we could buy near 0.40-0.60, is
mispriced given cheap-to-know state. Predicting direction from price history is a
sibling agent's lane. Offline, read-only, nothing deployed.

## Data
- `every-tick-single/data/pq-pm/5m/{snap,trade,res}` 09-12 15h → 09-20, plus the **local
  raw `mrec` 09-21 → 09-22 17h** (not yet in parquet), converted with a lightweight parser
  (SNAP roles cur/next1/next2 at 1 Hz, `trd` prints, RES). That gives **~10.1 days and
  18,4xx labelled bars** (bnb only from 09-19). **No fresher tape exists:** the `*-mrec`
  recorder deployments are no longer running in ns `every-tick-single` (only vacmaker +
  the btc sweeper pods are left), so nothing after 09-22 17h can be pulled.
- Scratch (not committed): session scratchpad `pm50/` (`extract.py`, `rawconv.py`,
  `panel.py`, `calib.py`, `cells.py`, `zstrict.py`, `olag.py`, `PREREG.txt`).
- Fire points: dt = t − ws ∈ {−600 (next2), −300, −120, −60, −30, −10, −3}; first 1 Hz row
  with t ≥ ws+dt (≤3 s gap). Price = displayed ask of the side bought. PnL c/sh =
  100·(win − ask − 0.07·ask·(1−ask)).

## Pre-registration (written before any outcome was looked at, `PREREG.txt`)
22 cells. C1 follow the book's lean / C2 fade it × 6 fire points; C3 follow/fade the last
resolved bar (N−1) at −120/−30; C4 follow/fade the current bar's implied winner at −30;
C5 follow the pre-open BUY-print $ imbalance at −30/−10; C6 partial-strike displacement
|z| ≥ 1.2 at −60/−30. E[max|t|] ≈ 2.49. Alive only if: c/sh > 0, day-clustered t ≥ 3.2,
stratified null p < 0.0023, positive ex-best-day and in ≥5/7 LOO-coin folds, tape-confirm
≥ 50%, ≥ +$6/day on ≤ $400/day. Quote-free control Q = realised PnL of every real
pre-open BUY print.

## 1. The next-bar book is a calibrated 0.50/0.51 quote. You pay ~2.4-3.7c/sh to be in it

| fire | n (asks 0.45-0.55, both sides) | win | mean ask | c/sh net |
|---|---|---|---|---|
| −600 (next2) | 36,839 | 0.500 | 0.506 | **−2.36** |
| −300 | 36,953 | 0.500 | 0.510 | −2.74 |
| −120 | 36,871 | 0.500 | 0.510 | −2.74 |
| −60 | 36,265 | 0.500 | 0.511 | −2.89 |
| −30 | 32,006 | 0.498 | 0.512 | −3.23 |
| −10 | 22,981 | 0.490 | 0.510 | −3.75 |

- The median ask on both tokens is 0.51 from ws−600 to ws−60. Between 84% and 99% of
  quotes sit in the 0.50 bin until ws−30, so there is almost nothing off 50c to
  mis-price. UP base rate is 50.39% (SE 0.37 pp), and by coin it runs 49.8-51.2%.
- Calibration (win − ask) is inside ±3c in every populated 0.05 bin at every fire point.
  Both tails of the book lose after the fee, as does the 0.50 bin (full table in the
  scratch `calib.py` output). The break-even at a 0.51 ask is a 52.75% hit rate: you need
  **+2.75 pp of edge on a coin flip** before anything else.

## 2. The 22 pre-registered cells: 20 testable, 20 negative

| cell | n | ask | win | c/sh | day-t | null z | LOO folds > 0 |
|---|---|---|---|---|---|---|---|
| C1 follow lean −600…−10 (6) | 462-16,399 | 0.52-0.57 | 0.51-0.55 | **−2.0 … −4.1** | −0.6 … −8.1 | 0.6-1.9 | 0-1 of 7 |
| C2 fade lean −600…−10 (6) | 15-8,572 | 0.44-0.47 | 0.40-0.48 | −1.3 … −9.0 | ≤ −0.5 | ≤ 0.8 | 0-2 |
| C3 prev-bar follow −120 / −30 | 18,458 / 17,825 | 0.51 | 0.487 / 0.488 | −3.8 / −4.2 | −5.3 / −6.1 | −2.8 / −2.4 | 0 |
| C3 prev-bar **fade** −120 / −30 | 18,457 / 17,739 | 0.51-0.52 | **0.513 / 0.511** | **−1.66** / −2.53 | −1.9 / −3.0 | **+2.67** / +2.35 | 0 |
| C4 current-bar winner follow / fade −30 | ~17,200 | 0.52 | 0.499 / 0.501 | −3.6 / −3.2 | −4.4 / −2.9 | ±0.5 | 0 |
| C5 print-flow follow −30 / −10 | 1,294 / 1,240 | 0.53 / 0.56 | 0.536 / 0.532 | −1.55 / −4.23 | −1.8 / −3.0 | 1.8 / 0.2 | 0 |
| C6 partial-strike \|z\| ≥ 1.2, −60 / −30 | 0 / 2 | — | — | — | — | — | — |

- The one real regularity is **2-bar reversal**. Bar N+1 goes the opposite way to bar N−1
  51.3% of the time (n = 18.5k, null z = +2.67). That is 1.3 pp against a 2.75 pp cost,
  so it is priced out by 1.7c/sh. The same effect shows up as C3-follow's null z of −2.8.
- The book's lean has no follow-through: C1 wins 51-55% at asks of 0.52-0.57.
- C6 is empty by construction. Until ~ws−10 the strike window [ws−62, ws−3] is barely
  formed, and |z| has a std of 0.10 at −30. **Displacement information only exists in
  the last ~10 s.** That is the openlag lane, next.

## 3. Quote-free control: every real pre-open taker BUY at 0.30-0.70 loses

$4.33M of printed pre-open BUY flow (deduplicated) over 11 days has a **ROI of −3.67% net
of fee**. It is negative on all 11 days (−1.25 … −6.66%) and on every coin except hype,
which is +2.0% on $4.6k and not material. By dt bucket it runs −2.0 … −6.4%. By size:
<$10 −2.6%, $200-1k −6.4% (**big pre-open buyers are the worst**). Buyers do win slightly
more than the price implies (equal-weight win 0.513 vs px 0.509). That is the "pre-open
flow is informed" result from `strat-preopen.md`, and it is 0.4 pp, a tenth of the cost.

## 4. (a) Openlag pre-open displacement re-check on 09-12→09-22: still not tradeable; the fresh slice is too thin to say anything

Strict-availability recon: Chainlink ticks with cl_ts ≤ the fire row's own cl_ts, rest
forward-filled; σ = std of 12 prior strike-to-strike returns. Side = sign(z).

| fire | \|z\| | n | clusters (ws) | win | ask | c/sh | t | day-t | null z | ex-best-day | tape-conf 1.5 s |
|---|---|---|---|---|---|---|---|---|---|---|---|
| ws−10 | ≥1.2 | 32 | 22 | 0.906 | 0.704 | **+18.9** | 3.58 | **2.49** (9 d) | +3.62 | +15.7 | 28% (9 fills) |
| ws−10 | ≥1.5 | 13 | 10 | — | 0.719 | +19.1 | — | 3.22 | +2.52 | — | — |
| ws−3 | ≥1.2 | 56 | 36 | 0.893 | 0.783 | +9.9 | 2.30 | **−0.38** (11 d) | +4.96 | +6.2 | 23% (13 fills) |
| ws−3 | ≥1.5 | 28 | 18 | — | 0.790 | +16.3 | — | 0.72 | +4.41 | — | — |

- **Fresh slice (09-21/22, the only new data):** ws−3 |z| ≥ 1.2 went **1 win in 4, −52.7c/sh**,
  and ws−10 went 2 triggers at −11c. With n = 4-6 this is not evidence either way. The
  re-open tell is still absent. The toward-ask slope is **+23.1c per unit z** on the fresh
  slice against +23.8 before, far above the <+10c/z that would reopen it, and the ask at
  |z| ≥ 1 is 0.72-0.77 on the fresh slice.
- The information is real (stratified null z of 3.6-5.0, LOO-coin all positive, ex-hype
  +7.7 … +15.5c). What kills it is the fill and the capacity. **Printed flow at ≤ ask
  within 1.5 s, capped at depth, is $74.66 over 10.1 days for ALL takers at ws−10**
  ($7.4/day, ex-best-fill $5.4/day). Those 9 fills fall in 7 macro bars, and 6 of the 9 are
  btc. At ws−3 it is $45.99, and $33.73 of that is one btc fill: ex-best-fill
  **$1.2/day**.
- Rough dollars for a $12 FAK at ws−10 |z| ≥ 1.2: 3.2 triggers/day × 28% fill × 17 sh ×
  26.6c ≈ **$4/day as a ceiling**, before competing with the takers whose prints are the
  "confirmation". The realistic figure is about $1-3/day. Day-t is 2.49 on 9 clusters
  against a bar of 3.2 on ≥ 20. Effect size also moves with the σ specification: the
  09-23 doc's σ gave ws−10 +10c, t = 1.54. That is a forking-path warning in itself.

## 5. Verdict per candidate

| candidate | verdict | key number |
|---|---|---|
| (a) pre-open displacement (openlag) | ⛔ still not tradeable | ws−10 \|z\|≥1.2: +18.9c/sh displayed, n=32 (3.2/day), day-t 2.49, 28% fillable, all-taker capacity $5.4/day ex-best; ws−3 day-t −0.38; fresh 09-21/22 1W/3L |
| (b) calibration of the N+1/N+2 opening price | ⛔ calibrated, dead by the fee | book 0.50/0.51, −2.4…−3.8c/sh at every fire point; 20/20 state cells negative; best −1.29c (C2 fade −60, n=1,082) |
| (b') 2-bar reversal (the only real regularity) | ⛔ priced out | 51.3% vs 52.75% break-even, null z +2.67, −1.66c/sh |
| (c) follow the pre-open flow / quote-free | ⛔ | $4.33M real pre-open buys −3.67% ROI, 11/11 days negative |

**Nothing passes.** The ~50c next-bar lane is closed **by arithmetic**. A taker at 0.51
needs +2.75 pp on a coin flip. The only state that carries that much edge is the
last-10-seconds strike displacement, and by then the book has already moved to
0.70-0.78 with 23-28% fillable. At 50c there is only the fee.

**Closest near-miss:** the ws−10 displacement taker (openlag at pre10, not pre3). Any one
of the following would reopen it:
1. A new recorder tape of ≥ 20 day-clusters with ws−10 |z| ≥ 1.2 holding day-t ≥ 3.2 and
   **≥ 40 tape-confirmed fills/month** with ex-best-fill ≥ +$3/day.
2. The toward-ask slope dropping below +10c/z on btc/eth/sol/xrp.
3. A venue change: fee, taker delay, or tick size.

Note that (1) is impossible while the `mrec` recorders are off. If the user wants the
monthly check to exist at all, one 5m recorder has to run.

## Cells counted
22 pre-registered + 8 openlag (2 fire × 2 thr × old/fresh) + 8 threshold-sensitivity
rows ≈ 38 → E[max|t|] ≈ 2.7. Largest day-clustered t anywhere: 3.22 (ws−10 |z|≥1.5,
n=13, chosen after the fact). That is below the bar and not admissible.

## Suggested decision-map row (README §1)
`Buying bar N+1/N+2 at ~50c (calibration of the next-bar book, prior-bar/current-bar/flow state, pre-open displacement) | ⛔ CLOSED BY ARITHMETIC (2026-09-26) | next-bar book is a calibrated 0.50/0.51 quote, −2.4…−3.8c/sh net of fee at every fire point ws−600…−10; 20/20 pre-registered state cells negative; only real regularity = 2-bar reversal 51.3% vs 52.75% break-even; $4.33M of real pre-open taker buys −3.67% ROI (11/11 days); displacement info exists only in the last ~10 s where the ask is already 0.70-0.78 (ws−10 |z|≥1.2 +18.9c displayed, day-t 2.49, 28% fillable, ≤$4/day ceiling); mrec recorders are OFF so no tape after 09-22 | strat-pm50-nextbar-20260926`
