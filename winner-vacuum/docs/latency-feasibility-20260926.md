# Can we get fast enough for the mid-bar latency-taker lane? — 2026-09-26

**Read-only.** No orders, no restarts, no new servers. Every probe ran inside the existing pod
`btc-mrec-every-tick-single` (Helsinki, worker2) and on the Kyiv laptop. The only request that
touched the order endpoint was an **unauthenticated** `POST /order`, which the API rejects with 401,
so no order can exist. Scripts and raw captures are in the session scratchpad `lat/`:
`feedcap.py`, `an_feed.py`, `an_lead.py`, `netprobe.py`, `postprobe.py`, `clk.py`, `signbench.py`
and `an_match.py`.
Context: [wallets-5m-20260926](wallets-5m-20260926.md) §3 (the edge-vs-delay ladder).

## 0. Answer

* **Verdict: MARGINAL at best. Infra relocation is not worth buying now.**
  1. **The first 60-70% of the gap is software, not geography, and it costs $0.** The live
     vacmaker waits on a 0.4 s scan loop (~200 ms on average), signs on the fire path and is not
     event-driven on Binance ticks.
  2. **Relocation (Tokyo signal or an executor next to the CLOB) saves only ~50-60 ms more.**
     Tokyo→Europe is ~105-120 ms one-way whichever box does it, and Helsinki already gets Binance
     in ~132 ms at the floor.
  3. **~355 ms of our 390 ms send→match (btc p50) belongs to the venue:** the 150 ms taker delay
     plus **~205 ms of venue-side time before the match**, quantized in ~110 ms steps.
     Nobody's infra removes it.
* Mapped onto the sim's clock, where L is measured from **Helsinki receipt** of the Binance tick
  to the displayed PM ask:

| config | Binance event → order at venue gate (pre-delay) | effective sim L (p50 venue time) | btc θ1 edge at displayed ask | at *persisting* ask (what a non-leader gets) |
|---|---|---|---|---|
| live today | ~380 ms | **~0.62 s** | ~+0.5 c | ~−0.4 c |
| (a) Helsinki, software-optimized | **~176 ms** | **~0.41 s** | ~+1.5 c | **~+0.5 c** |
| (b)/(c) Tokyo signal or Ireland executor | ~115-130 ms | **~0.35 s** | ~+1.9 c | **~+0.8 c** |

  The persisting-ask column interpolates wallets doc §3 (+1.01 c at 0.3 s, t 1.2; −0.35 c at 0.6 s).
  That is the fill a slower taker actually gets. **Every row sits below the new-lane bar**
  (t ≥ 3.2, 20 day-clusters). Incumbents are 4-7 wallets that co-fire within ±1 s 20-48% of the
  time. They take the vanishing asks first, and nothing here says we would out-race them.
* **Cheapest configuration that could work: (a), $0/month.** Make `whale_fire` event-driven on the
  Binance WS tick, pre-sign a FAK ladder per bar, add coincurve and keep the HTTP/2 session warm.
  That lets a small live A/B read persisting-ask fills directly from the order ledger.
  **Only if (a) shows ≥ +1 c/sh at t ≥ 3** would (c) be worth the extra ~+0.3 c/sh. (c) is an
  Ireland executor on AWS eu-west-1, ~$15-40/month (c7g.medium ≈ $30/mo on-demand, Lightsail
  ≈ $5-12), plus a probe that `POST /order` returns 401 not 403 from an Irish IP. **Not started —
  that is the user's decision.**

## 1. Clock sync (a precondition for every one-way number)

| host | method | offset (true − local) |
|---|---|---|
| Helsinki pod | SNTP on a *reused* UDP socket (cloudflare / google / hetzner) | **−0.15 … −0.23 ms** (delay 1.3 ms) |
| Helsinki pod | Cloudflare `/cdn-cgi/trace` second-boundary, warm TLS | −0.4 … +0.9 ms (±3 ms window) |
| Kyiv laptop | SNTP cloudflare | +29 → +18 ms **drifting over the 15-min run**; used +23.3 ±6 ms |

⚠️ **Trap (candidate bug):** SNTP on a *fresh* UDP socket from the pod reads **+50 ms**, with a
100 ms delay that falls entirely on the outbound leg. That is new-flow conntrack/NAT cost in k3s,
not clock error. **Reuse the socket, or use the CF second-boundary method.** An HTTP-midpoint
against Binance is useless here (±130 ms).

## 2. Binance feed latency (event time `E`/`T` → local receipt, NTP-corrected)

15-min concurrent capture on 2026-09-26 ~17:28-17:43 UTC (a quiet Saturday). Spot + futures come
from `stream`/`fstream.binance.com`, directly from Tokyo: TCP RTT from Helsinki is **264 ms**, the
same as AWS ap-northeast-1.

| stream | Helsinki p05 / p50 / p90 / p99 (ms) | Kyiv p50 / p90 |
|---|---|---|
| spot aggTrade | 132.0 / **133.2** / 168 / 261 | 131 / 276 |
| spot trade | 132.0 / 137.3 / 226 / 298 | 134 / 399 |
| futures bookTicker (has T) | 130.2 / **132.0** / 215 / 308 | 133 / 293 |
| futures trade | 130.6 / 140.1 / 258 / 306 | 133 / 201 |
| **history** (pod tape 09-13→09-22, 2.3M btc aggTrades) | 128 / **142.5** / 232 / 1,368 | — |
| **history, at trigger ticks** (\|2 s move\| ≥ 1 bps) | 130 / **147** / **323** / 5,560 | — |

* The floor of **~130 ms is propagation**, half of the 264 ms RTT. Kyiv is the same at p50 and
  worse in the tail. **The tail fattens exactly on the move ticks the strategy fires on**
  (p90 323 ms vs 232 overall): long-haul TCP bursts.
* Spot `bookTicker` has no timestamp. In the event study it crossed the 1 bps trigger **~15 ms
  before aggTrade on 5/5 events**, so it is a free ~15 ms.
* **Futures vs spot:** no lead in exchange time (CCF peak 0 ms, 10 ms grid). Locally, futures
  bookTicker lags spot aggTrade by ~20 ms. **No lever there** on this sample (only 5 triggers in
  15 min, so it is weak; recheck on a volatile day).

## 3. Does any EU-reachable venue lead Binance for BTC? — No

One-way from Helsinki: Kraken **28 ms**, Bitstamp **32**, Coinbase **62**, Bybit **~103**,
OKX **~138**, Binance **~133**. Cross-correlation of 250 ms returns on a 10 ms grid
(lag > 0 means the venue leads Binance spot):

| venue | exchange-time peak lag | Helsinki-receipt peak lag |
|---|---|---|
| Coinbase | −60 ms | 0 |
| Kraken | −200 | −100 |
| Bitstamp | −220 | −60 |
| Bybit spot / linear | −40 / −40 | +20 / **+40** |
| OKX spot / swap | 0 / 0 | 0 / +20 |

**Price discovery happens on Binance.** Every other venue lags it in event time. The only
local-receipt "lead" is **Bybit linear (+20-40 ms, corr 0.57)**. That is not information: Bybit's
wire to Helsinki is ~30 ms shorter than Binance's. It is a cheap, noisy proxy worth one A/B check
on a volatile day. It changes nothing in the verdict.

## 4. Polymarket order path

**Where the CLOB lives.** `clob.polymarket.com` sits behind Cloudflare, with an anycast edge
1.5-2 ms from the pod (colo HEL). Warm keep-alive RTTs from the pod:
* GET `/time`: p50 56 ms
* unauthenticated POST `/order` (401): **p50 59.8 ms, p10 57, min 54.5**, tight; HTTP/2 on one
  connection; no bimodality

Triangulating the minimum RTT (HEL 46-50, NBG 31 [from memory notes], Kyiv 62-65) against AWS
region RTTs from the same hosts (HEL: eu-west-1 40, eu-west-2 31, eu-central-1 28) **fits
eu-west-1 (Dublin) best**. London is possible only if Cloudflare backhaul adds ~10 ms. **Frankfurt
is ruled out** (NBG would read ~10 ms). ⚠️ This is inference, not a traceroute: Cloudflare hides
the origin. UK, DE, US, FR, NL, BE, PL and SG are known geo-blocked for trading. Ireland and Japan
are **unverified**.

**Breakdown of our 365-390 ms (btc).** Source: 389 live fills (51 btc) matched to venue trade
prints `ts` on the 09-12→09-20 tape (size match ≤ 3%). Measured venue `ts` − send start:
**btc p05 291 / p50 390 / p90 505 ms, min 242**. Match→response ≈ 0 ms (p50 −1), so the `ms`
field **is** send→match.

| component | ms | owned? | source |
|---|---|---|---|
| decision wait (0.4 s `whale_loop` scan) | 0-400, mean ~200 | **ours** (not in `ms`) | code `PM_TE_WHALE_SCAN_S=0.4` |
| EIP-712 sign (`create_order`, caches warm) | **6.8** p50 in pod (NativeECCBackend); 0.23 with coincurve | ours | `signbench.py` (throwaway key, nothing posted) |
| HTTP POST one-way to the API | ~28 (½ of 57-60 RTT) | ~ours (location) | `postprobe.py` |
| taker delay | **150** (since 09-04; 50 before) | venue, everyone | venue-check-20260926 |
| residual before match | **~60 (p05) / ~205 (p50) / ~320 (p90)** | venue | derived |

The residual is **quantized**: send→match modes sit at ~240, ~365 and ~475 ms, ~110 ms apart.
The match `ts` mod 100 ms is uniform, so this is not a wall-clock batch. The POST RTT has no such
modes, so it is not the network. It looks like venue-side processing of the delayed-order queue
in ~110 ms passes. **Cause unknown. Assume everyone pays it.** If it is a FIFO queue, arriving
earlier still matters.

History of the same field: before 09-04, FAK no-match rejects came back in **p05 64 / p50 84 ms**.
That was sign + RTT, rejected before any queue. Since 09-04 even no-matches take ≥ 216 ms.

**PM market-WS delivery to the pod** (event `timestamp` → receipt, live capture):
price_change p50 **24 ms**, p90 144. The historical mrec tape `t − ts` reads p50 57 ms (it
includes recorder processing).

## 5. Best achievable signal → order at the venue gate

This excludes the 150 ms delay and the venue residual, as the task asked.
M = measured here, A = assumed from public tables.

| config | Binance → signal host | decide + sign | host → CLOB | **total** | notes |
|---|---|---|---|---|---|
| live today | 142-147 (M) | ~200 wait + 7 (M) | 28 (M) | **~380** | |
| **(a) Helsinki optimized**: event-driven on the WS tick, bookTicker trigger, presigned FAK ladder, coincurve, warm HTTP/2 | ~132 (M, −15 via bookTicker) | ~1 | 28 (M) | **~160-176** | $0; p90 ≈ 350 because of the feed tail |
| (b) Tokyo signal box → relay → executor next to the CLOB | 2-5 (A, same AZ) | ~1 | Tokyo→Dublin ~105-115 one-way (A, AWS backbone RTT ~210-230) + 1-2 | **~110-125** | two VMs; the relay is on the same great circle as a direct WS |
| (b′) Tokyo box posts directly | 2-5 (A) | ~1 | Tokyo CF edge → origin ~105-115 (A) | **~110-120** | JP geo-block unverified |
| (c) executor in Ireland, direct Binance WS | ~110-125 (A: Tokyo→IE public internet) | ~1 | 1-3 (A) | **~115-130** | one VM, ~$15-40/mo |

Every relocation option converges on **~115 ms**, because physics puts Tokyo ~105-120 ms from any
EU CLOB. **Relocating beats (a) by only ~50-60 ms.** Going from live to (a) is worth ~200 ms.

## 6. Mapping to the edge curve, and competition

The sim's L starts at **Helsinki receipt** of the Binance tick (spot aggTrade in the mrec pod) and
reads the PM ask as displayed in Helsinki. The venue state that our order actually meets therefore
maps to:

`L_eff = (venue-gate arrival − Helsinki receipt) + 150 + venue residual + PM display lag (~25)`

| config | arrival − Helsinki receipt | L_eff at p50 residual (205) | L_eff at p05 residual (60) |
|---|---|---|---|
| live | +235 | **0.62 s** | 0.47 s |
| (a) | +29 | **0.41 s** | 0.26 s |
| (b)/(c) | −20 … −35 | **0.35 s** | 0.20 s |

On btc θ1 (wallets §3, linear interpolation):
* **Displayed ask:** L0.3 +2.13 → L0.6 +0.50, i.e. **~−5.4 c/sh per second**, or ≈ **−0.5 c per
  100 ms**.
* **Persisting ask:** **+1.01 → −0.35**, i.e. −0.45 c per 100 ms.

Gains:
* **Live → (a): ≈ +1 c/sh.**
* **(a) → (c): ≈ +0.3 c/sh.**

The 50-60 ms the infra buys is small next to the venue's own ~205 ms p50 residual and its
~110 ms quantization steps. Those steps are larger than the entire relocation gain.

**Competition.** Incumbents fill ~0.2 s *ahead* of the PM move in our clock, and Binance keeps
moving their way after their fill in our clock. So they already have a Tokyo-grade signal. Best
case, we arrive level with them in the same venue queue, and 4-7 of them split the vanishing asks
(20-48% co-fire within ±1 s). The ceiling is what they earn, ~1.4 c/sh, split. Our realistic
share is the persisting-ask column: **+0.5 c (a) to +0.8 c (c), t ≈ 1**.

In dollars, as a ceiling that ignores depth and crowding: ~970 btc triggers/day × ~8 sh ×
0.5-0.8 c ≈ **$40-60/day**. The unvalidated increment from infra is ≈ $20/day.

## 7. What would change the verdict

1. **A live (a)-config pilot.** A btc-only event-driven FAK taker, $4-5 clips. If the
   PF_TE_WHALE_ORDER-style ledger shows ≥ +1 c/sh at t ≥ 3 over ≥ 20 day-clusters, then price (c).
2. **The venue residual.** If the ~110 ms steps turn out to be ours (per-account, or per-connection
   ordering), they become the biggest lever on the table, larger than any relocation. The cheap
   falsifier is to rerun `an_match.py` on the post-09-20 tape once it is pulled.
3. **Geo-status probes** (`POST /order` 401 vs 403) from an Irish and a Japanese IP. Each costs
   cents, but each needs a throwaway VM, so it is the user's call.

## Caveats

* The 15-min live capture fell on a quiet Saturday, with only 5 btc triggers. The lead-lag event
  study is therefore anecdotal. The Binance latency history (2.3M ticks) is robust.
* The Kyiv clock drifted 11 ms during the run, so Kyiv numbers are ±6 ms.
* Tokyo↔EU one-way figures are assumed from public RTT tables plus our measured Helsinki↔Tokyo
  264 ms RTT. They are not measured from a Tokyo or Irish host.
* The CLOB origin location is RTT inference.
* The edge column inherits every limitation of the wallets §3 sim: displayed-ask fills, no depth,
  and a fixed row set.
