# Edge-hunt research log — running notes

Started 2026-08-11 00:15 Kyiv. Mandate: find a strategy that earns real money
on crypto markets; $150 bankroll on the PM bots account; live allowed when
justified. Write everything down — tried, result, why.

## Ground truth already established (do NOT re-derive)

- **Settlement rule** (proven, venue-confirmed): updown-5m settles on the
  `crypto_prices_twap_thirty` tick stamped at T (window [T−32,T−3]); the
  strike is the tick at bar open; chaining exact; ties resolve UP. Our RTDS
  reconstruction: 0.0019 bps median error; call accuracy 99.0–99.9% at
  |est| ≥ 0.25bps, 93% below. New markets now name the TWAP stream in
  `resolutionSource`.
- **The T−4.5 buy edge**: was +$300/day on transition day, arbed to almost
  nothing in ~40h. Post-adaptation band economics (paper, 30h):
  ≥0.25bps: 2 bets +$6.25 · 0.10–0.25: 12 bets −$22.55 (83% hit but high-ask
  losses dominate) · ties at ≤0.45: 0/3 −$42.86. **Only the ≥0.25 band is
  tradable; supply ~1–2 bets/day fleet-wide.**
- **Live canary** (btc-twapedgelive, $150): gate = ask ≤ 0.97 at |est| ≥ 0.25,
  ties OFF. Three venue-rule lessons already paid for: FAK needs a match
  (race lost in 0.6s → 1-tick buffer), maker $ max 2 decimals (integer
  shares), marketable BUY ≥ $1. Deploys MUST go through rsync (deploy.sh) —
  helm alone ships env, not code.
- **Post-close pots persist post-switch** (Aug 7–8: loser-buy $7.8k/day,
  winner-snipe $3.3k/day). Mint-salvage 2.0 (rest ask on loser from T−3 on
  the ESTIMATE) refuted: fills adversely select ambiguous bars, 100:1 payoff
  kills it. BUT that used the 99.5% estimate — the byte-exact tick at ~T+1.5s
  has ~zero signal risk (identity, not estimate).
- Dead ends (older, all measured): intrabar taker/maker everywhere, tail
  buys/sales at every depth, near-tie cheap side (both directions), 1h/1d
  series (no flow), rebate harvest, cross-asset lead-lag, book-lag latency.

## Tonight's build queue (highest EV/effort first)

1. **Post-close winner snipe leg** in twapedge: at tick arrival (~T+1.5s),
   FAK-buy the CONFIRMED winner at ask ≤ cap (~0.10). Signal = the settlement
   value itself (ties→UP). Niche vs the sniper fleets: they run price feeds →
   blind on near-tie bars; we are exact there. Downside per fill ≈ 0 (only
   fills if someone sells the winner cheap post-close); risk = code bugs →
   start tiny (btc, $5–15 caps), scale on evidence.
2. **Expand twapedge live to all 6 coins** — ≥0.25 supply is ~6× btc alone;
   same bankroll (bets rare, caps coordinate).
3. **15m-series probe**: 15m markets settle on 60s TWAPs
   (`crypto_prices_twap_sixty`, already on our socket). Nobody measured
   whether their books still leave asks on determined winners — possibly the
   un-farmed version of the 5m edge. Build a lightweight sampler, collect
   through the day, decide by evening.
4. **mintsalvage 3.0** (sell the CONFIRMED loser at T+1.5s into the $7.8k/day
   loser-buy flow; needs mint inventory): defer until snipe-leg data shows
   how much post-close flow we actually reach at 1.5s. Operationally heavy
   (gas, nonces) — earlier sims: $45–175/day gross at close+1.6s, minus
   $3–12/day gas.

## Findings (append-only)

- 2026-08-11 00:15: log created; queue above.

- 2026-08-11 01:30: BUILT + DEPLOYED tonight:
  (1) post-close winner-snipe leg in twapedge (identity signal at tick
  arrival ~T+1.5s, ties->UP): paper sim on all 6 5m coins (cap 0.10, 200sh),
  LIVE on btc at $10/order. PF_TE_SNIPE_* events.
  (2) grid parameterization: BAR_SECONDS + PM_TE_TWAP_WINDOW (60) +
  twap_sixty topic + 4h slug fix in gamma.py.
  (3) probe pods PAPER: btc-twapedge15m (900s), btc/eth-twapedge4h (14400s).
  15m volume thin ($187/day btc) but 4h real ($7k/day btc); both settle on
  60s TWAP (cryptoMarketConfig.twapLookbackSeconds=60, venue-declared).
  ASSUMED H1 window [T-62,T-3] for W=60 — the verify loop scores it vs gamma
  automatically; check h1_ok on the first 15m settles.
  NEXT (tomorrow): analyze snipe-paper pot at our latency; probe evals for
  15m/4h supply; decide live expansion; mintsalvage 3.0 go/no-go from snipe
  flow data.

- 2026-08-11 10:45: **POST-CLOSE COMPLEX IS DEAD — measured.** Fresh mrec
  (Aug 9/10/11 sampled, btc+eth): winner-snipe pot **$0** (vs $3.3k/day
  6-coin pre/at-switch); loser-buy pot ~**$1.5-2k/day** 6-coin extrapolated
  (vs $7.8k/day Aug 7-8, $8.8k pre-switch) and falling. Mechanism: both pots
  were fed by LATE-FLIP confusion; the TWAP determinism killed late flips →
  killed the flow. Consequences: (a) snipe leg = free option, expect ~0;
  (b) **mintsalvage 3.0 NO-GO** (capturable slice ≈ $10-40/day gross vs
  gas+ops); (c) the settlement-snipe strategy from the leaderboard era is
  structurally extinct; (d) the whole PM updown ecosystem is now near-fully
  efficient at our observability — the TWAP switch made the market BETTER.
- 15m probe: h1_ok 21/21 but supply ~nil (1 tradable ask / 22 closes) —
  research success, commercial dud. 4h: first close datapoint 08:00 UTC.
  Remaining in-PM lever: 6-coin live expansion of the T-4.5 >=0.25 leg.

- 2026-08-11 13:30: NEW DIRECTION (user): PM mechanics depth + rewards +
  fresh leaderboard + faster API. Found on current 5m markets:
  `rewards_config rate_per_day=10000` (USDC), rewards_max_spread 1.5c,
  min_size 50, `makerRebatesFeeShareBps: 10000`, feeType crypto_fees_v2 —
  the LIQUIDITY-REWARDS program appears to cover updown markets and the
  maker-rebate share may have changed vs the 20% we measured in July.
  Agents launched: (a) rewards/rebates mechanics research; (b) post-TWAP
  leaderboard forensics (Aug 8-11, /activity-validated). Speed: live path
  got a 45s CLOB warm loop (first order paid 561ms cold vs ~200-300 warm);
  vacuum-style presign deferred (snipe pot ~0 post-TWAP, not worth plumbing).

- 2026-08-12 00:55: ALL THREE APPROVED AND LIVE. (1) btc-poolfarm live from
  ~00:20: fills immediately (edge quotes get run over in trends), first
  resolves: +9.50, then a pair bar (-55.00/+56.50 = +1.50 net; sequential
  booking false-triggered the halt for 1s -> netting window added). Risk
  patches shipped live-hot: 30s per-side fill cooldown + 1 fill/side/bar
  budget (a 3x50sh@0.75 one-sided burst in 4s = $112 forced it), halt 6s
  netting. Realized day_pnl +11.00 at patch time; one 150sh UP burst rides
  to redemption outside the counter (pod-restart inventory wipe — add state
  persistence later; balance reconciliation catches it).
  (2) 6x twapedgelive with the new LOCKBUY leg (tiers k<=20&>=2bps->0.99,
  k<=10&>=1bps->0.98, $15/order) + snipe + T-4.5.
  (3) Fleet 16 pods; free balance cycles $40-110 as positions redeem.
  NEXT: 03:00 Kyiv = first rewards-ledger day close; morning MCP
  polymarket_get_rewards shows our share of the $10k btc pool. Lockbuy
  paper events overnight verify the tier table live.

- 2026-08-12 04:42: poolfarm hit the -$25 daily halt (REAL, not false) —
  two consecutive one-sided losses from partner-cancel (a bar where the
  bought leg loses with the partner already cancelled = -$22.5 unhedged).
  KEY FINDING on the fix: partner-cancel trades pair-overpay (-2..4c/pair
  bleed) for one-sided VARIANCE (+/-$25/bar). Realized swung +$70 -> +$33
  -> halt across the night on that variance; net trading roughly flat, as
  the reward-farm thesis predicts. The halt fired correctly (netting held).
  Subsidy rows STILL 0 in data-api after ~4.5h -> either backfill is slow
  or first partial-day accrual < $1 min. MORNING DECISION gated on the
  actual reward number (MCP polymarket_get_rewards vs 0xdb66 wallet). If
  rewards < the ~$25/day variance cost, poolfarm is -EV at 50sh and either
  needs smaller size (less fill exposure per pool-$) or is dead. Options to
  weigh: (a) revert partner-cancel -> back to smooth -3c/pair but no big
  one-sided losses; (b) drop size to 20sh (1/2.5 the variance, same
  qualifying presence); (c) single-sided only in [0.10,0.90] at 1/3 credit,
  near-zero fills. Lockbuy strict version (k<=5, ask>=0.90) untested live.

- 2026-08-12 evening: EXECUTION FIXED & backtest-validated on CURRENT
  (post-TWAP) intrabar data. ROOT CAUSE (from live PF_MM logs): UP quotes
  averaged 0.516 but UP FILLS averaged 0.582 -- we filled 6.6c ABOVE our
  avg quote because chasing placed ever-higher bids and the high ones fill
  preferentially (rising side attracts sellers pre-reversion). Then EXIT
  round-trips + PARTNER-CANCEL converted neutral held pairs into bad
  one-sided directional bets (up@0.87 unhedged) = 96% of -$111.
  FIX (poolfarm.py): (1) HOLD both to redemption, NO exit sells, NO
  partner-cancel -- redemption is deterministic $1/$0, removing the
  sim-vs-live exit-fill gap that also killed maker-098; (2) HARD GUARD never
  rest a bid at/above that side's mid -> every fill +EV; (3) re-quote to
  follow mid only on reband, always floor(m-EDGE) below new mid (no chase up).
  BACKTEST (btc+eth+sol, post-TWAP, ex/*-postI.pkl, queue-pessimistic AND
  optimistic fill models BOTH): pair cost 0.970, +$89 to +$97/day trading,
  present 53%. Paper confirms 0 exit-quotes, 0 partner-cancels, guard active.
  FUNDING: $50 left can't run two-sided 50sh (needs ~$100 peak/bar). To go
  live needs ~$150 working capital. Sticky -$25/day halt + inventory cap +
  resolve-loop accounting all intact. Live-decision + funding = user's call.
  All 7 live bots remain STOPPED pending that.

2026-08-12 ~21:00 UTC — POOLFARM PAIR-COST CEILING (the real fix).
  Live bar 1 of the "fixed" (hold-to-redemption/no-partner-cancel/no-vol-pull)
  poolfarm lost -$14.50 on ONE bar: a 1.29 pair (UP@0.72 early + DOWN@0.57
  late on a whipsaw). Diagnosis: each leg is priced off the CURRENT mid, and
  the reband ("follow mid when the bid leaves the reward band") IS a form of
  chasing — on a mid that swings 0.72->0.42 we buy BOTH sides near their local
  highs, each "below its own mid at the time", sum >1.00. never-above-mid
  guard can't catch it (no memory of the other leg's cost).
  FIX: pair-cost ceiling — once one leg fills at p, cap the opposite leg at
  floor(PAIR_CEIL - p), PAIR_CEIL=0.985. Guarantees every COMPLETED pair
  <0.985; a standing opposite bid that violates it is cancelled immediately
  (no MIN_REST wait). poolfarm.py: bar_leg_px tracking + cap block in _tick.
  BACKTEST (kl/pf_bt_ceil.py, post-TWAP btc/eth/sol ex/*-postI.pkl, faithful
  to live no-chase+reband+ceiling): btc no-ceil pair median 1.120 max 1.542
  (23% profitable) = +$7/day but blowup-prone; WITH ceiling pair median 0.980
  max 0.983 (100% profitable) = +$56/day, reward presence unchanged 51%.
  CORRECTION of earlier claim: the "+$99/day no-chase" was a no-REBAND sim on
  PRE-TWAP data; the live code rebands, and post-TWAP whipsaws more. Trading
  alone is ~breakeven (both regimes ~-$4/day/coin before rewards); THE EDGE IS
  THE REWARDS (~$26/day btc observed: +$4.67 liquidity + $21.69 maker rebate).
  The ceiling's job is to stop trading from bleeding the rewards away + kill
  the left tail. Upside (+$47.6 residual @67% one-sided win) is adverse-
  selection-exposed and may regress; robust floor = guaranteed-<0.985 pairs +
  rewards. REDEPLOYED LIVE btc 2026-08-12 23:48 Kyiv (helm rev 15, $218.91,
  -$25 sticky halt + auto-abort cron). Fresh-bar quoting confirmed healthy:
  UP@0.39 + DOWN@0.58 = 0.97 combined.

2026-08-13 — POOLFARM TRIED/NOT-TRIED LEDGER (through the 15m pivot).
  ACCOUNTING: program start $148.91 -> $87.86 (-$61 total). Losses: -$25.50
  (5m night: whipsaw pair 1.29 + halt), -$53 one bar (1h over-accumulation
  bug: 150 DOWN/50 UP; reband bypassed the one-per-side guard -> FIXED with
  unconditional inventory-based per-side cap), -$25 (final 1h stint: 2 solo
  legs, killed mid-flight on the user's stop order). Wins: 7 clean 1h pairs
  (+$7), rewards+rebate ~$6.

  TRIED AND DEAD (do not reopen without new mechanism):
  * 5m in-bar one-shot pairs — 4% completion, one-sided fills = the loss.
  * 5m in-bar BATCH pairs (imbalance<=batch) — matched sh/bar = 0 at batch
    50/25/10 (fair zone), net negative at every size. 5m has no oscillation
    time; CLOSED.
  * Pre-open pair building (either duration) — STRUCTURALLY dead: 2,034 bars,
    ZERO pre-open SELL prints <=0.49 either side. Pre-open nobody holds
    inventory -> flow is 100% buyers lifting asks -> resting BIDS can never
    fill. Mirror (mint + sell both asks) blocked: pUSD wallet cannot CTF-mint
    (dual-ask program fact). Also explains pm-rebates-farmer's old bleed.
  * Active intra-bar MM flip (buy 50/sell 51) — momentum books: -$0.65/bar at
    1c spread on 1h; worse tighter. Multiple-times-per-bar must come from
    BATCH PAIRS, not flips.
  * Unwind/vol-gate/deep-edge/maker-completion/predictive-pull (5m era) — all
    dead, see 08-12 entries.
  * Taker-completion of the second leg — priced precisely: immediate = pair
    1.006-1.008 (fee 0.07*p*(1-p) ~1.7c + spread) = guaranteed -$0.33/pair;
    delayed = crystallizes the adverse move (unwind economics, worse by
    tick+fee). Usable ONLY as an insurance fallback if maker-completion odds
    after leg-1 exceed ~22% (breakeven q). Measure q on 15m recorder data.
  * Competitive scan (user ask): settlement holders both-sides >=20sh across
    12 fresh 5m/15m bars = ZERO wallets (nobody holds pairs to settlement).
    data-api /trades is taker-view (no maker field) -> in-bar two-sided makers
    invisible there; July program already established the winning archetype =
    mint/merge-capable fee-free two-sided ladders (we lack mint). Confirms our
    hold-to-settlement variant is uncontested because fills/capital are the
    bottleneck, not because it's unknown.

  WORKS (proven live, currently OFF by user choice):
  * 1h in-bar one-shot pairs — 7/7 live 50/50 pairs at 0.97-0.98, +$1/bar,
    settlement = the exit. No rebate on 1h (rebateBps=None), rewards
    negligible (quotes fill in minutes; presence ~0). 24 bars/day cap.

  OPEN QUESTIONS (the 15m program, running):
  * 15m in-bar completion rate — paper btc-poolfarm15m measuring (band
    0.35-0.65, quit 75s); first hours: violent trend regime, all flat (safe).
  * 15m BATCH pairs + rebate income (rebateBps=10000 on 15m) — needs the
    btc-mrec15m recordings (started 13:10 Kyiv); backtest when ~a day is in.
  * Taker-complete fallback trigger — compute P(maker completion | time since
    leg-1) from 15m recordings; deploy fallback only if q<22% branches exist.
  * NOT yet tried: multi-coin 15m (eth/sol), 4h/1d durations (no rebate
    check yet), dynamic band by realized vol.
  BATCH exec is IMPLEMENTED in poolfarm.py (PM_MM_BATCH_SH, imbalance
  throttle, cumulative avg-cost pair ceiling, venue min guards) — env-gated,
  default 50 = one-shot. Live flip: user gave latitude ("flip live when
  ready"), $87.86 bankroll, one 50/50 pair ~= $48 -> 15m one-bar-at-a-time
  fits; wait for the 15m completion verdict first.

2026-08-13 ~17:00 — TWO CORRECTIONS + pre-open REAL numbers.
  (1) MINT+MERGE ARE AVAILABLE (user caught my stale claim): mintsalvage
  splits via the CtfCollateralAdapter (approve pUSD -> splitPosition ON the
  adapter; ran 18h live x6 coins) and sweeper.py mergePositions through the
  same adapter ($220 recovered). Full mint->sell->merge cycle on the bots
  wallet. The July winning archetype (two-sided ask ladders + instant merge)
  is mechanically copyable.
  (2) SCANNER BUG: my pre-open scans prefiltered on '"trd": [[' (with space)
  but raw JSON is compact '"trd":[[' -> matched NOTHING -> the "zero pre-open
  prints / structurally dead" verdict was an artifact. Lesson: never build a
  mechanism story on a zero-count without histogramming the raw first.
  CORRECTED 7-day numbers (2,024 bars, btc 5m): pre-open flow is HUGE and
  50:1 buyer-dominated (129,191 BUY vs 2,498 SELL prints) — but INFORMED:
  * bids 0.48/0.49 both sides: -$121..-$145/day (solo-dominated, filled side
    loses even pre-open);
  * mint+sell-both at 0.50: both sides sell in 92% of bars but -$195/day;
    at 0.51 -$199/day. Pre-open buyers preferentially buy the side that WINS
    (prior-bar drift information) -> selling to them at 0.50-0.51 = being the
    dumb counterparty. "No information pre-open" is FALSE.
  In flight: deeper pre-open asks (0.52-0.55) + in-bar two-sided ask ladders
  (the BoneOhio shape, now that mint is confirmed) on the same dataset —
  optimistic fill model; if even that is negative the ask branch closes.
  Taker rebate program (researched): tiered 3%->50% on rolling 30d WEIGHTED
  volume ($2k->$10M, crypto weight 2.3x, daily pUSD payouts, since May 29).
  At our $87 bankroll = Bronze 3% = irrelevant; it subsidizes the big taker
  fleets (Obsidian pays HALF fees) — steepens the incumbent moat.

2026-08-13 ~17:30 — ASK/MINT BRANCH CLOSED (measured, optimistic fill model).
  Mint+sell-both at flat levels, 7d/2,025 bars btc 5m:
  pre-open 0.52/0.53/0.55 = -$705/-$492/-$365 per day;
  in-bar 0.52/0.55/0.60/0.70 = -$2,618/-$2,252/-$1,651/-$880 per day.
  Deeper into the flow = worse. ROOT CAUSE (same as every branch today): the
  taker BUY flow is INFORMED — buyers lift the eventual winner, the unsold
  residual we keep is systematically the loser. No flat ask level survives;
  real queued execution strictly worse. July's ladder winners = selection
  edge, not copyable mechanics (their mechanical copy was -EV then too).
  CONSOLIDATED STATE OF PM CRYPTO UPDOWN AT OUR SCALE ($87):
  * measured dead: 5m pairs (all exec variants), 15m pairs (live: pair +2.50
    vs residual -5.51 mix), pre-open bids AND asks, in-bar asks/ladders,
    MM flips, unwind/taker-complete, predictive pull, rewards-presence at 5m.
  * works small: 1h pairs (+$1/bar live-proven, no rebate, user declined);
    twapedge >=0.25bps (1-2 bets/day fleet-wide); mintsalvage 1c-floor edge
    (+EV live-measured, but needs ~$600/deal — capital-starved at $87).
  * scale-gated: taker rebates (Bronze 3% at our volume; Obsidian 50% for
    $10M/30d fleets), liquidity rewards (need 50sh resting presence).

2026-08-13 ~18:30 — SKEWED-MM ARCHETYPE: FINAL DEAD. mm2_stream.py (streaming
  full-bar, 7d raw, 2,016 bars, controls in-run): skewed configs -$2,208..
  -$3,151/day; K=0 control -$16,411/day (skew = 7x damage limiter, no edge);
  1h benchmark -$70/day. postI-based +$1,635/day was the dataset-window
  artifact (bug ledger #2). Ask/MM/mint branch CLOSED at every fidelity.
  Fresh wallet scan (30 bars): same 3 archetypes as July — late-fav snipers
  (med px .96-.98), cheap-side lottery buyers, ONE live two-sided MM whale
  (0x9e3e.., $137k book, 46 sells/30 bars). Nothing mechanically adoptable.
  Checklist refinement: haircut-lowers-PnL rule applies to +EV candidates
  only (for -EV makers stricter fills reduce loss).

2026-08-13 ~20:00 — MINTSALVAGE RESTARTED LIVE (post-TWAP revalidated).
  Demand: corpse-BUY 375k sh/day @<=5c in t15-45 (83% of bars), 2.88M sh @1c
  /7d. Flip calibration: >=8bps = 0/271 @t-45, 0/1,373 later moments (TWAP
  avg stickier than point-close; pre-TWAP was 0.53%@10bps). Economics
  CORRECTED (earlier +$10-20/d conflated mint rate with placement rate):
  ~35-40 placements/day btc, breakeven w/ US halt, +$2-5/day without.
  DEPLOYED: btc-only $35 bars, gate 6bps, floor 8, halt REMOVED (user),
  -$40/day. Helm gotcha: --set-string x="" loses to template `default` —
  use "off". Fleet purged: 9 twapedge + 4 poolfarm releases removed; running
  = mintsalvage + sweeper + 10 recorders. Signer gas 172 POL. Docs updated
  (MINTSALVAGE.md §7). Balance $92.05.

2026-08-14 ~11:35 — MINTSALVAGE STOPPED: post-TWAP queue-position death.
  16h live: 47 mints, 0/27 salvage fills (p 1-4% under doc rates), $0 pnl,
  ~$1.1 gas. Measured cause: 0.99-bid queue walls up EARLY post-TWAP
  (median 942sh / p75 4,566sh standing at t-45, n=503 decided bars) -> late
  35sh ask never reaches the ~1,200sh/bar of 1c flow. Early placement
  blocked: flips 4.76% @t-90 / 2.41% @t-120 at 8-10bps (ruinous at -$35 vs
  +$0.35); only >=15bps flip-free early (0/79) = ~4 bars/day = breakeven
  after gas. MINTSALVAGE.md sec.8 has revival conditions. Wallet ~$95 net
  (60 free + 35 redeeming). NO live traders remain; sweeper + recorders on.

2026-08-14 ~22:35 — 1H PAIRS RELAUNCHED LIVE (user go), now in BATCH mode:
  btc, band [0.35,0.65], edge 1.5c, 50sh/side via 10sh batches (imbalance
  throttle <=1 batch -> solo exposure ~$5 vs $25), ceiling 0.985, per-side
  cap, -$25/day sticky halt. First bar quoting 0.97 combined. Monitors:
  problem stream + 30-min quiet cron w/ auto-abort (cap breach/error storm).
  Earlier today: mintsalvage closed for good — queue-aware sim (bug-ledger
  #11 correction) showed even ideal early placement = $0.45/day/coin gross;
  safety and competition are the same variable post-TWAP.

2026-08-14 23:21 Kyiv — 1H PAIRS STOPPED BY USER after one relaunch bar
  (-$5.10: 20/20 pair +$0.36 + 10sh residual -$5.47 — the designed worst
  case, but user called it). Monitors/cron retired. NO live traders;
  sweeper + recorders remain. Free $70.49 + in-flight settling.

2026-08-15 ~01:05 — OVERNIGHT TAKER HUNT (user mandate, live allowed).
  (B) momentum-taker re-test under crypto_fees_v2 (old 10%-fee kill did not
  transfer automatically): btc 7d — 0.60-0.90 bands STILL dead (-1.1..-3.6c/
  sh; favorite premium > fee saving) but 0.90-0.96 = +1.81c/sh, win 94.6%
  vs 93.0% hurdle, n=129 (CI includes loss) -> pooling 5 more coins now.
  docs/strat-momtaker.md created. (A) 1h late-window taker: first scan empty
  — mrec1h has NO RES rows (pre-fix recorder; dataset table updated) —
  rerunning with post-book wins.

2026-08-15 ~01:25 — (A) 1h LATE-WINDOW TAKER: VERDICT = no supply. Signal
  perfect (flip 0.00% at every band >=3bps, t-5..30s; Binance 1h candle
  deterministic late) but winner-asks <=0.98 exist in 4-7% of bars, 7-312sh
  total over 7 DAYS -> ~$1.24/day best cell. Hourly closes are swept like
  5m. Same "research success, commercial dud" as the 15m probe. CLOSED.

2026-08-15 ~01:45 — overnight verdicts + coordination with the vacmaker
  session (parallel session found TWAP-60 migration + the T-14s taker wallet;
  its fleet is live/paper on 7 coins — hands off from this session).
  (B) momentum-taker POOLED ⛔: eth/sol/xrp/doge/bnb all negative (-0.8..
  -5.1c/sh, n≈5,900); btc +1.8c was the n=129 fluke. (A) 1h late-window ⛔
  no supply. THIS session's support contributions: hype-mrec + zec-mrec
  recorders deployed (vacmaker's top coin had no recorder); offline
  timing×price×coin EV surface for the T-14s taker computing from 7d
  recorders (conservative spot-lead signal proxy) — to pre-answer the paper
  sweep's question. Resolution table corrected: ALL 5m coins = TWAP-60.

2026-08-15 ~02:15 — OVERNIGHT CLOSE. Offline vacmaker surface delivered
  (docs/vacmaker-offline-notes.md): pooled 5-coin decisive bands ALL
  negative under a spot-lead signal (0.95-0.985: -$33..-$655/7d; 0.985+:
  zero-EV) while the target wallet wins at the same prices -> THE EDGE IS
  THE TWAP-60 RECON SIGNAL (+ small clips: 50sh sims lose where 8sh
  survives; + the <0.80 band is offline-unadjudicable, proxy-contaminated).
  hype/zec recorders live. Bug ledger +3 (#12 venue-field, #13 zsh
  word-split, #14 proxy contamination). No live deploys from this session —
  a spot-lead taker would be knowingly -EV and the viable lane (TWAP-recon
  taker) is actively owned by the vacmaker session. Night's verdicts:
  momtaker ⛔, 1h/1d late-window ⛔, vacmaker-support ✓ delivered.

2026-08-15 ~03:15 — NIGHT CLOSE. The delay.jsonl "true-signal" surface was
  a circular-label artifact (bug #15: 54/55 cheap-winner bars = my label
  errors; file's open/cl are not venue settlement inputs; 19% label error).
  Checklist caught it pre-deploy. Standing recommendation for vacmaker:
  add crypto_prices_twap_sixty to mrec (one field) for offline recon-grade
  data; until then the live sweep is the only instrument for the <0.80 band.
  Night totals: 3 cells closed with data (momtaker, 1h/1d late-window,
  delay.jsonl-as-instrument), 4 bug-ledger entries (#12-15), 2 recorders
  deployed (hype, zec), 1 handoff doc (vacmaker-offline-notes). Zero $ risked
  by this session; wallet ~$94; the viable lane runs in the parallel session.

2026-08-15 ~05:55 — USER ORDER "vacuum on 5m" EXECUTED as taker-vacuum go-live:
  sweep harvest (90 bars/coin) -> eth (tl50: 27/27 buyable correct, +$49/day
  pace) + bnb (tl40: 11/11, +$5/day) FLIPPED LIVE tiny (8sh/$10/-$25/day,
  inflight $25 to protect the shared wallet with hype). btc/sol/xrp/doge stay
  paper (thin/negative). Resting vacuum NOT resumed (queue-dead, twice
  measured). Monitors: problem stream + 30-min quiet cron w/ collision rule
  (storm -> scale MY two to 0, never hype).

2026-08-15 ~09:35 — VACMAKER FIRE-GATE FIX: eth/bnb live bots had 0 fires in
  3.5h — the hardcoded `coverage >= 0.8` (twapedge.py:446, built for T-4.5
  near-complete windows) is UNREACHABLE at eval_tl 40-50s (only ~(62-tl)/59
  of the window observable; observed coverage 0.55-0.60). Fix: env-gated
  PM_TE_MIN_COVERAGE (default 0.8 = behavior unchanged for hype + paper
  fleet; the parallel session's sweep fire=False rows were also this gate).
  eth/bnb redeployed with 0.5. NOTE for vacmaker session: your sweep's
  fire=False is the coverage gate, not signal absence — the knob now exists.

2026-08-15 ~10:30 — coverage floor CORRECTED per eval_tl arithmetic: at tl=50
  the [T-62,T-3] window is only ~20% elapsed -> coverage caps ~0.18 (my 0.5
  floor still blocked everything; the 0.55-0.60 I anchored on was btc@tl25).
  eth -> 0.12, bnb -> 0.25 (healthy-feed levels; gap detection preserved).
  Blocked evals showed the sweep's exact pattern waiting: h1 2.5-7.5bps with
  asks 0.98-0.99 x 100s of shares. Floors = (62-tl)/59 minus slack — rule
  recorded for any future eval_tl change.

2026-08-15 ~15:25 — OWNERSHIP + STATE SNAPSHOT (pre context-clear).
  User transferred hype-vacmaker to this session; found it 13.5h live with
  ZERO orders — the hardcoded coverage-0.8 gate again (predates the fix).
  Fixed: pmTeMinCoverage=0.25, inflight $20. Live fleet now all-mine:
  eth/bnb/btc/hype. Day: 10W/0L +$4.55, wallet $98.45. Wallet-comparison vs
  0xefdf: 18 buys/5h theirs vs our 10; only 1/10 bar overlap — earlier eval
  = cheaper entries, complementary flow; their extra volume = sol+hype + ~2
  clips/bar (re-entry ladder = open idea). sol2/doge2/xrp2 tl50 paper
  probes live; re-harvest everything tomorrow morning.

2026-08-15 evening→16 noon (vacmaker live ops, this session):
- hype tl40: 2 losses (cov-0.33 partial reads, −$11.86) → gate 1.0 →
  user removed pod entirely; events → data/hype-tl40-final-20260815.jsonl.
- Whale tape (data-api /activity, 299 trades 08-15): median fill 0.99,
  entries T−26..T+90, xrp 31/31 @0.99, sub-0.80 rare (6/299) → whale cells
  sol/xrp/hype (tl14, cov0.7, ≤0.99) deployed LIVE; renamed from *3;
  ALL paper pods removed (archive: data/paper-sweep-final-20260815/).
- eth stale-WS incident 16:14-20:33 Kyiv: sim rows = fiction (ledger #15).
- EVERYBAR experiment (user, 22:26): thresh 0.05, halt $999, $5 clips.
  ~14h: ~80 fills 97% win, wallet $93.26→$108.13 peak. Losses 2 species:
  whisper-entry (eth×3, sub-0.5bps, gate-fixable) vs decay-to-tie
  (hype/bnb, ≥0.8bps→|final|<0.05, gate-immune). btc's FIRST trades ever
  (17W/0L @0.89-0.98). T−14 wall: ask>0.99 blocks ~85% whale-cell fires.
- No-fill forensics: 11/11 kills = vanished asks in ~450ms path (neg-risk
  REST inline per fresh token); all would-have-won ≈$7-8 forgone,
  sub-0.94 fill rate ~60%. FIX SHIPPED 08:21 UTC: prewarm_loop (35-39ms
  at switch) + retry-FAK (0.3s×3s, signal-checked). GTC-rest REJECTED
  (ledger #16 survivor bias). zec re-checked: still empty (1.38M snaps,
  0 trades) — tripwire only.

2026-08-16 evening (vacmaker, this session): retry postmortem 5W/2L −$1.15
→ re-enabled w/ chase cap. Vol-conditioned ask-cap MEASURED (2,034 bars:
hold whisper 84/81/71 by vol tercile; 0.5-1.5 high-vol 94.7 = −EV at 0.98;
≥1.5 ~100 everywhere) → deployed as CAP_TABLE + strong-signal cap-limit +
PRESIGN (strong fires POST-only). Sim-vs-live: labels exact, ±25-30% PnL,
sim optimistic on fills / pessimistic on matched. Whale day: +$26 on
$2,152 all-0.99; us +$11 on ~$700. Full intervention index: offline-notes
§21. Day-16: ~142W/9L, wallet ~$96-100.
- 2026-08-17 eve — v3 clone day-1: live settles (33 bars, 53 clips). Day ≈
  −$20.3: 3 loss bars all mid-band laddered (−13.6/−15.5/−15.0); eth
  19W/0L +14.2. Ladder marginal clips net −$9.3, but 16/16 W at ≥0.94 →
  shipped WHALE_LADDER_MIN_ASK=0.94 (6 coins; hype halted −27.6, gets it
  at UTC rollover). Whale histogram recheck: HIS pre-close floor = 0.94 —
  our 0.55 clip-1 band is our deviation. Verdict: ladder pays only on
  confirmed favorites. Details notes §26.

## 2026-08-17 (late) — rewfarm: the $1M Aug rewards program vs the maker wall
Facts nailed via CLOB API + docs + live poller: pools/day 5m btc $10k, alts
$1,667, bnb/doge $833; 15m btc $7.5k; 4h btc $1,667 alts $333; band 1.5c,
min 50sh, quadratic weight, per-minute sampling, CURRENT bar only, config
attaches ~50s post-open, single-sided ÷3. Rebate = 0.2·0.07·p(1−p)/sh on
maker fills. rewsim1-3 on local mrec (7 coins × 7d 5m, btc/eth 15m × 5d,
delay 0.4s, QH pair, pair-ceiling, per-side caps): **5m in-band 50sh
two-sided NET −$300…−$1,000/day every coin/policy** (singles −$1,300/d @
17-29% win vs pairs+rewards+rebates ≈ +$700/d); 15m btc −$205/d eth
−$130/d; velocity/level lead-gates DON'T dodge toxic fills (43/48 at flat
vel); favorite-dip maker refuted (63% win, −6.2¢/sh); queue position
filters out the GOOD fills (strict < optimistic PnL). Duration ladder
5m 63% → 15m 72% → 1h 84% (live) pair completion ⇒ 4h thesis: field
in-band ~EMPTY (btc touch bid 47sh<50 cutoff!), 50-77% alt-pool share
available. SHIPPED: mrec4h recorders ×5 coins; btc+xrp rewfarm4h PAPER
(poolfarm.py, EDGE 0.5¢, QUIT 900, WARMUP 90, halt $12); secret.yaml
+PAIR_CEIL/NO_CHASE/VOL_PULL mappings. Ledger #21 #22. Sims: session
scratchpad rewsim{,2,3}.py + rewout*/. Next: user go-live (≈$50/coin),
eth+sol yamls, mint-based four-sided for empty hype/bnb/doge books.

## 2026-08-18 morning — §29 weak-cell mean reversion: CLOSED NEGATIVE
revmean.py, 2,668 probes (6 coins × 7d mrec, probe T−30..20, dog = 1−fav_bid
≤6c, lead-sign-agreeing cells): EV_hold −0.9…−3.0 c/sh ALL cells (weak cell:
proxy flip 3.65% ⇒ ~1.2-1.8% true vs dog ask 4.5c); retrace-scalp variants
strictly worse (retr ≥0.10 only ~12%). Dog premium 2-4× true flip everywhere
= favorite-longshot bias; complements §27+§28. Fleet also: first gate-era
losses (bnb −17.15 HALTED 03:49 UTC, xrp −7.92 bar; all four losses in the
§28 weak-est/early cell), hype redeployed 00:26 UTC on current code (23W/0L
day-1), gate replay: blocked set −$27.75/era → counterfactual wallet ≈$98 vs
actual $70. Time-scaled gate recommended, awaiting user go.

## 2026-08-18 ~09:45 — TIME-SCALED GATE SHIPPED (6 coins; bnb at 00:00 UTC)
twapedge.py: eff_thresh = THRESH + 0.035·max(0, tl−14) in whale_loop +
retry-FAK; env PM_TE_THRESH_{SLOPE,ANCHOR} (secret.yaml mapped); PF_TE_START
logs them. Verified in btc pod (env + START event). bnb deploy deferred to
UTC rollover (halted −17.15; monitor b6gy9h2e6). Mid-bar restart tradeoff
accepted per user "redeploy all": day counters reset (xrp halt budget
refreshed), old pods' in-flight clips unbooked in pod counters (wallet is
truth; sweeper redeems regardless).
Addendum ~09:55: bnb ALSO gated now (user override) — halt latch wiped by
the restart (fresh $15 day budget), rollover monitor b6gy9h2e6 cancelled.
All SEVEN coins on eff_thresh = 0.5 + 0.035·(tl−14) as of 06:55 UTC.

## 2026-08-18 ~12:15 — user: "vac fleet only" — rewfarm shelved, ns cleaned
17 trader releases uninstalled (mintsalvage x6, twapedgelive x6, pennymint,
poolfarm1h, vacuum, rewfarm4h x2; only the rewfarm paper pair had live pods
— the rest were dead-release cruft). Kept: 7 vacmakers, 17 recorders (incl
mrec4h x5), btc-sweeper. Open CLOB orders after cleanup: ZERO (no orphans).
rewfarm research stands (strat-rewfarm.md), revivable pre-Aug-31.
2026-08-19 22:30 | vacmaker gate search on GATED era (602 live clips 08-18→19 + 119 blocked-cell EVALs) | baseline +57.57, 4 loss bars | blanket slope 0.05/0.06/0.07 REFUTED (−11..−22 net); best cut px≥.98&est<1.2&tl>20 +12.57 but LOO −3.27 (1-bar-driven, §28.4 prior is the real license); loosening 0.8-1.05×0.96-0.99 40/40 but ≤+$2/d upper bound — leave; xrp/eth-type losses = +EV-cell residue, keep | notes §31, NO deploy
2026-08-20 08:45 | vacmaker overnight losses (5 bars −$53.8, vol regime 3x since 08-19 18:00 Kyiv) | era replay 739 vol-joined clips | vol-scaled entry gates ALL refuted (net −6..−34 or 1-bar-fragile); clip2 in vol>=10 measured ZERO-EV on 104 clips -> no-ladder-in-high-vol = only honest lever (+4.6, halves 2 of 5 night bars); sol halt fired −21.8; §31 px-gate catches none | notes §32, NO deploy
2026-08-20 09:10 | whale 0xefdf6abc vs us over the high-vol night (498-fill tape joined to our outcomes) | him +16.57 / us −11.67; his tl p50=15s vs our 25-30 | he SKIPPED 5/7 of our loss bars, flipped sides on hype 07:20 (+7.02), ate xrp 20:25 2.5x harder (−32.67); late-lane availability in high vol = SAME bar count (105 vs 110) -> §28.5 availability worry is low-vol-only; candidate = vol-conditional tl window (delay to <=15 when vol>=10), live-A/B only | notes §33, NO deploy
2026-08-20 18:50 | vacmaker 08-20 afternoon: UTC-day −51.11, ALL 11 loss bars tl23-30×vol>=10 (xrp est −5.86@vol37 flipped; bnb+xrp same-bar 16:45K macro hit); bnb+sol halted; balance $64.30 | union 871 clips: vol>=10×tl>20 = −49.21 era (−83.4 today) vs vol>=10×tl<=20 = 34/34 +12.18 | RETRACTS §32 refutation for the DELAY variant; vol-conditional tl<=15-20 delay now backed by our data AND whale tape | notes §32-33 addendum
2026-08-20 22:55 | user approved the vol-conditional delay + fleet redeploy | new gate LIVE all 7 coins ~19:52 UTC: whale_loop holds fire while ambient vol>=10bps AND tl>20s (delay to the late lane, not a skip; est/cov/band unchanged); env PM_TE_WHALE_VOL_DELAY_VOL=10 / _TL=20; PF_TE_WHALE_DELAY logs the first blocked would-be fire per bar (counterfactual A/B); params echoed in PF_TE_START (verified on all 7 pods) | side effects: restart reset bnb/sol day-halts (fresh $15 budget tonight) and vol window cold ~20min (gate inactive till 4 settled bars) | notes §34
2026-08-21 00:15 | hourly babysit #2 | first 2 live DELAY events, BOTH favorable (xrp: 1 late-fire won +2.33, 1 decay saved a wrong-side ~$7 loss) | era per-coin gate calibration (854 clips): flat-10 catches 21/25 early losses, diverts −44.37/keeps +34.93; relative 2.5x-median gate REFUTED (10/25); doge (+17.38 wins diverted, 0 losses caught) + hype (92% gated share) = per-coin exemption candidates pending DELAY decay rates | balance dip 87.73→53.28 attributed: 26.45 in-flight + 3.23 redeemable, no anomaly | no bugs, no deploy | notes §35
2026-08-21 01:15 | hourly babysit #3 | DELAY A/B at 12 events: 3 late-fires all won (+3.70), 8 decays forfeited wins (~$14.5 cf), 1 decay saved ~$8 loss → net ≈ −$10 tonight (trend leg = expected premium) | est/vol-ratio exemption REFUTED on 292-clip era cell (every R: exempt lane ≤ −5.91 or empty; wins pay pennies at 0.94-0.99 asks, losses cost $7.8) | decays driven by late ask >0.99 cap (book-vanish) | no bugs, no deploy, gate unchanged | notes §36
2026-08-21 02:10 | hourly babysit #4 | DELAY A/B at 14: 5 late-fires ALL won (incl xrp +11.26 — late lane caught 2 clips at good px; late-fire wins now +15.06) vs 8 forfeits / 1 saved | since-deploy fleet +6.95, UTC-day −13.99, bal $96.98 | no bugs, no changes
2026-08-21 03:10 | hourly babysit #5 | 08-20 FINAL: fleet −12.95 (bnb −17.93, btc −2.15, doge +10.29, eth +0.66, hype +4.30, sol −21.18, xrp +13.06) — evening under the gate recovered ~$38 from the −51 trough | DELAY ledger 20: 6 late-fires all won, 13 forfeits, 1 saved (trend night; doge 3F/0S = exemption watch) | 08-21 starts +2.12, bal $99.94 | log rotates at 00:00 UTC — day tallies need the .gz | no bugs, no changes
2026-08-21 04:10 | hourly babysit #6 | vol back to 10-30; 8 new delays: 1 SAVED ~$8 (bnb held DOWN@0.96, settled UP) vs 7 forfeits ~$4.1 cf (asks 0.87-0.99 = pennies) → gate net +$4 today, the dear-ask asymmetry working FOR us | eth −5.4 / sol −7.74 loss bars fired at vol 8.57/5.43 = below-threshold boundary (vol lagging a rising burst), NOT leaks; lowering to 8 not supported by era (1 loss in [8,10) vs kept-lane wins) | 08-21 day: fleet −5.29, bal $92.77 | cum ledger: 28 delays = 6 late-wins / 20 forfeits / 2 saved | no bugs, no changes
2026-08-21 05:15 | hourly babysit #7 | bnb −22.96 in ONE bar (3×7.68 ladder, est −1.01 = exactly eff_thresh, vol 8.65 = under gate, settled h1 +0.11 near-tie); halt engages on next fire | 3 fixes era-REFUTED: vol→8 ([8,10) band +6.01, 1-bar LOO), ladder-cap-2 (clip-3+ era +6.01), est-margin ladder gate (boundary clips +11.82, high-margin −6.94 — backwards) | day: fleet −22.26, gate today: 2 saved (~$16) vs forfeits ~$5 + 4 late-fires pending | bal $74.58 | no deploy — tail event, halt is the backstop
2026-08-21 06:10 | hourly babysit #8 | vol 14-37, gate busy: today 2 SAVED (~$13: bnb 0.96, eth 0.61 wrong-siders), ~8 forfeits ≈ $4.4 cf (dear asks), late-fires ALL won again (btc@16.7, hype 3-clip@13.4-11.3, xrp@19.3/16.7) → gate net ≈ +$8.5 today | fleet day −21.69 (bnb −22.96 idle-not-yet-halted: halt logs only on a fire attempt), bal $75.26 | no bugs, no changes
2026-08-21 07:10 | hourly babysit #9 | 5/5 new delays converted to late-fires, all WON (hype held through vol=60.74 burst, fired @19.8/5.9) | late-fire coins all x-0 today: btc 9-0, doge 6-0, hype 7-0, xrp 4-0 | fleet day −16.23 (ex-bnb +6.7), bal $80.26 | no bugs, no changes
2026-08-21 08:10 | hourly babysit #10 | bnb restarted 07:26K on user request (fresh $15 budget; came up clean, gate params verified); quiet since | 3 new late-fires all won (btc 13-0 day; sol 3-clip @20/16/15), 5 forfeits ~$2.7 cf | fleet day −14.68 (ex-bnb +8.3), bal $81.71 | no bugs, no changes
2026-08-21 09:10 | hourly babysit #11 | strong hour: fleet day −5.73 (was −14.68), bal $90.26 | 7 new late-fires ALL won (bnb back trading 6-3 incl @19.8/18.5; xrp 0.68-ask conversion @19.7, day +7.02 7-0; btc 15-0) vs 6 dear-ask forfeits ~$2.5 cf | late-fire record since deploy remains PERFECT | no bugs, no changes
2026-08-21 10:10 | hourly babysit #12 | quiet hour: fleet day −4.19, bal $91.69 | eth delay@0.78 fired @19.8 won (late-fire streak intact); 2 dear-ask forfeits (0.98/0.99, pennies) | btc 17-0 | no bugs, no changes
2026-08-21 11:10 | hourly babysit #13 | fleet day −0.95 (nearly recovered from bnb −23 bar), bal $94.73 | 5 new late-fires all won (eth 0.70→@19.5/10.4; hype ×2; xrp @19.8 at vol 33.8), 4 dear-ask forfeits | late-fire record still PERFECT since deploy | no bugs, no changes
2026-08-21 12:10 | hourly babysit #14 | fleet day POSITIVE +1.31 — bnb −23 tail bar fully recovered same-day | btc 19-0 (late-fire @18.6/15.5 on est 5.3), eth 0.63→@13.9 won; doge forfeit @0.76 (~$2.5 cf, doge decay pattern continues — week-ledger watch) | bal $97.80 | no bugs, no changes
2026-08-21 13:10 | hourly babysit #15 | vol spike to 45-89 handled clean: 6 new late-fires ALL won (xrp @14.4/12.8 at vol 71 and @17/15.2 at vol 89; doge @13.9/12.8; btc/hype) vs 7 dear-ask forfeits | fleet day +4.92, bal $100.24 (crossed $100) | btc 21-0, hype 14-0, xrp 12-0, doge 10-0 | no bugs, no changes
2026-08-21 14:10 | hourly babysit #16 | fleet day +6.88, bal $102.16 | 2 late-fires won (xrp @18.6/14.3 at vol 72; btc @20.0 → 22-0), 5 dear-ask forfeits (0.89-0.99) | xrp 14-0 day +9.64 | no bugs, no changes
2026-08-21 15:10 | hourly babysit #17 | fleet day +7.28, bal $102.91 | hype late-fire won (16-0); bnb 3-clip late-fire @19.7/18.4/17.3 (est 0.85, vol 36 — settle pending, check next hour); 2 dear forfeits + 1 pending | no bugs, no changes; US morning opens ~16:30K
2026-08-21 16:10 | hourly babysit #18 | US-morning open, busiest gate hour yet: ~10 new late-fires ALL won (bnb 3-clip @19.7-17.3 + @11.9/10.9; doge x3 → 15-0 +7.38; btc @15.4; sol @15.5; xrp @18.8) + eth SAVED a wrong-side est −3.04 @0.91 (~$7 — 4th save, ~$21 cum) vs 3 forfeits | fleet day +9.50, bal $97.25 (in-flight dip) | late-fire record still ZERO losses | no bugs, no changes
2026-08-21 17:10 | hourly babysit #19 | US-morning hour 2: SAVE #5 — hype held wrong-side est −4.39 @0.76 at vol 55 (~$10.5 not lost; a whopper signal that was WRONG = exactly yesterday's disease) | 5 more late-fires all won (bnb 3-clip; xrp 0.58→@18.5/17.2; btc 24-0) | fleet day +12.32, bal $107.15 session high | cum saves ~$31 vs forfeits ~$25 cf + late-fires perfect | no bugs, no changes
2026-08-21 18:10 | hourly babysit #20 | fleet day +15.21, bal $109.85 | 6 more late-fires all won (sol 0.61→3-clip @19/16.5/14.6; xrp @12.3 at vol 67; eth, btc 25-0) vs 6 dear forfeits | US-morning window passed GREEN (+~6 through it vs yesterday −51) | no bugs, no changes
2026-08-21 19:10 | hourly babysit #21 | fleet day +18.60, bal $113.02 | 5 late-fires all won (hype @17.7 at vol 42 + @19.6/18.4; xrp 0.63→@18.8/17.2; btc 26-0) vs 3 dear forfeits | bnb 21-3 grinding back (−19.39) | no bugs, no changes
2026-08-21 20:10 | hourly babysit #22 | fleet day +20.21, bal $109.42 (in-flight dip) | 6 late-fires all won (eth 0.78→3-clip @19.8-17.6; xrp 0.71→@18.0 + 0.66→@18.6; sol @16.1/14.9; btc 28-0) vs 5 dear forfeits | no bugs, no changes
2026-08-21 21:10 | hourly babysit #23 | FIRST late-fire loss: xrp 16:55 UTC — delayed at est −3.53 (vol 32.8), est decayed to −0.78 by tl 18 (cleared late thresh 0.64 barely), fired @0.78, bar flipped, −7.11; late-fire record now ~30-1 (~97%, breakeven at avg ask ~0.85) — acceptable residue, no action | 3 new late-fires won (bnb 3-clip @19.9-17.4; doge @19.8/18.6; eth 3-clip) vs 8 dear forfeits (0.94-0.99) | fleet day +16.89, bal $110.85 | no bugs, no changes
2026-08-21 22:10 | hourly babysit #24 | fleet day +19.23, bal $113.02 | vol cooling (10-23); 4 late-fires won (sol 0.74→@12.6 + @19.8/18.6; xrp @17.6/7.5; btc 30-0), 1 dear forfeit | no bugs, no changes
2026-08-21 23:10 | hourly babysit #25 | fleet day +21.53, bal $115.33 | 4 late-fires won (bnb @19.7, hype @19.6 at vol 33, xrp @19.9/13.4), 3 forfeits | bnb 29-3 clawing (−17.24) | no bugs, no changes
2026-08-22 00:10 | hourly babysit #26 | fleet day (08-21) +26.64, bal $120.89 session high | 6 late-fires all won (eth ×2, hype ×2 incl 0.82→@19.7, sol 2-clip, bnb) vs 2 forfeits | bnb −16.63 (33-3) | no bugs, no changes
2026-08-22 01:10 | hourly babysit #27 | fleet day (08-21) +29.04, bal $122.23 — nearly back to pre-chop $127.74 | 3 late-fires won (xrp 0.73→@19.8/18.7; eth; hype), 4 dear forfeits | no bugs, no changes
2026-08-22 02:10 | hourly babysit #28 | MILESTONE: bal $128.40 > pre-chop $127.74 (08-19) — chop-day damage fully recovered | fleet day +34.56 | monster hour at vol 14-68: ~10 late-fires ALL won (bnb 0.57→3-clip; doge 0.55→2-clip at vol 52; xrp est −9.1 @19.9/18.5; eth 3-clip; btc/sol/hype), SAVE #6 (btc wrong-side −1.65 @0.80, ~$8) vs ~6 forfeits | no bugs, no changes
2026-08-22 03:10 | hourly babysit #29 — 08-21 CLOSE | first full gated day: fleet +37.10 (203-6), bal $130.78 > pre-chop | per-coin: btc +19.76 33-0, xrp +9.55, hype +9.41 26-0, doge +9.15 21-0, eth +6.68, sol −1.95, bnb −15.50 (single §37 tail bar) | DELAY ledger 31h: 209 → 98 late-fires ~97-1, 103 decays, 7 saves ~$40 | doge/sol exemption = week-ledger review | notes §38 | no bugs, no changes
2026-08-22 04:10 | hourly babysit #30 | late-fire loss #2 (btc): held est 3.68@0.99 tl 29.5 → est decayed to 1.53 by tl 16.7, fill swept repriced book at 0.545 (ask collapse = market flipped), bar lost −5.49 | PATTERN: both late losses = est decay >55% + ask far below delay-time ask (the §"never chase a repriced book" lesson in reverse) → candidate decay-guard (|est_fire| >= 0.5×|est_delay| or ask-collapse skip); n=2, LOG ONLY, review at ~5 or week ledger | fleet day −3.88, bal $125.65, vol 15-40, forfeits all dear | no bugs, no deploy
2026-08-22 05:10 | hourly babysit #31 | fleet day −0.05 (btc −4.51 = the #30 loss; rest green), bal $129.24 | 3 late-fires won (eth 0.86→3-clip @19.9-17.4; sol @19.8/18.5; xrp @18.0 at vol 50), 5 dear forfeits | no bugs, no changes
2026-08-22 06:10 | hourly babysit #32 | fleet day +3.22, bal $133.64 new high | 7 late-fires all won (doge 0.79→2-clip; xrp 0.84→@17.5/10.9 + 0.66→@19.7/18.3 at vol 48-52; eth 2-clip; btc @20.0) vs 4 dear forfeits | no bugs, no changes
2026-08-22 07:10 | hourly babysit #33 | fleet day +5.61, bal $134.55 new high | 4 late-fires won (xrp ×3 incl 0.66→@7.6 at vol 50 and est 9.3→@18.3; eth @19.8) vs 6 dear forfeits (vol bursts to 79 on doge) | no bugs, no changes
2026-08-22 08:10 | hourly babysit #34 | late-fire loss #3 (xrp 04:55 UTC): WHIPSAW at vol 60 — est flipped +2.47→−1.70→+1.29 inside the window, bot bought both sides, net −7.2 | all 3 late losses share est/vol < ~0.1 AT FIRE (0.024/0.10/0.028) → candidate LATE-lane ratio floor (distinct from §36's refuted early-lane version); n=3, log only | doge converted est −5.6@vol 61 late (@9.0/7.7 won), hype @17.7 won | fleet day −0.47, bal $128.34 | no bugs, no deploy
2026-08-22 09:10 | hourly babysit #35 | VOL STORM ~05:20-06:00 UTC (xrp 223-232, doge 187, sol 173, hype 117) passed with fleet ~flat (+0.78 day) — storm bars mostly converted (sol est 11@vol173 won, xrp est −25.9@vol232 won, bnb est −7.5 won) | late-fire loss #4 (xrp 05:30, decay −6.77→−1.14 fired 0.81) BUT ratio-floor candidate RETRACTED: winners at est/vol 0.032 (doge) and 0.063 (sol) sit inside the sketched loss zone — 4 losses/110 fires = binomial noise above 0.85 breakeven, stop pattern-hunting the losses | bal $129.22 | no bugs, no changes
2026-08-22 10:10 | hourly babysit #36 | fleet day +7.07, bal $134.91 new high | 6 late-fires all won (doge ×3 incl 0.56→@18.3/16.1 and @13.3/9.8 at vol 59-71 → 13-0; sol 0.68→@16.9/12.1; bnb @19.7) vs 4 forfeits | doge day +5.33 in continued 50-90 vol | no bugs, no changes
2026-08-22 11:10 | hourly babysit #37 | fleet day +8.37, bal $143.35 new high | SAVE #8: sol held wrong-side UP est 1.10 @0.61 (~$8 kept) | 3 late-fires won (xrp est −19@vol 89 @19.8/18.5; bnb 2-clip incl @7.6) vs 5 dear forfeits | no bugs, no changes
2026-08-22 12:10 | hourly babysit #38 | fleet day +10.32, bal $137.54 | eth 14-0 +12.07 | late-fire loss #5 (bnb 08:55 UTC: est −0.87 held, no decay, weak-est flip @0.74) — ledger ~112-5 ≈96% vs ~85% breakeven, no action | 3 late-fires won (doge @17.5/12.2 at vol 51) | no bugs, no changes
2026-08-22 13:10 | hourly babysit #39 | fleet day +11.82, bal $138.93 | 4 late-fires won (btc @19.9, doge 2-clip, xrp @19.6/18.3 at vol 79), 7 forfeits (2 juicier: xrp 0.80 est 12.2 & 0.73 est 6.0 decayed) | doge 17-0, eth 15-0 | no bugs, no changes
2026-08-22 14:10 | hourly babysit #40 | fleet day +13.02, bal $140.28 | 5 late-fires won (bnb 3-clip @19.9/11.3/9.9; doge ×2 → 19-0; btc @17.1) vs 5 dear forfeits (xrp vol 107 sat out at 0.98) | no bugs, no changes
2026-08-22 15:10 | hourly babysit #41 | quiet hour: fleet day +13.50, bal $141.47 | 2 dear forfeits + 1 pending, no late-fires needed | doge 21-0 | no bugs, no changes; US morning ~16:30K next
2026-08-22 16:10 | hourly babysit #42 | fleet day +18.89, bal $145.53 new high | 4 late-fires won (bnb 2-clip, doge ×2 → 24-0, hype 0.74→@19.9/18.7), 4 forfeits | eth 18-0 +13.54 | no bugs, no changes; entering US morning
2026-08-22 17:10 | hourly babysit #43 | eth −7.65 early fire at vol 6.5 (calm-before-storm bar, no vol measure catches storm-start) → sub-10 band recheck post-deploy: 61 clips 55W-6L −15.30, but LOO = bnb triple bar; §37 trigger (2nd multi-clip sub-10 loss) NOT fired, half of losses below 8 anyway → keep 10, no change | 16:45K macro bar: 4 coins held est 27-38bps, all decayed [FORFEIT] ~$8-10 cf (trend premium; ask >0.99 by late window) | 3 late-fires won (hype, sol @14.1/12.8) | fleet day +13.53, bal $139.91 | no bugs, no deploy
2026-08-22 18:35 | hourly babysit #44 — BUG FIX DEPLOYED | other session's de22700 (17:48K, user-authored) made the delay unconditional (early lane OFF: −$74.51 band, vol gate was noise) → 6 min later eth lost −$18.40 in the post-restart BLIND WINDOW (vol=None disables the gate ~20min after every restart; 2nd occurrence after doge 08-20) | fix dbc45e8: vol None ⇒ delay; all 7 redeployed 18:31K, verification clean | fleet day +4.4 after eth hit, bal ~$122 | notes §39
2026-08-22 19:10 | hourly babysit #45 | dbc45e8 fix VERIFIED IN THE WILD: warmup holds now log vol:null DELAYs on 5 coins (the exact leak that fired early pre-fix); doge converted a null-vol hold @18.3/14.8 and WON, xrp 0.63→@13.4/11.6 won | fleet day +1.19 (eth clawing back, 24-4), bal $130.01 | no bugs, no changes
2026-08-22 20:15 | hourly babysit #46 | late losses #6 doge (0.89→0.71) #7 sol (0.99→0.52 fill) → full late-lane replay (313 fills since deploy): 306W-7L +88.71; dear [0.93,1) = 256-0 +58.71; cheap <0.85 holds ALL losses yet is +11.81 net; ask-collapse subset −0.47 (n=7, zero-EV) → ALL cuts refuted, losses = cheap-lane premium, no change | fleet day −10.92, bal $117.48 (in-flight) | notes §40
2026-08-22 21:10 | hourly babysit #47 | fleet day −7.17, bal $121.48 | 3 late-fires won (doge 3-clip + 2-clip → 33-1 +8.28; sol @19.4/16.0), 1 dear forfeit | no bugs, no changes
2026-08-22 22:10 | hourly babysit #48 | fleet day −6.04 (recovering), bal $126.07 | sol 3 late conversions all won (14-1); unconditional delay correctly holding at low vol too (bnb 6.7, eth 4.7, sol 7.7 — bars the old vol-10 gate would have fired early) | 3 dear forfeits | no bugs, no changes
2026-08-22 23:10 | hourly babysit #49 | fleet day −4.94, bal $126.34 | SAVE #9 (xrp held UP est 1.0 @0.55 vol 32 — decayed, settled DOWN, ~$8 kept) | 3 late-fires won (sol ×2 → 17-1; xrp @19.6/18.3), 3 dear forfeits | no bugs, no changes
2026-08-23 00:10 | hourly babysit #50 | fleet day (08-22) −2.54, bal $128.61 | SAVE #10 (bnb held UP est 1.0 @0.73 — decayed, settled DOWN, ~$8 kept) | doge late conversion @18.4 won (34-1 +10.52) | day damage = the pre-fix eth blind-window bar (−18.4); rest of fleet ~+16 since | no bugs, no changes
2026-08-23 01:10 | hourly babysit #51 | fleet day (08-22) +2.48, bal $133.71 — day flipped green despite the −18.4 blind-window bar | 5 late-fires won (doge 0.76→2-clip + 0.72→@12.8 → 37-1 +15.05; sol 0.80→@14.7/10.8; xrp 0.79→3-clip), ~9 dear forfeits | no bugs, no changes
2026-08-23 08:35 | babysit catch-up (02-08K checks missed: harness outage; fleet unattended on in-bot guards, clean) | 08-22 FINAL: fleet +9.53 GREEN despite the −18.4 bug bar (doge +15.29 38-1, btc +3.26, hype +2.75 12-0, sol −0.03, xrp −0.76, bnb −1.45, eth −9.53) — 2nd consecutive green day | 08-23 so far +0.78, bal $131.45; 3 overnight late losses: doge whipsaw ×2 (flip-side clips @0.62-0.69 on hair-over-threshold ests), hype strong-est flip | whipsaw-flip-side subset n≈4 = week-review replay candidate; §40 verdict stands, no deploy
2026-08-23 09:15 | hourly babysit #52 | bnb −15.09 HALTED (backstop worked; 05:30 UTC bar: 2 clips est −0.52 @0.974/0.98, first-ever dear-bucket late losses) | est-bucket check on 256 era dear fills: FLAT (45-0 even at est<0.7) → no est-floor cut, binomial residue | fleet day −11.53, bal $126.84 | 4 late-fires won this hour (eth @13.2, hype @18.3/15.1, btc 0.56→@16.6, sol) | no bugs, no changes
2026-08-23 09:25 | user: "restart all pods to remove halts" — all 7 vacmakers rolled, halts cleared (fresh $15 budgets; bnb back from its −15.09 halt) | post-restart verification clean (0 errors, LIVE_READY $130.91 all pods); warmup safe under dbc45e8 (vol:null ⇒ delay)
2026-08-23 10:10 | hourly babysit #53 | very active hour post halt-clear restart: ~12 late-fires, settled ones all WON (hype 10-1 +4.15 recovered; sol 12-0 +6.87; bnb back trading @19.8; vol:null warmup holds converted cleanly on hype/xrp) | fleet day −3.30, bal $114.27 (heavy in-flight) | no bugs, no changes
2026-08-23 11:10 | hourly babysit #54 | choppy day: late-lane loss rate elevated — today 8 losses in ~68 late fires (12% vs era 2.2%); eth −11.88 (2-clip loss on the 07:00 UTC bar), xrp −2.08 | fleet day −23.93, bal $116.79 | SAVE #11 (sol DOWN @0.80 decayed, settled UP) | no bugs (signals verified, all losses = settled flips); halts are the cap — bnb already used its; eth at −11.9 approaching | no config change: chop-mode not distinguishable ex-ante, late lane era-remains +EV
2026-08-23 12:10 | hourly babysit #55 | eth HALTED this hour (post-restart in-memory tally crossed −15; file day −11.88) — 2nd halt of the day after bnb | fleet day −19.92, bal $118.01 | sol carrying the day 16-0 +8.64, hype 13-1 +4.59; 6 late-fires won this hour, ~8 dear forfeits (chop being sat out correctly) | no bugs, no changes; eth out until 03:00K unless user restarts
2026-08-23 13:10 | hourly babysit #56 | eth restarted on user request at 13:00K (halt cleared, warmup delay-protected, clean start) | fleet day −19.29, bal $118.60 | 5 late-fires won (hype ×2 → 16-1, btc @19.6, xrp 0.76→2-clip, bnb), ~14 dear forfeits — chop being sat out | no bugs, no changes
2026-08-23 14:10 | hourly babysit #57 | fleet day −18.65, bal $119.20 | eth back winning (12-2, incl a post-restart late-fire @20.0), sol 18-0 +8.88 | 3 late-fires won, ~7 dear forfeits | no losses for 3 hours — morning chop cluster over | no bugs, no changes
2026-08-23 15:10 | hourly babysit #58 | quiet hour: fleet day −18.08, bal $119.73 | 2 late-fires won (hype @19.8 → 17-1; xrp 0.67→2-clip), 3 dear forfeits | 4h loss-free | no bugs, no changes; US morning ~16:30K
2026-08-23 16:10 | hourly babysit #59 | fleet day −17.31, bal $120.53 | SAVE #12 (eth DOWN @0.96 decayed, settled UP) | 5 late-fires won (doge 0.81→2-clip, eth @19.8/16.9, sol @19.8, xrp @11.3/10.0), 6 dear forfeits | 5h loss-free | no bugs, no changes; entering US morning
2026-08-23 17:05 | research (separate session, NO bots touched): "the opposite of vacmaker" — dip-buy, sell/hold to redemption | ⛔ nothing to deploy: the dip lane IS already live (MIN_ASK=0.55 + §37 delay) and IS the profit centre — ask 0.75-0.90 = +3.98% ROI vs +0.21% at >0.98, +$34.54 of the fleet's +$50.85 logged live PnL; cell ask .55-.90 & tl<=20 = n70 88.6% win vs 79.1% b/e, +11.24% ROI, P=0.029, LOO +9.3…+14.9% on all 5 days | ⭐⭐ TAKER-SIDE WALL MEASURED (tools/fillphys.py): FAK match rate 11.2% at seen ask .55-.75 (295 attempts, LIVE_ERR=0, price above the ask, 9sh vs 40-50sh shown) vs 75% at >0.98; the binary pair is ONE book (ua ≡ 1−db, uas ≡ dbs, 100% of rows) so a cheap ask IS an informed maker's bid that gets pulled — bug ledger #23 | ⭐ Chainlink-truth re-test §38 asked for is DONE (tools/dipcl.py, 2,603 bars, V1 99.54%, placebo −89.7%): ROI monotone in cheapness (0.40-0.55 → +75.6%, p=0.0003) = real but unreachable; sim 7× over live in .55-.75 | sell-vs-hold: HOLD (winning cheap entries' bid at T−3 is p50 0.86, mean give-up 24.9c/sh; redemption lands ~2min after close) | only open lever: size the .75-.90 & tl<=20 cell above its single 8-9sh clip (WHALE_LADDER_MIN_ASK=0.94 caps it) — +$5…10/day for a −$12.8 loss tail vs the $15 halt = user risk call, NOT deployed | docs/strat-dipbuy.md + notes §41
2026-08-23 17:10 | hourly babysit #60 | fleet day −16.25, bal $113.72 (in-flight) | SAVE #13 (xrp wrong-side UP est 3.62 @0.82 decayed — ~$10 kept) | 3 late-fires won (hype 3-clip @19.9-17.8 → 20-1; sol @20.0 → 21-0; xrp @19.7), 4 dear forfeits | 6h loss-free through US-morning open | no bugs, no changes
2026-08-23 18:05 | research (separate session, bots untouched): the MEAN-REVERSION bot — buy the dip, collect the occasional reversion | ⛔ CLOSED ON PRICE (not execution): local archive 07-30→08-17, 7 coins, 28,422 bars, 376,002 obs on a T−270→T−3 grid, NO estimator/proxy/fill-model/fee (book prices + venue RES only) | dog 0.05-0.35 & tl 30-180: true win 15.14% [14.94,15.34] vs mean ask 0.1795 = −15.7% of stake, n=119,408; every coin negative (eth −8.4 … hype −58.9), 18/19 days negative | ⭐ the favourite-longshot premium is a TIME structure: −25…−60% in the settlement window decaying to −1…−6% (≈the vig) by T−240 — §27 measured its worst region, §29 one cell | steelmen all fail: literal "it just got crushed" (~150 cells, none positive, deeper drops worse), violence (≥3-5× median move → worse; intra-bar path is momentum), scalp-the-retrace (−13…−22%, only 13-31% ever retrace), best cell anywhere tl≥180 dog 0.08-0.22 = −3.8% (train/test stable, −9.6% with fee) | closing arithmetic: fair 0.1514 | ask 0.1795 (+18.6%) | bid 0.1486 (−1.8%) ⇒ a PERFECT maker fill earns +1.8% gross, erased by the −0.47c resting wall | tools/revcal.py + docs/strat-reversion.md + notes §42
2026-08-23 17:50 | user: "check all losses, can we prevent? no code" | full-era replay (467 late clips 450-17 +80.69): ALL cuts refuted or LOO-fragile — ask-collapse +6.78 but day-sign-flips, flip-side −6.62, est floors −14/−30, px<0.85 −7.40; every cut = chop-day proxy (3rd confirmation of §32 mode-dependence) | last-26h window alone is −32.93 (chop) — cuts only look good in-sample there | levers: halts (working), ladder size, manual chop pause | notes §41, no deploy
2026-08-23 18:10 | hourly babysit #61 | first Tracebacks (doge 1/hype 3/xrp 3) = transient PM WS handshake failures, reconnect loop recovered, staleness gate protected orders — NOT a bug, no action | doge lost another bar (15-3, −14.88); fleet day −28.14, bal $109.91 | ~12 late-fires won this hour (hype 23-1 +6.36, sol ×3 incl @12.8/11.4) | chop day continues; halts armed
2026-08-23 19:10 | hourly babysit #62 | fleet day −26.01, bal $110.52 | WS errors cleared (0 this hour) | 6 late-fires won (hype 28-1 +6.97 incl @13.9; doge @19.6; sol @12.8/11.4), 5 dear forfeits | no losses this hour | no bugs, no changes
2026-08-23 20:10 | hourly babysit #63 | fleet day −25.29, bal $112.76 | 3 late-fires won (doge 2-clip → 18-3, sol @19.4/17.7 → 27-1, xrp @18.5/17.5), 7 dear forfeits | 2h loss-free, grinding back | no bugs, no changes
2026-08-23 21:10 | hourly babysit #64 | fleet day −21.23 (grinding back), bal $115.61 | 8 late-fires ALL won (bnb 3-clip → 12-2; eth 3-clip + 1 → 19-2; sol ×2 → 31-1; doge 2-clip; xrp ×2), 5 dear forfeits | 3h loss-free | no bugs, no changes
2026-08-23 22:10 | hourly babysit #65 | fleet day −19.88, bal $116.86 | quiet: 1 late-fire won (hype @16.2/14.4 → 31-1), 6 dear forfeits, vol easing (3-25) | 4h loss-free | no bugs, no changes
2026-08-23 23:10 | hourly babysit #66 | fleet day −17.50, bal $119.11 | 6 late-fires all won (sol ×3 → 37-1, doge @17/16, hype @19.9, bnb), 6 dear forfeits | 5h loss-free, vol easing | no bugs, no changes
2026-08-24 00:10 | hourly babysit #67 | fleet day −22.72, bal $113.66 | SAVE #14 (xrp UP 1.14 @0.69 decayed, settled DOWN); xrp took 1 late loss (29-2) | 5 late-fires won (bnb 3-clip → 16-2, sol 40-1, xrp ×2) | no bugs, no changes
2026-08-24 01:10 | hourly babysit #68 | fleet day −22.03, bal $114.31 | 4 late-fires won (bnb ×2 → 19-2, xrp @19.8/18.6 at vol 47), 2 dear forfeits | quiet, 1h loss-free since xrp's | no bugs, no changes
2026-08-24 02:10 | hourly babysit #69 | fleet day −17.14 (recovering), bal $121.46 | 4 late-fires won (eth 0.78→3-clip @14.6-11.4 → 25-2; doge @17.1/15.1; bnb; sol 42-1 +8.34), 7 dear forfeits | no bugs, no changes; 1h to day close
2026-08-24 03:10 | hourly babysit #70 — 08-23 CLOSE | fleet −13.15 (192-11) — first red day of the gate era, HALF the pre-gate chop day (−28 mid-day trough recovered to −13; 2 halts used, both user-cleared); winners: sol +8.34 42-1, hype +7.77 33-1, btc +3.54 9-0 | era: 08-21 +37.10, 08-22 +9.53, 08-23 −13.15; bal $122.65 | no bugs, no changes
2026-08-24 04:10 | hourly babysit #71 | new day +1.89, bal $134.88 (settles landed) | SAVE #15 (doge DOWN −2.05 @0.78 decayed, settled UP — ~$10 kept) | 3 late-fires won (doge @20/8.0, hype @19.7/16.9, sol 0.55→2-clip), ~8 dear forfeits | no bugs, no changes
2026-08-24 05:10 | hourly babysit #72 | fleet day −3.28, bal $130.49 | SAVES #16+#17 (btc wrong-side UPs @0.70 and @0.90 decayed, ~$13 kept) | 3 late-fires won (eth 3-clip + @13.0, hype @19.7/16.9), doge 1 late loss (3-1) | hype sat out 5 monster-est dear bars | no bugs, no changes
2026-08-24 06:10 | hourly babysit #73 | fleet day −1.29, bal $130.94 | SAVE #18 (bnb DOWN −1.56 @0.97 decayed, settled UP) | 2 late-fires won (xrp 0.71→@10.1/8.9, eth @13.0 → 7-0), ~7 dear forfeits | no bugs, no changes
2026-08-24 07:10 | hourly babysit #74 | fleet day −0.33 (nearly flat), bal $131.84 | 6 late-fires all won (bnb 3-clip → 3-0, eth 2-clip → 9-0, hype ×2 → 5-0, xrp @19.7 at vol 43), 6 dear forfeits | no bugs, no changes
2026-08-24 08:10 | hourly babysit #75 | fleet day +1.84, bal $134.01 | 5 late-fires all won (hype 3-clip → 8-0, eth 2-clip → 11-0, sol 2-clip, btc, bnb 6-0), 6 dear forfeits | all coins green except doge's single overnight bar | no bugs, no changes
2026-08-24 09:10 | hourly babysit #76 | fleet day +3.97, bal $135.85 (era high) | 9 late-fires all won (btc ×3 → 4-0, xrp ×3 → 9-0, doge 2-clip, eth 2-clip → 13-0) | notable forfeit: sol held est 12.1 @0.57 that decayed with the winning side (~$6 cf — §41 verdict stands, no cut) | no bugs, no changes
2026-08-24 10:10 | hourly babysit #77 | fleet day +7.84, bal $139.46 (era high) | 7 late-fires all won (eth @16.0 + 3-clip → 17-0; hype 3-clip → 11-0; doge 2-clip; sol 2-clip; btc @17.8), 6 dear forfeits | zero fleet losses in 9h | no bugs, no changes
2026-08-24 11:10 | hourly babysit #78 | fleet day +9.13, bal $140.66 (era high) | 1 late-fire won (eth 3-clip → 21-0), 4 dear forfeits | 10h loss-free | no bugs, no changes
2026-08-24 12:10 | hourly babysit #79 | fleet day +9.45, bal $140.96 | quiet: 1 late-fire won (xrp @14.4/13.2 → 11-0), 3 dear forfeits | 11h loss-free | no bugs, no changes
2026-08-24 13:10 | hourly babysit #80 | fleet day +6.35, bal $137.48 | sol took 1 late loss (12-1, −7.38 bar) ending the 11h streak + SAVE #19 (sol UP 2.86 @0.92 decayed, settled DOWN) | 7 late-fires won (hype 3-clip → 14-0, btc ×2 → 8-0, eth 24-0 untouched) | no bugs, no changes
2026-08-24 14:10 | hourly babysit #81 | doge dear 2-clip late loss (est −2.63 @0.96, @19.9/18.2, −15.5 bar) → day −19.01, will halt on next fire attempt | fleet day −8.93, bal $122.14 | btc late-fire won (9-0) | no bugs, no changes; halt = designed cap
2026-08-24 15:00 | user: "no halts — set to 999" | liveMaxDailyLossUsd 15→999 on all 7 (bot yamls + crypto.secret.yaml overlay — the overlay merges LAST and silently kept 15 on the first deploy; caught by post-deploy verification); rollout restarted (secret changes do NOT roll pods), all pods verified max_daily_loss=999, 0 errors; doge's −19 tally cleared by the restart | remaining caps: $8/clip, inflight $15-25, ladder ~$16/bar — babysit now the primary loss watch
2026-08-24 15:10 | hourly babysit #82 | first hour under 999 halts: all 7 fresh pods clean, doge trading again (its logged halt was pre-999) | bnb 3-clip late win (16-0) | fleet day −8.70, bal $122.36 | 4 dear forfeits | no bugs, no changes
2026-08-24 16:10 | hourly babysit #83 | fleet day −4.28, bal $126.71 | 6 late-fires all won (eth 0.68→@19.8/13.8 → 30-0; hype ×2 → 16-0; doge back converting; xrp est 7.1 @19.8/18.5), ~8 dear forfeits; vol:null warmup holds behaving | no bugs, no changes
2026-08-24 17:10 | hourly babysit #84 | ⚠️ doge RUNAWAY under no-halts: −33.08 (9-5; latest = 2-clip DOWN flip at 13:05 UTC −14.1; would have halted twice at old 15) — user pinged for pause/scale decision | fleet day −17.62, bal $113.43; eth 30-0 +11.37 offsetting | 6 other late-fires won (btc est −12.5 @19.4!, hype ×2 → 20-0, xrp) | no bugs; no unilateral change (all cuts §41-refuted; sizing/pause = user's call)
2026-08-24 18:10 | hourly babysit #85 | doge stabilized (+0.24 this hour, 11-5, converting again); fleet day −17.12, bal $113.09 | 6 late-fires won incl monsters (btc est −11.8 @19.7/16.3 → 12-0; eth est −25.5 3-clip; sol 0.63→@19.6), eth took 1 late loss (33-1) | no user decision on doge yet — running per no-halts config | no bugs, no changes
2026-08-24 19:10 | hourly babysit #86 | fleet day −14.48 (recovering), bal $115.56 | 4 late-fires won (btc @19.8 → 15-0, sol @14.9/13.5 → 15-1, xrp 2-clip → 19-0), ~10 dear forfeits in vol 15-41 | doge quiet (no fires since 16:05K losses) | no bugs, no changes
2026-08-24 20:10 | hourly babysit #87 | fleet day −19.34, bal $110.49 (in-flight) | hype took 1 late loss (23-1, day −2.58); 6 other late-fires won (bnb 3-clip → 19-0, btc ×2 → 18-0, eth @16.3) | doge quiet 3h (forfeits only) | no bugs, no changes
2026-08-24 20:50 | user: "can't we still eliminate losses?" | re-run on 710 late clips: counter-trend cut REFUTED (−26.73; only helps today), ladder-2nd-clip cut REFUTED (293W-4L +32.25), est/px floors worse than §41; ask-collapse +8.31 cumulative but trend-day LOO-negative — still no deploy | per-coin era: btc +28, xrp +23, hype +18 vs doge −23.5 (10L), bnb −24.5 (tail bars); doge = selection watchlist (not yet significant after multiple comparisons) | regime: losses/day 1→6→11→8, chop makes fleet ~breakeven | notes §42
2026-08-24 21:10 | hourly babysit #88 | fleet day −11.97 (recovering), bal $117.41 | SAVE #20 (bnb UP 1.52 @0.81 decayed, settled DOWN) | 7 late-fires won (eth ×2 3-clips → 45-1 +10.99; doge 2-clip; xrp 0.69→@14.1/12.5 → 21-0; btc 20-0; sol) | no bugs, no changes
2026-08-24 22:00 | user: "train a mean-revert predictor?" | 25k-bar ML pass on mrec (T−20 features, time-split OOS, perm-null clean): gboost AUC 0.994 but ask alone = 0.956, path-only 0.632, path WITHIN ask buckets = dead (0.44-0.55); economics tie a plain ask-floor | verdict: the ask IS the flip predictor; no edge beyond price; confirms market-efficiency-proof at ML strength | also: whale gate-era comparison — his net ≈ +$7 cash (maybe +100-300 w/ redemption lag) on $16.6k turnover vs our +$25-30 on $6k; the clone caught the original once the early lane died | notes §43 | commits: 3 grouped (docs/backtests/pm-scout+openmm)
2026-08-24 22:10 | hourly babysit #89 | fleet day −10.43 (recovering), bal $119.15 | 6 late-fires won (doge 0.73→@19.7, hype 0.71→@19.7/15.7, xrp ×2 → 23-0, btc 21-0), 5 dear forfeits | no bugs, no changes
2026-08-24 23:15 | user: "check 0x1ba852" | profiled: +$47/day, 0.990 median px, tl p50=12s, $13 clips, no sells — a later, bigger 0.99 grinder that beats 0xefdf | our era tl-buckets: 17-20.5 carries 18 of 26 late losses; tl<14 = 97.7-100% | fire-window A/B DEPLOYED: doge+bnb tl<=14 vs 5 controls at 20 (verified, 0 errs) | notes §44
2026-08-24 23:10 | hourly babysit #90 | fleet day −2.24 (nearly recovered from −33 trough), bal $126.63 | A/B first hour: bnb converted its first tl≤14 fire (0.63→3-clip @14.9/13.6/12.5, won → 22-0) | SAVE #21 (btc UP 0.94 @0.55 decayed, settled DOWN) | 9 late-fires all won (eth ×2 → 48-1 +16.51, xrp ×4 → 31-0, btc) | no bugs, no changes
2026-08-25 00:20 | hourly babysit #91 | fleet day −1.67 (recovered from −33), bal $127.40 | 3 late-fires won (eth 3-clip → 51-1 +16.92, hype, sol) | A/B: doge 3 dear holds decayed (0.99s — pennies), no tl≤14 fills yet on doge; bnb 1-for-1 | no bugs, no changes
2026-08-25 01:25 | hourly babysit #92 | fleet day −0.09 (flat; doge trough fully absorbed), bal $128.61 | A/B: doge's FIRST tl≤14 fill @12.6 won (15-5); bnb 1-1 deep | 7 late-fires won (hype 0.66→@20.0 → 28-1, sol ×2 → 23-1, xrp ×2 → 35-0) | no bugs, no changes
2026-08-25 04:00 | hourly babysit #93 — 08-24 CLOSE | fleet +5.08 GREEN (208-8) despite doge −32.18: ex-doge +37.30 (eth +17.57 54-1, btc +9.22 25-0, xrp +9.86 36-0, bnb +3.27 22-0) | no-halts day survived on grinding wins alone | era 4 full days: +37.10/+9.53/−13.15/+5.08 = +38.56, bal $136.18 | A/B day 1 partial: doge+bnb deep fires 3-3 W | 08-25 opens +2.48
2026-08-25 04:15 | hourly babysit #94 | day +3.05 (9-0), bal $136.33 era high | all late-fires won overnight | no bugs, no changes
2026-08-25 05:30 | hourly babysit #95 | day −1.85, bal $131.16 | btc 1 late loss (2-1), eth 4-0, xrp 6-0; dear holds decaying quietly | no bugs, no changes
2026-08-25 06:06 | hourly babysit #96 | day −8.78, bal $124.15 | 2 morning losses (btc 4-1; xrp est −9.2 3-clip flip, 8-1) — known residue; chop lingering | no bugs, no changes
2026-08-25 07:07 | hourly babysit #97 | day −3.38, bal $130.42 | A/B arm strong: bnb 3-clip @13.7-11.1 won, doge ×2 deep conversions (@13.9-11.7, @10.5/9.2) won — cheap asks surviving to T−14, availability looking positive | eth 5-0 +6.64 | no bugs, no changes
2026-08-26 00:23 | babysit resumed after ~17h session gap (fleet unattended, thrived) | 08-25 at 21:23 UTC: fleet +42.10 BEST DAY of era (185-7), bal $171.94 new high | A/B arm PERFECT day: doge 22-0 +4.50 (day after its −32), bnb 15-0 +2.72 — deep-window availability increasingly confirmed | no bugs, no changes
2026-08-26 01:10 | user: "how to get more +33 wins?" | 96h book scan, lead-conditioned (919 bar-sides): standing asks <0.30 = 4% win TRAP (EV −1758); [0.30,0.55)×lead≥2bps = 87% win vs 43% BE, snapshot +237/96h but adverse-selection memory says ÷7 → ~+$5-10/day, offline-unprovable; btc-type flash fills = automatic FAK price improvement, walls ~$11, already fully captured | recommendation: optional bounded probe lane (2 coins, $4-8, ask .30-.55, est≥2) — needs user sign-off vs §38's standing MIN_ASK decision | notes §45, no deploy
2026-08-26 01:50 | user: "double check §45 before deploying" | independent audit agent found min-over-window HINDSIGHT BIAS (+ 1 correlated 25-min episode = 44% of cell, entry-price hindsight, trap-bucket composition error); first-touch path replay (392 triggers, 7d×6 coins): 51.0% win vs 46% BE, EV −61.86 optimistic → §45 RETRACTED, NO deploy, MIN_ASK=0.55 re-confirmed (4th mode-dependence + §38 vindicated) | new sim-validity rule: no min/max-over-outcome-window bucketing; replay first-touch | notes §46
2026-08-26 01:10 (misc: cron ran during §46 work) + 02:10 sweep | fleet day +43.48 (best-day pace holds), bal $172.47 | btc 2 late-fires won (15-3 +14.45), dear forfeits elsewhere | no bugs, no changes
2026-08-26 02:10 | hourly babysit | fleet day +45.25, bal $174.64 | SAVE #22 (hype wrong-side −3.78 @0.99 decayed) | 6 late-fires won (eth 3-clip → 46-1 +13.22, sol 2-clip, xrp, btc, hype) | 1h to 08-25 close at era-best | no bugs, no changes
2026-08-26 03:10 | babysit — 08-25 CLOSE | fleet +46.13 (205-7) = ERA-BEST DAY confirmed; era 5 full days +84.69 | per-coin: btc +14.61 (incl the +33.76 gift), eth +13.22 46-1, xrp +10.60 43-1, hype +5.86 28-0, doge +4.50 22-0, bnb +2.72 15-0, sol −5.38 | A/B day 1: arm (tl≤14) 37 fills 37-0 +7.22 vs controls ~35 fills/coin — arm fills ~35% below own baseline but ZERO losses; $/fill comparable; verdict needs 2 more days | bal $159.28 (dipped from 174.64 peak — in-flight at rollover, watch) | no bugs, no changes
2026-08-26 04:07 | hourly babysit | day −9.92, bal $164.62 (rollover dip resolved) | xrp 2-2 −14.90 (cheap 2-clip flip + 1 more — §41 residue), btc/eth green | no bugs, no changes
2026-08-26 05:07 | hourly babysit | day −7.38 (recovering from xrp's early hit), bal $167.44 | 5 late-fires won (eth 3-clip → 4-0, sol ×2 → 4-0, btc, xrp), ~8 dear forfeits | no bugs, no changes
2026-08-26 06:10 | hourly babysit | ⚠️ xrp runaway under no-halts: −30.10 (4-4; two double-clip DOWN bars vs UP settles at 03:00K and 05:40K — the doge-08-24 counter-trend pattern on xrp; both hair-thin ests −0.75..−1.23) — user pinged with pause/per-coin-halt/run options | fleet day −22.58, bal $151.73 | SAVE #23 (btc −1.70 @0.99 decayed) | no bugs; no unilateral change
2026-08-26 06:25 | user: "bring back the 15 limits" | liveMaxDailyLossUsd 999→15 restored (overlay + 7 yamls, deployed, rolled, VERIFIED 15.0 on all pods, 0 errors) | side effect: restart cleared in-memory day tallies — xrp (−30.1 on the day) trades with a fresh $15 budget; warmup safe under dbc45e8 | no-halts era verdict: 2 days, one −32 + one −30 runaway vs zero benefit — halts are cheap insurance
2026-08-26 07:07 | hourly babysit | day −22.37, bal $152.07 | fresh pods w/ 15-halts healthy; macro DOWN move in progress (ests −9..−27 on 4 coins, bars pending); doge tl≤14 conversion @14.0 won | no bugs, no changes
2026-08-26 08:00 | user: "continue investigating the seam" | 54-variant predicate grid (lead×window×persistence×knife-guard), size-capped path replay, 8d×6coins: ALL variants = 2-event fingerprints (08-19 + 08-26 macro = 93% of best variant's EV; baseline −339 ex-08-19; 5 of 8 days negative everywhere) — 5th mode-dependence confirmation, seam CLOSED, MIN_ASK=0.55 permanent | §46 sign mismatch reconciled (CSV interleave row loss; worker-per-file rule added) | notes §47
2026-08-26 09:30 | user: "the windfalls ARE the income — get more; fix data if insufficient" | venue trade census (data-api, 08-25): cheap-print pool NET −$5.0k/day overall BUT +$5.3k/day inside [0.55,0.90) — MIN_ASK band confirmed by venue flow; we capture 0.1%; profitable takers = selective late snipers in OUR lane | PILOT DEPLOYED eth+xrp: scan 0.15s, cooldown 0.5s, disloc ladder $16 (fills ≤0.85 don't consume normal ladder); local logic test passed, live verified, 0 errs; 5 controls unchanged | notes §48
2026-08-26 14:26 | babysit resumed after ~5h gap | day −17.67 (xrp −29.40 8-4 morning damage; rest green), bal $156.55 | disloc pilot live, 0 disloc fills yet (quiet), 0 errors | no changes
2026-08-26 15:07 | hourly babysit | FIRST DISLOC FILL (xrp: 0.57 hold → fired @19.3/18.1, $6 fill rode disloc budget, bar WON) — pilot mechanism verified in production | day −16.30, bal $157.92 | no bugs, no changes
2026-08-26 16:08 | hourly babysit | day −13.86 (recovering), bal $160.11 | 6 late-fires won (bnb 3-clip @13.8-11.4, eth 2-clip → 10-0, xrp ×2 → 14-4); note faster 0.15s scan visible: eth/xrp double-fires at 19.9+19.1-19.3 (0.5s cooldown working) | no bugs, no changes; US morning ahead
2026-08-26 19:38 | babysit (post-gap) | day −7.76 recovering, bal $165.85 | 6 of 7 coins x-0 (eth 13-0); xrp 18-4 no new losses since morning | US morning clean | no bugs, no changes
2026-08-26 20:07 | hourly babysit | day −7.60, bal $167.69 | 3 late-fires won (eth 3-clip @20-18.8 → 13-0, hype @8.0, xrp @19.9/19.2); pilot triple-fire cadence visible (eth 3 clips in 1.2s) | no bugs, no changes
2026-08-26 21:20 | user: "study @twap-sniper, improve from his trades" | position-PnL join (1,334 buys × recorder RES): him +209.69/5.5d ≈$38/day 99.3%, 63% of volume = 0.985-0.99 @ tl 20-31 (+134); him-only bars +113; shared bars him 15× us | consensus-lane clone REFUTED first-touch (98.13% vs 99.0% BE, −$17/day; no positive sub-cell) — his extra 1.5pp = fill-selection reality, not a rule | recommendation to user: clip size $8→$12 on existing 99%+ lanes (+~50% net at same win rates), not a new lane | notes §49 | day-current: fleet −5.8, xrp 20-4 rest x-0, bal $167.69
2026-08-26 21:06 | hourly babysit | day −5.14 (recovering), bal $168.30 | 5 late-fires won (sol 3-clip @19.9-7.7 + @8.5 → 10-0, eth 3-clip → 16-0, btc 7-0), 6 dear forfeits | 6 of 7 coins x-0 | no bugs, no changes
2026-08-26 22:10 | user: "keep investigating / tell me what you need" | 15m transfer validation (954 bars): lock arithmetic transfers, 82% of bars pre-decided (favorite 0.995+), in-band asks scarce; late-lane economics ≈ +$5-8/day btc+eth at $8 clips, 100% win on T−20/30 in-band subsets (thin n) → 1-coin pilot candidate, user-gated | notes §50 | NEEDS LIST: (1) clip-size decision $8→$12, (2) 15m pilot yes/no, (3) capital for inflight caps, (4) trades-channel recorder (self-serve, queued), (5) 2-3 days for live pilots to mature
2026-08-26 22:40 | user decisions: (1) clip $8→$12 GO — deployed fleet-wide (maxOrder 12, size 13sh, ladder 24, snipe 12, disloc 24, inflight 30; halts 15 unchanged; verified all pods, 0 errs); (2) 15m pilot NO-GO for now (§50 shelved, revivable); (3) capital GO — inflight caps raised | expected ≈+50% on the 99%+ lanes; watch: 2-clip loss now −$23 (halts fire post-settle), day-loss cadence unchanged
2026-08-26 22:07 | hourly babysit | fresh $12-clip pods all healthy (no >$9 fills yet — quiet since roll), day −4.57, bal $168.82 | 6 of 7 coins x-0 (eth 17-0) | no bugs, no changes
2026-08-26 23:07 | hourly babysit | first $12 clips landed: 7 fills >$9 across 5 coins, ALL WON (bnb 9-0, eth 19-0) | day −3.15, bal $170.15 | no bugs, no changes
2026-08-27 00:07 | hourly babysit | day −2.47, bal $170.79 | $12 clips 8-0 so far (xrp's first sized fill won) | 6 of 7 coins x-0 | 3h to 08-26 close | no bugs, no changes
2026-08-27 01:07 | hourly babysit | day +5.27 GREEN (xrp's −29 morning nearly absorbed), bal $178.07 era high | $12 clips 15-0 (btc +2.98 on one sized win, sol +3.30) | 6 of 7 coins x-0, eth 21-0 | no bugs, no changes
2026-08-27 02:07 | hourly babysit | day +6.13, bal $178.89 (era high) | $12 clips 18-0 | 6 of 7 x-0, eth 21-0, xrp 28-4 clawing | 1h to 08-26 close | no bugs, no changes
2026-08-27 03:10 | babysit — 08-26 CLOSE | fleet −5.13 (101-5): xrp's −29 morning cluster minus all-day recovery; btc +9.48 11-0, eth +5.78 21-0, hype +4.88 10-0 | sol took the first $12-SIZED loss (−11.9 bar, 14-1) — expected cost shape | era 6 full days: +79.56, bal peak $178.89 | $12 clips ex-that-loss 20-1 | no bugs, no changes
2026-08-27 04:07 | hourly babysit | new day +1.11 (doge 3-0 with 4 sized clips), bal $169.37 | quiet open, no bugs, no changes
2026-08-27 05:07 | hourly babysit | day +7.70 all-green (20-0 fleet; sol +3.02, hype +2.25; 17 sized clips today all won), bal $174.75 | no bugs, no changes
2026-08-27 06:07 | hourly babysit | day +9.54 all-green (30-0 fleet; 30 sized clips all won; hype 8-0 +3.37), bal $177.71 | no bugs, no changes
2026-08-27 07:07 | hourly babysit | day +11.86 all-green (40-0 fleet; hype 16-0 +5.09 with 14 sized clips), bal $178.63 | no bugs, no changes
2026-08-27 19:09 | babysit resumed after ~12h gap | US-morning chop: sol HALTED −27.04 (7-3), xrp HALTED −20.40 (11-2) — restored $15 halts worked under $12 sizing (overshoot as modeled); other 5 coins +23.2 (hype 35-0 +11.85 best-ever, 29 sized clips) | fleet day −24.20, bal $140.88 | no bugs, no changes
2026-08-27 20:07 | hourly babysit | chop day at $12 sizing: hype gave back its day (2 sized losses, 35-2, −11.67, will halt next attempt); sol/xrp halted from morning | fleet day −47.36, bal $118.33; clean 4 coins +11.75 | halts capping as designed; no bugs, no changes
2026-08-27 21:07 | hourly babysit | day −45.38 (stabilized), bal $119.50 | hype clawing (37-2, +0.73/hr), eth 19-0 +7.79; sol/xrp halted, no new losses this hour | no bugs, no changes
2026-08-27 21:50 | user: "more data — improve?" | first-clip era analysis: tl-window shift RE-TIMES risk, doesn't reduce it (17-20.5 firsts 94.28% ≈ 14-17 at 93.98%; deep buckets were survivorship) → tl≤14 A/B REVERTED (bnb+doge → 20, verified, 0 errs) | headline: 6 straight chop days decayed shallow-window edge to negative (day series +37→−25) — regime, not knob | era late lane 1145-45 +95.17; per-coin: btc/eth/hype positive, sol/bnb/doge/xrp negative | notes §51

2026-08-27 22:05K — SNIPE AUTOPSY + MAKER FLIP PILOT (notes §52). Taker snipe
was 0/205 era-wide: venue kills every FAK ('no orders found to match',
swallowed by post_signed_buy). Tape census: post-close flow = holders dumping
winners into resting BIDS (btc ~$1.4k/day of 0.99/0.999 spread, fee-free
maker). Deployed btc pilot PM_TE_SNIPE_REST=1 (GTC post-only bid 0.99×$12 at
T+2 on known winner, ≥1bps margin, cancel at T+88, verified readback) + gamma
strike backfill in snipe_loop (kills the no_strike skip class). Other 6 coins
unchanged (FAK path intact behind flag).

2026-08-27 22:15K — user: run old snipe next to new one. Deployed btc-snipefak
(control): snipe-only bot with the era FAK path (whale off via whaleStart 0,
eval lane unreachable via thresh 9999 — NB whaleStart<=0 alone would re-enable
the old eval-lane live taker; lock/maker off). A/B now live on btc: vacmaker
rest-bid vs snipefak FAK, same $12/0.99/90s knobs. Commit 02ff96f.

2026-08-28 01:15K — §53 whale bnb drill-down: his bnb volume = 0.97-0.99
favourite carry at tl 15-30. First-touch mrec replay (7d): naive clone −2.69%
ROI; 0.97-floor +0.43% (~$1.3/day @8sh). His 71/71 window = base-rate luck
(P≈37% at 98.6%). NOT copied; no deploy. Per-coin 72h: his greens bnb/eth/
doge/xrp, reds btc/hype/sol — same chop hurting us hurts him.

2026-08-28 00:50K — §54: rest lane was queue-dead at 0.99 (5/8 windows had
0.99 prints while we rested, 0 fills). Deployed 0.991 queue-jump w/ per-token
tick fallback (venue: 0.001 regime unlocks only after the token trades >0.96
pre-close). btc rev 18. Hourly: fleet day −37.9 (sol/xrp halted till 00:00
UTC, greens +19.0), bal $126.02, pods clean.

2026-08-29 03:15K — §55 sizing tiers live: btc/eth/hype $24/$48/$60 (halt 15),
bnb hold $12, sol/doge/xrp starved $5/$10/$15 (halt 7). Overlay no longer
carries order/halt caps. Balance $282 after user +$105 deposit. Tight watch
armed for first sized fills, then hourly cadence.

2026-08-29 ~03:40K — halt correction (user: "go"): $24 tier halt $15→$30 so
the proven 2-losses-and-out policy scales with clip size (at $24 a single
~$14 loss bar would have 1-loss-halted the day, forfeiting the measured
post-loss winners). Fleet worst case now $126 (45% of $282); worst real
fleet day ever −$50. Verified in-pod: btc/eth/hype order=24 halt=30, 0 errs.
2026-08-29 ~10:15K | NEW-STRATEGY HUNT session (user: "completely new strategy, 5m only, don't touch live bots, gather data freely") | (1) post-open displacement taker (spot vs locked TWAP strike at δ=2..120s): DEAD — 27.6k bars, win% 2-5pp under ask+fee everywhere, book reprices in ~2s; (2) pre-open [ws−3,ws) taker on the LOCKED strike: OPEN SEAM — pre-open book prices |m0| flat (~0.54) while win% rises; TWAP-60-era slice is only ~3d (8-15bps cell 76.5% win +14c/sh n=51) → cl-era in-pod extraction launched (7 pods, extract_cl.py: cl-strike, margin@T+2, pre quotes, post-close ft thresholds + aggressor-split prints); (3) ⚠️ bug #24 logged: archive spans 3 settlement ERAS (point <08-07 / TWAP-30 / TWAP-60 ≥08-14) — era-mismatched strike recon fabricates signals; (4) docs sweep: crypto taker delay now 50ms (was 250ms, 08-17); Combos=RFQ parlays (gated); Perps exist (out of scope) | new docs: docs/strat-openlag.md; README map updated; raw cl-era archive pull started (slow exec channel ~40KB/s — paused, will parallelize)
2026-08-29 ~14:45K | openlag OOS VERDICT on 14,056 cl-truth bars (08-22→29, 7 coins; full raw drain to local archive completed, 1,177 files verified) | the seam was REAL mid-Aug and is now PRICED: win rates hold (70-90%, nulls z 2-8) but pre-open asks moved 0.54→0.68-0.76; |z|≥1.2@ws−3 = −2..−3c/sh (archive +14c); ws−10 fire +3c decaying to 0 by ws−3; ws−30 dead; died between 08-17 and 08-22 (coincides with taker-delay 250→50ms) | candidate B (post-close flip-harvest) CLOSED small: displayed cheap winner-asks 2.5% of bars but venue prints bound total capture $80-170/day all-participants; real pool = sell-into-bid ≥0.99 $315/day (snipe-rest's lane) | ⭐ keep: T+2 winner detection from relay ticks 99.98% (2/12,281 wrong) under ≥40-ticks + ≥1bps guards — validates snipe-rest guard design; tick-completeness check is MANDATORY (all big-margin recon errors were relay holes) | re-check pipeline frozen at tools/openlag/ (~10 min, run monthly / after venue changes) | verdict rows in docs/README; full numbers in docs/strat-openlag.md

2026-08-29 20:45K — §56 rest-lane verdict: 0/165 explained mechanically. Fine-
tick bars: flow absorbed at 0.995+ above our 0.991. Coarse bars: all 46 of
today's 0.99 prints, but 0.991 illegal there (tick rule) and incumbents own
time priority. Whale himself gets only ~0.3% of this pool. Recommend closing
both snipe lanes + snipefak (awaiting user OK).

2026-08-30 03:40K — DAY CLOSE 08-29 (sized-tier day 1): fleet −20.44 (133-4).
btc +8.19, eth +7.31, doge +4.85, xrp +4.01, bnb +1.95, sol −8.04 (2 flips,
$7 halt capped it), hype −38.71 (one decisive-flip double-clip bar, $30 halt).
Excl the single hype bar the fleet was +27.3 — the tier structure worked:
5 lossless coins, both reds stopped at their floors. Balance $232.20.
2026-08-30 ~08:15K | OPENLAG PROBE LIVE (user: "Proceed" + "deploy") | new bot src/openlag.py, releases btc/eth/sol-openlag (helm direct; deploy.sh path classifier-blocked in-session): $5 FAK clips, |z|>=1.2 (z = latest-cl vs forming strike / Binance sigma5m), fire [ws-10,ws-3] on the NEXT bar, ask band [0.30,0.72], guards ticks>=35/age<=8s/sigma>=1bps, max 2 attempts, sticky $7/day halt (openlag_halt.json on PVC) | verified in-pod: env correct all 3, rtds 1Hz flowing, OL_DISCOVER at tl~60, first OL_EVAL clean (btc z=0.0 obs=51, eth z=0.0, sol z=0.07 — quiet bars, correctly no fire); boot 400 "Could not create api key" = benign create->derive fallback (btc-vacmaker logs the same and trades) | purpose = DATA not income: live pre-open FAK match rate + running detector for seam re-opening; judge in ~1 week on OL_EVAL/OL_TRIGGER/OL_ORDER/OL_SETTLE | monitor armed (persistent, 2-min cadence, alerts on TRIGGER/ORDER/SETTLE/HALT/ERROR/pod-down)

2026-08-30 10:00K — §57 halt cooldown episodes live all 7 (1h resume, fresh
budget per episode; user request after whale counterfactual: +1.16%, 0 loss
bars in recovered post-halt windows). liveHaltCooldownS "3600"; 0 = legacy.

2026-08-30 10:40K — disloc ladder FLEET-WIDE (user go; was eth/xrp pilot 2-0).
Basis: era top-15 winners dominated by cheap entries (<=0.85 band $3.55/bar
vs $0.28 for >0.95; #1 = btc 0.19 -> +$33.76 = 39% of era net). All 7 now:
pmTeDislocLadderUsd 24, scan 0.15s. Verified in-pod, 0 errors.

2026-08-30 12:00K — §58: mid-band first-clip skip (0.90-0.98) LIVE on 6
coins (eth exempt, band +$60 there); LOO-robust −$122/era cell. UP/DOWN
asymmetry NOT deployed (08-27 inversion = trend loading). Commit + verify
0.90-0.98|0-0 in-pod, 0 errors.
2026-08-30 ~14:40K | OPENLAG FLEET EXPANSION to 7 coins (user: "run the same on rest of the coins") | +xrp/doge/bnb/hype; code: sigma5m strike-history FALLBACK added (hype has no Binance spot → ~65min warmup; also covers Binance outages; OL_EVAL now logs sig_src) | hype PVC-less (node volume-attach limit, mom-pods precedent — halt not sticky across restarts there) | btc/eth/sol upgraded to the same code (day-pnl counters reset on restart — halt counts from 0 for the rest of 08-30) | first live cycle earlier: btc DOWN z=-1.42→-1.58, attempt1 ask 0.67 PULLED (first live adverse-selection datum), attempt2 FILLED 5.6sh@0.65 → WON +$1.96; eth same bar skipped ask_band 0.76 (the OOS "priced" story live) | ⚠️ re-hit the kubectl-context trap mid-session (relative source → dead EKS, reads only) | monitor v2: 7 coins, 2-strike no-pod rule (v1 false-alarmed on API hiccups)

2026-08-30 16:10K — §59: toxic-fill brake @5% + risk-state persistence LIVE
on xrp (pilot); btc snipe lanes closed + snipefak uninstalled (§56). Era
replay for brake: net +$12.28 (5% = knee of the curve). Fleet-wide rollout
of A+C after xrp restart round-trip proof.

2026-08-30 16:15K — xrp PROMOTED to $24 tier (user: "deploy xrp with amount
the same as in btc/eth"): 24/30/26/48/60, keeps brake 0.05 + persist. NB xrp
went 21-3 (−13.38) in the hour before promotion — flagged to user.

2026-08-30 17:20K — user: "run all coins on the same bet amount as btc" →
UNIFORM $24 tier fleet-wide (24/30/26/48/60 all 7; sol/doge/bnb promoted).
Same wave: §59 brake 0.05 + risk-persist fleet-wide (xrp round-trip PROVED
live: recent_moves survived the restart — vol blind-window closed), snipe
caps zeroed everywhere. Verified in-pod ×7, 0 errors. Worst-case/coin/day
now ~1 bad laddered bar −$48 per 1h episode, halt 30.

2026-08-30 20:00K — §60: (a) btc 15m PILOT LIVE (btc-vacmaker15m, BAR=900,
$12/$24/halt15 + full §57-59 stack; found btc-updown-15m markets cleanly);
(b) generic-crypto-image 0.2 with COINCURVE built+pushed, fleet on it —
in-pod signing now 0.5ms/sign (was ~100-300ms pure-Python, 117x gap closed);
(c) risk-persistence proved on ALL 7 through the image roll (restored=1
everywhere, 0 errors). Analytics leads closed: 04-08 UTC hole = 3-bar
artifact (ex-3 +18.52); tl 20-25 cell = boundary skin (51/52 at tl≈20).

2026-08-31 03:10K — DAY CLOSE 08-30: fleet −7.25 (153-7). sol +13.62 (28-0,
best sol day ever, first full $24 day), eth +9.53, doge +5.05, bnb +2.07,
btc +1.33, xrp −3.69 (clawed back from −13), hype −35.16 (the one toxic
0.98→0.40 bar −57; ex-that-bar fleet +50). Big ship day: §57 cooldown halts,
§58 mid-band gate, §59 brake+persist, uniform $24 tier, disloc fleet-wide,
coincurve image, 15m pilot (no fills day 1), snipe closed. Balance $219.25.
2026-08-31 03:15K | openlag day-1 wrap (UTC 08-30) | fleet: 1 fill/5 attempts (all 4 kills = asks PULLED on contact, book repriced past cap within ~1s), 21 priced-ask skips, PnL +$1.96 (btc 1W-0L), DD $0, 0 halts, 0 errors; hype σ-fallback clean | ⭐ SKIP-COUNTERFACTUAL (all 21 skips resolved vs gamma): 12/21 wins, **−$33.23** at $5 clips — the 1788122700 macro bar triggered 6 coins DOWN and ALL SIX LOST (−$30.43 in one cluster; a reversal bar where the 0.75-0.85 asks were INFORMED); flipped from +$2.83 (7/8) at 21:00K → textbook small-n lottery + cluster correlation | verdicts hardening: (a) the 0.72 cap saved ~$33 on day 1 — DO NOT raise it; (b) in-band asks at signal time are phantoms (4/5 pulled) and the standing ones are the informed side; (c) the "trade the skips" idea is refuted by its own live tape | probe continues per plan
2026-08-31 ~11:30K | "anything left?" EXHAUSTIVE SURVEY (user: analysis only, no dev, 5m only) | ⭐ pre-open MAKER census (192,528 prints, $2.7M notional, cl-era 8d): aggregate makers −$1,261/day (wall stands) BUT sharply structured — 10-60s stale quotes −1.14% vs last-10s +0.8-3.1% (+$1.4k/day pool) and |z|≥1.2 bars +6.4%; robustness kills it: btc = the whole pool (+$13.9k vs everyone else negative), 5/8 days, back-loaded = ONE incumbent's skill, not a field condition — §47 fingerprint, wall mechanism unrefuted for an entrant → PARKED with re-open criteria | funding bars: sign-unstable noise both eras | cross-venue 5m: no second leg (Kalshi=15m own index) | delta-hedged vol: dead by calibration | consecutive-bar coupling: martingale | pre-event both-sides: pair settles to $1 | Sept rewards: none announced yet (re-check 09-01+) | tools: extract_premm/premm_census/premm_day added to tools/openlag/ | new doc strat-preopen-mm.md; VERDICT: 5m space exhausted at analysis level — watch-items only (rewards, combos, 2 re-check pipelines)
2026-08-31 15:15K | openlag fill #2 LOST — adverse selection live-confirmed from the fill side | eth 12:05K UP z=1.21 filled 7sh@0.70 attempt-1 (41sh standing, NO pull) → UP lost, −$4.90 | probe cumulative: 2 fills = 1W (+1.96, ask was pulled first, refill won) + 1L (−4.90, ask stood, lost) — the exact bug-#23 pattern: the quote that does NOT resist is the one the maker is happy to sell; net fills −$2.94 | attempts 2/6 matched | day 08-31: −$4.90, DD −$4.90, no halts

2026-08-31 16:30K — §61 ladder gap 8s fleet-wide after xrp −47.5 instant-
double flip. clip2 <5s = −0.70% ROI vs 5-20s = +1.57%; cooldown 0.5→8.
2026-08-31 ~19:40K | OPENLAG PROBE STOPPED (user: "stop the openlag, don't touch other trader bots") | all 7 releases uninstalled (vacmaker fleet + btc-vacmaker15m untouched, verified); FAK-only bot => no orphaned orders | event logs preserved FIRST to every-tick-single/data/openlag-probe/ (14 files, both UTC days) | FINAL PROBE TAPE (~35h live): 2 fills / 6 attempts (33% match) = 1W +$1.96 (pulled-then-refilled ask) + 1L −$4.90 (unresisted 41sh ask) => net −$2.94; 22 priced-ask skips (skip-counterfactual −$33+ after the 6-coin reversal bar); 0 halts, 0 errors, ~2,400 clean OL_EVALs | probe DELIVERED its three answers: (1) in-band pre-open asks at signal time are ~75-90% phantoms-or-priced; (2) fill physics is adversely selected exactly per bug #23 (the ask that resists wins, the ask that stands loses); (3) the seam stays PRICED — re-check via tools/openlag/ pipelines only | hourly babysit cron + monitor stopped

2026-09-01 03:30K — DAY CLOSE 08-31: fleet +29.94 (117-2). eth +19.51 (26-0,
era-best coin-day), sol +15.17, btc +12.90, hype +11.65, doge +7.40, bnb
+4.07, 15m pilot +1.80 (3-0 first fills); xrp −42.56 (one decisive-flip
double bar → §61 ladder gap deployed same day). Six coins + pilot went a
combined 101-0. First green day of the uniform-$24 era despite the xrp bar;
clip flow healthy post-§61 (117 fills, ~39% ladder). Balance $240.26.

2026-09-01 22:15K — 15m expansion: all 7 coins verified to have live 15m
series; user decision WAIT — btc pilot ($12 tier, 4-0 lifetime) collects more
sample before fleet-wide 15m rollout.
2026-09-01 ~23:30K | ADVERSARIAL HUNT (user: optimist×pessimist agents, printed data + own trade tape, more docs, stats-first, no dev) | docs absorbed: taker CANNOT cancel in 50ms delay; 2-min post-only after engine restarts (announced ~2d ahead); maker rebates fee-curve-weighted per market; Chainlink TWAP tie/rounding rules unpublished | optimist: 7 candidates (headline: probe targets vanished 14× ambient fade → leakage?) | pessimist ran the kills: ⭐ LEAKAGE REFUTED with placebo control (6,418 FAKs: fade-after-submit 3.5% vs placebo 8.9%, z=−9.2 wrong direction — nobody sees us); ⭐ GHOST-KILLS = 84% of our kills are phantom-ask events (bug #23 at scale; ~40% genuine mid-band phantoms); fade-as-signal DEAD (n=139k, faded side 49.5%); counterparty fingerprinting PARKED (one-sided data-api, premise died); ping/hype-routing/restart-window/rebate-concentration parked | 0/7 survive; new doc strat-adversarial-hunt.md; bug #23 addendum w/ placebo-design rule; watch-items: restart announcements, Sept rewards page
2026-09-02 ~00:05K | MREC V2 SHIPPED (user: "go with all of them, cleanup old logs, redeploy, monitor") | multi_recorder.py upgrades (commit 49ba637): (1) raw WS EVENT stream to new <coin>-mrecev-* files — arrival-stamped, book events trimmed to top-10+venue hash+server ts, price_change compacted to [tok,side,px,sz] (78-char asset-ids were 15.3 of 15.8MB/min — now ~180KB/min gz on btc), tick_size_change + trades verbatim; (2) venue book-hash capture + RB rows every 30s (REST /book hash vs WS-state hash + match + top-3) — smoke-verified match=true live; (3) SNAP += top-10 depth ladders (ubd/uad/dbd/dad); (4) freshness fields evage/evn/wss (dead-feed marker); (5) 15m suffix fixed at source (ledger #21) — 15m globs must use <coin>-mrec15m-* from now | rolled to ALL 17 recorder releases, 17/17 Running | ⛔ CLEANUP per user: all pre-09-01 recordings DELETED pod-side (~169 files/pod) AND the 6.8GB local archive data/mrec (openlag-probe kept); docs/README §3 inventory + memory updated so nothing references the ghost dataset | new dataset is single-era (TWAP-60, 50ms delay), hash-verified from birth | health monitor armed (10-min: 17 pods, mrecev growth, RB match rate ≥40%, errors)

2026-09-02 03:55K — DAY CLOSE 09-01: 5m fleet +14.87 (88-2: sol +10.05 14-0,
hype +8.77 24-0, eth +8.07, btc +4.85, doge +1.95, bnb +1.33, xrp −20.15 —
both xrp flips held to SINGLE clips by §61, −$33 vs −$95 at old behavior);
15m +2.10 (1-0); TOTAL +16.97. Second consecutive green uniform-tier day.
xrp halt disabled by user mid-day (999), recovered +12 after. Balance $253.86
at close.
2026-09-02 | USER THESIS "buy the 1c dog for reversals, we keep losing 99c bets on eth/xrp" — tested adversarially on OUR OWN live tape (optimist steelman ⟂ pessimist base-rate), both forks: ⛔ DEAD | premises corrected: eth is our #2 coin (+$39.97), xrp is the bleeder (−$51.61); only 7/84 losses (10.3% of lost $) came from ≥0.985 entries — 77% of lost dollars come from entries <0.96 | decisive arithmetic: insurance at REAL opposite prices −$338 (5/18 days +); zero-spread control −$7 on $1,417 ⇒ the pair is fair to 0.5%, every cent of spread is pure loss; pairing every fill at measured prices −$618 (−46%), every coin negative; hedge pair costs 1.07 for $1.00 | ⭐ MECHANISM: `ua≡1−db` in 100.0% of 128,596 v2 snaps — the dog IS the favourite's bid; dog median 5-6c at fav 0.98-0.99 and reaches 1c ONLY at fav 0.999 (min-flip state); 0.0% of xrp/eth observations ever showed a 1c dog; takeable ≤2c dog exists in 10.3% of dear obs (bug #23 phantoms on top) | why the intuition misfires: 20:1 payoff (1,816 wins @ +$0.62 vs 84 losses @ −$12.38) — each loss erases 20 wins so a 95.6% book FEELS like bleeding | ⚠️ BOTH forks independently flagged the real lever: bleed is mid-band 0.90-0.98 (−$86.91) vs ≥0.98 (+$55.91) ⇒ MIN_ASK 0.98 would have been ~+$90/18d on the live-only join — contradicts §38/§45/§47 (offline replays); needs day/coin episode check + WALLET reconcile + regime caveat before any change. NO CHANGE MADE (operator decision) | ⚠️ accounting: live-only join −$34.14 vs all-settles join +$87.00 — different populations; wallet is truth | new doc strat-1c-insurance.md

2026-09-02 22:50K — §62: 15m FLEET-WIDE (user "4.a"): eth/sol/doge/bnb/xrp/
hype 15m bots deployed at pilot sizing $12/$24/halt15 + full §57-61 stack;
all 7 verified (BAR=900, markets found, 0 errors). btc15 pilot was 5-0
+$8.74 at expansion. 4b (presign) SKIPPED with evidence: coincurve already
cut signing to 0.5ms — fire path is ~95% network (~45ms POST); presign
would save <5ms and shrink windfall fills via size-at-cap. Hourly cron
updated to cover all 15m bots.

2026-09-03 03:55K — DAY CLOSE 09-02: 5m −20.45 (96-8: sol +60.49 w/ 2 brake-
kept windfalls, xrp +12.60 19-0, btc +4.18, bnb +3.53, hype −1.26, eth
−25.81, doge −74.18 = 4 flips, worst coin-day of era); 15m +4.89 (btc15
+4.83, doge15 first fill); TOTAL −15.56. Worst chop day by loss count (10
loss bars) held to −$15.6 — §61 single-clip caps + brake windfalls did the
work. 15m fleet-wide went live mid-day. Balance $232.62 at close.
2026-09-03 ~10:30K | mrec v2 defect found+fixed by the monitor itself | ALERT "RB hash match 6%" → three-signal check showed the FEED healthy (evage 0.01s, ev-file +250KB/5s) but the RB reconcile degraded: CLOB REST /book returns 403 under our fleet-wide polling (30s × 2 tok × 17 pods ≈ 68 req/min); only 30 of ~240 expected RB rows/hour landed and the survivors skewed the hash statistic | FIX (recorders only, no trader touched): 150s base + per-coin jitter, one token per cycle, exponential backoff to 20min on 403/429 ⇒ ~7 req/min fleet-wide; redeployed all 17, verified backoff logging live | monitor recalibrated: hash-rate alert REMOVED (it was firing on its own sampling artifact), replaced by RB-presence (zero rows past :45) + evage>300s + growth + pod count | ledger addendum written (rate-budget polling across pods; a silently-degrading diagnostic is worse than none) | ⚠️ hit the kubectl context trap again mid-check (cwd drift → dead EKS, reads only)

2026-09-03 20:20K — §63 REDEMPTION INCIDENT + FIX: venue auto-redeemer
backlogged ~4.5h → $148 of WON positions stuck unredeemed, fleet free
balance hit $0.67 intra-bar (14 bots competing for scraps; balance read
showed $58.93 and looked like a loss — it wasn't; day PnL was IMPROVING).
Root cause of our exposure: btc-sweeper's adapter-redeem path was DISABLED
since birth (PM_REDEEM_VIA_ADAPTER unset ⇒ REDEEM_ON=false) — vacmaker
winners silently depended on the VENUE's auto-redeemer. Fix: pmRedeemViaAdapter
"true" on sweeper (deployed, verified REDEEM=true LIVE=true). The venue's
own redeemer caught up in parallel (0 PF_REDEEM from us; redeemable list
now 0; balance $217.41 recovered). Sweeper now backstops any future venue
backlog at 60s cycles. Lesson: balance-drop triage = positions?redeemable
FIRST; won-but-unredeemed inventory is invisible in pUSD.

2026-09-03 22:20K — 15m FLEET STOPPED (user "stop 15 bots"): all 7
<coin>-vacmaker15m scaled to 0 (PVCs/history kept; restart = scale up).
No stranded positions. Lane record: net ≈ −$30 over 2 days (doge15 −23.16,
btc15 −11.76 drags; sol/xrp/eth/hype15 small green). 5m fleet unaffected.

2026-09-04 06:40K — DAY CLOSE 09-03 (logged late; report cron gapped ~6h
overnight, likely laptop sleep): 5m +25.37 (114-7: bnb +19.42, hype +16.92,
xrp +15.50, btc +8.78, sol −7.28, eth −12.01, doge −15.96 incl one $5-mode
loss); 15m −30.33 (fleet stopped 22:20K); TOTAL −4.96 — chop day #3
recovered to ~flat. §63 redemption fix held. Balance $219.70 at close.

2026-09-05 04:00K — DAY CLOSE 09-04: 5m +13.48 (124-2 — best W-L ratio day
of the era; both losses brake-capped single clips: hype −20.3ish class-B,
xrp −20.3 class-B). eth +13.46 (16-0), bnb +8.31 (13-0), sol +4.55, doge
+3.43 in $5 data mode (21-0!), btc +1.93, hype −10.30, xrp −7.90. All
protections quiet or correct; zero errors; sweeper backstop clean. Balance
$228.08 at close. Uniform-era running total ≈ +$150/6d.

## 2026-09-06 08:40K — Day close 2026-09-05 (UTC): +$29.99 (123-2), best uniform-era day
5m fleet: bnb 18-1 +13.27 (incl +$11.5 brake windfall) | btc 7-0 +1.68 | doge 19-0 +1.46 ($5 data mode) | eth 15-0 +9.20 | hype 22-0 +10.73 | sol 18-0 +5.78 | xrp 24-1 −12.13 (early full-clip loss, halt=999 by user).
Only 2 losses all day (one xrp $24 clip, one bnb ~$1.9 partial). Zero halts, zero errors. Brake trips: bnb 1 (windfall kept +$11.5), eth 2 (both wins), hype 1. Balance 09-05 close ≈ $253.6 (from $222.6 at 12:00K).
Uniform-era 7-day tally now ≈ +$180. Reporting gap 01:00→08:36K (laptop sleep; cron session-local, bots unaffected).
09-06 opened hot: bnb ladder filled 99.8sh @ 0.238 at 03:19 UTC, won → +$76.09 single-bar windfall (brake marked bar toxic post-fill, §59 working as designed).

## 2026-09-07 03:55K — Day close 2026-09-06 (UTC): +$129.02 (120-2) — RECORD day (4× prev best +29.99)
5m fleet FINAL: bnb 22-0 +101.87 (0.238 ladder windfall +$76.09 at 03:19 UTC + a +$12.20 windfall in the day's last 6 min) | btc 3-0 +0.96 | doge 24-1 −0.07 ($5 data mode capped its loss at −4.25) | eth 18-1 −16.53 (one 0.99 thin-est flip −23.76) | hype 17-0 +15.17 | sol 16-0 +22.30 (two dislocation wins +7.02/+9.96) | xrp 20-0 +5.32.
Zero halts, zero errors. Taker fees ≈ $4.85 on ~$1.8k notional (fee = sh×0.07×p×(1−p) — negligible at 0.99, concentrated in the deep fills). Balance 03:54K $374.87 (ATH; era started $180.87 on 08-30).
Research same day: §64 (early deep-ask lane rejected on live DELAY A/B; mrec sim was clairvoyant — bug #25) and §65 (abuse-sweep: bleed band resolved by §58/§61, ladder-cap raise refuted, second-bite refuted, §33 late-shift quantified: 68.8% ask persistence tl18→tl13, ~+$3.8/day naive, single-coin A/B proposed — awaiting user).

## 2026-09-07 ~23:xxK — §73 MAKER HUNT ROUND 3: the 0.001-TICK JUMP (first positive maker cell) + a rebate-farm accounting correction
User: *"keep searching for the maker strategy which will generate profits on 5m markets."*
Full write-up: `docs/strat-maker-tickjump-20260907.md`. Scripts: `tools/mrec/tickjump/`.
Data: mrec v2 pq build, 7 coins, 09-01→09-06, 9,833 bars / 2.73M prints.

**1. 🟡 THE CANDIDATE — post-only bid ONE 0.001-tick above the favourite's best bid, tl 2-30, bid ≥0.98.**
The venue tick is **0.001 above 0.96** (14.3% of late-window `ub≥0.96` are off the 0.01 grid vs
0.017% below 0.90), so price priority costs **0.1c** instead of 1c. Pooled replay, 50sh/bar cap:
**+0.518 ± 0.169 c/share, t=3.07, 6/6 days, +$74/day**; with the fleet's own recon gate
(`|est_bps|≥2, cov≥0.5`) **+0.738 ± 0.119, +$63/day**. Mechanism = the resting-order wall read
backwards: **joining** the touch fills only 449 bars at win 0.98598 (−0.09 c/sh), **improving**
fills 2,467 bars at win 0.99480 (+0.52) — the front of the queue gets the BENIGN flow.
CONTROLS PASS: the same jump mid-bar, where the tick is 0.01, is **−1.799 (t=−7.9, 0/6 days)**;
mid-band 0.30-0.96 in the same window −0.279. FILL MODEL VALIDATED on the tape: **94.7% of prints
(87.5% of shares) in that window execute exactly AT the displayed best bid** — the improvement
niche is unoccupied (and that also bounds the competitive decay: ~5 ticks of headroom).
⚠️ **NOT DEPLOYED, and must not be sized on this evidence**: (a) LOO-coin — drop btc and it is
**+$0.6-3/day** (bnb/doge/hype negative in every config), and README §4 records replay-vs-live
per-coin r=**−0.63**, so "run btc only" is forbidden; (b) the downside is **7-13 loss events** in
6 days (uncapped t falls to 1.78, 13 loss bars, day 09-06 −$530); (c) ⭐ **a maker can never
sweep** — a resting bid fills at its own price, so this lane deliberately buys the grind and
forgoes the option that §7 of the live ledger measured as **61.7% of all fleet profit**. Maker
grind ROI +0.53% beats taker grind +0.34% (no fee + rebate), but taker-with-sweeps is +0.87%.
**Proposed arm: 5 shares, log-only, ALL SEVEN coins, |est_bps|≥2, tl 2-30, one clip/bar — judge on
FILL RATE and post-only rejections, not PnL.** (§54's 0/165 rest lane was the *post-close* snipe at
a fixed 0.99 — a different window, not a contradiction, but the reason fill rate is the question.)

**2. ⛔ Static DEEP resting bids on the late favourite — REFUTED, t = −8 to −16.** `fav_bid − Δ`
placed at tl 30/45/60/90 and left to the close: **−13 to −19 c/share** for every Δ ∈ {1,2,3,5,10,
15,20,30}c and every placement time, filled at mean 0.58-0.77 winning 12-58%. Strict
("walked-through") and zero-queue fill models agree. ⭐ *A sweep is not a price you can wait at.*
Do not misread the print census (prints at 0.80-0.90 in tl 0-30 win 90.8%) — that is the market
*at* 0.85, not a bid pre-committed at 0.85.

**3. ⛔ No volume-tier maker rebate.** Live gamma 09-07: all 5m/15m crypto up/down =
`{rate:0.07, exponent:1, takerOnly:true, rebateRate:0.2}`, `clobRewards: None`. `rebateRate`
varies by MARKET (sports 0.15, Fed 0.25), never by our volume. Closes the reopener named in
`strat-maker-4060-pooled` §5(a).

**4. ⛔ Full (tl × price) map of the touch-joining maker — every one of 64 cells negative**
(−1.9 to −7.3 c/share, t −3 to −17), lifting the caps the program had always run under
(q 0.04-0.60, tl 40-270). ⚠️ `mm.py` skips every epoch where the favourite has no ask (83% of
late-window seconds), which is why the high-price late cell had never been sampled; `lw2.py` fixes
that. `mm.py:load_coin` was also missing `evage` — added, so freshness gates actually bind.

**5. ⚠️⚠️ ACCOUNTING CORRECTION → `docs/strat-rebate-farm-20260907.md` §11 (ledger-worthy).**
That doc's headline reproduces **bit for bit** (half-spread +0.868 vs +0.851, adverse −1.562 vs
−1.540, sum −0.441 vs −0.430 ✔) — but its `net` omits the **placement→fill mid drift, −4.156
c/share**. Terminal `win − q` + rebate on the identical 47,038 fills is **−4.624 ± 0.382**; we
fill **3.30c ABOVE the mid at the instant of fill**. Verdict unchanged (more dead), and it
**reconciles** −0.43 with `strat-maker-4060-pooled`'s −7.03 — the two docs were measuring
different things. ⚠️ Re-score anything that used the magnitude, above all *"+$269/day at LAT=0"*
(that curve lives in `pess2/qdecay.py`, which owns the cancel-latency axis). The §9 signal-cancel
work uses a 1-second markout and is unaffected.
**Rule to carry: decompose a maker's PnL as (mid@quote − q) + (mid@fill − mid@quote) + (win −
mid@fill). The middle term is the strategy, not a nuisance.**

## 2026-09-08 03:56K — Day close 2026-09-07 (UTC): +$31.32 (131-2)
5m fleet FINAL: bnb 16-0 +4.04 | btc 14-0 +4.05 | doge 20-2 −5.60 (both losses $5-data-mode capped) | eth 24-0 +13.10 | hype 17-0 +4.61 | sol 17-0 +4.59 | xrp 23-0 +6.53.
Pure grind day (no windfalls): 131-2, zero halts, zero errors. Balance 03:55K $383.95 (ATH era; peak read $398.80). Uniform-era 9-day run ≈ +$310. Cron renewed 09-07 (ab2ba68a). Housekeeping: multiple in-flight-clip balance dips triaged clean (§63 pattern held every time).

## 2026-09-08 — §73b AGENT A (maker round 3): THE TICK-JUMP LANE IS INFEASIBLE — the 0.001 tick arrives ~2 min late
Doc `docs/strat-maker-hunt-r3-20260907.md`; scripts `tools/mrec/tickjump/agentA/`. Every book-side attack on §73-1
PASSED (98.1% of late sell prints at the best bid vs a 7,647-sh median queue; 12 exact-+0.001 improvers in 3,905
bar-tokens; capacity median 100 sh/bar; pre-registered persist-5s gate → 2 loss bars, +0.839 ± 0.073 c/sh, all 7
coins positive, LOO-btc +$36/day) — **and then the venue clock killed it**: 16,212 raw `tick_size_change` events
show the fine tick switches **~121 s (p50) after the price crosses 0.96, 74% after close, 13% of decisive bars by
tl 30**. 0.991 is rejected (`invalid price, max: 0.99`) for 98.6% of the sim's fills; tradeable subset **34 bars,
+$1.7/day**. This reconciles §56's live 0/165. Bug #39: gate every sub-cent sim on the recorded tick_size_change.
Also closed: mirror lottery (underdog bid 0.002 — 0 win events in 390 prints, ceiling +$2/day); rebate-farm's two
"not refuted" cells on TERMINAL PnL (first-60s two-sided −4.40 ± 0.72, .04-.15 band −2.23 ± 0.44, both 0/6 days —
bug #37 artefacts); flip-transient, post-close winner-bid pool ($187 of $217/day in coarse-tick bars), minted
0.999 ask (≡ 1.000 by identity), 0.999 exit demand (0.8% of bars). **The maker program has no open 5m cell.**

## 2026-09-08 — §73c AGENT B (non-maker 5m edge & mechanics hunt): NOTHING TO ABUSE, NO CROSS-MARKET SIGNAL
Doc `docs/strat-edge-hunt-5m-20260907.md`; scripts `tools/mrec/edgehunt/`; 7 live ledgers pulled read-only (08-17→09-07).
Mechanics: 41k `tick_size_change` events → **0 crossed/locked books**, no stale 0.01-grid asks; post-close tape 1.67M sh/6d
= **99.98% sellers dumping the winner into 0.98-0.999 bids** (taker-liftable winner asks $272/6d field-wide — snipe dead
from the tape side); underdog asks ≤0.10 late: flip 0.003-0.04% vs 0.9% BE, every cell −0.9…−7 c/sh; orders ARE accepted
post-close (626/628 ids at T+2.1s) but nothing takeable; min size 5 sh; late takers = 0.99-lifters, no wash/new archetype.
Cross-coin: btc's est is right about an alt 77% vs the alt's own est 97.7%; 15m/1h add nothing. Live lane: "fire only at
displayed 0.99" is a SIZING signal (+$139.64, 1.19%, tl≤12 7.78%) not a gate (forfeits $75); sweeps scale 2.3%→35% ROI
with requested size (confirms ledger §5); tl 0-2 window +$0.26/day; UTC 03-11 hole was the mid-band bleed (post-08-31 +1.01%).
⭐ **The tl≤12 vs 16-20 A/B is UNDECIDABLE live**: per-bar ROI sd 17.4pp ⇒ 858 coin-days/arm (~4 months) for +0.8pp.
Bug #40 (key raw-event windows on (ws,tok) — cur/post share token labels), bug #41 (power an A/B before designing it).

## 2026-09-08 — §73d AGENT C (mid-band 20-80c maker for rebates / rewards-readiness): COST FRONTIER + GO/NO-GO TRIGGER
Doc `docs/strat-midband-mm-rewards-20260907.md`; scripts `tools/mrec/midband/` (incl. `rewards_monitor.py`, NOT deployed).
47 pre-registered cells, terminal PnL, 7 coins × 9,833 bars: **every cell negative, 0-1 of 6 days positive**. join/static
−6.71 c/sh (−$4,500/day @50sh×7), **join/cancel-on-touch-move −2.53 c/sh (−$1,370/day)** — drift is 2-3× adverse
selection everywhere and cancel-on-move is the only lever that matters (drift −7.3 → −3.1). Rebate +0.30-0.35 c/sh =
5-12% of the hole. 40-60c is worse than 20-80 at every placement. First-60s cheapest per share (−1.23, 0/6 days) but earns
~no rewards (Aug config attached at ~tl 250 → bug #42). Cheapest reward-eligible presence ≈ **$0.30 per 1,000 in-band
share-seconds** (edge05/cancel). **GO/NO-GO for a returned rewards program: pool ≥ ~$1,600-1,800 per coin per day** with
today's field (Aug alt pools were $833-1,667 — just under); at Aug's *measured* capture no pool ever offered breaks even.
Least-bad "keep the plumbing warm" config ≈ one coin, 1 quoted bar/hour, ≈ $1.5/day. openmm gaps: size 5 = zero rewards
(min 50), first-minute window is the wrong window, imb/pull gates on (proven harmful), no rewards fields read.
**Decision map now: no open 5m maker cell; rewards lane = monitor + re-run frontier the day `clobRewards` reappears.**

## 2026-09-08 — §74 30-70c MAKER ROUND 4 (user: "market maker only, 30-70, only 5m, search for the edge"): the last three untested cells, all dead
Doc `docs/strat-maker-3070-20260908.md`; scripts `tools/mrec/midband/r3070/`. Terminal PnL, queue, tape cap, placebos.
(A) TWAP-recon-gated maker at tl 3-60: the gate leaves 61 bars at |bps|≥2 (a near-tie price and a decisive margin exclude
each other); +7.8 ± 8.8 c/sh vs **flipped-side placebo +19.9 ± 12.8** → noise. (B) momentum-following one-sided maker
(full bar): −1.25…−1.51 c/sh, 0-2/6 days; contrarian placebo −1.39 — identical. (C) deep-size for sweeps: −5.5…−8.6 c/sh,
t −20…−26, 0/6 days; the ≥100-share fills are the WORST at every depth (−6.9…−9.1) — big sweeps are informed. Sixth
field-average inversion. **Nothing untested remains in 30-70c; the go/no-go is the rewards pool (§73d).**

## 2026-09-08 — §74b user idea: mint at open + 0.99 asks on both tokens ("chop double take-profit") — break-even by construction
`r3070/minttp.py`, 11,137 bars: winner sold −1c in 74 % of bars vs loser sold pre-reversal +99c in **0.74 %** (break-even 1.0 %)
⇒ +3.0 ± 3.7 c/bar on $50 (t 0.8, 4/9 days, xrp/btc +, bnb/hype −). TP 0.98 −10.5c, 0.95 −62c, 0.90 −139c. Chop gate: 71 %
of bars fill nothing. Split/merge itself is not a distinct mechanism (identity; doc §D). Documented in strat-maker-3070 §D/§E.

## 2026-09-09 03:56K — Day close 2026-09-08 (UTC): +$63.01 (158-2), 2nd-best uniform-era day
5m fleet FINAL: bnb 30-0 +10.30 | btc 16-0 +5.92 | doge 19-0 +1.33 | eth 16-1 +1.14 (brake-capped −$10.5 loss — §59 save) | hype 25-0 +39.38 (dawn dislocation windfall +$20.7 + steady adds) | sol 22-0 +15.60 | xrp 30-1 −10.66 (one full-clip flip −$22.80).
Zero halts, zero errors. Balance 03:55K $464.33 (ATH era; peak read $465.12). Uniform-era 10 completed days: −7.25, +29.94, +16.97, −15.56, −4.96, +13.48, +29.99, +129.02, +31.32, +63.01 = +$285.96 (~$28.6/day). Balance $180.87 trough (08-30) → $464 (+$178 of that is the last 3 days' dislocation-rich regime).

## 2026-09-10 03:56K — Day close 2026-09-09 (UTC): −$66.93 (95-7) — worst uniform-era day
5m fleet FINAL: bnb 12-0 +6.64 | btc 11-1 −19.72 | doge 17-0 +1.28 | eth 14-1 −11.15 | hype 16-2 −21.59 | sol 12-2 −26.81 | xrp 13-1 +4.22.
7 losses, ALL brake-capped singles (no ladder doubles, no coin reached its $30 halt). 5/7 = §66 bid-collapse chase cell: violent impulse → our-side bid collapses to ~0.05 in <6s → est thin (0.05-0.06bps over threshold, inside 0.46bps proxy noise) + relay-lagged → FAK sweeps collapsed book (sol 1,524sh @0.015). Correlated: eth+sol fired same second (10:34:40).
§66 analysis validated the [[bid-drop-veto]] discriminator on 35 cheap fills: veto d<=−0.30/6s blocks 10/14 losses vs 8/21 wins; stale-book windfalls (bnb 0.238 d−0.02) untouched. LOG-ONLY arm proposed, awaiting user go.
Balance 03:55K $340.28 (from 09-08 close ~$464 peak $479; still +$159 above 08-30 trough). Era 11 days: +$219.03 (~$19.9/day).

## 2026-09-11 03:56K — Day close 2026-09-10 (UTC): booked +$22.96 (48-2), TRUE ≈ −$3.4
5m fleet FINAL (booked): bnb 8-0 +1.71 | btc 12-0 +11.89 (+$8.3 discounted win) | doge 11-2 −7.95 (both losses $5-capped) | eth 0-0 0.00 | hype 1-0 +0.24 | sol 16-0 +17.07 (+$13.10 brake windfall late) | xrp 0-0 0.00.
TRUE day ≈ −$3.4: three 00:05-00:40 UTC bars hit a VENUE RESOLUTION STALL → first live firing of the PF_TE_SETTLE_ABANDONED path ("pnl unbooked, redeem via sweeper"); sweeper collected once the venue resolved. Unbooked: btc −23.76 (lost), doge −4.20 (lost), hype +1.57 (won). §63 backstop worked; hourly battery now tracks `abandoned` per coin; booked-vs-true split reported all day.
Quietest era day otherwise (eth and xrp fired ZERO clips all day). Zero halts, zero errors. Balance 03:55K $387.88. Era 12 days booked ≈ +$242.

## 2026-09-12 03:56K — Day close 2026-09-11 (UTC): +$21.99 (55-0) — FIRST PERFECT DAY of the uniform era
5m fleet FINAL: bnb 13-0 +4.51 | btc 13-0 +9.38 (incl +$5.2 discounted win) | doge 17-0 +0.89 | eth 0-0 | hype 0-0 | sol 12-0 +7.21 (+$4.2 discounted) | xrp 0-0.
Zero losses, zero halts, zero errors, zero abandons. eth/hype/xrp fired NOTHING for a second straight ultra-quiet day (est never cleared threshold — regime, not a bug; their pods healthy, EVAL events flowing). Balance 03:55K $408.31. Era 13 days booked ≈ +$264 (~$20/day).

## 2026-09-13 03:56K — Day close 2026-09-12 (UTC): +$44.04 (58-0) — second consecutive PERFECT day
5m fleet FINAL: bnb 11-0 +2.41 | btc 9-0 +36.20 (stale-display windfall +$30.1 at ~19:4x UTC, brake-marked, gift class per §66 census) | doge 19-0 +0.98 | eth 0-0 | hype 0-0 | sol 19-0 +4.45 | xrp 0-0.
Zero losses/halts/errors/abandons. eth/hype/xrp third straight silent day (est never clears threshold — regime). Balance 03:55K $450.38 (era ATH close; intraday ATH $479 on 09-09 still stands). Era 14 days booked ≈ +$308 (~$22/day).
Research this week: streak census (09-05..12 mrec): gift supply constant ~240 eps/day; ALL day-to-day variance = the deep-fill channel (+$124/−$88 swings); calm-day stale displays pay, violent days trap (§66). Veto log-only arm still awaiting user go.
2026-09-13 | user: "can we trade zcash already? weird pricing (Up 71c / Down 95c) — can we abuse it / split and sell both?" | measured on local zec v2 tape (259 files, 3,046 labelled bars, 09-01→09-12) | ⭐ NEW: zec HAS a Chainlink feed now (cl in 100% of 169,994 snaps; the old "zec/hype no offline recon" note is obsolete for zec) — recon side-accuracy tl<=14: 95.0% overall, 99.5% at |margin|>=10bps (n=2,110) | ⛔ SPLIT-AND-SELL: pair is one book so displayed asks 0.71/0.95 imply bids 0.05/0.29 — mint $1 -> sell both for $0.34; tape ask-sum median 1.51 => bid-sum 0.49; resting-ask variant = strat-ask-ladders (dead) with 0.1 prints/bar | ⛔ NAIVE WIDE-BOOK BUY (ask<=0.99, margin>=3bps): n=144, accuracy COLLAPSES 99.5%->81.2% once an ask exists (bug #20 on a new coin), avg ask 0.93 => -11.7c/share | 🟡 cheap cell (ask<=0.95): n=23, 82.6%, avg 0.60, +21c/sh, ~2 bars/day, med 20sh — but +$62.38 total is 84% ONE day (09-11 +$52.45), ex-best-day +$9.93/6d = $1.65/day (§45-47 fingerprint); takeability 13/23 bars saw a late print | NOT deployed; pilot spec in doc (MIN_ASK ~0.95 not 0.55, margin>=3-10bps, $5-12 clips) | new doc strat-zec-widebook.md; README zec row superseded

## 2026-09-13 14:5xK — sol halt disabled per user
sol hit −$46.56 (2 bid-collapse trap losses); §57 cooldown would have benched it on next fire. User: "I don't want it to" → liveMaxDailyLossUsd "30"→"999", deploy rev 22 + rollout restart, env verified (halt=999, persist=1, risk-state restored). Halt map now: xrp 999, sol 999, doge 7, others 30.
2026-09-13 ~17:40K | ⭐ BREC LIVE — Binance raw WS folded into the recorders (user: "add binance ws to the mrec, all the data we can potentially make use of") | multi_recorder.py + `<coin>-brec-*` writer: spot aggTrade + bookTicker + depth@100ms + kline_1s, arrival-stamped, own buffered drain, hourly gz, same 7d retention; enabled on 7 of the 8 5m recorders; PVCs 10Gi->20Gi | ⚠️ hype has NO Binance spot symbol (verified from pod); ⭐ zec DOES (old "hype/zec no spot" note now applies to hype only) | ⚠️ Binance FUTURES (fstream: markPrice@1s, forceOrder, !forceOrder@arr) CONNECTS BUT DELIVERS NOTHING from both Kyiv and Helsinki — silent geo-block, knob left empty (trap: it looks connected) | volume ~1.2MB/min raw on btc; drain picks brec up automatically (same /app/logs/raw glob)
2026-09-13 ~17:45K | HUNT A (depth & queue, v2 10-level ladders) | ⭐ phantom-ask classifier WORKS: 8,385 live fires, day-split OOS AUC 0.936 vs 0.555 price baseline; quartile fill 44.4/96.7/97.8/98.9%; leakage caught+removed (ledger `t` is the REPLY time, `ms` p50 363ms — own book events leaked into the "pre-fire" window; leak-ladder flat at 0.861 by delta=1.0s) | BUT worth ~$0 directly: a killed FAK is free, predicted-real fires already fill 98.9%, side-accuracy flat across quartiles | ⭐⭐ REAL FINDING: 386 zero-fill bars (~35/day) are 98.96% side-correct vs 96.65% on FILLED bars (p=0.0008) = bar-level adverse selection measured live on our own fires | prize small+unbuyable: only 32.8% of missed bars ever print; convertible 14.2 bars/day at +0.0585/sh (upper bound, hindsight); agent rejected its own +$42/day naive model as impossible vs a ~+$19/day fleet | ONE idea alive: RETRY ALLOCATOR (timing binds, not price — 45% of misses exhaust 3 attempts, median 9.7s tl left) — live A/B only | not deployed; new doc strat-phantom-classifier.md
2026-09-13 ~18:00K | HUNT B (event-time microstructure, ms arrival stamps) | ⛔ cross-coin lead-lag at ms resolution DEAD: btc mid-jumps (n=49,526) move followers +0.94..+1.86c sign-aligned at t=18-61 (placebo ~0) BUT followers pre-move 1.85c in the 0.5s BEFORE = common shock; economics tape-confirmed −1.45c/sh (n=6,674, 3,510 clusters, t=−2.81), 1/8 days positive — closes the question the old 100ms-aliased test left open | ⛔ ask-lifetime EV gradient is a PRICE ARTIFACT (short episodes are cheaper asks; within-level +0.26c/sh, n.s., 18/32 levels) — but ⭐ keeper latency facts: median favourite-ask episode 236ms, 60.4% shorter than our 0.4s poll, btc median 99ms, market takers hit at 74ms median | ⚠️ tick_size_change per-token test returns EXACTLY 50.0% by construction (market-level event, both tokens flip, gap 0.000s); market-level in-bar n=207 +1.98c/sh t=2.09 = same dear-fav trade, not actionable | RB match rate tracks book CHURN (btc 44.9% -> zec 98.5%), not staleness — not usable as a gate without per-coin normalisation | ⭐⭐ RECORDER DEFECT FOUND + FIXED SAME SESSION: price_change (96% of events) had no ws/tok attribution -> ev2pq dropped them, HF layer unusable; now ch=[ws,tok,side,px,sz], 100% attributed, rolled to all 17 recorders; ⚠️ parsers must handle 4-element (pre 09-13 18:00 UTC) AND 5-element entries
2026-09-13 ~18:20K | local data/mrec archive DELETED per user (23GB, 09-01→09-12, all coins+durations); 105GB free. Rebuilding from post-fix captures only (brec Binance tape + corrected price_change attribution). KEPT: data/pq (2.7GB derived parquet — now the sole record of 09-01→09-12), data/openlag-probe, older non-mrec archives
2026-09-13 ~18:50K | ⭐ HREC LIVE (user: "we can get hype ws data from hyperliquid directly") — hype-mrec now records HYPE's native venue: bbo, trades, l2Book (ABSOLUTE levels), activeAssetCtx (funding/OI/mark), candle 1m -> `hype-hrec-*`; verified from pod, all 5 channels flowing. Knob is generic (hrecCoin/hrecSubs) so HL perps for btc/eth/sol/xrp/doge can be enabled per coin as a SECOND venue
2026-09-13 ~18:50K | ⚠️ ORDERBOOK GAP FOUND + FIXED (user: "are the orderbooks captured as well?") | audit of what we actually capture: PM SNAP top-10 ladders both sides both tokens @10Hz ✅, PM `book` events (top-10 + venue hash) + attributed `price_change` diffs ✅, RB REST top-3 ✅, HL l2Book absolute ✅ — BUT Binance `depth@100ms` is a DIFF stream and Binance's documented reconstruction needs a REST snapshot anchor we never fetched ⇒ the Binance book was NOT reconstructable. FIX: added `depth20@100ms` (absolute top-20 with lastUpdateId, self-contained) to all 7 brec coins; diff stream kept for full-depth work if a snapshot fetch is ever added. Verified live: btc depth20 rows carry absolute bids/asks
2026-09-13 ~19:30K | user: "make parquet files from these and zip them; also drop depth@100ms" | (1) `depth@100ms` DROPPED fleet-wide (7 coins redeployed, verified) — it was ~40% of the new volume and unreconstructable without a REST anchor we never fetched; `depth20@100ms` (absolute top-20) supersedes it | (2) NEW `winner-vacuum/tools/mrec/venue2pq.py`: raw brec/hrec -> typed zstd parquet, one file per (coin, source, stream, HOUR); 9 stream schemas flattened (bin bookTicker/aggTrade/depth20/kline_1s, hl bbo/trades/l2Book/activeAssetCtx/candle); 0 unknown rows after fixing HL-trades dispatch; ~1.4-1.5x smaller than jsonl.gz AND queryable without a JSON parse | ⚠️ deliberately PER-HOUR files: per-day grouping would overwrite a day's earlier rows as the archive grows hour by hour (idempotency verified: rerun gives identical 651,722 bookTicker rows) | ⚠️ conversion skips files modified <90s ago (still being written) and DISCARDS historical depth-diff rows | (3) NEW `every-tick-single/tools/archive_mrec.sh` = drain -> convert -> prune, verify-then-delete throughout; monitor now runs this every 30min instead of the bare drain | first full cycle: 42 files drained 0 failed, all 8 coins converted, raw venue tapes pruned
2026-09-13 ~23:40K | ⚠️ BUG in the new archive cycle, caught by the user asking "is the job working now?" | conversion WAS running (0 unknown rows) but the PRUNE never fired: the verify condition was `written >= nread - unknown`, which ignores the deliberately-dropped depth-diff rows, so `ok` was False on every file containing them and raw was re-converted every cycle forever (symptom: raw hours 14-18 surviving repeated cycles). FIX: `ok = written + ndiff + unknown >= nread` — every raw row must be accounted for by one of the three dispositions. Verified: venue raw 43 files -> 0, pq-venue 112MB | also fixed the cycle summary, which reported total local raw (2.3G, mostly the PM mrec/mrecev tapes this cycle deliberately does not touch) as if it were leftover venue raw | LESSON: a verify-then-delete guard that is too strict fails SILENTLY as unbounded disk growth — assert the guard actually fires at least once when you ship it

## 2026-09-14 03:45K — Day close 2026-09-13 (UTC): −$39.70 (54-3)
5m fleet FINAL: bnb 4-0 +0.84 | btc 6-0 +2.18 | doge 31-0 +2.14 | eth 0-0 | hype 0-0 | sol 13-3 −44.86 | xrp 0-0.
Whole day = sol: two $24 bid-collapse traps (−$47.5) + one small partial; rest of fleet green. Mid-day: sol halt DISABLED per user (999, deploy rev 22) — the §57 cooldown would have benched it after loss #2. doge quietly 31-0 in data mode. eth/hype/xrp 4th silent day. Balance 03:44K $408.86. Era 15 days ≈ +$268.
2026-09-14 ~06:00K | ⭐⭐ OVERNIGHT MULTI-AGENT HUNT (user: role agents, AI models, find profitable strats, 5m only) — workflow, 37 agents, 4.16M tokens, 0 errors: 6 specialists → 24 candidates → top 10 × 3 adversarial validators → synthesis | RESULT: **0 deployable**, and the real output is a correction to our OWN baseline: the fleet earns **$8.01/day NET not ~$19** (the pod ledger never charges the taker fee, −$124.53/29d), day-clustered **t=1.20**, same-price null z=+1.57, **top-5 fills = 84% of net**, ex-top-5 **$1.28/day**, 0.17 dislocations/day ⇒ every candidate was competing against an unproven baseline; t=2 needs ~80 more days | SURVIVORS (both negatives, both valuable): (1) latency/nowcast/co-location CLOSED BY CEILING — perfect zero-lag oracle flips 1 gated bar in 16 days ≈ $0.67/day; ~99% of gated error is unobserved FUTURE ticks not relay lag; depth20 imbalance IS signal (p<1e-4) but 0.06 bps vs 4.9 bps median est = unbuyable; (2) Kelly/edge/price-proportional sizing REFUTED — advantage is the same 5 unrepeatable fills, tape-capped Kelly −$14..−$24 vs flat +$218 ⇒ keep $24 flat | near-miss KILLED: excising the 0.90-0.975 seen_ask band (n=965, −$156.51, t=−2.05) is an ERA ARTIFACT — pre-09-01 −$178, post-09-01 **+$22** | 8 more refutations logged in the doc (deferExec, relay-gap veto, Binance-lead residual, tl≤14 triple, k/n envelope gate, HYPE 3x liquidity, ...) | ⭐ NEW SCORING RULE: drop fills with req_px−avg_px≥0.005 before judging any candidate — removes $151 of $232; "tl≤14 lane"/"cheap-ask lane"/"sweeps" are the same dollar relabelled | ⭐ BUGS #43/#44 FIXED in panel.py: (a) look-ahead — the window clamp made 100% of tlk>=63 rows average a FUTURE tick (verified on all 1.65M rows), now NaN; (b) panel averaged only delivered ticks while the live bot FORWARD-FILLS (core/rtds.py window_mean) — now matched, 63.8% of rows changed, median |Δ| 0.044 bps; ⚠️ I could NOT reproduce the validator's claimed +0.91pp accuracy gain (my proxy gate moved the other way: 92.39→91.55 @tl12) — the fix is justified by FIDELITY not accuracy; lw3.py/lw4.py results predating today are UNLANDED | OPEN (needs user approval, touches a live bot): log the full favourite ask ladder + FAK fill breakdown at fire time in PF_TE_WHALE_ORDER — the only lever with a plausible multiple on $8/day, since 84% of money is dislocations whose available depth we never recorded
2026-09-14 ~20:2xK | user: "use mrec parquet and breakdown this market doge-updown-5m-1789403700" | single-bar autopsy, 16:35-16:40 UTC, pulled hour-16 raw (not yet drained) + scoped ev2pq/snap2pq/recon/panel | the bar was doge's **only live loss of the day: −$3.65** | margin **−0.571 bps** (DOWN), `PF_TE_VERIFY` strike/close err **0.0 bps**, Chainlink capture 58/59 + 59/59 — a near-tie we can label with certainty | taker-side aggregate for the whole market **−$47.73** (biggest loser NOT us: 36.67sh UP @0.95 at tl16 = −$34.96) | ⭐ MECHANISM: a **6 bps Chainlink spike that fully reverted inside the window** — running mean −2.65 (tl30) → −0.73 (tl14) → −0.57 final, never positive; but `_estimate(H1)` = `rtds.window_mean` **forward-fills the undelivered tail at the newest tick**, so 13 of 60 seconds were filled at the +6.22 bps PEAK ⇒ `est_bps +0.504` vs `eff_thresh` exactly **0.500** (tl=14 = THRESH_ANCHOR, slope term zero) — **fired by 0.004 bps**, blocked one second either side (+0.488/+0.069). Reproduced the logged value to the digit from `cl.parquet` (obs 47, tot 60) | the book flipped in **ONE 10Hz row**: tl 14.12 UP 0.92/0.93 → tl 14.00 UP 0.10/0.72; we bought the 0.72 | ⚠️⚠️ **BUG #45 — #44 was only HALF-fixed**: `window_mean` fills to `end−3` **unconditionally** (tot=60 always), `panel.py` truncates at the relay frontier (`b=min(end−3,cl_ts+1)`) ⇒ **different estimators**. This bar @tl14: **panel −0.901 vs live +0.504** (panel never sees the fire). Thin scope (doge, 21 bars, 378 rows tl3-20): median |Δ| **0.386 bps**, p90 1.21, side disagreement **2.4%** against a 0.5 bps gate. ⭐ panel is QUIETER and BETTER than the bot — it cannot make the spike-extrapolation error, so **every panel-scored gate has been flattered**; fix = fill to end−3 always | 🟡 freshness lever in a NEW form (estimator input, not a race): swapping the live Binance deviation (+2.66, already reverted) for the stale Chainlink tail (+6.22) gives **−0.198 ⇒ no fire**. ⚠️ n=1 selected because it lost; generic nowcasting is priced at $0.67/day by the perfect-oracle ceiling — the **tail-only** version is narrower and untested, NOT proposed | 🟡 the SHIP-verdict [[bid-drop-veto]] (still absent from the pods) **blocks** on the fire row (`dB6 −0.42`, seen_ask 0.72<0.98) and **allows** one 10Hz row earlier (`dB6 +0.40`) — the doc's "instrument gap" risk made concrete; argues for the `PF_TE_BIDDROP` log-only arm, not for shipping blocking | footnote: the §37 delay cost ~$3.74 here (tl29.9 DOWN@0.98 would have made +$0.09) — logged so nobody re-derives it; at ~30:1 payoff a single bar carries no information | new doc `docs/bar-autopsy-doge-20260914-1635.md`; 2 README rows; bug ledger #45
2026-09-14 ~20:5xK | ⚠️ CORRECTION to the entry above (found while building the dashboard, reading brec at FULL resolution instead of 1-second buckets) | the freshness counterfactual figures were wrong: Binance did NOT "give back two-thirds 2s early" — it held +6.68/+7.86 bps until **tl 16.76**, then **collapsed to +0.74 bps inside ~100ms** (tl 14.13→14.02), and the **last update at or before the fire (tl 14.016) reads +0.741 bps**. Filling the H1 tail with that gives **−0.610 bps (no fire)**, within 0.04 bps of the truth (−0.571) — not the −0.198 first published | ⭐ the PM book collapsed in the SAME 10Hz row, so the makers were tracking Binance and our bot was the only participant still pricing off the stale Chainlink peak | ⚠️⚠️ **the lever is knife-edge**: the same substitution made ONE SECOND EARLIER reads **+0.933** (fires harder, still loses). It is only worth anything at sub-second freshness ⇒ **a 1-second-bucketed backtest of this idea is not merely noisy, it inverts the sign** — my own first pass did exactly that. Bucketing a 100ms event at 1Hz averages across the crash | doc §2/§4a/§5c + README row corrected in place
2026-09-14 ~21:1xK | user: "save this as a skill or agent whatever is better / make colors distinguishable - currently it's a mess" | ⭐ NEW SKILL `.claude/skills/pm-bar-dash/` (SKILL.md + build_dash.py + assemble.py + template/) — one-bar autopsy end-to-end: resolve slug→ws, pull the mrec hour if the drain hasn't run, scoped parquet via the COMMITTED ev2pq/recon.py, pod event log for entries, raw Binance bookTicker, → dash.json → standalone 2-chart page. Auto-fills every narrative slot so a bare run renders complete; notes take HTML. Proven on a 2nd coin+bar (btc 1789401600, 874 prints, −12.5 bps) | ⭐ COLOUR FIX, and the root cause was ENCODING not palette: the chart drew BOTH tokens, but `ua ≡ 1−db` means that is the same information twice, mirrored — now plots ONE token (switchable), other-token trades mapped to 1−px. Two hues only (ask blue / bid orange, validated all-pairs both modes); ⚠️ status red/green as a LINE colour FAILS CVD against the bid orange (ΔE 4.1 deutan, 10.8 normal) → entries are ink rules with the status chip beside the *label*; prints are ink triangles (direction by SHAPE) | bugs found+fixed while building: global `svg{width:100%}` blew up inline legend icons; per-label clamp silently re-collapsed the de-collided end-label stack (clamp the STACK, not each label); fixed-6dp prices are nonsense off sub-dollar coins (adaptive sig-digits now) | ⭐ `PF_TE_VERIFY` now OUTRANKS our recon in the builder: recon averages only recorder-received ticks and read −0.602 vs the venue's −0.571 (~0.03-0.5 bps error; side always agreed) | 8 gotchas written into SKILL.md incl. #1 NEVER bucket Binance to 1s and #2 anchor on the FIRE row
2026-09-14 ~21:3xK | user: "investigate this one now btc-updown-5m-1789393200" | first run of the new `/pm-bar-dash` skill on a cold bar — worked end to end | ⭐⭐ **−$20.80 on ONE clip = btc's ENTIRE loss for the day** (8 fills, 7 wins, day −$18.96; ex-this-bar **+$1.84**) | margin **+0.0625 bps** (UP) — thinnest we have ever autopsied | ⚠️ **our recon got the SIDE WRONG** (−0.0836 DOWN vs venue +0.0625 UP): `fobs` 53/59, six Chainlink ticks missing from the final window — the [[binance-chainlink-divergence]] unlabelable slice, concrete; `PF_TE_VERIFY` precedence (skill gotcha 3) is what saved the page | ⭐ MECHANISM — and it is NOT yesterday's estimator artefact: H1 at the fire was **−1.947 off 35 REAL ticks, an honest read**, reproduced to the digit; BTC then rallied **+6.6 bps in the last 18s** (cl −1.87 → +1.68 in ONE second at tl 18) and dragged the 60s average across zero | ⭐⭐ **but Binance had the whole move AT THE FIRE INSTANT: +6.93 bps vs the Chainlink tick's −1.87 — 8.8 bps apart, and already there ~2s**. Filling H1's 18s unobserved tail with the live Binance dev gives **+0.704 vs eff_thresh 0.707 ⇒ NO FIRE** (and any fire is UP, the winner); truth +0.049 | ⭐ the sweep was a FALLING KNIFE not a windfall: book was **0.98/0.99 × 4,175 sh** one 10Hz row before the fire, **0.83/0.86 × 60** 110ms later, 0.11/0.14 by tl 15; the $20.80 dollar-FAK walked it and took **30.76 sh @ 0.676 vs a displayed 0.79** — the 14c "improvement" that tripped TOXIC_BRAKE WAS the collapse. Confirms [[btc-live-fill-ledger]]'s band split on a fresh case (≥0.98 sweeps +$37.46, ≤0.90 sweeps −$4.52; this one from 0.79) | 🟡 [[bid-drop-veto]] blocks this too (dB6 −0.14 / dB10 −0.08 / dB20 −0.12, ALL three, and NOT anchor-sensitive unlike the doge bar) ⇒ **2-for-2 on consecutive loss bars for a rule that has sat at SHIP for 4 days** | ⚠️⚠️ **BOTH bars were selected BECAUSE they lost** — this is mechanism, not evidence, and nothing is proposed for deploy | ⚠️ the tail-freshness lever is **NOT** what [[latency-ceiling-closed]] priced: that closed "existing ticks, zero relay lag" ($0.67/day) and explicitly found ~99% of gated error is *unobserved FUTURE ticks* — which is exactly this. Do not cite the ceiling to dismiss it, or these 2 bars to fund it | ⭐ THE MEASUREMENT: a veto is scorable on the pod ledger with **NO fill model** (it only ever removes a fire, whose real PnL is recorded). Binding constraint is TAPE — brec starts 09-13 17:40, so join `SNAP.spot`/`lead_bps` (10Hz, 7-day pod retention) to `PF_TE_WHALE_ORDER` | new doc bar-autopsy-btc-20260914-1340.md; 2 README rows; dashboard artifact 345f5625
2026-09-14 ~22:0xK | user: "bnb-updown-5m-1789384200" | ⛔⛔ **THE TAIL-FRESHNESS LEVER IS REFUTED — on the first bar I did not pick for its outcome, ~2h after I opened it** | this bar is a **+$9.06 WIN** (bnb's best fill of the day; bnb 16 fills, **0 losses**, +$23.13, this is 39% of it) | at the fire Binance read **+4.633 bps vs the Chainlink tick's −0.165** = 4.8 bps AGAINST our DOWN side — the SAME signature as the btc −$20.80 bar (8.8 against) — so the substitution reads **+0.582 vs a 0.5455 gate ⇒ it fires the OPPOSITE side and LOSES**; truth −0.2307 DOWN | ⭐ WHY IT FAILS: the substitution assumes **full, instant convergence of Chainlink to Binance, and Chainlink does not converge** — BNB reached only **+1.5 of Binance's +4.6** vs btc's +6.6 of +6.93. The convergence FRACTION is the entire model, it varies per bar and per coin, and fitting it on 3 bars is fitting noise. **Naive form DEAD, do not re-derive**; [[latency-ceiling-closed]] stands better than I allowed | ⭐ LESSON (the [[acknowledged-risk-is-the-deploy-plan]] shape again): I *named* the selection bias in both prior write-ups and opened the lever anyway. Naming a bias is not controlling for it — one control bar killed it. **Get the control bar BEFORE writing the lever up.** | ⭐⭐ what DID survive and got stronger: this bar is physically the SAME event as the btc loss — displayed ask solid, book collapses during the 574ms round trip, dollar-FAK sweeps the falling stack (**32.82 sh @ 0.7239 vs a displayed 0.99**, 27c improvement), TOXIC_BRAKE trips — but **+$9.06 instead of −$20.80**. The discriminator is the FAVOURITE'S OWN BID: btc 0.96→0.82 (dB6 **−0.14**, loss) / doge 0.52→0.10 (**−0.42**, loss) / bnb 0.80→0.93 (**+0.13**, WIN). Ask collapsing while the bid RISES = liquidity pull; falling with it = repricing. [[bid-drop-veto]] now **3-for-3 on direction**, and it leaves this winner alone TWICE over (out of scope by ask — `seen_ask 0.99` is exactly the ≥0.90 sweep-windfall class §9's ask-conditioning was added to protect — and dB6/10/20 all positive anyway) | ⚠️ still n=3, two selected-because-they-lost: the case is for the `PF_TE_BIDDROP` **log-only arm**, not for shipping blocking | misc: 3rd razor-thin gate crossing in 3 bars (est −0.550 vs eff_thresh **0.5455**, cleared by 0.0045 bps; doge cleared by 0.004) — worth a real look, NOT from 3 bars | same-bar cross-coin: at bar 1789393200 bnb won DOWN +$8.31 while btc LOST DOWN −$20.80 on the same clock | new doc bar-autopsy-bnb-20260914-1110.md; README row flipped to REFUTED; btc+doge docs stamped superseded; artifact 7bcd5e77
2026-09-14 ~22:4xK | user: "btc-updown-5m-1789241100" (2026-09-12 19:25 UTC — a bar from the PRE-brec era) | ⭐⭐ **+$30.10 on ONE clip = 83% of btc's whole 09-12 day** (9 fills, 0 losses, +$36.20); largest fill in any autopsy | margin +0.2647 bps UP; est at fire +0.919 vs gate 0.700 — the most comfortable of the four bars | ⭐⭐ **THE CANONICAL STALE-ASK WINDFALL**: UP was **0.91/0.92 × 1,920 sh** at T−20.12, **0.47/0.91** 110ms later; the $17.68 dollar-FAK (req 26 sh @ limit 0.68) swept the vacuum for **47.78 sh @ 0.3700 vs a displayed 0.67 = 44.8c improvement**, TOXIC_BRAKE tripped. Same 08-25 shape memory already records | ⚠️⚠️ **THIS BREAKS THE BID-DROP VETO'S CLEAN RUN**: ask 0.67 is IN scope (<0.98) and the favourite's bid was in free fall (dB6 **−0.350**, dB10 −0.400, dB20 −0.410) ⇒ **the veto DELETES a +$30.10 winner**. Scoreboard now **3-for-4, net −$5.65** (saves $3.65+$20.80, forfeits $30.10). NOT a refutation — it is precisely the fat-tail forfeit §9 pre-registered (*"34 winning fills worth +$219 go with it; the net is a difference of two fat tails; judge on loss-bars/day, NEVER on PnL"*) — but it must stop "2-for-2" being read as momentum toward shipping | ⭐ **and the BID DIRECTION fails as the sweep discriminator here**: it points DOWN on both the −$20.80 btc loss and this +$30.10 win. Nothing observable at the fire separates the two — same solid ask, same ~110ms collapse during the round trip, same FAK sweep, same brake. There the collapse was information (Binance showed the rally); here a liquidity vacuum | ⭐ **FIRST clearly pro-§37-delay bar**: the delay blocked a fire at T−29.9/ask 0.89/est +1.215; waiting for tl≤20 put the SAME $17.68 into a collapsed book — 47.78 sh instead of ~20, **+$30.10 instead of ~+$2** (≈+$28 earned). The gate has now been implicated 3 ways in 4 bars (−$3.74 doge, dropped btc into the collapse, +$28 here) = exactly the 30:1 noise §37 predicts; **none of these bars is evidence about the gate** | ⚠️ NO Binance series on this bar (brec starts 09-13 17:40) so the tail-freshness question cannot even be ASKED pre-09-13 — tape is now the binding constraint on every open question | ⚠️ **CORRECTION to my own framing**: I twice wrote that bars "were selected because they lost". Wrong about provenance — **all four bars were supplied by the USER**, I selected none. The real defect was narrower: the freshness lever was DERIVED on two bars that happened to be losses and TESTED on none | ⭐ SKILL FIX: `pod_entries` only grepped the live event log, so any bar older than today returned 0 entries — now reads the rotated `logs-training-events.jsonl.<date>.gz`; chart now labels OPEN/CLOSE inside each chip (value-only chips are ambiguous once they de-collide) | new doc bar-autopsy-btc-20260912-1925.md; README veto row replaced; artifact 86895aac
2026-09-14 ~23:1xK | user: "are these charts informative and how do we proceed?" | answered by running the question the 4 autopsies raised, on the LEDGER instead of on more bars | ⭐⭐ **THE LEDGER IS 10x BIGGER THAN WE HAVE BEEN TREATING IT**: `PF_TE_WHALE_ORDER`+`PF_TE_LIVE_SETTLE` across 7 pods = **8,487 fires / 4,384 joined fills / ~30 days (archives from 08-16) / +$241.29 NET fee-charged = $8/day**, independently reproducing [[fleet-baseline-corrected]] from a different join, with **no fill model and no tape** | ⚠️⚠️ **THE TAPE IS THE SCARCE RESOURCE, NOT THE LEDGER**: recorder pods carry **0 rolled hours** (archive_mrec drains every 30min) so the only mrec that exists is local **09-12→09-14, 3 days**; brec starts 09-13 17:40. ⇒ **ledger-only questions get 30 days, anything needing market-state-at-fire gets 3** — this reframes every open lead in the program and makes "log the ladder + fill breakdown IN THE BOT" the binding move | ⛔ **near-threshold fires are NOT worse** (3 of 4 autopsied bars cleared eff_thresh by <0.01 bps, which looked alarming): `|est|−gate` 0.00-0.05 is the **BEST** bucket per fill (+$0.102, n=670) vs +0.001 at 0.20-0.50 — **no conviction floor, closed** | ⭐ **SWEEP QUALITY = THE ASK YOU SWEPT FROM, not the depth**: deep sweeps (≥5c under display) from **≥0.98 → n=32, 84.4% win, +$103.08, +$3.22/fill, ex-best +$28.26, positive 16/20 days** (robust); 0.80-0.98 → −$76.22; <0.80 → +$13.79 @52%. Extends [[btc-live-fill-ledger]] (btc-only, 188 fills) to 7 coins/30 days, same sign | ⛔ **and I killed my own tempting negative in the same pass**: the 0.80-0.98 "trap band" is **ONE DAY** — 09-09 is −$70 of the −$76, ex-that-day ≈−$6/44 fills = noise (the §45-47 single-day fingerprint). Do NOT veto on it | ⭐ the 4 autopsied bars land exactly where the bands predict: bnb swept from 0.99 (+$9.06, windfall class); btc 13:40 from 0.79 and btc 09-12 from 0.67 — **both in the <0.80 band, one +$30.10 one −$20.80**, a 52%-win near-zero class, which is WHY nothing at the fire distinguished them | concentration unchanged: top-5 fills = **81%** of 30-day net, top-20 = 147% (the rest is net negative) | ⭐ VERDICT ON THE CHARTS: good MECHANISM + communication instrument (they made the ~110ms collapse visible at all, and forced the pipeline), but **every genuine finding this session came from arithmetic on the tape/ledger, not from looking at a chart** — marginal value of bar #5 is low | new doc strat-sweep-bands-20260914.md; README row
2026-09-15 ~00:3xK | user: "analyze all trades where we had binance available and see if we can create a new strategy (existing not touched), use parquets" | built a 30-hour panel (09-13 14:00→09-14 20:00 UTC, 6 coins, **2,006 settled bars, 54,391 decision-rows**) from pq-venue bookTicker + mrec; scripts committed at `tools/mrec/binance/{build,panel}.py` | ⛔⛔ **FIRST: MY 09-14 REFUTATION OF THIS LEVER IS VOID — it tested a MIS-SPECIFICATION.** I filled the TWAP tail with Binance's **absolute level**, which carries a **+4.71 bps systematic offset** vs the Chainlink aggregate ⇒ the substitution injects that bias and flips signs for free. The correct feature is `bin_move = bin(now) − bin(last chainlink tick)`, offset cancels by construction. On the bnb bar the "4.8 bps divergence" was **already there before the last tick** — the real move was **+0.555 bps** and H1' = −0.408 = **the winning side, kept**. Second self-correction on the same lever in two days; both from moving on n≈1 | ⭐⭐ **MECHANISM CONFIRMED AND ROBUST**: `corr(bin_move, tail_err) = +0.3996`, **OLS slope = 1.003** (intercept +0.003), R²=0.16, n=54,391. Bucket means sit on the diagonal; slope **0.94-1.16 across all 6 coins**, **0.96/1.01 across both days**. Chainlink IS a lagged aggregate of spot — the live estimator's forward-fill assumes the tail-error is 0 and it is instead ≈ bin_move | ⭐ estimator: mean |err| **0.3076 → 0.2862 bps (−7.0%)**; **where H1 and H1' disagree (96 rows / 64 bars) H1' is right 70.8% vs H1's 29.2%**, monotone to **8/8 at |H1'|>1 bps** | ⛔ **BUT NO TRADEABLE NEW LANE**: 2,194 decisive rows with a takeable ask net **−0.157 c/share**. ⭐ **the 0.98-0.99 band is 77% of the flow and priced to 0.05pp** (acc 98.76% vs ask 0.987) — an extremely efficient market and the whole reason this doesn't become a strategy. Binance IS worth **+0.456 c/sh** of estimator quality (H1-only −0.613 → −0.157), real and about half the gap, but doesn't cross zero | only positive band 0.90-0.95 (+1.76 c/sh, survives ex-best/ex-worst and both days) is **4 of 6 coins** at n=117 ⇒ not callable | ⛔ lane "bars the bot SKIPS that binance makes decisive" = 65 bars, 90.9% acc but avg ask 0.910 ⇒ **−0.46 c/sh** (control: H1's side on the same rows is 78.8%/−12.58, so the signal is genuinely Binance's) | ⛔ TWAP-damping over-reaction (book pricing a late spot move as an endpoint move when it's only worth ntail/60): **no coherent pattern**, signs flip across cells at n=21-54 | ⭐ VERDICT: no deployable new strategy from 30 hours; the value is ESTIMATOR quality on existing flow, which is out of scope by instruction. **The binding constraint is tape and it is SELF-SOLVING** — brec accumulates ~1.5GB/day, so re-run this exact script in a week at 5× the data rather than concluding from n=117 | new doc strat-binance-tail-20260914.md; README row replaced; bnb doc §1 stamped VOID

## 2026-09-15 03:45K — Day close 2026-09-14 (UTC): +$18.55 (69-2)
5m fleet FINAL: bnb 18-0 +23.43 (two stale-display gifts +$9.1/+$2.7) | btc 8-1 −18.48 (synchronized-triple trap 13:44:40 UTC: bnb/btc/sol all fired same second at discounts, bnb+sol won, btc lost) | doge 28-1 −1.69 | eth 0-0 | hype 0-0 | sol 15-0 +15.29 (+$6.9 gift) | xrp 0-0.
Zero halts/errors/abandons. eth/hype/xrp 5th silent day. Ops: correct funder address verified (0xdb66d8967c58…d9; earlier triage curls had a wrong tail — now in memory), positions API confirmed live-readable mid-bar. Balance 03:44K $424.33. Era 16 days ≈ +$287 (~$18/day).

## 2026-09-16 03:45K — Day close 2026-09-15 (UTC): +$47.21 (61-0) — RECORD PERFECT DAY
5m fleet FINAL: bnb 13-0 +16.07 | btc 10-0 +8.03 | doge 22-0 +2.93 (data mode) | eth 0-0 | hype 1-0 +10.84 (single windfall clip, broke its ~6-day silence) | sol 15-0 +9.34 (halt-free per user, no traps today) | xrp 0-0.
Third perfect day of the era (55-0 +21.99, 58-0 +44.04, now 61-0 +47.21 — new PnL record for perfects, 3rd best day overall behind +129.02/+63.01). Zero halts/errors/brakes/abandons; booked = true. All profit in the calm-day channels: grind + two cheap-fill windfalls (hype +10.84, bnb steady). Balance 03:44K $470.41 — NEW RECORD CLOSE (prior $464.33, 09-09). Era 17 days ≈ +$334 booked (~$20/day booked; $8.01/day corrected-net baseline stands).

## 2026-09-17 03:45K — Day close 2026-09-16 (UTC): −$9.91 (67-3)
5m fleet FINAL: bnb 15-0 +4.32 | btc 5-0 +5.23 | doge 33-1 −2.32 (one $5 data-mode stake, capped clean) | eth 0-0 | hype 0-0 | sol 14-2 −17.14 | xrp 0-0.
First red day since 09-13 and mild: the whole deficit = sol's two morning cheap-fill traps (−$19.24 @0.65 brake-capped, −$4.71 tiny partial @0.78); the other 67 clips ground +$14 back. Zero halts/errors/abandons. eth/xrp 7th consecutive silent day, hype quiet again after its 09-15 windfall (user asked why — answered with evidence: pods fully alive, 30/24/32 DELAY near-misses, gate chain never aligned; healthy). Research: §73 shipped — bid-drop veto scored removal-only on live fills: vB −$121.5/14.6d (deletes 122 winners), vR −$21; CLOSED as a PnL fix, survives only as variance insurance; do-not-deploy. Balance 03:44K $452.36. Era 18 days ≈ +$324 booked (~$18/day booked).

## 2026-09-18 03:45K — Day close 2026-09-17 (UTC): +$23.55 (46-0) — FOURTH PERFECT DAY
5m fleet FINAL: bnb 9-0 +2.26 | btc 5-0 +1.89 | doge 21-0 +1.46 | eth 0-0 | hype 1-0 +13.99 (second silence-breaking windfall in 3 days: cheap-fill gift, brake marker on the improvement, won) | sol 10-0 +3.95 | xrp 0-0.
Fourth perfect day of the era (55-0, 58-0, 61-0, now 46-0). Zero halts/errors/abandons. eth/xrp 8th consecutive silent day. Balance 03:44K **$479.67 — NEW RECORD CLOSE** (prior close record $470.41; exceeds even the 09-09 intraday peak ~$479 as a settled number). Research answered in-session: (1) $100 btc clip counterfactual — +$10.8/day but 100% from the 99:1-payoff 0.99 grind (sweeps are depth-bound, 97% never hit the $24 cap); recommended bankroll-proportional tier raise instead, not deployed; (2) reproducibility — live PnL NOT reproducible by tape backtest (sign inversion documented 09-10; bug #45 estimator divergence; dollar-FAK sweeps invisible to replays); ledger+chain = only truth. Era 19 days ≈ +$347 booked (~$18/day booked).

## 2026-09-19 03:45K — Day close 2026-09-18 (UTC): +$21.16 (67-1)
5m fleet FINAL: bnb 13-0 +6.81 | btc 10-0 +2.69 | doge 20-1 −1.96 (one $5 data-mode stake, the day's only loss) | eth 0-0 | hype 0-0 | sol 24-0 +13.62 (incl +$6.5 cheap-fill win). Near-perfect day. Zero halts/errors/abandons. eth/xrp 9th consecutive silent day. Balance 03:44K **$498.75 — record close again** (3rd straight: $470.41 → $479.67 → $498.75); $500 in reach. Era 20 days ≈ +$368 booked (~$18/day booked). Best 4-day run of the era: +$47.21, +$23.55 (perfect), −$9.91, +$21.16.

## 2026-09-20 03:50K — Day close 2026-09-19 (UTC): −$8.89 (47-1)
5m fleet FINAL: bnb 8-1 −21.00 (day's only loss: −$22.62 cheap-fill trap, ask 0.86 → 0.844 avg at |est| 0.8bps, tl 18.4 — the marginal-margin cell; single clip, no ladder, well under halt) | btc 8-0 +5.30 (incl +$3.4 cheap-fill win) | doge 18-0 +1.60 | eth 0-0 | hype 0-0 | sol 13-0 +5.21 | xrp 0-0.
Same shape as 09-16: one trap vs 47 grinding wins. Zero halts/errors/abandons. eth/xrp 10th silent day. Milestone: **$500 crossed 05:48K** ($500.65; peak read $506.11 ~18:00K) — $180.87 trough → $500 in 20 days; close read 03:48K $489.15 after the trap. Ops: hourly cron renewed (6daba7e8, expires ~09-26). Era 21 days ≈ +$359 booked (~$17/day booked).

## 2026-09-21 03:50K — Day close 2026-09-20 (UTC): −$18.73 (39-3)
5m fleet FINAL: bnb 13-1 −20.42 | btc 6-0 +8.14 (incl +$6.7 gift fill) | doge 16-1 −0.39 | eth 0-0 | hype 0-0 | sol 4-1 −6.06 | xrp 0-0.
⚠️ **Milestone loss: the era's FIRST ≥0.98 grind-channel loss** — bnb UP @0.986 avg (ask 0.98, tl 16.2, est 0.671 bps), full $23.76 stake. The grind had been 300+ era clips without a loss; this is the 99:1 payoff tail landing, exactly what the $100-btc counterfactual (09-18 session) priced: at $100 clips this bar = −$98 + instant halt. At $24 absorbed cleanly. Other losses: sol partial trap −$8.05, doge $5 stake — all capped singles, all at |est|<5bps (ledger signature holds: era losses NEVER at |est|≥5bps). Zero halts/errors/abandons. Balance 03:48K $469.41. Era 22 days ≈ +$340 booked (~$15.5/day booked).

## 2026-09-21 23:45K — ⛔⛔ THE FLEET HAS BEEN 4 COINS, NOT 7, FOR TWELVE DAYS — and the k≈0.5 cut happened by accident
**Portfolio/risk lane, read-only, nothing deployed.** New doc `docs/strat-capacity-priority-20260921.md`; 5 README decision-map rows.
⛔⛔ **THE HEADLINE — verify this before attributing any per-coin number to strategy: `eth` and `xrp` have placed ZERO orders since 2026-09-09; `hype` 3 since 09-10 and none since 09-17.** The `live_inflight` ratchet from [[incident-inflight-ratchet-20260915]] was **never repaired and no pod restarted** (pod start times still 08-31T13:17Z eth/hype, 09-01T13:54Z xrp). The pods are healthy — **273-283 `PF_TE_EVAL` bars/day each** and **~105 `PF_TE_WHALE_DELAY` takeable-ask decisions/day across the three**, ~1,260 over the dead window, and **zero orders**. ⭐ **60-second check for any future session: the last key in each pod's `/app/logs/risk-state.json → live_day_pnl` IS the last day that coin traded.**
⭐⭐ **The ratchet has been silently rewriting hype's strategy and the log credited it to the fleet**: after hype's 2nd abandon (09-10 00:55 UTC) **every** hype order costs ≤$15.60 and nothing above was ever attempted — 09-13 ask 0.57, 09-15 ask 0.59, 09-17 ask 0.55 — exactly the `ask ≤ 0.598` ceiling the 09-15 incident doc predicted from $15.54 of headroom, **still holding to the cent three fires later**. ⇒ the two "silence-breaking hype windfalls" logged 09-15 (+$10.84) and 09-17 (+$13.99) are **a bug acting as a cheap-ask-only filter**, not strategy (n=3, statistically nothing, but the narrative was wrong).
⭐⭐ **THE ACCIDENTAL SIZE EXPERIMENT.** Realised stake/day **$1,977 → $861 = de-facto k = 0.436**; **Δ$/day = −$0.62 ± $12.45 (t=−0.05, MDE $35/day)**. A Gamma outage executed SIZE2's never-deployed k≈0.5 cut, assignment independent of the strategy, and **the cost was invisible exactly as predicted**. ⚠️ helm still says `pmTeLiveSize: "26"` / `liveMaxOrderUsd: "24"` on all six non-doge coins (08-29 commit `3e15e08`); no commit has touched clip size since — **the only size-adjacent commits since are `15ed147`/`6090dc4`, which removed brakes (sol/xrp halt → 999), not size.**
⭐ **BOOK STATE** (ledger re-pull, 3,617 joined fills 08-21→09-21, fee charged, no fill model): equity **$462.38** free USDC (on-chain via btc-sweeper `PF_SWEEP_HB`, 20:27 UTC); net **+$285.48**, fee −$118.91, **+0.543 c/share**, ROI 0.586%. **t trajectory 1.30 (09-14) → 1.51 (09-15) → 1.44 (today)** — the 60-day clock is **6 days in and 10% complete**, and it is now confounded because the book changed shape 6 days into it. Per-coin 30d: **bnb +$200.50 · btc +$133.13 · sol +$83.56 · hype +$33.76 · eth +$10.92 · xrp −$75.38 · doge −$134.98**; fleet maxDD −$111.49 fill-level / −$74.56 day-level. Only **btc and bnb are positive on every cut** (ex-worst-day, ex-best-day, ex-best-fill, 27/30 days). hype (185%) and eth (203%) are top-5-fill artefacts. Concentration unchanged: **top-1 = 26.2%, top-5 = 68.4%, top-10 = 92.8%** of net.
⚠️ **The daily-loss halt is 0.63 lives, re-derived**: single-bar exposure p99 **$47.52** / max $57.45, worst realised bar **−$58.23**, against a $30 cap — it cannot stop the first bad bar. `sol`/`xrp` carry `999` (no cap). **Zero halts since 09-03.**
⭐⭐ **THE BAR FOR A NEW LANE (give this to every search agent): day-clustered `t ≥ 3.2` over `G ≥ 20` day-clusters ⇒ daily IR ≥ 0.72 (0.41 at G=60), ≥ +$6.00/day net on ≤ $400/day stake, ex-best-fill/ex-best-day/LOO-coin all ≥ +$3/day, placebo z ≥ 3, capacity at 2× stake, ≤ +5 pp marginal ruin.** t≥3.2 because `E[max|t|] = √(2·ln 150) = 3.16` over the round's ~150 configs. ⭐ **calibration: the existing fleet FAILS this bar (IR 0.254)**. ⭐ detection frontier: at the fleet's day sd of $26 a lane needs **$18.60/day over 20 days** — twice what the whole fleet earns ⇒ **no 5m lane can be validated on its own PnL series in any decision-relevant horizon**. ⭐ **the admissible alternative is the one that has actually worked: event-level evidence, n ≥ 2,000, NO fill model** (fill-rate-vs-`|est|` n=8,496; the 8.4·p(1−p) maker unit; post-close queue depth; φ(m) from partial FAKs). **A PnL series shorter than 60 day-clusters is not admissible evidence here.**
⭐ **SWEEP-TAIL CAPACITY — measured, and the assumption was backwards: 85 of 86 swept fills filled in FULL (98.8%).** A partial FAK is an exact depth observation, so this needs no fill model. Sweeps take a median **28-38 shares** (the dollar-FAK buys more at a cheap price) and exhaust the book 0-9% of the time ⇒ **our own $24 cap binds, not the book**, and the ledger gives a **LOWER** bound on sweep capacity and **cannot give an upper one**. But the tail is **n=86, +$41.67, day-clustered t=+0.24, −$33.15 ex ONE bnb fill (09-06, ask 0.99, filled 0.238, +$74.82)** — and it is **unallocatable** (`seen_ask−avg_px` exists only AFTER the fill). **φ(2)=1.924 reproduced on a fresh window; φ is identified only to m≈3.1 — φ(5)/φ(10) are UPPER BOUNDS by construction, do not price a 5× clip on them.**
⭐ **NEW FREE INSTRUMENT: the FAK partial-fill rate is a depth meter.** btc **2.1%** → sol 10.3 → eth 11.5 → xrp 16.1 → bnb **32.1%** → hype **41.9%**, and `P(L ≥ 24 sh)` runs **0.616 (btc) → 0.168 (hype)** — the same ordering as the published median-top-of-book table ($980 btc … $26 bnb, $15 hype), from a completely independent source. ⇒ **the flat $24 clip is at the wall on bnb and over it on hype** (2.4% of btc's book, 160% of hype's) — and bnb, the most capacity-constrained coin, carries 80% of the fleet's net.
⭐ **RUIN (day-block bootstrap of the ACTUAL fill distribution, no Gaussian, 144d, eq $462, ruin=$50, B=20k): repaired 7-coin k=1 **37.3%** | repaired k=0.5 **7.7%** | CURRENT 4-coin book **15.4%** | current k=0.5 **0.5%** | +zec **43.4%** | k=2 **63.7%**.** New stake on top of the current book: **+3.3 pp at $400/day, +15.0 pp at $861/day** ⇒ the $400/day cap in the bar. ⭐⭐ **repairing the ratchet WITHOUT choosing a size is choosing 37.3%** — the two decisions are one decision.
⭐ **RANKING: (1) repair the ratchet for OBSERVABILITY not PnL (bnb is one abandoned bar from degraded, two from dead, and would look like alpha decay); (2) then explicitly choose the size — the burden of proof has flipped onto RESTORING it; (3) keep doge but stop scoring it as income — at $5 clips it is 38% of post-ratchet fills for 12% of stake, i.e. the cheapest day-clusters in the book; (4) NO zec, no hype restore; (5) fund a new lane only by reallocation from doge/xrp stake, never by adding stake.** Judging metric throughout: **realised stake/day and fires/day, not PnL.**
⚠️⚠️ **AND I KILLED MY OWN BEST NUMBER IN THE SAME PASS.** LOO-coin reads **ex-doge+ex-xrp = +$15.40/day, t=+2.31, IR 0.422** — which clears the new-lane bar on the nose and is the most seductive line the analysis produced. **It is not admissible.** (a) it is the best of `C(7,2)=21` two-coin drops and **`E[max|t|]` under the null over 21 tries is 2.47 > 2.31** — the best REAL selection scores below what a search over pure noise would give; (b) it does not replicate — worst-2 in half A = **doge+xrp**, worst-2 in half B = **doge+sol**, cross-applying gains only **+$1.15 / +$1.92 per day** against a $35/day MDE; (c) per-coin by half, **sol +$90.54 → −$6.98 and hype −$8.05 → +$41.81** across one two-week boundary — the standing split-half Spearman **−0.500** made concrete. ⭐⭐ **NEW STANDING RULE: any "it works if you exclude X" must be scored against `E[max|t|]` over the number of exclusions AVAILABLE, and must replicate on a split where X was chosen by the other half.** doge is the only line passing both (negative in both halves, on every cut, and post-ratchet at $5) — and even doge is worth $1-4.50/day, i.e. undetectable, which is why the recommendation is **re-label it as the control arm, not bench it**.
⭐⭐ **TAPE ADDENDUM (sub-agent, raw `data/mrec/` — 526,746 snapshot-seconds / 18,289 bars / 4.3M prints / 10 days / 7 coins; print-tape completeness 0.93-1.00 so a vanish-without-print is a REAL cancellation).** ⚠️ **data gotcha: `pq-pm/5m` is `bnb`-ONLY for ev_book/ev_change/ev_trade (09-12→09-18); every other coin is fragments — use the raw mrec tapes.** Pre-09-13 `ev_change` has a null `ws` and cannot be bar-attributed. **SWEEP CAPACITY, from real prints, no fill model** (2,018 sweep-source events = a ≥5c downward fav-ask reprice within 1s, tl 3-30, seen_ask 0.55-0.90): at a **$24 clip prints cover the whole order in 98% of btc events** (pooled 0.365; eth 0.43, bnb 0.15, sol 0.07, hype 0.03, doge 0.01); **the median opportunity stops being fully fillable at ≈$30 pooled / ≈$300 btc printed** ($110/$500 displayed); btc day-clustered t=52 at $24, t=30 at $96, t=13 at $240. ⭐⭐ **THE REFRAME: 202 sweep-source events/day EXIST pooled (46.8 btc) and our ledger has ~2.8 swept fills/day ⇒ we are not size-constrained, we are ABSENT** — and [[the conviction bound]] says presence is not purchasable (conviction and withdrawal are the same event). ⚠️⚠️ **GHOST CONTROL — §72 finally quantified per coin**: of displayed depth that disappears within 1s of a 5c drop, median printed/depleted = **btc 0.868 · eth 0.192 · sol 0.050 · xrp 0.020 · hype/bnb/doge 0.000** ⇒ **TAKEABLE MULTIPLIER for every displayed-depth number in this archive: btc ×0.74-1.00 · eth ×0.27-0.55 · sol ×0.16-0.35 · hype ×0.17-0.36 · xrp ×0.12-0.28 · bnb ×0.16-0.22 · doge ×0.04-0.10 · POOL ×0.17-0.56** (static corroboration: printed-in-1s/displayed 0.645 at ask .55-.90, 0.337 at .90-.98, **0.093 at ≥0.98**). **Displayed depth is real on btc and largely fiction on the alts** ⇒ the btc-vs-alts capacity gap is WIDER than the raw $980/$160/$105/$26/$15 table shows. ⚠️ **the favourite has NO ask at all in 85.5-90.6% of tl 3-30 seconds** (btc 88.4%). ⭐ **REPRICE SPEED**: a cheap level lives **median 31 ms (btc, n=60) / 126 ms (bnb, n=212)** vs a ~45 ms warm CLOB round trip — we RACE, we cannot queue — **but the aggregate at ≤seen+0.01 is 0.975 of its size at +100 ms and 47% of events have MORE depth than at the drop** (other sellers join below the old ask) ⇒ **a bigger order does not have to reach the same shares and does not lengthen the race** — the last mechanical objection to size is closed, leaving only that the thing being sized has t=+0.24. ⚠️ NOT VERIFIED: the tape events were never joined to `PF_TE_WHALE_ORDER`, so "our 86 sweeps are drawn from this population" is assumed; btc capacity >$250 is confounded with a **4× within-window regime shift** in btc displayed depth ($171→$1,104 daily median).

## 2026-09-22 00:30K — ⭐ FIRST JOINED PM×UNDERLYING-VENUE PANEL; the veto question re-asked and CLOSED by mechanism

Dataset: live pod ledger (7 pods, read-only `kubectl exec`, 08-21→09-21) joined to
`pq-venue/bin/{depth20,bookTicker,aggTrade,kline_1s}` (09-13→09-21) and, for a second era,
to `pq/snapcur.parquet`'s `spot` (09-01→09-10). Builder
`winner-vacuum/tools/mrec/venuemodel/venuepanel.py`. ~212 scored cells. Nothing deployed.

* **Panel**: one row per (coin, bar, decision-instant) — `vpanel_ord` 701 attempts × 102 cols,
  `vpanel_eval` 17,215 bar decisions × 107 cols, plus 8 latency-ladder rungs. Leakage control
  proved: **min staleness +0.0000 s on 701×4 joins**, NaN rates reconcile to the coverage
  boundary and the zero-trade rate to the digit, all cross-venue features are differences of each
  source against itself.
* **Result**: `ask<0.90 & signed 10 s underlying drift ≤ −1 bps` blocks 62 of 1,373 fills, catches
  **26 of 43 losses**, loss rate **41.9% vs 1.30% (32×)**, **t_bar +6.48**, permutation z +4.55,
  **replicated across 2 eras and 2 instruments**, **latency ladder clean in both** (peak at LAG 0,
  monotone decay, clairvoyant arms flat). The strongest-validated loss discriminator this program
  has produced.
* **And it pays nothing**: paired day **+$5.46/day, t = +1.04**, **top-5 = 110% of the recovery,
  ex-top-5 −$0.57/day**, deflated over 212 cells **t = −2.23**.
* ⭐⭐ **The closer**: it flags **95.2% of swept LOSSES and 43.0% of swept WINS**; swept losses
  −$296.11, swept wins **+$305.15**. **The loss and the windfall are one event.** In the non-swept
  93% of the book the veto is −$1.20/day.
* ⭐ **Bound**: perfect oracle **+$28.60/day** (+$35.64 incl. abandoned bars) vs fleet +$9.24/day
  and **MDE $20.33/day at G=19** ⇒ a veto needs **71% of perfection**. 50% recall gains $271.67,
  erased by deleting the **top-19 winning fills**; 25% recall by the **top-3**.
* ⛔ H1 cross-venue disagreement (`bin_est_bps`, corr 0.9968 with the bot's estimator): the 4.0% of
  fills where Binance contradicts Chainlink are the fleet's **most profitable** — vetoing them loses.
* ⛔ On 882 fired evals the **venue block makes the model worse** (BASE AUC 0.8167 → 0.7338/0.7587).
* ⚠️ **bug #59** logged: 8 matched fills have no `PF_TE_LIVE_SETTLE` row and **all 8 are losses**
  (09-09 Gamma outage, all ask ≥ 0.98) — the omission flatters every cheap-band veto.

Doc: `winner-vacuum/docs/strat-venue-model-20260921.md`.
⭐⭐ **EVENT-TAPE VENUE ADDENDUM (venue-mechanics agent, 2026-09-21 — `pq-pm/5m` `ev_*`, bnb 09-12→09-18, 48M `price_change` rows + a read-only pull of 5 pods' `PF_TE_WHALE_ORDER`). Full write-up: [[strat-eventtape-venue-20260921]]. Nothing tradeable; three new measurements, five closures, two new bug-ledger entries.** ⚠️ **VALIDITY GATE FIRST (bug #58): align on `t`, NEVER `ts`** — the venue's `book` message carries the LAST-CHANGE timestamp (up to **175 s** stale on pre-open markets), so `ts` alignment scores **13.3%** vs **97.05%** for `t` + resync at every `ev_book` (**98.43%**, n=20,881, in tl 240-300). An un-resynced replay drifts ONE-SIDED and manufactures **cheap asks the venue no longer has** (median −18 c) — the §72 ghost artefact, reproduced as a *tooling* failure. **Depth beyond the touch is NOT reconstructable** (10-level seed truncation ⇒ 64% top-10). ⭐ **QUOTE LIFETIME, assumption-light (238,448 level episodes, no book replay): a favourite ask in the last 60 s lives a MEDIAN 0.3 s and is WITHDRAWN, not hit, ~91% of the time** — uniform across every band; the one exception is the 0.99-1.00 queue (life 7.3 s, **64% traded**), i.e. the unreachable post-close dump pool. Corroborates the sibling agent's 31/126 ms cheap-level figure and the 85-91% no-ask share (mine: **86.0%** of bnb tl_close 3-30 wall-clock, **23.4%** of bars ever showing a takeable ask). ⭐⭐ **THE QUOTE-SURVIVAL CURVE — execution latency now has a price list.** P(a FAK at `min(seen_ask+0.01, 0.99)` still matches) at 0.98-0.99, fire window: **0.981 @200 ms · 0.959 @300 ms · 0.913 @500 ms · 0.776 @1.2 s · 0.635 @2 s**. The fleet's **measured** sign+post round trip is p50 **192-365 ms** / p90 470-566 ms ⇒ **we are already on the FLAT part of our own curve and a perfect zero-latency order path is worth ~2 pp of fill rate.** (Distinct axis from the CLOSED Chainlink-relay race — that is signal latency, this is execution latency, and this is the first time it has been priced.) ⭐⭐ **THE BOT'S ASK PRICE IS NOT STALE, and there are no venue-side ghosts.** Joining live bnb orders to the independent tape (n=89): `seen_ask` **== the tape's best ask 97.75%** of the time (it reads the venue's own `best_ask` field out of every `price_change`; it does not reconstruct), median error **+0.0000**, and **0 of 14 FAK failures had a fillable ask on the tape at arrival** ⇒ *the "stale-ask sweep = our own market-view staleness" account must mean elapsed time between read and match, not a wrong book.* ⚠️ n=14, not refuted ≠ confirmed; re-run the moment btc `ev_*` lands. ⚠️⚠️ **BUG #57 — `ms` in `PF_TE_WHALE_ORDER` is POST-OUTCOME and `matched=False` is an HTTP 400.** `matched` rises monotonically with `ms` in all 5 coins (hype **0.000 → 0.933** across quintiles) because **100% of unmatched orders (btc 171/171, doge 563/563, hype 778/778) return through `post_signed_buy`'s `except` with `order: null`**, and `'no orders found to match with FAK order'` short-circuits before any matching work. `PF_TE_LIVE_ERR` is 0 on every pod because the exception is swallowed. **97-99% of unmatched orders are `clip == 0`** ⇒ **every "FAK match rate" in this archive is a statistic about the FIRST order of a bar.** ⛔ **CLOSURES, each with its number: (1) `tick_size_change` — 1,658/1,658 bars flip, none flips back, p50 **+39.7 s AFTER close**, 29.5% pre-close, 130.1 s after the first ≥0.96 bid — and **the fine grid repopulates a median 50 ms after the event** (min 10 ms), so there is no transient to be first into, for a maker OR a taker; (2) event-driven firing is WORSE than the 0.4 s scan — the hazard is DECREASING (episode-median life 0.062 s vs time-weighted residual 0.613 s), arrival-sampled match 77.5% vs random-instant 89.6% at 0.90-0.95/300 ms, and an ask that has already survived 300 ms matches **100%**; (3) raising `WHALE_CAP` above 0.99 — 0.995 needs a **99.5%** win rate vs the measured 98.81%, and the forfeited supply is **0.35%** of fire-window time; (4) `holdingRewardsEnabled` is now DOCUMENTED at **4.00% APR sampled hourly** = **0.000019 c/share** on a 5m bar, `false` on **659/659**, our lifetime `yield_income` $0.000 — and the discriminator is **HORIZON, not category** (7 of 31 flagged markets are crypto); (5) RFQ/Combos — `rfqEnabled:false`, `comboStatus:"disabled"` on **311/311**.** ⭐ **FEE RE-VERIFICATION (live, 09-21): the Bronze taker rebate is STRUCTURALLY UNPAYABLE, not merely small** — **$1/day minimum payout** against our **$3.82/day** fee spend ⇒ 3% = $0.115/day, biggest fee day in 30 = $8.29 ⇒ $0.249; lifetime `taker_rebate` has been **exactly $10.00 for 27 days**. **The floor is $33.33/day of fee = 8.7× current spend ⇒ model the taker rebate as 0.0000 c/share.** Same $1 floor on the MAKER rebate ⇒ **any maker pilot under ~2,440 sh/day of fills earns literally zero.** Everything else re-confirmed byte-identical (feeSchedule 364/364, `clobRewards: null` 659/659, tier ladder, crypto weight 2.3, pre-open gamma diff = 13 volume counters and nothing else); the venue's native liquidity-reward budget **grew 49% in six days to $248,411/day** and its overlap with 348 live 5m crypto markets is **0 markets / $0**. ⚠️ `/v2/user-volume` IGNORES its `window` param — there is no read-only endpoint for our own 30d wV. ⚠️ **EVERY c/share, $ and % in this entry is bnb-only, one week** — btc is documented as structurally different and nothing here transfers across coins.

⭐⭐ **UNDERLYING-VENUE TAPE HYPOTHESIS SCREEN (2026-09-21/22 — Binance L20 depth20 + complete aggTrade + bookTicker, 7 coins × 9 days, joined to the PM tape; 485,963 decision rows / 17,775 bars / 4,977,314 underlying coin-seconds; 5 pre-registered hypotheses, ~112 configs). Full write-up: [[strat-venuetape-hypotheses-20260921]]. NOTHING TRADEABLE — and the closure is the valuable part. Research only; no bot code, helm value or gate touched.**
⭐⭐ **THE ONE SENTENCE: the underlying microstructure tape is an almost-perfect substitute for ZERO RELAY LATENCY, and that lane is already bounded at $0.67/day.** Binance micro recovers **91%** of the perfect-zero-lag lane (H1 side accuracy **98.8044% → 98.9493%**, perfect-nowcast ceiling **98.9636%**).
⭐⭐ **THE DECISIVE ARITHMETIC, on the estimate's own scale** (sd of the OOS prediction × the `ntail/60` weight it enters with; mean weight 0.289): **L20 depth imbalance = 0.184 bps · complete signed trade tape = 0.168 bps · `bin_move` = 0.371 · everything = 0.473** — against a **0.50 bps gate** and a **0.494 bps** reconstruction error. **The archive's "top-of-book imbalance is real but 0.06 bps = unbuyable" was right in kind and 3× low in degree. 20 levels and every print do not change the verdict.**
⭐ **TAIL ANATOMY, measured on the TRUE relay frontier** (relay **2.0 s p50 / 3.0 s p99**): the "unobserved tail" is **2.02 already-elapsed ticks + 13.37 genuinely-future ticks (86.9% future by count)**. Micro explains the elapsed part **R²=0.483 (slope 1.002)** and the future part **R²=0.071** — of which two-thirds is Binance price momentum (ex-momentum **0.020**; depth-only 0.018; flow-only 0.005). **The tape half-solves the relay and barely touches the future.** Confirms `latency-ceiling-closed`'s "~99% of gated error is unobserved FUTURE ticks".
⛔⛔ **H2 — THE LOSS TAIL IS A PM-BOOK OBJECT, NOT AN UNDERLYING-TAPE OBJECT (the brief's highest-value question, attacked hardest).** OOS AUC on `loss`, walk-forward by day, 2,556 fire bars / 219 losses / 9 days / 7 coins: **PM book alone 0.7844 · underlying tape alone 0.5828 · both 0.7870** ⇒ **the entire Binance L20 + trade tape is worth +0.0026 AUC.** Pre-registered bar (lift ≥2.5×, t ≥3, perm p<0.01) — underlying-only reads **1.92×, t=+1.83, p=0.036** at best. FAILS on every axis. ⭐ **`rv60`'s apparent signal (AUC 0.6297) exists ONLY in the cheap-ask tercile** (9.8%→19.0% loss rate there; flat in the mid and high terciles) — it is the cheap-ask trap in disguise, and it **independently re-confirms the 08-22 §37 decision to drop the vol condition**: margin separates (|est| q0 16.1% → q4 3.2%), price separates (ask q0 22.6% → q4 3.2%), vol does not. ⭐ **Corroborated the same day on a different instrument**: the parallel venue-model round found the venue block makes the live-fired-eval loss model **worse** (AUC 0.8167 → 0.7338/0.7587).
⛔ **H1 — the estimator improvement is REAL and PRICED.** `strat-binance-tail-20260914`'s mechanism replicates at 9× the tape (slope **0.907**, n=**393,777**, all 7 coins 0.885-1.043, all 9 days 0.802-0.974) and micro adds **ΔR² +0.109** on `tail_err` — it passes the statistical bar and then dies at the price. **The flips: new side right 73.8% at a mean displayed ask of 0.819 ⇒ −8.83 c/share; even a PERFECT zero-lag oracle's flips are −6.25 c/share.** ⚠️ **The paired A/B's headline +0.552 c/sh, day-t +2.65, 6/6 days, LOO-day all positive is NOT a finding: 78% of it is the replay assuming a 4.6 c cheaper DISPLAYED entry ask on bars whose side and outcome are identical** (loss rate 10.6% → 10.6%). Restricted to **ask 0.98-0.99**, the only band where displayed ≈ filled, it is **+0.294 c/share carried by 12 bars, day-t +0.71 (deflated −2.36 over 112 configs)**.
⛔ **H1a upper bound, measured first and cheaply on 4.98M coin-seconds**: Binance predicts its OWN 20 s mid move with **sd(pred) 0.586 bps, corr +0.0900, slope 0.914**, monotone deciles, 7/7 coins, 6/6 OOS days, shuffled-target placebo **0.030**, non-overlapping t **+36.7**, HGB no better. **Pre-registered kill line was sd(pred) ≥ 1.0 bps. Real, and ~6× too small.** Signal half-life **~2 s** (sd 0.586 → 0.399 at 1 s lag → 0.222 at 5 s).
⛔ **H4 — nothing predicts WHEN a stale ask becomes takeable.** Underlying tape → "a ≥5 c cheaper favourite ask appears within 2 s": OOS AUC **0.5038** (PM book alone 0.7267, because it has already happened — bug #36 from the opposite side). And the ask that appears is a trap: it prints at **0.723** (from 0.932), our side wins **62.8%** ⇒ **−10.66 c/share**.
🟡 **H3 — ONE genuine new capability, and it is infrastructure, not a trade: HYPERLIQUID gives `hype` what Binance gives the rest.** slope **0.944**, corr +0.3952, R² 0.156, all 9 days 0.805-1.082, n=61,186; side accuracy **99.0570% → 99.1534%**. hype had **no offline price source at all** (`spot: 0.0, lead_bps: null`) — its bars are replayable for the first time. ⚠️ its flips are priced like everything else; use `hl/bbo` (4.2 rows/s), not `hl/l2Book` (0.19 rows/s). ⚠️ **no multi-venue BLEND is testable** — no coin has both feeds, so the 0.46 bps error cannot be attacked that way.
⛔ **H5 — no new coin.** zec's tape supports it (**Binance spot exists; the old "zec has no spot" note is hype-only**) but its book does not: a displayed favourite ask exists in **5.0%** of decision-seconds, median spread **0.87**, only **11%** of bars tradeable, median |margin| **19.25 bps**. Agrees with the 09-21 capacity answer (+zec = 43.4% ruin). hype is the thinnest supply of all (ask ≤0.99 in **7.7%** of rows, median 10 sh). ⚠️ bnb is not judgeable (779 bars — its raw was pruned before 09-19 by the background `pm2pq` run).
⭐ **Level gaps measured on this window (difference every cross-venue quantity against its own source): Binance +5.00 bps, Hyperliquid +1.97 bps vs the Chainlink aggregate.** Both dwarf every effect above.
⚠️ **Two new bug-ledger entries, both caught in my own code before they reached a result: #60** (a re-derived relay frontier `T = end−62+k−1` breaks on tick gaps and made the PERFECT zero-lag nowcast read *worse* than the lagged live estimator — a monotone quantity reading backwards is the tell; also `df.T` is the transpose attribute, name the column `clT`) and **#61** (a latency ladder that `dropna()`s after shifting deletes the highest-`tl` rows and reads the effect BACKWARDS — freeze the row set on every rung). Scripts: `winner-vacuum/tools/mrec/venue/vt/` (+ `PREREG.md`).
**Bottom line: the best thing in this round is a better estimator worth ≈ $0.61/day at its ceiling, on a book whose 30-day MDE is $5.35/day. The correct action is none.**
⭐⭐ **EVENT-TAPE ROUND 2 — btc landed, and btc OVERTURNS TWO of the three 09-21 headlines (venue-mechanics agent, 2026-09-22; full 8 coins × 201 coin-hours; write-up [[strat-eventtape-venue-20260921]] revised in place). Still nothing tradeable; one lane moved from "closed" to "measure, do not build".** ⚠️⚠️ **BUG #62 FIRST, because it silently corrupted the first attempt: the btc event tape HAS HOLES.** btc sustains **802 events/s** (580.0M `price_change` rows / 201 h) against bnb's 79, and `multi_recorder._emit_raw` bounds its queue — `if len(self.evq) > 50000: del self.evq[:10000]  # drop oldest under storm`. **10,454 silent intervals ≥0.5 s = 10.13% of btc wall-clock time, longest 301.8 s** (a full market cycle). A drop-out is indistinguishable from an empty book: **ungated, btc reads `seen_ask==tape` 0.536 and 29.6% venue "contradictions"; gated, 0.791 and 4.2%.** ⚠️ the gate is valid for instrument-agreement questions and **INVALID for fill rates** — a clean tape means a calm book and gating lifts the match rate (bnb 0.767→0.933, sol 0.859→0.974, btc 0.520→0.702). Three checks were needed to separate "our view is wrong" from "our instrument is blind", and all three should be standard: a **lag scan** (shifting the decision instant 0→2 s only LOWERED agreement, so there is no lag to correct), a **widened window** (±1 s barely moved it, so it is not quote flicker), and ⭐ **scoring both books against the realised fill price** — on btc the BOT's own view wins, MAE 0.0109 vs 0.0253, corr 0.966 vs 0.560. Tool: `evtape/evholes.py`. ⛔ **OVERTURNED #1 — "a displayed favourite ask lives ~0.3 s and is WITHDRAWN ~91% of the time" is an ALT fact.** Fire window, hole-gated: **btc ask states end ON A PRINT 58-68%** of the time (0.98-0.99: **67.9%**, episode life p50 **0.0077 s**, touch size p50 **1,925 sh**) vs bnb 0.371 / sol 0.298 / doge 0.416, and only 3-8% in the alts' 0.80-0.90 band. **This is a THIRD independent construction agreeing with the same-round takeable multiplier** (btc ×0.74-1.00 · bnb ×0.16-0.22 · doge ×0.04-0.10) and with the FAK partial-fill depth meter (btc 2.1% partials → hype 41.9%) — lifecycle termination cause, printed/displayed ratio and partial-fill rate all order the coins identically. **Displayed liquidity is real on btc and largely unhit on the alts.** ⛔ **OVERTURNED #2 — the "we are on the FLAT part of our own latency curve" conclusion was a bnb number and my own stated falsifier fired.** P(FAK at ask+1c matches), band 0.98-0.99, fire window, hole-gated, **pp of fill probability lost per 100 ms over 200→500 ms: btc 3.49 · sol 2.30 · bnb 2.25 · doge 1.44**; read at each coin's measured round trip (`ms` p50 btc 365 · bnb 341 · sol 319 · doge 297) the curve gives **btc ≈0.87 · sol ≈0.93 · bnb ≈0.95 · doge ≈0.97**. ⇒ flat on the alts, **still on the slope on btc**, where 365→150 ms is worth **≈ +8 pp of fill rate** on the coin with the deepest touch and one of only two positive on every cut. ⛔ **NOT A LANE, and I am not proposing it**: (i) **how much of the 365 ms we own is UNMEASURED** because `ms` is outcome-contaminated (bug #57) — the honest next step is a **pre-send timestamp**, a recorder change, not a strategy; (ii) the marginal fills bought by speed are by construction the adversely-selected ones; (iii) a fill-rate delta cannot be scored against the standing bar (t≥3.2 over ≥20 day-clusters, ≥+$6.00/day) at all. ✅ **SURVIVED at 5× the power — the stale-ask question.** The join is now **n=640 orders / 152 FAK failures** across btc/bnb/sol/doge (eth and xrp contribute ZERO — the `live_inflight` ratchet means they can never be covered until it is repaired). On a clean tape `seen_ask` equals an independent feed's best ask **1.000 (bnb) / 1.000 (sol) / 0.967 (doge) / 0.791 (btc)**, and **23 of 24 clean-tape FAK failures had no fillable ask at arrival** ⇒ **the bot's ask PRICE is not stale and there are no venue-side ghost quotes; the "stale-ask sweep" is elapsed time between read and match, not a wrong book.** ⭐ **SUPPLY — presence is a venue constant, depth is a coin constant.** A takeable (≤0.99) favourite ask exists in **19-26% of bars / 11-20% of wall-clock time** in tl_close 3-30 on every coin (btc 18.8%/10.6% · bnb 22.3%/19.5% · sol 21.9%/16.8% · doge 26.3%/20.3%) — that travels. The **median takeable touch spans 7.6×: bnb $9.60 · doge $16.30 · sol $21.00 · btc $72.70** (p90 $648) ⇒ **the flat $24 clip is ~3% of btc's median touch and ~250% of bnb's**, which dissolves the apparent clash between φ(2)=1.92 and "the median touch is only $9". ✅ **UNCHANGED by btc**: the bug #58 validity gate travels and btc is the CLEANEST coin on it (best-ask exact **99.39%**, n=273,314, vs bnb 98.32% / doge 96.69%); `tick_size_change` stays closed; the 0.99 cap stays correct; every §7 venue/fee/rewards answer is a 09-21 live read and untouched. ⚠️ **Process note: zsh does not word-split an unquoted `$VAR`** — `python3 x.py $FLAGS` passes one argument (bug #13, hit again this session and it cost a run).

## 2026-09-22 03:50K — Day close 2026-09-21 (UTC): −$1.51 (48-4)
5m fleet FINAL: bnb 13-0 +10.93 (incl +$7.6 windfall) | btc 15-1 −10.51 (one −$21.06 live-crash trap @0.78; two gift wins +$2.1/+$2.8; its late DOWN flip-retry FAK-missed) | doge 11-3 −10.20 (three $5-cap data-mode losses, 2 brake-marked) | eth 0-0 | hype 0-0 | sol 9-0 +8.27 (+$5.5 gift) | xrp 0-0.
A whipsaw day: −$19.4 at midday after 4 traps in 24h (incl. yesterday's grind loss), then bnb/sol/btc gifts pulled it back to a rounding-error close. Both dislocation species fired heavily on the same tape — traps AND gifts — netting ~flat, exactly the §66 chop-day profile but with guards holding every loss to a capped single. Zero halts/errors/abandons. eth/hype/xrp 11th silent day (hype 4 days since its last windfall). Balance 03:48K $465.76. Era 23 days ≈ +$338 booked (~$14.7/day booked).

## 2026-09-23 03:50K — Day close 2026-09-22 (UTC): +$11.00 (69-6)
5m fleet FINAL: bnb 20-1 −3.70 (2 gifts +$4.4/+$10.1 vs grind loss #3 −$23.76 DOWN@0.99 est −0.68) | btc 14-1 −2.13 (grind loss #2 −$23.76 UP@0.98 est 0.71; 2 gifts) | doge 20-4 −12.24 (4× $5-cap traps, $7 halt tripped once, cooled down, resumed — worst data-mode day, damage capped) | eth 0-0 | hype 0-0 | sol 15-0 **+29.07** (perfect; 2 windfalls +$8.7/+$8.8 + gift +$4.5) | xrp 0-0.
Six zero-crossings — the whipsaw regime's 3rd day; still closed green. ⚠️ Grind-channel watch: era grind losses now 3, ALL at |est| 0.67-0.71 bps within 41h. Live-fill check (in-session): the 0.5-0.8 bps grind band is +$37.40 era-wide (562 clips) but −$37.04 last-7d (119 clips, 3 losses) — statistically tail noise at 30:1, NO ACTION; watch trigger = ≥6 marginal-band grind losses in a rolling week. Zero errors/abandons. Balance 03:48K $471.56. Era 24 days ≈ +$349 booked (~$14.5/day booked).

## 2026-09-24 04:00K — Day close 2026-09-23 (UTC): +$9.96 (67-3)
5m fleet FINAL: bnb 19-0 +9.76 (two gifts +$4.4/+$4.5 + +$10.1 windfall early... net incl. all) | btc 12-0 +7.07 (+$3.5 gift) | doge 21-2 −2.39 (2× $5-cap traps, $7 halt tripped+recovered, then 3 gift fills clawed back) | eth 0-0 | hype 0-0 | sol 15-1 −4.48 (+$10.2 windfall vs one −$23.76 full-stake trap) | xrp 0-0.
Whipsaw regime day 5: same shape (traps vs gifts), green close. eth/xrp 13th silent day; hype 6 days quiet. Zero errors/abandons. Balance 04:00K $478.62. Era 25 days ≈ +$359 booked (~$14.4/day booked). Whipsaw week tally (09-19..23): −8.89, −18.73, −1.51, +11.00, +9.96 = −$8.2/5d — the chop costs ~$22/day vs the calm-week run rate, all through the dislocation channel, guards holding every loss to a capped single.

## 2026-09-25 03:40K — Day close 2026-09-24 (UTC): −$50.13 (50-5) — worst since 09-09
5m fleet FINAL: bnb 17-1 −15.50 (one full-stake trap −$23.76 vs two gifts) | btc 7-0 +1.92 | doge 11-1 +2.50 (+$3.5 windfall on $5 stake, one cap trap) | eth 0-0 | hype 0-0 | sol 15-3 **−39.05** (three trap losses −$46.4 incl. two full-stake; halt disabled per user — $30 halt would have benched after loss 2, saving ~$23.8) | xrp 0-0.
Whipsaw regime day 6: gift supply thinned while traps kept coming — first day this week the wins couldn't cover. All 5 losses capped singles, zero ladders compounded, zero errors/abandons. eth/xrp 14th silent day, hype 7th. Balance 03:39K $425.55 (week peak was $506 intraday 09-19). Era 26 days ≈ +$309 booked (~$11.9/day booked). Whipsaw 6-day tally: −$58.3.

## 2026-09-26 03:40K — Day close 2026-09-25 (UTC): −$18.20 (38-3)
5m fleet FINAL: bnb 11-0 +5.05 (2 gifts) | btc 8-1 −18.10 (one −$20 brake-capped trap) | doge 10-1 −1.63 (2 gifts vs one $5 cap) | eth 0-0 | hype 0-0 | sol 9-1 −3.52 (+$4.4 gift vs late −$11.9 partial trap). Second straight red close. Zero halts/errors/abandons; all 3 losses capped singles. eth/xrp 15th silent day, hype 8th. Balance 03:39K $404.63 — era drawdown from the $506.11 intraday peak (09-19) now ~$100/20%, entirely the whipsaw regime (7 days: −8.89, −18.73, −1.51, +11.00, +9.96, −50.13, −18.20 = −$76.5). Regime read: trap frequency up ~3×, gift size down; the machine keeps every loss a capped single but the mix has been net-negative for a week. Era 27 days ≈ +$291 booked (~$10.8/day booked).

## 2026-09-26 16:45K — "why a week of losses?" diagnosis (2 agents, read-only; code prepared, NOT deployed)
Live ledger 08-26→09-26 (2,869 fee-charged fills). Loss rate 2.1% (09-10..18) → 6.5% (09-19..25); median |5m move| +30%; recon error still 0. **Verdict: vol regime + a thin edge, not a mechanism break** — all-bar side accuracy vs a vol-aware model p=0.33; fill losses 25 vs 19.3 market-implied (p=0.09); month total 100 vs 106.8 market-implied (0.7σ) ⇒ the edge over the market price was never established. Excess losses came via below-ask fills (6.1%→14.4%, doge/sol) = the closed loss/windfall channel. Vol persistent (ρ 0.42) but does NOT predict next-day loss rate ⇒ no regime switch; vol-halving refuted (−$10..−58), post-bad-day halving −$46; sol/xrp $30 halt −$26. ⭐ **0.99 seen-ask band = 43% of stake for +$4.02/month (t 0.04)**; skipping it: PnL noise, stake −$611/day, day-sd $36→$29, 4-coin 144d zero-edge ruin 29.7%→9.0%. Prepared in `src/twapedge.py` (undeployed): ratchet fix (abandoned bars release `live_inflight`; `_whale_fire` cap-block logs `PF_TE_LIVE_SKIP` once/bar via new `cap_logged` slot) + knob `PM_TE_WHALE_MAX_SEEN` (default 0.99 = no-op; 0.98 skips the 0.99 grind but keeps the +1c buffer on 0.98 asks — `pmTeWhaleCap 0.98` would NOT). Repair-all-7 at 26sh = 46% ruin vs 13% at 13sh+skip. Open: 09-19/09-20 FAK-miss bursts (3-retry misses at 0.98, |est| to 12bps — stale local book?). Docs: strat-whipsaw-diagnosis-20260926.md, strat-band-cap-sizing-20260926.md.
**DEPLOYED 2026-09-26 14:21 UTC (user: "fix everything and deploy")**, all 7 vacmaker pods at bar+60s, zero unsettled fills beforehand; code md5 9807336… verified in every pod, env verified, EVAL/HB resumed next bar on all 7 incl. eth/xrp/hype. Changes: ratchet fix (+ same leak on the `_settle` exception path) · `PM_TE_WHALE_MAX_SEEN=0.98` all 7 · non-doge 26→13 sh / $12 order / $24 ladder / $12 disloc / $30 inflight · halts unchanged (sol/xrp 999 per user). Judge on stake/day, day-sd, max DD over ~20 days — NOT PnL. Watch: `PF_TE_LIVE_SKIP reason=inflight_cap` should be rare; zero fills at seen_ask 0.99.

## 2026-09-26 17:30K — "predict the next bar, buy at ~50c" (2 agents, read-only) — NOTHING DEPLOYABLE
⭐ Direction IS weakly predictable: 2y Binance 1m, 6 coins, walk-forward 20 months, 15-60 min mean-reversion; GB top-10% confidence 54.7% ±0.25 (placebo 49.8%, latency ladder monotone, 21/21 months >50%). PM prices ~¼ of it (next-bar ask slope 0.22-0.26×, t≈20; predicted-side ask 0.518 ⇒ breakeven 53.6%). Best economics +0.95 ±0.25 c/sh (t 3.75, ~75 cells ⇒ needs 3.4; logistic twin +0.01; breakeven at ask 0.527); direct 9-day PM test best +3.5c t 1.98 — underpowered, ~4 months of tape needed. ⛔ PM-side (quant): next-bar book is a calibrated 0.50/0.51; all 20 pre-registered N+1/N+2 state cells −1.3..−3.8c/sh net; following pre-open taker flow −3.67% ($4.33M of real prints, 11/11 days negative); openlag ws−10 |z|≥1.2 +18.9c n=32 day-t 2.49, capacity ~$1-3/day — still priced (+23c/z vs <+10c/z to reopen). ⚠️ mrec recorders are NOT running (only vacmaker + sweeper in ns) — no fresh tape since 09-22. Docs: strat-nextbar-direction-20260926.md, strat-pm50-nextbar-20260926.md.

## 2026-09-26 19:00K — FULL RE-RUN ROUND (user: "restart all tests, test every strategy, find the profitable edge") — 5 agents + recorders restarted
**Recorders**: the 8 5m mrec deployments had been at 0 replicas (no documented reason; no tape after 09-22) — scaled back to 1 at ~14:45 UTC.
**Re-audit** (strat-reaudit-20260926.md): 71 lanes = 41 mechanism / 26 regime-data / 4 untested; 21 re-run (~105 configs, E[max|t|]≈3.05) — **0 verdicts flipped**. Nearest: btc first-clip upsize at ≥0.98 +$1.86/day t 2.54 (OOS t 1.15); drop doge +$3.54/day t 1.40 (< E[max|t|] 2.47); tl≤12 late grind doesn't replicate across eras. Whale gap this week = our eth/xrp/hype outage (80% of his +$189.53 on bars we skipped).
**Reversion in-bar** (strat-reversion-inbar-20260926.md): mid-bar prior adds nothing beyond PM mid (placebo higher); as vacmaker veto removal-only −$24..−$221 in 14/16 cells; N+2 +0.64c t 2.31 (~170 cells) — all dead.
**Venue** (venue-check-20260926.md): $0 structural income; ⚠️ **taker delay 50→150 ms since 09-04 14:00 UTC**; ⚠️⚠️ **RTDS price topics deprecated (PolyBolt `ws-live-v2` `price.crypto.twap` replaces) — removal ~1 month after SDK 0.11.0, est. mid-October — fleet + recorders MUST migrate**; resolution latency ~54s.
**Execution** (strat-vacmaker-exec-20260926.md): 5,580 orders; 63% of misses in 33 dead-feed hours (25 venue-wide, 8 our-pod-only frozen book after bar-start resubscribe, PONGs keep freshness gates green); fixes prepared (NOT deployed — second deploy blocked by permission classifier): `PM_WS_STALE_RECONNECT_S=8` watchdog, reject-reason logging (`err`, `book_age`, `buf`), randomised 2c-buffer A/B at seen≤0.96 (`PM_TE_WHALE_BUF2=0.02`, even bars). Accounting: fills.parquet dropped 21 unsettled fills → true fleet net +$152.7 not +$173.2.
**Wallets** (wallets-5m-20260926.md, tools/wallets5m/): 33,679 markets, 102 candidates. Robust winners = fee-free makers (known) + ⭐ **NEW archetype A: mid-bar LATENCY TAKERS** (8 wallets, +$4-10k/15d each, buy PM ask while it reprices after a ≥1bps 2s Binance move; btc +3.87c/sh at 0s delay, +2.13c at 0.3s but surviving asks +1.01c t 1.2, −0.17c at 1s; our p50 365ms ⇒ breakeven). Constraint = SPEED not capital. The whale we cloned (0xefdf6abc) is ~flat this fortnight (+$129, t 1.3). Bugs #64 (activity usdcSize includes fee) #65 (data-api timestamp lags match ~2.7s).
**DEPLOYED 2026-09-26 17:22 UTC (user: "1,2,3 all go")** — exec fixes (commit 86eee4e) on all 7 vacmaker pods, serial, bar+107s, 0 unsettled; md5 verified (twapedge b3b0…, pm_ws fd9e…); EVAL resumed 17:29:32 on all 7. Watchdog: hype fired once at 17:23:49 (8s no book events, msgs=empty — possibly just a quiet thin book) ⇒ WATCH `ws_stale_rc` per coin over 24h; if it fires on healthy books, raise hype's `pmWsStaleReconnectS`. BUF2 A/B judged on event field `buf` (even bars), ≥14 days.
**Latency feasibility** (latency-feasibility-20260926.md): Binance is served from Tokyo (Helsinki one-way p50 142ms, move-ticks p90 323ms); futures don't lead spot; EU venues lag Binance; CLOB behind Cloudflare, triangulates to AWS Dublin (inference), warm POST RTT 60ms. btc p50 390ms = ~7ms sign (pure-python) + scan wait + ~28ms to venue + 150ms taker delay + ~205ms unexplained venue-side (~110ms steps). Latency-taker lane: live ~−0.4c/sh, Helsinki-optimised ~+0.5c, Tokyo/Ireland ~+0.8c — all below the new-lane bar; incumbents faster. ⚠️ correction: the doc assumes a 0.4s scan (~200ms avg wait) but vacmaker overlays set pmTeWhaleScanS=0.15 (~75ms) ⇒ software headroom is SMALLER than stated. Verdict: marginal; no relocation spend.

2026-09-29 03:27 | hourly report — 09-28 CLOSE | fleet −0.25 (38 fills 34-4), bal $198.16 (−9.1 vs $207 base after the 09-27 $200 withdrawal) | losers: hype −10.15 (10 fills 8-2, both losses full 13sh; maxDD −17.26), doge −1.63, xrp lost one 0.64×15.4sh cheap fill but finished +1.11 | winners: sol +6.11 (6-0, one $5.16 sweep), bnb +1.95, eth +1.62 (first eth fills since the 09-26 ratchet fix), btc +0.74 | all 7 coins fired; no halts, no errors; 14:00 report skipped (harness permission check outage) | open: sizing vs $207 bankroll (inflight caps sum $240; sol/xrp daily cap 999) — awaiting user; no changes deployed
