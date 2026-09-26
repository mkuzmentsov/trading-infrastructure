# Venue check — PM 5m crypto up/down, 2026-09-26 (polymarket-expert, read-only)

Baseline: [venue-mechanics-20260908](venue-mechanics-20260908.md), [strat-venue-fees-20260915](strat-venue-fees-20260915.md).
Everything below was re-read live on 2026-09-26 ~14:40 UTC (gamma, clob, data-api v2, docs `.md` + changelog). No orders.

## Verdict
**Nothing harvestable. $0/day of new structural income.** Two real venue changes since 09-04, both
negative or neutral for us, plus one operational deadline that can break the fleet.

## What changed
| date | change | effect on us |
|---|---|---|
| **09-04 14:00 UTC** | crypto **taker delay 50 → 150 ms** (changelog "Data API v2 release" entry) | our FAK now sits 150 ms uncancellable. At the 09-21 slope (btc −3.49 pp fill / 100 ms; sol 2.30, bnb 2.25, doge 1.44) that is **≈ −3.5 pp btc fill rate**, ≈ −1.5…−2.3 pp on the alts. Not in any repo doc before today. |
| **09-15** | **PolyBolt WS** `wss://ws-live-v2.polymarket.com/ws`, channel `price.crypto.twap` (window 60 only, CLOB creds required, 2-min snapshot on subscribe) | ⚠️ **RTDS price topics are "legacy", removal planned one month after SDK 0.11.0** (≈ mid-Oct). The fleet reads `crypto_prices_chainlink` + `crypto_prices_twap_sixty` from RTDS (`every-tick-single/.../core/rtds.py`, `multi_recorder.py`). **Migrate before removal or the recon/recorders go blind.** No edge: the latency ceiling is closed ($0.67/day perfect oracle). |
| ~09-20 | resolution (`closedTime`/`/v2/resolutions resolved_at`) p50 **T+70 s → T+54 s** (p10 53, max ~87–94 s, 7 sample days) | capital recycles ~15 s sooner; worthless at $400. (The old "post_secs ≈ 305 s" was a recorder artefact.) |
| 09-04 | Data API v2 (`/v2/resolutions`, `/v2/user-pnl`, `/v2/prices-history`) | tooling only |

## Unchanged (53 live bars, 8 coins × {−1…+2, +12, +280} bars)
* `feeSchedule {rate 0.07, exponent 1, takerOnly true, rebateRate 0.2}` 53/53; `feeType crypto_fees_v2`; docs table identical.
* Taker tiers identical ($2k/20k/200k/1M/4M/10M wV; 3/8/18/32/44/50%). Docs now show `wV = … × Bonuses` ("multipliers PM may run"); none observed. Fleet wallet still **Bronze** (profile API); 30d v2 volume $94.3k USDC / 10,077 trades.
* `clobRewards null` 53/53; rewards scan: native 16,380 mkts $136.5k/day, sponsored 43 mkts $3.1k/day, **overlap with 5m = 0**. `rewardsMinSize 50 / maxSpread 4.5` still configured (armed, unfunded). Aug TWAP program page: "has ended".
* `holdingRewardsEnabled false` 53/53 (true only on long-dated politics); still undocumented beyond a type field.
* Coins: btc eth sol xrp doge bnb hype zec (no new); listed 23.25–23.75 h ahead; `clearBookOnStart false`; `rfqEnabled false`, `comboStatus disabled`; tick 0.01 → 0.001 near close; orderMinSize 5.
* Order types GTC/GTD(+60 s guard, ≥3 min)/FOK/FAK, postOnly, batch 15, `DELETE /orders` ≤1000, heartbeats 10 s, 2-min post-only after engine restarts. Nothing new.
* Settlement: `cryptoMarketConfig twapLookbackSeconds 60`, source `…-usd-twap-60s-streams`, all 8 coins.

## Closed lanes — reopened?
* **Maker / rebate farm**: the 150 ms delay is a speed bump that hands makers a last-look. The 09-07 info half-life (~150 ms) was measured on 09-01…09-06 tape, mostly the 50 ms era. **Not reopened**: even the clairvoyant cancel there netted −0.208 c/sh. Cheap falsifier if anyone wants it: split that markout by `ts < / ≥ 2026-09-04 14:00`.
* Rewards, holding rewards, neg-risk, pair/mint arb, post-close sniping, tier farming: **no change, stay closed.**
