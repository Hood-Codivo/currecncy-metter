# Currency meter account backtest — OHLC pressure v2

In **Study & replay**, apply the desired strength settings, then scroll to **Account backtest** and click **Run account backtest**. Choose evaluation, development, or full history. Download JSON for every trade and equity observation. Replay cutoffs apply to the backtest too; changing applied settings or replay position clears its result.

The account simulator is separate from the overlapping paper examples. Defaults: USD 10,000 equity, 25% notional allocation, four-bar OHLC pressure smoothing, two confirming closes, minimum candidate gap 10, eight-bar maximum hold, 2 bps round-trip spread, 0.5 bps slippage per side, zero commission. These are explicit research assumptions, not calibrated broker costs or recommended settings.

## Execution and accounting

- Uses synchronized M15 candles for all 28 pairs and the active eight-currency [OHLC pressure v2 model](model.md). No interpolation or synthesized crosses. Weekends are excluded using the existing approximate FX calendar.
- One position at a time. One candidate per qualifying gated currency-pair run; candidates while invested are ignored. A new candidate needs the rule to re-arm (candidate change, gate/threshold failure, or a gap).
- After confirmation at close T, wait a whole M15 candle. If still valid at T+15m, enter at the next candle's open. This fill becomes visible only after that candle is complete.
- Decide exits at completed closes for a stored currency direction flipping against the position or maximum holding time; fill at the following candle's open. A discontinuity between close and next open therefore changes the fill price.
- Size base-currency units from a percentage of current USD equity, using contemporaneous open prices for USD conversion. Cap entry notional plus costs to available equity. Allocation is exposure, **not** a stop-loss risk percentage. No leverage or intrabar stop is modeled.
- Convert quote-currency P&L to USD at the valuation/fill timestamp. Spread, commission and slippage are modeled as USD notional charges, rather than pretending OHLC contains executable bid/ask quotes. Spread is split across both sides; commission and slippage apply per side.
- Equity is marked at each M15 close with estimated liquidation costs. Drawdown includes unrealized P&L but cannot measure intrabar excursions. Open positions at the endpoint stay open and marked, rather than receiving a fabricated closing trade. A pending exit may therefore remain unfilled.
- Exit before the approximate Friday 17:00 New York weekly close: decide at 16:45 and fill at the following open. Suppress fresh entries near that shutdown. This known schedule does not use future prices.
- Missing synchronized history while exposed halts the account at the last valued observation. Flat periods can resume after gaps. Never discard unresolved exposure and continue as though it did not exist.
- No financing, swaps, taxes, margin calls, broker lot rounding, or holiday calendar. Short positions use a collateralized FX/CFD-style P&L model.

## Evaluation

The last 30% of available observations is a chronological evaluation period. Earlier observations are development. Each simulation starts flat with the same initial equity; no positions or confirmation counts carry across the split. Pressure, EMA and recent-turn state at the evaluation boundary can use preceding historical prices, which were already known then. Development open trades remain marked at the boundary.

This is a holdout mechanism, not a claim that the data is genuinely unseen. Freeze settings before reviewing evaluation results. Repeated tuning against evaluation results invalidates the holdout. No automatic optimization is performed. Returns are not annualized. Profit factor is null when realized losses are zero. Limited samples are labelled explicitly.

## Longer history and reproducible reports

Run from `currency-meter/`:

```bash
.venv/bin/python scripts/backtest.py
# Stop the local backend first: refresh locking is in-process.
.venv/bin/python scripts/backtest.py --fetch-history
.venv/bin/python scripts/backtest.py --csv-dir /path/to/history --output artifacts/long-history.json
```

The fetch option requests up to 5000 M15 candles per pair using the configured Twelve Data key, existing 15.5-second spacing, daily budget and cooldown. It saves only a completely validated basket; failed downloads retain previous data. It does not purchase history or change the provider plan. This is one bounded batch, not a multi-year archive. [Twelve Data documents the 5000-record limit](https://support.twelvedata.com/en/articles/5656039-how-to-get-historical-prices).

CSV input supports longer datasets without provider requests or changing the live cache. Supply all 28 canonical files (e.g. `EURUSD.csv`, `EURNZD.csv`) with `timestamp,open,high,low,close` columns. `timestamp` must be an ISO 8601 **candle close** time with timezone offset, aligned to 15 minutes. Convert provider opening timestamps by adding 15 minutes before importing. Inputs reject duplicate timestamps, future candles, nonfinite/nonpositive prices and invalid OHLC ranges. Use one consistent provider across the basket. Missing timestamps remain gaps.

Reports default to `artifacts/ohlc-v2-backtest.json`; the CLI exposes sizing, cost, rule and evaluation parameters via `--help`. The API is `GET /api/backtest` with the same underscore-separated settings and optional Unix `as_of`. It uses all retained candles, as does the study view. It makes no upstream requests.

## Migration and historical results

Active responses identify `ohlc-pressure-v2` and include the fixed model specification. The former `artifacts/account-backtest.json` and November 16 results are preserved as v1 history; they are not current-model performance. V2 was designed after viewing the old sample, so the same chronological evaluation segment cannot be claimed as untouched validation of v2.
