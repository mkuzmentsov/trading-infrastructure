# trading-mcp

Multi-exchange MCP server. Each exchange's tools live in their own module under `src/trading_mcp/exchanges/` and register themselves only when their API credentials are present in `.env`.

| Exchange        | Status        | Tool prefix         |
|-----------------|---------------|---------------------|
| Binance         | ✅ implemented | `binance_*`         |
| Kraken (spot)   | ✅ implemented | `kraken_*`          |
| Kraken Futures  | ✅ implemented | `kraken_futures_*`  |
| Hyperliquid     | ✅ implemented | `hyperliquid_*`     |
| WhiteBIT        | ✅ implemented | `whitebit_*`        |
| Bybit           | ✅ implemented | `bybit_*`           |
| MEXC            | ✅ spot + read-only futures | `mexc_*`   |
| Bitget          | ✅ implemented (needs passphrase) | `bitget_*` |
| OKX             | ✅ implemented (needs passphrase) | `okx_*`    |

Plus a **cross-venue aggregator** (no prefix) that fans out to every configured
exchange — yield / borrow / funding / NAV / promotions, plus a one-call
**daily snapshot**, **dust-cleanup plan**, **smart promotions filter**, and a
**buy/sell helper** that compares price+fee across venues and (optionally)
routes the order.

Runs locally as a Docker Compose service over streamable-HTTP. Claude Desktop attaches via the `mcp-remote` bridge.

---

## 1. Configure your API keys

```bash
cd trading-mcp
cp .env.example .env
$EDITOR .env   # fill in keys for the exchanges you want to enable
```

You only need to populate the exchange blocks you care about — leaving keys blank skips that exchange entirely.

**Binance permissions** (set on https://www.binance.com/en/my/settings/api-management):

| You want to…                  | Enable                       |
|-------------------------------|------------------------------|
| Read balances / Earn rates    | Read only                    |
| Spot / Margin trading         | Enable Spot & Margin Trading |
| USDⓈ-M / COIN-M Futures      | Enable Futures               |
| Withdraw to whitelisted addr  | Enable Withdrawals           |

IP-whitelist your API keys to your machine's egress IP for safety.

The `binance_withdraw` tool is gated by a `confirm=True` flag — a dry-run is returned first so Claude has to explicitly re-issue with confirmation.

## 2. Start the server

```bash
docker compose up -d --build
docker compose logs -f trading-mcp
```

It binds to `127.0.0.1:8765` (loopback only — not reachable from the LAN). On startup it logs which exchanges were registered:

```
INFO trading-mcp: Registered 39 tools from trading_mcp.exchanges.binance
INFO trading-mcp: Registered 17 tools from trading_mcp.exchanges.kraken
INFO trading-mcp: Registered 19 tools from trading_mcp.exchanges.hyperliquid
INFO trading-mcp: Registered 18 tools from trading_mcp.exchanges.whitebit
INFO trading-mcp: Registered 13 tools from trading_mcp.exchanges.aggregator
```

Unconfigured exchanges register 0 tools and log `Skipped …`. The aggregator
always registers — its tools internally degrade per-venue.

## 3. Wire it into Claude Desktop

Claude Desktop launches MCP servers via stdio, so we use [`mcp-remote`](https://www.npmjs.com/package/mcp-remote) as a bridge.

Edit `~/Library/Application Support/Claude/claude_desktop_config.json` (macOS):

```json
{
  "mcpServers": {
    "trading": {
      "command": "npx",
      "args": ["-y", "mcp-remote", "http://127.0.0.1:8765/mcp"]
    }
  }
}
```

Restart Claude Desktop. The hammer-icon tool menu should now list tools like `binance_get_portfolio_overview`, `binance_find_best_earn_rates`, `binance_place_spot_order`, …

## 4. Tools by exchange

### Binance (39)

**Portfolio:** `binance_get_portfolio_overview`

**Market data:** `binance_get_price`, `binance_get_klines`

**Spot:** `binance_get_spot_balances`, `binance_get_spot_open_orders`, `binance_place_spot_order`, `binance_cancel_spot_order`, `binance_get_spot_trade_history`

**USDⓈ-M Futures:** `binance_get_futures_account`, `binance_get_futures_positions`, `binance_get_futures_open_orders`, `binance_place_futures_order`, `binance_cancel_futures_order`, `binance_set_futures_leverage`, `binance_set_futures_margin_type`, `binance_get_futures_funding_rate`

**COIN-M Futures:** `binance_get_coin_futures_account`, `binance_get_coin_futures_positions`, `binance_place_coin_futures_order`, `binance_cancel_coin_futures_order`

**Margin:** `binance_get_margin_account`, `binance_margin_borrow`, `binance_margin_repay`, `binance_place_margin_order`

**Simple Earn:** `binance_list_earn_flexible_offers`, `binance_list_earn_locked_offers`, `binance_find_best_earn_rates`, `binance_get_earn_flexible_positions`, `binance_get_earn_locked_positions`, `binance_subscribe_earn_flexible`, `binance_subscribe_earn_locked`, `binance_redeem_earn_flexible`, `binance_redeem_earn_locked`

**Dust & Convert:** `binance_get_dust_assets`, `binance_transfer_dust` (dry-run unless `confirm=True`), `binance_get_margin_dust_assets`, `binance_transfer_margin_dust` (dry-run unless `confirm=True`), `binance_convert_quote`, `binance_convert_accept` (dry-run unless `confirm=True`)

**Transfers:** `binance_universal_transfer`, `binance_get_transfer_history`

**Deposits / withdrawals:** `binance_get_deposit_address`, `binance_get_deposit_history`, `binance_get_withdraw_history`, `binance_withdraw` (dry-run unless `confirm=True`)

**Promotions:** `binance_list_promotions`

### Kraken (17)

**Balances:** `kraken_get_balances`, `kraken_get_balances_ex`

**Spot trading:** `kraken_place_spot_order` (limit/market; `validate=True` = Kraken-side dry-run), `kraken_cancel_order`, `kraken_get_open_orders`

**Funding (deposit/withdraw):** `kraken_get_deposit_methods`, `kraken_get_deposit_address`, `kraken_get_withdraw_addresses`, `kraken_withdraw` (`confirm=False` = WithdrawInfo preview; whitelisted-`key` only), `kraken_get_withdraw_status`

**Earn:** `kraken_list_earn_strategies`, `kraken_list_earn_allocations`, `kraken_get_earn_allocation_status`, `kraken_get_earn_deallocate_status`, `kraken_earn_allocate`, `kraken_earn_deallocate`, `kraken_find_best_earn_rates`

### Kraken Futures (10)

Separate API from spot (`futures.kraken.com`, separate keys). Linear USD perps
are `PF_<COIN>USD` (BTC→XBT); tools accept a plain coin and map it.

**Account:** `kraken_futures_get_accounts`, `kraken_futures_get_open_positions`, `kraken_futures_get_open_orders`

**Market data (public):** `kraken_futures_get_tickers` (mark + funding APR + OI), `kraken_futures_get_funding_rate`, `kraken_futures_get_instruments`

**Trading:** `kraken_futures_place_order`, `kraken_futures_cancel_order`, `kraken_futures_cancel_all_orders`, `kraken_futures_set_leverage`

> Feeds the cross-venue `compare_perp_funding` alongside Hyperliquid + Binance.

### Hyperliquid (20)

**Market data:** `hyperliquid_get_meta`, `hyperliquid_get_spot_meta`, `hyperliquid_get_all_mids`, `hyperliquid_get_funding_rates`, `hyperliquid_get_funding_history`

**Account:** `hyperliquid_get_perp_account`, `hyperliquid_get_spot_balances`, `hyperliquid_get_open_orders`, `hyperliquid_get_fills`, `hyperliquid_get_user_funding_payments`, `hyperliquid_get_vault_equities`, `hyperliquid_get_hlp_summary`

**Trading:** `hyperliquid_place_perp_order`, `hyperliquid_market_close_position`, `hyperliquid_cancel_perp_order`, `hyperliquid_set_leverage`

**Transfers:** `hyperliquid_bridge_usdc` (spot↔perp), `hyperliquid_vault_transfer` (dry-run unless `confirm=True`), `hyperliquid_transfer_subaccount` (sub↔master, dry-run unless `confirm=True`), `hyperliquid_withdraw_usdc` (master-level → Arbitrum addr; dry-run unless `confirm=True`), `hyperliquid_get_deposit_info` (CEX→HL caveat: deposits credit the sender, so route via your own Arbitrum wallet)

**Discovery:** `hyperliquid_find_best_funding_rates`

> HLP vault address is hard-coded as the default for `hyperliquid_vault_transfer`. HLP has a **4-day unlock period** from the most recent deposit — verify before subscribing.

### WhiteBIT (18)

**Balances:** `whitebit_get_main_balance`, `whitebit_get_trade_balance`, `whitebit_get_collateral_balance`

**Spot trading:** `whitebit_place_limit_order`, `whitebit_place_market_order`, `whitebit_cancel_order`, `whitebit_get_active_orders`

**Funding (deposit/withdraw/transfer):** `whitebit_get_deposit_address`, `whitebit_withdraw` (dry-run unless `confirm=True`), `whitebit_transfer` (internal main↔spot↔collateral)

**Crypto Lending (Smart-Flex earn):** `whitebit_list_lending_plans`, `whitebit_get_lending_investments`, `whitebit_lending_invest`, `whitebit_lending_withdraw`, `whitebit_lending_close`, `whitebit_get_lending_payment_history`

**Fees:** `whitebit_get_fee_schedule`

**Smart Staking:** `whitebit_smart_staking_info` (the staking product has no REST API — but Lending above does)

### Aggregator (13)

Cross-venue tools that pick up whichever exchanges have credentials and merge the answer:

**Discovery:**
- `find_best_yield_anywhere(asset, top_n)` — best APR across Binance Simple Earn (flex+lock), Kraken Earn, Hyperliquid HLP.
- `find_cheapest_borrow(asset)` — Binance Cross-Margin daily borrow rate (annualized). More venues land here when added.
- `compare_perp_funding(coin)` — current funding APR side-by-side: Hyperliquid + Binance USDⓈ-M.
- `funding_carry_screener(top_n, min_oi_usd)` — ranks Hyperliquid perps by `|funding APR| × liquidity`.
- `find_best_promotions(keywords)` — raw sweep of the Binance announcement feed.

**State + planning:**
- `get_total_nav(idle_threshold_usd)` — USD NAV summed across every venue + idle stablecoins.
- `aggregator_get_daily_snapshot(idle_threshold_usd, dust_threshold_usd)` — one call: NAV + positions + open orders + dust + idle yield recs + relevant promos.
- `aggregator_find_all_dust(threshold_usd=5)` — sub-threshold balances across all venues, tagged by cleanup method.
- `aggregator_dust_cleanup_plan(threshold_usd=5, confirm=False)` — ordered plan; `confirm=True` executes the Binance + HL-USDC legs.
- `aggregator_relevant_promotions(min_value_usd=10)` — Binance announcements filtered to held assets and tagged (airdrop / Launchpool / Megadrop / hold-to-earn / trade-to-earn).

**Execution helpers:**
- `aggregator_compare_buy_sell_prices(coin, side, amount_usd)` — best effective fill price (taker-fee adjusted) across Binance / Kraken / WhiteBIT / HL spot books.
- `aggregator_get_market_summary(coin)` — price + 24h + funding APR + best Earn APR + Binance depth probe at $1k / $10k.
- `aggregator_route_order(coin, side, amount_usd, max_slippage_bps, confirm=False)` — dry-run venue choice; `confirm=True` executes (Binance spot only for v1).

### Polymarket (22)

Prediction-market CLOB. Read tools always register; portfolio tools need
`POLYMARKET_ADDRESS`/`POLYMARKET_FUNDER`; trading needs `POLYMARKET_PK`.
Orders must use the **proxy** wallet as funder/maker, not the signer EOA.

**Discovery & structure:**
- `polymarket_scan_markets(view)` — newest / volume / closing / rewards.
- `polymarket_get_market(slug|condition_id)` — includes the DESCRIPTION (resolution rules — read
  it before betting).
- `polymarket_get_clob_market_info(condition_id)` — authoritative tick size, min order size,
  base fees, live rewards config, RFQ status. Gamma's copy of the reward config lags; this one doesn't.
- `polymarket_get_combo_markets()` — catalog of combo (multi-leg conjunction) legs, plus `rfq_live`.
  Pages the whole catalog (cached 5 min); `search` filters client-side.
- `polymarket_combo_quote(legs, amount_usd)` — price-only RFQ; legs = `['<slug>:<outcome>', ...]`.
- `polymarket_combo_buy(legs, amount_usd, max_price, dry_run=True)` / `polymarket_combo_sell(legs, shares, min_price, dry_run=True)`
  — RFQ + accept in ONE call (quotes live seconds); Exchange-v3 EIP-712 order; Safe/Proxy wallets only;
  cap `PM_COMBO_MAX_USD` (default $10). `polymarket_combo_status(rfq_id)`, `polymarket_combo_positions(status)`.

**Ops layer (`pm_ops.py`, state on PVC `/data`):**
- `polymarket_get_live_games(state, search)` — Polymarket's own sports feed (score/period/live/ended,
  `cancelled_or_postponed`) + real books for the moneyline.
- Guards on every BUY (`place_order`, `combo_buy`): `PM_TRADING_ENABLED`, `PM_MAX_ORDER_USD` (10),
  `PM_MAX_DAILY_BUY_USD` (50), `PM_MAX_BUY_PRICE` (0.99), `/data/KILL`. `pm_guard_status()`,
  `pm_kill_switch(reason)` (clear only by hand: `kubectl -n trading-mcp exec deploy/trading-mcp -- rm /data/KILL`).
- `pm_journal_write/read/delete/log` — memory across runs. `pm_queue_list/ack` — watcher → Claude hand-off.
- Watcher thread (`PM_WATCH_MODE=log`, every 120 s): logs ended-game winners with a real ask ≤ 0.97 and
  live mid jumps ≥ 0.15/5 min to `/data/watch.jsonl` + queue. **No auto-buy** — `pm_watch_stats(hours)`
  first shows whether that inventory exists.
- `place_order(..., expire_minutes=N)` → GTD maker order; `polymarket_cancel_all()`.

**Books & prices:**
- `polymarket_get_book(token_id)` — one book with depth-within-2c and a THIN warning.
- `polymarket_get_books([token_id, …])` — **batch**, one round-trip. Use this for anything
  multi-leg: every leg must be read at the same instant for the comparison to be valid.
- `polymarket_get_price_history(token_id, interval)` — series + realised vol + drift.
- `polymarket_get_flow(condition_id)` — whale/insider flow: net aggressive flow per outcome,
  buyer concentration, largest recent prints.

**Edge scanners:**
- `polymarket_scan_reward_pools()` ⭐ — live liquidity-reward pools ranked by *capturable* yield,
  measured against real books: counts the qualifying competition (resting size ≥ `rewardsMinSize`
  within `rewardsMaxSpread` of the midpoint — the only orders that score) and models your share.
- `polymarket_scan_negrisk()` — multi-outcome basket mispricing, **net of the taker fee**. Reports
  both directions and flags incomplete outcome sets.
- `polymarket_scan_cheap_longshots()` — cheap asymmetric payoffs, flagging `fee_free` and
  `holding_rewards`.

**Portfolio:** `polymarket_get_positions`, `polymarket_get_redeemable`, `polymarket_get_activity`,
`polymarket_get_transfers`

**Trading & rewards:** `polymarket_place_order` (`execution="maker"` = post-only, the default —
zero fee and reward-eligible; `"taker"` = FAK), `polymarket_get_open_orders`,
`polymarket_get_order`, `polymarket_cancel_order`, `polymarket_get_rewards` (splits liquidity
rewards from maker rebates), `polymarket_get_reward_percentages` (live share of each pool you are
earning), `polymarket_check_order_scoring` (an order can be resting and still score nothing)

> Fees: taker pays `rate × p × (1−p)` per share, makers 0. Crypto 0.07, Sports 0.05,
> Politics/Finance/Tech 0.04, Economics/Culture/Weather/Other 0.05, **Geopolitics 0**.
> Strategy context and standing verdicts: `PROJECT-INSTRUCTIONS.md` and `prompts/03-05`.

## 5. Adding a new exchange

1. Create `src/trading_mcp/exchanges/<name>.py` with a `register(mcp: FastMCP) -> int` that:
   - returns `0` early if its credentials aren't in env (so the server still starts)
   - defines each tool inside the function with `@mcp.tool()` and an `<name>_*` prefix
   - returns the number of tools registered
2. Import and add the module to the loop in `src/trading_mcp/server.py::_register_all`.
3. Add the env block to `.env.example`.
4. `docker compose up -d --build`.

## 6. Operating notes

- Container restart policy is `unless-stopped`; survives reboots.
- `BINANCE_TESTNET=true` routes Binance to testnet — useful when first wiring this up.
- Logs: `docker compose logs -f trading-mcp`.
- Code changes: `docker compose up -d --build`.
- Stop: `docker compose down`.

## 7. Security

- All credentials live only in `.env` on your machine; `.env` is git-ignored and Docker-ignored.
- Port bound to `127.0.0.1` only — no LAN exposure.
- Binance withdrawals require a second confirmed call.
- Treat the MCP as an extension of your trading session: anything Claude can do, the API keys allow.
