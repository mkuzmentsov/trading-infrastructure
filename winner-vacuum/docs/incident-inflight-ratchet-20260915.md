# ✅ REPAIRED 2026-09-26 14:21 UTC — `live_inflight` ratchet (was: silently killed coins)
**Deployed all 7 pods (user-approved):** abandoned bars and `_settle` exceptions now release
their inflight budget; `_whale_fire` cap-block logs `PF_TE_LIVE_SKIP` once per bar (`Bar.cap_logged`).
Shipped together with the size cut (non-doge 26→13 sh, $12 order, $30 inflight) and
`PM_TE_WHALE_MAX_SEEN=0.98` — see strat-band-cap-sizing-20260926.md. Revert: `git revert` + redeploy.

# (history) ⛔ LIVE DEFECT: `live_inflight` ratchets up permanently and silently kills coins
**Found 2026-09-15 by the quant-analyst agent while looking for a selection effect.
Independently re-verified in this session. NOTHING DEPLOYED — both repairs are the user's call.**

## Status right now

| coin | leaked | headroom of $60 | can still fire? | pod age |
|---|---|---|---|---|
| **eth** | $47.52 | $12.48 | ⛔ **NO — dead since 09-09 19:59 UTC** | 15d |
| **xrp** | $47.52 | $12.48 | ⛔ **NO — dead since 09-09 19:59 UTC** | 14d |
| **hype** | $44.46 | $15.54 | ⚠️ only at **ask ≤ 0.598** | 15d |
| doge | $14.85 | $45.15 | degraded (fires at $5 clips) | 12d |
| bnb | $0 | full | ✅ one bad bar away | 15d |
| btc / sol | $0 | full | ✅ **only because they restarted** | 40h / 2d8h |

**Three of seven coins have been dead or crippled for six days.** The pods are `Running`, the WS is
ready, balance is $466.96, they presign every bar and still emit 30-58 `PF_TE_WHALE_DELAY`
decisions/day on takeable asks — and never fire. Nothing in any log says why.

## The bug

`winner-vacuum/chart/files/scripts/twapedge.py`, `settle_loop`:

```python
if up is None:
    if now > ws + BAR_SECONDS + 900:
        bar.settled = True            # <-- live_inflight NEVER decremented
        _event("PF_TE_SETTLE_ABANDONED", ...)
    continue
```

`live_inflight` is incremented on every fire (lines 489, 551, 1188, 1348) and decremented **only on
the normal settle path** (lines 852, 864). When a bar's outcome is unresolvable for 15 minutes the
abandoned path marks it settled and `continue`s — **skipping both decrements forever**. The counter
is in-memory, so it ratchets monotonically until `live_inflight + clip > LIVE_INFLIGHT_CAP` ($60)
blocks every fire.

⚠️ **And the block is silent.** `_whale_fire` (line 1328):
```python
if self.live_inflight + sh * ask > LIVE_INFLIGHT_CAP:
    return                            # no event
```
Its two sibling call sites both log `PF_TE_LIVE_SKIP` with `inflight=`. **This one returns bare** —
which is why six days of total inactivity produced no diagnosable signal.

**Trigger**: a Gamma outage on **2026-09-09 19:00-20:30 UTC**. `PF_TE_SETTLE_ABANDONED` counts on the
pods: xrp 4, doge 4, btc 2, eth 2, sol 2, hype 2, bnb 1 — every coin has leaked at least once.

## Verification (independent of the agent that found it)

1. **Code**: the increment/decrement asymmetry and the bare `return` read exactly as described. ✔
2. **Point prediction**: hype's $15.54 headroom implies it can only fire at `26 sh × ask ≤ $15.54`,
   i.e. **ask ≤ 0.598**. Its only recent fire — **2026-09-15 19:39 UTC — was `seen_ask 0.59`,
   `req_sh 26`, $15.34.** Inside the ceiling by 20 cents. ✔
3. **Why btc/sol are fine**: pod ages **40h and 2d8h** vs 14-15d for the latched three. A restart
   zeroes the in-memory counter. They are not healthy, they are *recently rebooted*. ✔

## What it cost — deliberately not quantified in dollars

The only available fill model **reads the sign backwards** (−$49.53 against an actual +$56.22 on the
four coins that kept trading over the same five days — bug #46 again), so no dollar counterfactual is
credible. What *is* measurable: the opportunity set is intact — **402 gated eth/xrp/hype decisions in
5 days, 98.0% side-correct, 62 of them at ask < 0.90** — and on their own historical ledger rates,
restoring them is worth **−$1.19/day naively, +$0.57/day excluding xrp's single −$42.94 day**.
Indistinguishable from zero.

⭐ **So the exposure is not the P&L. It is that the ratchet takes coins permanently, invisibly, and
one at a time** — and bnb is one abandoned bar from joining them, while btc and sol are only clear
because they happened to restart.

## The two repairs (separate, both need the user's decision)

1. **Code** — decrement `live_inflight` on the abandoned path, and make the `_whale_fire` cap-block
   log `PF_TE_LIVE_SKIP` like its siblings so this can never again be silent. Arguably also
   persist/reconcile the counter rather than trusting in-memory state — *"every local counter is a
   cache"* ([[openmm-5m-maker]], five reconciliation bugs).
2. **Ops** — clear the three latched pods. A restart zeroes the counter, but per §26 a restart is
   itself a behavioural event and should land at a UTC-00:00 rollover.

## Unrelated config drift found in the same pass

**`eth` alone has `PM_TE_FIRST_SKIP_LO=0` / `_HI=0`** where the other six carry `0.90` / `0.98` —
drift from the 08-31 deploy. Verified live across all seven pods. It is also an accidental 10-day
control arm for the mid-band skip, and it came out **positive**: 223 attempts / 40 fills / **+$15.43,
1 loss**. Removing eth takes the pooled 0.90-0.98 clip-1 cell from −$81.56 to **−$124.87**.

---

# ⭐ 2026-09-22 — "how can we still run eth/xrp": the full option set, investigated

**Still unrepaired.** eth and xrp have now placed **zero orders for 13 days** (last fire
2026-09-09); hype fires only under its $15.54 ceiling. Verified again against the pods 09-22 19:10
UTC. Nothing was changed.

## The decisive fact: there is NO in-place fix — the process must restart

`twapedge.py` has **no control surface at all**: no signal handler, no HTTP/admin endpoint, no
runtime-read control file (grepped for `signal.`, `SIGHUP/SIGUSR`, `aiohttp`, `web.Application`,
`add_routes`, `HTTPServer`, and every `open("/app…")` — zero hits). `live_inflight` lives only in
the `Strategy` instance. **You cannot clear it without ending the process.**

⇒ every option below is "restart, with or without a code change first". The only real choice is
**whether the coin re-dies on the next outage.**

## Restarting is SAFER than the archive implies — three objections checked and cleared

1. **`live_inflight` is NOT persisted.** `_save_risk` writes exactly `live_day_pnl`, `halt_until`,
   `halt_base`, `halt_episodes`, `recent_moves[-60:]` — the leaked counter is absent, so a restart
   genuinely zeroes it. (This is why btc/sol are clear; btc's container restarted **again** at
   09-22 03:16 UTC, `restartCount=2` — *btc survives by crashing*.)
2. **⭐ The 08-22 vol warm-up hole is CLOSED — `recent_moves` IS persisted and restored on load.**
   That was the documented reason a restart is "a behavioural event"
   ([[acknowledged-risk-is-the-deploy-plan]], −$14.62). It no longer applies. The warm-up objection
   to restarting eth/xrp is stale.
3. **eth and xrp hold NOTHING.** They have not fired since 09-09, so there is no open bar to orphan
   and no unbooked position to create. **They are the safest restart targets in the fleet** — the
   mid-bar risk that motivates the "land it at a UTC-00:00 rollover" rule cannot apply to a coin
   that is not trading. (Sweeper heartbeat 09-22 19:12 UTC: `pusd=464.63`, nothing stranded.)
   ⚠️ That argument does **not** extend to hype, which still fires.
   eth's `halt_until` decodes to **2026-09-02 10:54 UTC** — in the past, not a blocker.

## The leak arithmetic — why this recurs, and how fast

`PF_TE_SETTLE_ABANDONED` from the pods' own rotated archives (not container logs, which had
rotated past the event):

| coin | abandoned | dates | leaked | state |
|---|---|---|---|---|
| **eth** | 2 | 09-09, 09-09 | $47.52 | ⛔ dead |
| **xrp** | 3 | 08-31, 09-09, 09-09 | $47.52 | ⛔ dead |
| doge | 4 | 08-31, 09-09 ×2, 09-10 | $14.85 | degraded |
| hype | 2 | 09-09, 09-10 | $44.46 | ⚠️ ask ≤ 0.598 |
| btc | 1 | 09-10 | — | clear (restarted 09-22) |
| sol | 1 | 08-31 | — | clear (restarted 09-13) |
| **bnb** | **0** | — | $0 | ✅ **and it carries 80% of fleet net** |

⭐ **One abandoned bar costs ~$23.76 of a $60 cap = 40%. TWO KILL A COIN** (a 26-share clip at
ask 0.98 needs $25.48 of headroom; after two leaks only $12.48 remains). **09-09 alone produced two
on eth and two on xrp** — a single bad outage day is sufficient. Leaks are not a steady drip: they
cluster entirely on **08-31, 09-09, 09-10**, i.e. Gamma outage days.

⇒ **A bare restart buys roughly "until the next outage day that hits the same coin twice."**
bnb is two bars from death and is the coin that matters most.

## ⚠️ Deploy-mechanism correction (the capacity doc says "revert = previous image tag" — wrong)

The strategy code does **not** live in the image. `deploy.sh` does
`rsync -aL src/ → chart/files/scripts/` and `helm upgrade`; `chart/templates/deployment.yaml`
mounts those `.py` files from a **ConfigMap**, and the image
(`mkuzmentsov/generic-crypto-image:0.2`, identical on all 7 pods) only supplies dependencies.

⇒ **a code fix needs no image build.** Ship: `./deploy.sh <coin> live vacmaker`.
**Revert: `git checkout` the script and redeploy.** A helm upgrade rolls the pod, so any config or
code change *includes* the restart — option B and C below are supersets of option A, not
alternatives to it.
✔ Verified `diff -rq src/ chart/files/scripts/` is clean and `git status` on `winner-vacuum/src`
and `chart` is empty, so a deploy right now ships **only** the intended change.

## The options

| | what | clears the latch | prevents recurrence | blast radius | revert |
|---|---|---|---|---|---|
| **A** | `kubectl rollout restart` eth + xrp | ✅ | ⛔ **no** — re-dies on the next double-outage | 2 pods, neither trading | n/a (state reset) |
| **B** | raise `PM_TE_LIVE_INFLIGHT_USD` 60 → e.g. 120 (helm) | ✅ (upgrade rolls the pod) | 🟡 delays it — 4 leaks instead of 2 | **weakens a real risk control** | one helm key |
| **C** | **code fix** (below) + `./deploy.sh` | ✅ | ✅ | the coin(s) deployed | `git checkout` + redeploy |
| **D** | C, plus reconcile `live_inflight` against actual open positions at startup | ✅ | ✅✅ | larger change | same |
| **E** | do nothing | ⛔ | ⛔ | — | — |

**B is the one to avoid.** The cap is sized at roughly one bar of exposure (measured single-bar
p99 **$47.52**, max $57.45), so doubling it doubles worst-case simultaneous exposure to buy a delay,
against a $30 daily-loss cap that is already only **0.63 lives**.

### The option-C patch (two hunks, both in `twapedge.py`) — NOT APPLIED

1. **`settle_loop`, the abandoned path (~line 807)** — release the budget. Correct because the bar
   is over: the position is redeemed by the sweeper, so the money is no longer at risk, only
   unbooked. Mirror the normal-path decrements at lines 852/864:

```python
if up is None:
    if now > ws + BAR_SECONDS + 900:
        bar.settled = True
        if bar.whale or (bar.live and bar.live.get("filled")):
            rel = 0.0
            if bar.live and bar.live.get("filled"):
                rel += bar.live["cost"]
            for cl in bar.whale:
                rel += cl["cost"]
            self.live_inflight = max(0.0, self.live_inflight - rel)
            _event("PF_TE_SETTLE_ABANDONED", bar=ws,
                   whale_clips=len(bar.whale),
                   released=round(rel, 4),
                   inflight=round(self.live_inflight, 2),
                   note="outcome unresolvable; positions "
                        "redeem via sweeper, pnl unbooked")
    continue
```

2. **`_whale_fire` (line 1328)** — make the block audible; it is the only one of the three cap
   checks that returns bare, which is why six days of silence produced no signal. Match the sibling
   at 446-448:

```python
if self.live_inflight + sh * ask > LIVE_INFLIGHT_CAP:
    _event("PF_TE_LIVE_SKIP", bar=bar.ws, reason="inflight_cap",
           inflight=round(self.live_inflight, 2))
    return
```

**Hunk 2 is worth shipping even if hunk 1 is rejected** — it is log-only, cannot change a trading
decision, and converts the next occurrence from invisible to greppable.

## Recommendation

**C on all seven coins, then judge on `fires/day` and realised `stake/day` — never on PnL.**
Restoring eth/xrp is worth **−$1.19/day naively, +$0.57/day excluding xrp's single −$42.94 day**,
i.e. indistinguishable from zero: **the repair is for observability, not income.** A is acceptable
as an immediate stopgap for eth/xrp alone (they hold nothing, so it is nearly free) but it leaves
bnb — 80% of fleet net, two bad bars from the same fate — unprotected.

⚠️ **Sizing is a SEPARATE decision that must be made at the same time.** The outage has been
running the fleet at a de-facto **k = 0.436** ($1,977 → $861 stake/day) since 09-09 at a measured
cost of **−$0.62 ± $12.45/day (t = −0.05)**. Restoring all seven coins at `pmTeLiveSize: "26"`
returns zero-edge 144-day ruin to **37.3%**, versus 15.4% today and 7.7% at k≈0.5.
**Repairing without choosing a size IS choosing 37.3%.** See
[strat-capacity-priority-20260921](strat-capacity-priority-20260921.md) §3.
