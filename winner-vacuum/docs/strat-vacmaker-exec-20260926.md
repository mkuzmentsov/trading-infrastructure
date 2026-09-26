# vacmaker execution and plumbing audit (2026-09-26)

Analysis only. Nothing deployed, restarted, or committed. The patches listed in §6 are uncommitted in the working tree.
Data: full pod event logs for all 7 vacmaker pods (`/app/logs/logs-training-events.jsonl*`, pulled read-only at
~15:10 UTC 09-26). There are **5,580 `PF_TE_WHALE_ORDER` rows: 2,893 fills and 2,687 misses**. Outcomes come from
`PF_TE_LIVE_SETTLE`, with `PF_TE_VERIFY` true_move as the fallback. `PF_TE_EVAL` supplies `pm_msg_age`. The mrec tape
(`every-tick-single/data/pq-pm/5m/{snap,ev_change,trade}`) covers 09-12 to 09-20 only. No fill model is used anywhere.
Scripts are in scratchpad `exec/` (`build.py`, `tapecmp.py`, `evalcmp.py`).

## Verdict

1. **The FAK-miss bursts were feed failures, not a price-buffer problem, and they were worth almost nothing.**
   63% of all misses (1,706 of 2,687) fall in 33 feed-incident hours. 25 of those hours were **venue-wide**: every
   coin's `pm_msg_age` shows a PONG sawtooth, and the independent mrec recorder shows the same. On 09-19 from 17:00 to
   20:00 UTC the recorder's event age had a median of 8 to 14 s, and venue trades fell 20 to 60 times (doge 378/h went
   to 6/h). 8 of the hours were **bot-side dead subscriptions** on one coin while the recorder was healthy: btc 09-17
   18-19h, btc 09-20 21-23h, xrp 09-26 12-13h. In those hours the bot's ask equalled the tape's ask from **240 to 270 s
   earlier**, which is the bar-open snapshot, and at the same moment the tape had no real ask (1.00). Fills made during
   incidents: 35 fills, +$11, 0 losses. **Upper bound on forgone wins: about $0.2/day from bot-side episodes and
   $0.75/day including venue incidents, which are not fixable.** The "forgone $110 on 09-20" is fictitious: it prices
   phantom 0.58 asks.
2. **Buffer: the second cent is the only execution lever with supporting evidence (grade C, $0 to +1.5/day).** Among
   fills at seen ≤0.97, the group that landed **+1c above the seen ask** made **+$68.6 on 117 fills, day-t 1.50**. It
   had 8 losses against 11.1 market-implied, was positive in both halves, and was positive in 7 of 7 leave-one-coin-out
   runs. Fills AT the seen ask made −$21.0 (29 losses vs 27.4 implied). When the book moves toward us during the round
   trip, the market is confirming our side. Real (non-frozen) misses at seen ≤0.97 number 179 (5.6/day) and won
   **91.6% at a mean seen of 0.82**. The fraction a +2c limit would convert cannot be measured offline, because only 3
   such misses fall inside the tape window. It ships as a bar-parity A/B.
3. **tl slice: nothing.** 12 band × tl cells. The only |t| above 2 is 0.98 × tl 10-15 (t 5.2), a zero-loss bucket
   where t is mechanically inflated. The 0.90-0.97 × tl 15-21 cell (−$96) sits entirely in H1 and has been blocked
   since 08-30 by FIRST_SKIP. E[max|t|] over 12 null cells ≈ 1.6.
4. **Coins:** loss-vs-market heterogeneity is real (χ² 18.2, 6 df, **p = 0.006**). bnb is z −2.3 (5 losses vs 12.1
   implied) and btc is −1.9. doge is +1.65 and xrp is +2.1. Only **doge replicates**, above market in all three thirds
   (9/7.1, 7/5.4, 14/10.4). The $5-clip doge era (09-04+) made −$34.1 over 23 days (t −1.64, 11 of 23 days positive).
   xrp's excess is all 08-26..09-05. **Option: doge off, about +$1.5/day, grade C- (not significant after 7-coin
   deflation).** There have not yet been enough eth, xrp or hype fills since the 14:21 fix to judge them (1 xrp fill,
   +$0.11).
5. **Other leaks.**
   * `fills.parquet` omits **21 fills** on bars with no `PF_TE_LIVE_SETTLE` (13 `SETTLE_ABANDONED` plus restarts).
     These were the ratchet feedstock. With VERIFY outcomes, fleet net is **+$152.7, not +$173.2**. Two of those fills
     were losses: doge 09-09 −$4.96 and hype 09-09 −$21.71.
   * There are zero `PF_TE_LIVE_ERR` events. Presign and prewarm are clean. The snipe has been dead since 08-30.
     "Could not create api key" at boot is harmless: the client derives the key.
   * **All 2,687 misses have order=None, and the reject reason exists only in stdout.** Frozen and incident misses
     return in 70-90 ms. Real race misses take ~350 ms, and fills ~430 ms.

## 6. Patches (uncommitted, not deployed; all default-off)

| file | change | env to enable |
|---|---|---|
| `src/core/pm_ws.py` (shared with every-tick-single) | dead-subscription watchdog. If neither current token has had a book event for N s inside [start+10, end−1], break and reconnect, at most once per 30 s. Adds a `stale_reconnects` counter | `PM_WS_STALE_RECONNECT_S=8` |
| `src/engine/clob.py` | `LAST_POST_ERR` holds the swallowed exception text | — |
| `src/twapedge.py` | `WHALE_ORDER` gains `buf`, `book_age`, `err`. HB gains `ws_stale_rc`. The second buffer cent applies at seen ≤ `WHALE_BUF2_MAX_SEEN`, on even bars only when AB=1 | `pmTeWhaleBuf2: "0.02"` (+ `…MaxSeen 0.96`, `…AB 1`) |

The 8 s watchdog threshold was chosen from recorder book age at tl 3-30 in healthy hours. Book age exceeds 5 s in
≤1.5% of seconds on btc, 0.7% on hype, and ~0 elsewhere. A false positive costs a ~1.5 s feed gap and does not block
any order.

**Buffer A/B decision rule (pre-registered):** keep it if the fill rate at seen ≤0.96 on even bars beats odd bars by
≥5 pp over ≥14 days, **and** converted fills (`avg_px > seen+0.015`) show losses ≤ market-implied after ≥100 of them.
Otherwise revert to 0.
