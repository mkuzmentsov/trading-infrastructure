# Systematic re-audit of every 5m lane ever tested (2026-09-26)

Read-only. Nothing deployed, nothing proposed for deployment. Pods not touched; local data only.
User order: "restart all tests — test every strategy, find the profitable edge". This lane re-audits the
archive: classify every closed lane, re-run the re-openable ones on the freshest local data, say which
verdicts moved. openlag (pre-open seam) and next-bar-50c were re-checked today by other agents and are
skipped here (`strat-openlag-recheck-20260923`, `strat-pm50-nextbar-20260926`, `strat-nextbar-direction-20260926`).

## 0. Answer first

**No verdict flipped. Nothing clears the new-lane bar (day-t ≥ 3.2, ≥ +$6/day on ≤ $400/day stake,
ex-best-day and LOO-coin ≥ +$3/day). The closest lane is worth +$1.86/day.**

| | count |
|---|---|
| lanes classified | **71** |
| **M** closed by mechanism (fresh data cannot reopen) | **41** |
| **R** closed by regime / data / power / explicit trigger | **26** |
| **U** never properly tested | **4** |
| R/U lanes re-run or trigger-checked in this audit | **21** (5 instruments, ~105 configs ⇒ E[max\|t\|] ≈ 3.05) |
| verdicts flipped | **0** |

Top 3 closest to reopening (all fail the $ bar by 3-10×):

| # | lane | fresh number | why it is not open |
|---|---|---|---|
| 1 | **btc first-clip upsize at seen ≥ 0.98** (09-07 🟡, "the one actionable proposal") | **+$1.86/day, day-t 2.54, 31/32 days; OOS 09-08→26 +$1.35/day t 1.15**; 1 loss / 258 fills vs 4.1 market-implied (P≈0.08); ex-sweep +$1.05/day | $ is 3.2× short of $6; t 2.54 < 3.05 round-deflated; upper bound at φ(3)≤3 is ~+$4/day; one btc loss at 0.98 (−$23.79, 09-22) costs 12 days of the gain |
| 2 | **Drop doge** (09-21: "the only stable line") | **+$3.54/day, t 1.40**; doge negative in both halves again (−$90.89 / −$22.50) and OOS 09-22→26 +$2.82/day; doge losses **29 vs 22.7 market-implied** (only coin materially worse than the price) | t 1.40 vs E[max\|t\|] 2.47 over the 21 available drops; ex-best-day +$1.26 |
| 3 | **Late grind: fav 0.95-0.99, \|est\| ≥ 0.5, tl ≤ 12, TAPE-confirmed** (the "fire later" / T−4.5 twapedge / whale-timing family) | era B (09-12→20) **+0.85 c/sh, +$2.50/day, 1 loss vs 2.7 implied**; era A (09-01→10) **−0.09 c/sh, −$0.64/day, 3 losses vs 3.0 implied** | sign does not replicate across eras; losses = market-implied in A; the *displayed* version reads +$20/day and is ghost quotes (18-30% of displayed asks print) |

Honourable mention: the FRONTIER §5.1 cell (`seen 0.90-0.98 & tl<12`, 17/17 days, t 4.29 on 09-16) is
still 0 losses in 36 fills (t 3.33 on the 32-day ledger) — but **OOS 09-17→26 it produced 2 fills in 10 days
($0.10/day)**. The supply is gone, not the sign.

Two side findings that matter for the live book:

* **The whipsaw week is shared with the reference wallet.** On the 150 bars both we and 0xefdf6abc traded
  in 09-19→25, **we lost −$80.69 and he lost −$90.72**. His week was positive only on bars we did not touch
  (+$137 net), and **~80% of his "his-only" profit 09-17→25 is on eth/xrp/hype — the coins our fleet was
  silently not trading** (ratchet incident). On the 4 coins we did trade, his-only bars made +$38 on $9.8k.
  The gap to the whale this week is our outage, not his signal.
* **Every venue trigger is unchanged today**: `clobRewards` None and `/rewards/markets` count 0 on all 7 coins'
  live 5m markets; `rfqEnabled` false, `comboStatus` disabled, `holdingRewardsEnabled` false; fee
  `{rate 0.07, exponent 1, takerOnly, rebateRate 0.2}`; 1h still not on the `-updown-` TWAP slug form
  (`btc-updown-1h-<ws>` → none; 15m and 4h exist). No maker / rewards / nested-duration lane reopens.

## 1. Instruments

| id | data | span | use |
|---|---|---|---|
| L | live `PF_TE_WHALE_ORDER` matched fills, fee charged (`build.py` from today's band-cap lane) | 08-26→09-26, 32 UTC days, 2,869 fills, +$173.15, $5.41/day, day-t 0.85 | every $ verdict on a lane the fleet actually trades; removal-only / scaling only |
| T-A | `pq/` snapcur + trades + res | 09-01→09-10, 7 coins (no zec) | era-A replication |
| T-B | `pq-pm/5m` snap(role=cur) + trade + res | 09-12 15h→09-20, 8 coins (bnb 09-19/20 only) | freshest tape |
| W | `tools/whalepnl.py 240` (data-api + gamma, read-only) | 09-16→09-26, 1,275 bars, $27.4k staked | reference-wallet re-score; fee added (`stake·0.07·(1−p)`), one net-sell bar with p>1 dropped |
| V | gamma + `clob /rewards/markets` on the live 5m markets | now | venue triggers |

Ghost-quote control: every tape cell is reported **displayed** and **tape-confirmed** (a real BUY print on
that token at ≤ the ask within 2 s). Only tape-confirmed numbers are admissible. Null: loss count vs the
Poisson-binomial Σ(1−price) — the calibration null that the 0.005-stratum permutation estimates.
Pre-registrations were written before each block ran: scratchpad `audit/PREREG-ledger.txt` (#1 ledger,
#2 calibration panel, #3 late grind).

## 2. The classification table (71 lanes)

M = closed by mechanism (identity, fee arithmetic, measured adverse selection, queue physics, venue clock,
information bound). R = closed on regime / data / power, or carries an explicit trigger. U = never
properly tested. "Re-run" = what this audit did.

### 2.1 M — closed by mechanism (41)

| # | lane | mechanism | source |
|---|---|---|---|
| M1 | Pair arbitrage (UP+DOWN < $1) | identity `ua ≡ 1−db`, 0 occurrences / 2M pairs | strat-btc5m-scan-20260907 |
| M2 | Mint a pair and market-sell a leg | cash no-op by identity | strat-mintsell-20260907 |
| M3 | Mint as completing leg / maker exit | mint contributes $0; maker exit is the adverse-selected instrument | strat-btc5m-scan |
| M4 | Maker one leg + taker other leg | identity | strat-rebate-farm §10 |
| M5 | Mid-band MM 20-80 / 40-60 / 30-70 (47 cells, pooled, recon-gated, momentum, deep-size) | −4.6 c/sh terminal adverse selection; maker benefit 8.4·p(1−p) < selection at every price | strat-midband-mm-rewards, strat-maker-4060-pooled, strat-maker-3070, strat-maker-postclose |
| M6 | Rebate farming | rebate = 20% of own taker fee (0.25 c/sh) vs −1.54 c selection, >20σ | strat-rebate-farm-20260907 |
| M7 | imb0 maker fill-quality gate | worse once queue modelled | strat-maker-4060-pooled §3 |
| M8 | Signal-driven cancel on resting quote | cancel loses the race; rate 0.000 vs 0.112 | strat-rebate-farm §9 |
| M9 | Static deep resting bid on late favourite | t −8…−16 | strat-maker-tickjump §9a |
| M10 | Resting bid on recon winner 0.95-0.99 pre/post close; SNIPE_REST | queue median 17,391 sh at the hit price | notes §66, strat-maker-postclose |
| M11 | Maker 0.001 tick-jump | tick arrives ~121 s late; fine grid repopulates in 50 ms | strat-maker-tickjump, strat-eventtape-venue §5 |
| M12 | tick_size_change transient (taker) | same: no transient to be first into | strat-eventtape-venue §5 |
| M13 | Pre-open maker ("be the puller"), pre-open bids / mint-asks | informed taker flow pre-open | strat-preopen, strat-preopen-mm |
| M14 | Mint + 0.99 asks both tokens | break-even by construction | strat-maker-3070 §E |
| M15 | Inventory-skew pro MM, mint + ask ladders | the one wall (informed taker flow) | strat-ask-ladders |
| M16 | Intra-bar flipping (buy 50 sell 51) | same wall | strat-mm-flip |
| M17 | Two-sided openmm .44-.56 | pilot −$8.40, same wall | strat-openmm-5m |
| M18 | 1h / 15m pairs, poolfarm | sim calibrated to live −0.246 vs −0.238/bar; resting fills 0.47c above mid | strat-poolfarm-1h/15m/5m |
| M19 | Mint→hold→salvage loser @1c | queue-position death post-TWAP | MINTSALVAGE §8 |
| M20 | Stop-loss / exit a losing clip | `ub ≡ 1−da` ⇒ exiting = buying the dog; bid moves first 15/15 | notes §71 |
| M21 | Wait-for-dip entry | `ua ≡ 1−db`: the dip is the other side's bid; win rate falls faster than price, live 0/20 LOO-day | strat-dip-entry-20260918 |
| M22 | Ladder entry (multi-level quote) | monotone worse | strat-predictor-btc5m §5 |
| M23 | Conviction gate est ≥ 2 bps | conviction and fillability inverse (fill 0.83→0.02); per-bar unit flips sign | strat-frontier-20260916 |
| M24 | Loss-tail veto (PM book, underlying tape, ML) | loss and windfall are one event; needs 71% of a perfect oracle, best rule gives 19% | strat-venue-model-20260921 |
| M25 | Bid-drop veto as a PnL fix | same event; deletes the windfall sweeps (−$121/14.6 d) | memory bid-drop-veto, strat-losstail-veto |
| M26 | Latency / zero-lag nowcast / co-location | perfect oracle $0.61-0.67/day; 87% of residual is future ticks | STRATEGY-ANSWER-20260921, latency-ceiling |
| M27 | Underlying-venue microstructure side flips | flips priced (−8.83 c/sh; perfect nowcast −6.25) | strat-venuetape-hypotheses |
| M28 | Binance correction of the TWAP tail | real (slope 1.00) but inside the M26 ceiling | README row 52 |
| M29 | Event-driven firing | decreasing hazard: fresh quote is the worst one | strat-eventtape-venue §4.3 |
| M30 | Predict which 0.99 asks are stale | nothing to predict — already happened (bug #36) | strat-sweep-mechanism |
| M31 | Nested durations dominance | certainty ⇒ nothing in-band for sale (4h 1/219) | strat-nested-durations |
| M32 | RFQ / Combos channel | disabled on 311/311 (re-verified today, V) | strat-eventtape-venue §7.3 |
| M33 | holdingRewards | 4% APR ⇒ 0.000019 c/sh; false on all (re-verified today) | §7.2 |
| M34 | Volume-tier maker rebate / taker-rebate tier | does not exist / $1 payout floor needs 8.7× current fee | strat-maker-tickjump §9b, §7.1 |
| M35 | Kelly / edge-proportional sizing | no estimated edge to be proportional to | hunt-20260914 |
| M36 | Cross-coin lead-lag / cross-duration signal | own est 97.6% vs btc 2.4% when they disagree | strat-edge-hunt-5m §2 |
| M37 | Cross-venue 5m arb, delta-hedged vol | no second leg; win% ≈ price − spread in every cell | strat-preopen-mm survey |
| M38 | 1c insurance / opposing-side lottery / weak-est dog reversion | dog ask IS the favourite's bid; lottery over-priced | strat-1c-insurance, notes §27/§29 |
| M39 | Leaderboard / Sylldra mechanical copying | fee 1.7× the gross edge; taker-view selects lucky wallets | leaderboard-closed, wallet-sylldra |
| M40 | Mean-reversion / buy the losing side | loser over-priced at every tl (time structure) — ⚠ empirical, re-run in R8 below and holds | strat-reversion |
| M41 | Post-close taker flip-harvest at scale | venue prints bound all-participant capture | strat-openlag, strat-fresh-hypotheses |

### 2.2 R — regime / data / power / trigger (26), with what this audit did

| # | lane | closed because | re-run here | fresh result | flipped? |
|---|---|---|---|---|---|
| R1 | Pre-open locked-strike seam | priced away, monthly re-check | skipped (re-checked today) | — | — |
| R2 | Next-bar ~50c | +0.95 c/sh best, unverified ask leg | skipped (today) | — | — |
| R3 | Post-close flip-harvest (gated) | $1.86/day, 70% one bar (09-23) | no fresher tape than 09-23's | — | no |
| R4 | zec cheap cell | n=7, 0/7 printed | same data as 09-23 | — | no |
| R5 | hype re-add as cheap-ask coin | ≤0.60 fires 0W/4L | same data | — | no |
| R6 | 4h TWAP taker / 4h ≥20 bps cell | supply 0.46% (trigger ≥5% over 20 day-clusters); needs 60 days | trigger only: 4h slug live, rewards $0 | trigger not met | no |
| R7 | 15m / 1h TWAP taker | 15m negative; 1h is a point-price family | trigger: 1h `-updown-` slug | still absent | no |
| R8 | Mean-reversion / dog buy (08-23 data deleted) | loser over-priced | **T-A/T-B calibration panel, 42 cells** | 41/42 era-B tape-confirmed cells negative, lone positive t 0.62 | no |
| R9 | Mid-bar momentum-taker (08-15) | −1…−3.6 c/sh | same panel, fav bands | 0.60-0.95 at tl 30-240: −0.34…−4.9 c/sh era B, 0/8 LOO positive in most | no |
| R10 | "Buy the dip" cheap band / dip lane | cheap ask = estimate wrong | same panel + ledger C2 | ledger: seen <0.80 is **+$55 / 87 fills** (sweep-driven), removal C2 −$2.62/day | no |
| R11 | Mid-band MM / 4h reward farm "if a rewards pool returns" | clobRewards $0 | trigger: V | $0 on all 7, rewards API count 0 | no |
| R12 | Raise MIN_ASK 0.55→0.90 | flip-flopped: re-opened 09-06, refuted live 09-07 | **L C1** | −$4.32/day, t −0.90; OOS −$0.91 | no (stays refuted) |
| R13 | btc first-clip upsize ≥0.98 (🟡) | not deployed | **L C5** | **+$1.86/day, t 2.54**, OOS +$1.35 t 1.15 | no — top-1 near-reopen |
| R14 | Fire later / tl ≤ 12 / T−4.5 twapedge ("tiny supply", "mildly negative", "undecidable") | observational only | **L C3/C4 + late-grind panel (#3)** | C3 −$1.22/day (removal lower bound), OOS +$5.20 t 0.72; tape: +0.85 c/sh B vs −0.09 A | no — top-3 |
| R15 | FRONTIER §5.1 cell (0.90-0.98 & tl<12) | "deserves a longer ledger" | **L** | 36 fills 0 losses t 3.33 overall; **OOS 2 fills / 10 days, $0.10/day** | no (supply gone) |
| R16 | Marginal clip / cadence | "marginal clip earns nothing" | **L C6** | drop clip≥2: +$0.49/day t 0.16, OOS −$0.92 | no |
| R17 | Coin exclusion (doge) | E[max\|t\|] over 21 drops | **L C7** | **+$3.54/day t 1.40**, OOS +$2.82 | no — top-2 |
| R18 | UTC 04-08 hole | 3-bar artefact | **L C8** | +$1.10/day t 0.58, OOS −$1.05 | no |
| R19 | UP/DOWN asymmetry | no book counterpart | **L C9/C10** | UP-only +$0.38, DOWN-only −$5.79 (t −1.20) | no |
| R20 | 0.90-0.98 "bleed band" | inverted 09-10 | **L C12** (drop 0.90-0.95) | +$1.58/day t 1.04, OOS −$0.73 | no |
| R21 | Whale gap ("his lead is capital") | 08-21 | **W** | whale 10 d +0.34% net; overlap bars lose equally; his-only +$189.53/9 d (t 3.65) is ~80% our offline coins | no — see §0 |
| R22 | "Settlement is a 60 s average so the digital is tighter" | ~1 pp, priced | covered by R8 panel | ≥0.95 asks at tl 15-120 calibrated to ±1.4 c | no |
| R23 | ML direction predictor / MODELS §3.7 depth wager | market mid AUC 0.8493; φ(2)=1.92 measured since | R13 is its only tradeable form | — | no |
| R24 | Entry-timing: tighten VOL_DELAY | 09-10 refuted | L C3/C4 | as R14 | no |
| R25 | Structure hunt (5,420 bars, permutation null) | nulls read t≈2-3 | R8 panel is the price-only version | — | no |
| R26 | Restoring size k=1 / adding stake | ruin burden (37% vs 7.7%) | not re-run (sizing lane today) | — | — |

### 2.3 U — never properly tested (4)

| # | lane | why untested | cheapest test |
|---|---|---|---|
| U1 | Execution latency on btc (3.49 pp fill per 100 ms) | `ms` is post-outcome (bug #57); how much of 365 ms we own is unmeasured | a PRE-SEND timestamp in the recorder — a code change, not an analysis |
| U2 | ask-AGE gate | spec left open 09-23; bound says it cannot clear $6/day even if real | ev_change reconstruction (bug #58 rules) on the raw mrec; low priority because of the bound |
| U3 | Per-coin depth-proportional sizing (capacity rule, not Kelly) | proposed 09-21, not tested because it concentrates into btc on btc's past | a ledger replay with the FAK partial-fill depth meter |
| U4 | hype replay via Hyperliquid (`hl/bbo`) as an estimator input for live hype | infrastructure solved 09-22, never run as a hype fire rule | same late-grind panel with `hl_move`; hype's cheap band is bug #20, so expect M38 |

## 3. Re-run detail

### 3.1 Ledger re-runs (L, 12 pre-registered configs, removal-only or scaling)

Baseline +$5.41/day, day-t 0.85, ex-sweep +$4.05/day. Δ columns are config − baseline.

| cfg | full Δ$/day | t | OOS days | OOS Δ | OOS t | ex-sweep | ex-best-day | ex-top-5 | LOO-coin min/max |
|---|---|---|---|---|---|---|---|---|---|
| C1 MIN_ASK .90 | −4.32 | −0.90 | 19 | −0.91 | −0.12 | −3.98 | −7.60 | −3.10 | −5.84/−1.32 |
| C2 MIN_ASK .80 | −2.62 | −0.80 | 19 | +2.31 | +0.59 | −2.21 | −3.93 | −1.23 | −3.84/−0.51 |
| C3 keep tl ≤ 12 | −1.22 | −0.25 | 10 | +5.20 | +0.72 | −3.04 | −3.00 | −1.66 | −4.48/+2.48 |
| C4 keep tl ≤ 16 | −0.93 | −0.18 | 10 | +4.16 | +0.73 | −2.76 | −2.96 | −3.10 | −3.79/+1.77 |
| **C5 btc clip-1 ≥0.98 ×1.92** | **+1.86** | **+2.54** | 19 | +1.35 | +1.15 | +1.05 | +1.67 | +2.19 | 0/+1.86 |
| C6 drop clip ≥ 2 | +0.49 | +0.16 | 11 | −0.92 | −2.05 | +2.66 | −0.84 | −0.18 | −1.19/+3.07 |
| **C7 drop doge** | **+3.54** | +1.40 | 5 | +2.82 | +1.04 | +2.15 | +1.26 | +0.49 | 0/+3.54 |
| C8 drop UTC 04-08 | +1.10 | +0.58 | 18 | −1.05 | −1.05 | +1.00 | −0.12 | −2.63 | +0.20/+2.06 |
| C9 UP only | +0.38 | +0.08 | 27 | −3.12 | −0.64 | −0.75 | −1.15 | −3.49 | −1.24/+2.98 |
| C10 DOWN only | −5.79 | −1.20 | 27 | −5.67 | −1.12 | −3.30 | −7.70 | −1.47 | −8.88/−2.12 |
| C11 \|est\| ≥ 2 | −5.98 | −0.98 | 10 | +5.18 | +0.79 | −5.21 | −8.40 | −3.31 | −8.56/−0.15 |
| C12 drop 0.90-0.95 | +1.58 | +1.04 | 24 | −0.73 | −2.61 | +1.90 | +0.52 | −1.00 | +0.87/+1.75 |

E[max|t|] over 12 = 2.23. C5 is the only config above it, and only on the full window. Three configs (C3,
C4, C11) are positive OOS (+$4-5/day) because the OOS window is the whipsaw week, when every rule that
fires less looks good; their OOS t is 0.7-0.8.

C5 detail: 258 btc first clips at seen ≥ 0.98, +$64.64 (+1.09 c/sh), **1 loss vs 4.1 market-implied**, 28
sweeps (+$27.95 of it), per-day positive on 31/32 days, the one loss (09-22, −$23.79) is the whole left tail.
Scaling assumes the second $24 fills at the same avg_px (φ(2)=1.92 is pooled; btc's partial-fill rate is
2.1%, so this is the coin where it is most plausible).

Per-coin 32-day ledger (for the record): bnb +$200.56 (5 losses vs 12.1 implied) · btc +$94.34 (5 vs 10.4) ·
sol +$67.93 (21 vs 22.2) · hype +$23.52 (12 vs 17.2, last fill 09-17) · eth −$8.92 (last 09-09) · xrp −$90.90
(20 vs 12.8, last 09-09) · doge −$113.39 (29 vs 22.7). Only btc and bnb beat the market's own loss count.

### 3.2 Calibration panel (T-A, T-B, 42 cells × 2 eras): the estimator-free taker family

Take either side at the displayed ask at tl ∈ {240,180,120,60,30,15}, bands ≤0.05 … 0.95-0.995.
Tape-confirm rate 16% of displayed. **Era B: 41/42 tape-confirmed cells negative**; the one positive
(≤0.05 at tl 180, +1.06 c/sh, n=133) has day-t 0.62. Era A: 6 positive cells of 42, max day-t 0.75.
Mid-band (0.40-0.60) is −1.7…−22 c/sh everywhere; the favourite 0.60-0.95 is −0.3…−11.7 c/sh in era B.
The reversion, dog-lottery, momentum-taker and dip lanes stay closed on September tape.

### 3.3 Late grind (T-A, T-B, pre-registration #3)

Relay-lagged TWAP-60 estimator rebuilt from snap `cl/cl_ts` (only ticks already relayed at the row;
the unobserved remainder filled with the last value). Accuracy ladder reproduces the archive (|est|
0.5-1: 98.6-98.7%, ≥5: 99.98%). Gate |est| ≥ 0.5, fav ask 0.95-0.99, $24 fills capped at printed size.

| tl | era | displayed n / $/day | tape-confirmed n | losses vs implied | c/sh | $/day | day-t |
|---|---|---|---|---|---|---|---|
| 20 | A | 1,378 / +24.61 | 822 | 12 vs 13.6 | +0.08 | +3.12 | +0.62 |
| 20 | B | 907 / −21.09 | 589 | 9 vs 9.5 | −0.02 | −1.57 | −0.20 |
| 12 | A | 564 / +20.39 | 169 | 2 vs 2.6 | +0.27 | 0.00 | 0.00 |
| 12 | B | 326 / +3.47 | 145 | 1 vs 2.1 | +0.68 | +1.41 | +0.56 |
| 8 | A | 421 / +20.36 | 76 | 1 vs 1.1 | +0.07 | +0.54 | +0.40 |
| 8 | B | 191 / +6.33 | 54 | 0 vs 0.8 | +1.43 | +1.58 | +4.80 |
| 5 | A | 354 / +20.03 | 22 | 0 vs 0.3 | +1.23 | +0.43 | +3.56 |
| 5 | B | 133 / +9.40 | 7 | 0 vs 0.2 | +2.00 | +0.26 | +2.66 |

Read: the displayed column is the ghost-quote trap in its purest form (+$20/day in era A on asks that
print 6-30% of the time). Tape-confirmed, losses sit on the market's own implied count in every row, so
there is no evidence of an edge over the price. The day-t 4.80 / 3.56 cells are zero-loss cells with <1
implied loss (P(0 losses) 0.43-0.75): a "no loss yet" artefact worth $0.3-1.6/day. One bar per ws over
tl ≤ 12: **era A −$0.64/day (3 vs 3.0 implied), era B +$2.50/day (1 vs 2.7)** — sign does not replicate.

### 3.4 Reference wallet (W)

| window | bars | net (fee added) | stake | ROI |
|---|---|---|---|---|
| 09-17→26 | 1,214 | +$90.23 | $26,594 | +0.34% |
| whipsaw 09-19→25 | 862 | +$46.41 | $19,478 | +0.24% |
| last 72 h | 368 | −$22.57 gross | $6,380 | −0.35% |

Whipsaw week overlap: 150 bars both traded — **ours −$80.69, his −$90.72**; ours-only −$13.43; his-only
+$137.13. His-only 09-17→25: 934 bars, +$189.53 (+0.89%), day-t 3.65, 8/9 days, ex-top-5 +$164.11; ≥0.98
band 876 bars, 3 losses vs 9.7 implied. By coin: eth +$67.89, hype +$50.47, xrp +$33.24 (**$151.60 on the
three coins our fleet was not trading**), btc +$25.47, sol +$19.28, doge +$13.61, bnb −$20.44.
At our stake cap ($400/day) his his-only ROI is worth ~$3.5/day with eth/xrp/hype included, ~$1.6/day
without — below the bar, and the part that is ours to take is simply "have all 7 coins actually trading",
which is the ratchet fix (commit 61c3fb4), not a new lane.

## 4. Discipline notes

* Configs this round: 12 (ledger) + 84 (calibration) + 8 (late grind) + 1 (frontier cell) ≈ 105 ⇒
  E[max|t|] ≈ 3.05. Nothing clears it on a non-zero-loss cell.
* Removal-only ledger configs are lower bounds for "fire later" lanes; scaling configs (C5) are upper
  bounds on the extra-size fill. Both stated, neither modelled.
* The OOS window for most lanes is the 09-19→25 whipsaw week (−$76.5). Rules that fire less read
  positive OOS for that reason alone; none of them reach OOS t 1.
* No new bug entries. One tooling note: `tools/whalepnl.py` defaults its per-bar dump to `/tmp/whale_bars.json`
  and does not charge the taker fee; pass the 3rd argument and add `stake·0.07·(1−p)` (done here).

## 5. Files

Scratchpad `audit/` (session 93fe187e): `PREREG-ledger.txt`, `led.py`/`led.out` (§3.1), `cal.py`,
`calan.py`/`calan.out`, `cal_{A,B}.parquet` (§3.2), `late.py`, `latean.py`/`latean.out`, `late_{A,B}.parquet`
(§3.3), `whale240.json`, `whale72.out` (§3.4). Ledger: scratchpad `ledger/fills.parquet` (built today by
the band-cap lane from pod event logs pulled before this audit).
