# Band cap, regime sizing, halts, and the combined config (2026-09-26)

Analysis only. Nothing was deployed or restarted and no pod or helm value was changed.
Data: the live `PF_TE_WHALE_ORDER` fill ledger, fee charged, no fill model. 2,869 fills over 32
UTC days (08-26 to 09-26; 09-26 is a partial day). Base: **+$173.15, $5.41/day, day-t 0.85, day
sd $35.96, stake $1,428/day**. EVAL `vol` was joined per (coin, bar). Only 0.45% of fills have no
vol. Scripts are in the session scratchpad (`ledger/an_band.py`, `an_ruin.py`, `an_mix.py`) with
outputs in `an_band.out` and `an_ruin.out`.

## 0. Mechanics check (this changes how Q1 is implemented)

* `whale_loop` gates on **`PM_TE_WHALE_CAP`**, not on `pmTeMaxAsk`. No overlay sets
  `pmTeWhaleCap`, so all 7 coins run the default of 0.99. Setting `pmTeMaxAsk: 0.98` on btc, bnb
  and eth does **not** keep those coins out of 0.99 asks, and the ledger confirms it: btc has 175
  fills at 0.99 and bnb has 234.
* The price is `px = min(ask + 0.01, WHALE_CAP)`. So `pmTeWhaleCap: "0.98"` does two things. It
  skips asks seen at 0.99. It **also removes the +1c buffer on asks seen at 0.98.** Of the 1,130
  fills seen at 0.98, **453 landed above the displayed ask** (avg px up to 0.99), for **+$48.64
  with 3 losses**. With a 0.98 limit, those orders fill only partially or not at all.
* `pmTeWhaleCap: "0.985"` is **not** safe. When the token's tick is 0.01, a price of 0.985 fails
  client validation, so every fire at a seen 0.98 would error out. Only 35% of fills seen at 0.98
  printed at sub-cent prices.
* The clean version needs a small code change: a separate max-seen-ask env (for example
  `PM_TE_WHALE_MAX_SEEN`) checked in the loop, with the price cap left at 0.99. Below, C1 is that
  version and C2 is the worst case of the helm-only version.

## 1. Band cap: score from removing fills only

| cfg | Δ total | Δ $/day | day-t | half 1 (t) | half 2 (t) | ex-top fill | LOO-coin range | coins + | day sd | stake cut/day |
|---|---|---|---|---|---|---|---|---|---|---|
| **C1 skip seen 0.99** | **−4.02** | −0.13 | −0.04 | −60.9 (−0.76) | +56.9 (+0.83) | +70.8 (top = bnb 09-06 +$74.82 sweep) | [−70.9, +70.8] | 3/7 | 35.96 → **29.09** | **−$611** |
| C2 C1 + over-ask 0.98 fills lost (helm-only worst case) | −52.66 | −1.65 | −0.46 | −93.4 | +40.8 | +22.2 | [−106, +24] | 3/7 | 27.66 | −$884 |
| C3 skip seen ≥0.98 | −118.60 | −3.71 | −0.80 | −152.3 | +33.7 | −43.8 | [−187, −20] | 2/7 | 29.30 | −$1,221 |
| C4 skip 0.99 on ladder clips only | −41.98 | −1.31 | −0.51 | −33.1 | −8.9 | +32.8 | [−77, +35] | 2/7 | 30.15 | −$82 |
| C5 skip 0.99 on opening clip only | +37.96 | +1.19 | +0.49 | −27.8 | +65.8 | +12.9 | [−11, +79] | 5/7 | 35.79 | −$529 |

Fills seen at 0.99 break into two groups:

* **Non-sweeps:** −$32.67, 15 losses out of 1,174 (1.28%). The fee-inclusive breakeven is 0.93%.
  **P(≥15 losses | breakeven) = 0.139.** The excess loss rate is not significant.
* **Sweeps:** +$36.69 from 46 fills with 4 losses. Two sol dumps at avg 0.21 and 0.28 lost −$25.08
  and −$24.96, and bnb at 0.96 lost −$23.83. One bnb fill at 0.238 won **+$74.82**. The big wins
  and the big losses in this bucket are the same event: a sweep. The dollar-sized FAK sent at 0.99
  is the order that both catches the windfall and buys the informed dump.

Split-half replication fails. C1's sign flips between halves, so neither half predicts the other.
C5 is the only positive row, and it was picked after looking at the results, so it is not
proposed. **As a PnL change, C1 is noise.** As a variance change it is large: day sd falls 19% on
the full fleet, and on the current 4-coin book it falls from 30.6 to 18.3 (§4). The 0.99 band holds
43% of stake at a measured EV of about zero. That is the "moving budget out of a zero-EV use" case,
not new risk. **Grade: defensible risk reduction.** Last-7-day hindsight: C1 would have saved
+$54.18 this week (5 of the week's 25 losses were at 0.99). The full-month number is −$4. The week
is not the evidence.

## 2. Regime-conditional sizing (halve the clip when flagged; PnL assumed to scale linearly)

The vol threshold is a per-coin quantile of **earlier days only**, so there is no look-ahead.

| cfg | Δ total | day-t | half 1 / half 2 | LOO range | flagged |
|---|---|---|---|---|---|
| V50 vol ≥ prior p50 | −57.99 | −0.98 | −60.1 / +2.2 | [−111, +1] | 39% |
| V75 | −36.14 | −0.77 | −48.3 / +12.2 | [−62, −8] | 19% |
| V90 | −10.27 | −0.35 | −19.6 / +9.3 | [−25, +4] | 9% |
| Y1 coin had ≥1 loss yesterday | −11.49 | −0.15 | −22.0 / +10.6 | [−49, +40] | 36% |
| Y2 coin had ≥2 losses yesterday | +24.63 | +0.61 | +25.1 / −0.4 | [−11, +54] | 18% |
| F4 fleet had ≥4 losses yesterday | −3.25 | −0.10 | −6.8 / +3.5 | [−30, +24] | 43% |
| F6 fleet had ≥6 losses yesterday | −46.03 | **−2.45** | −42.3 / −3.7 | [−65, −21] | 24% |

Why vol sizing fails: across vol terciles the loss rate rises 2.5% → 3.5% → 4.5%, but ROI goes
+0.61% → +0.09% → **+0.40%**. High-vol bars are also where the cheap entries and windfall sweeps
happen, so shrinking size in high vol shrinks the winners along with the losers. Every
vol-conditioned row is negative. F6 is significantly **harmful**: bad fleet days are followed by
recoveries. **Grade: refuted (vol) / noise (loss-count). Do not implement.**

## 3. Daily-loss halts on sol and xrp

The simulation uses the real 1-hour cooldown with re-arming episodes, and it realises PnL at
settlement (bar + 300 s).

| cfg | Δ total | day-t | episodes | fills blocked | Δ from 09-10 on |
|---|---|---|---|---|---|
| $30 on sol+xrp | −26.32 | −1.22 | 6 (xrp 08-26/30/31, 09-01; sol 09-13, 09-24) | 13 | −$0.8 |
| $15 on sol+xrp | −32.84 | −1.49 | 12 | 23 | −$1.8 |
| $30 until midnight (legacy) | −51.13 | −1.63 | 6 | 60 | −$1.8 |

The halts block the recovery fills. Beyond this week they change almost nothing: 2 episodes in 17
days. xrp has not traded since 09-09. The effect on day sd is +0.6, meaning slightly worse. **Grade:
noise, and slightly negative.** The only argument for a halt is mechanism: it caps the loss on a
**bug day**, like the inflight ratchet. That makes it ops insurance, not a PnL rule. xrp's 999 was
the user's own call on 09-01.

## 4. Ruin (day-block bootstrap, B = 20k, eq₀ = **$405**, ruin below $50, zero-edge re-centred)

Scenarios with all 7 coins use 08-26 to 09-09, the only days on which every coin traded.
Scenarios labelled 32d use the full ledger.

| scenario | stake/day | day sd | ruin 60d | **ruin 144d** | median maxDD 144d | p05 DD |
|---|---|---|---|---|---|---|
| A repair all 7 @ 26sh | 2,059 | 45.0 | 25.2% | **46.3%** | −539 | −1,103 |
| A99 same, skip 0.99 | 1,204 | 38.2 | 18.9% | 39.6% | −466 | −950 |
| B all 7 @ 13sh | 1,114 | 26.0 | 5.9% | 21.7% | −314 | −639 |
| **B99 all 7 @ 13sh, skip 0.99** | 659 | 21.0 | 2.0% | **13.3%** | −255 | −523 |
| cur4 @26 + eth/xrp/hype @13, skip | 847 | 28.0 | 7.7% | 25.6% | −338 | −700 |
| C32 current book (bnb/btc/doge/sol @26) | 896 | 30.6 | 9.8% | **29.7%** | −371 | −753 |
| **C32-99 current book, skip 0.99** | 483 | 18.3 | 0.9% | **9.0%** | −228 | −462 |
| D32 current book @13 | 513 | 17.5 | 0.5% | 7.2% | −213 | −430 |

On $405, today's book already sits at **~30% zero-edge ruin over 144 days**. The 09-21 figure was
15.4% on $462; the equity drop since then accounts for the difference. Skipping 0.99 roughly
matches halving the clip on ruin (9.0% vs 7.2%). Its advantage is that it removes the zero-EV band
rather than scaling down the whole book.

## 5. Multiple testing

15 configs were tried (5 band, 7 sizing, 3 halt). Under the independence approximation, the
maximum |t| across 15 null configs has E = 2.05 and p95 = 2.93. The best |t| was 2.45, which was F6
and pointed the wrong way. **Nothing survives deflation.** Every recommendation below rests on
mechanism and ruin, not on PnL.

## 6. Recommendation (as a diff; the user decides; not deployed)

```yaml
# all 7 overlays (chart/bots/<coin>_vacmaker.yaml)
+ pmTeWhaleCap: "0.98"          # helm-only; costs the +1c buffer at seen 0.98 (worst case C2)
                                # preferred: code knob PM_TE_WHALE_MAX_SEEN=0.98, px cap stays 0.99
# sol_vacmaker.yaml, xrp_vacmaker.yaml
- liveMaxDailyLossUsd: "999"
+ liveMaxDailyLossUsd: "30"     # bug-day insurance only (xrp 999 was the user's 09-01 call)
# IF AND ONLY IF the inflight ratchet is repaired (code), same release, all coins except doge:
- pmTeLiveSize: "26"   liveMaxOrderUsd: "24"   pmTeWhaleLadderUsd: "48"   pmTeDislocLadderUsd: "24"   pmTeLiveInflightUsd: "60"
+ pmTeLiveSize: "13"   liveMaxOrderUsd: "12"   pmTeWhaleLadderUsd: "24"   pmTeDislocLadderUsd: "12"   pmTeLiveInflightUsd: "30"
# doge unchanged (5sh floor). No vol or loss-count sizing.
```

* Without the ratchet repair: 4 coins at 26 shares with 0.99 skipped. **9% ruin over 144d**,
  median DD −$228.
* With the repair: 7 coins at 13 shares with 0.99 skipped. **13%**, the same ruin class, with
  7 coins generating day-clusters. Repairing at 26 shares is 40-46% ruin, so no.

**Judging metric:** stake/day, day sd, and max DD over 20 days. Not PnL. **Revert:** delete
`pmTeWhaleCap`, and restore the prior `pmTeLiveSize`/USD keys and 999. Apply at a UTC-00:00
rollover, not as a fleet restart in the middle of a day.

**Reverse the 0.99 skip if:** the non-sweep loss rate at a seen 0.99 is at or below 0.9% over at
least 1,500 more fills (it is 1.28% now), or equity rises above ~$1,000, where the ruin argument
fades.
