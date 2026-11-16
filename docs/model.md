# Calculation model and current limitations

## Model and data contract

`GET /api/strength?baseline=basket&step=0` returns 32 synchronized synthetic M15 points. It creates internally consistent prices for 28 pairs, then runs the same calculation function exposed by `POST /api/calculate`. Synthetic origin: 2026-11-06 08:00 UTC. Reference prices remain fixed. Demo playback is not a live feed.

`POST /api/calculate`: JSON `{"baseline":"GBP","pairs":[{"base":"EUR","quote":"USD","reference":1.1,"close":1.101}, ...]}`. Exactly 28 unique relationships across the eight supported currencies required. Inverse duplicates, unsupported currencies and nonpositive/nonfinite prices rejected. Caller must supply synchronized prices and a common reference instant; this price-only endpoint cannot verify timestamps.

For each pair, r=100*ln(close/reference). Add r/8 to base, subtract r/8 from quote. This is the complete equally weighted eight-currency constrained least-squares solution. Subtract selected currency to change display baseline. Units are log-return percentage units, not exact simple percentage returns. The full basket is mandatory to prevent silent composition drift. This is not verified T-WIN mathematics.

## Live Twelve Data pipeline

Fetch 96 M15 OHLC candles per pair, request UTC, validate timestamps and finite positive prices, and discard candles whose closing time is not at least 5 seconds in the past. Provider timestamps identify bar openings; API chart timestamps identify closings (opening + 15 minutes). All data comes from one provider; no cross-rates are synthesized.

Intersect timestamps across all 28 pairs, keeping up to 33 common closes to produce up to 32 strength observations. `previous_candle` measures each observation against the preceding close and excludes comparisons spanning gaps longer than M15. `window_start` measures each observation against the first common close in that window. This rolling reference is explicitly not a daily/session anchor. Response includes dropped-timestamp and gap counts. Sampling is by observation, with gap notices; no synthetic fill-forward is used.

A cached snapshot is stale when its latest calculated close is over 30 minutes old. Weekends and holidays may legitimately cause this; the UI does not claim stale data is current. Background refresh keeps the prior full snapshot available and replaces it only after complete-basket validation. OHLC history accumulates in SQLite. The Study & replay view uses retained history; see study.md for replay and paper-rule methodology.

## Remaining work

Daily/session reference modes need reset conventions. Study replay and experimental paper scenarios are implemented. Automatic refresh scheduling, account authentication, validated trade alerts and order execution are not implemented. Session windows use local weekday schedules and DST conversion, not a holiday-aware broker calendar. Provider prices are indicative data, not executable quotes. The bot and meter share provider limits but do not share a central rate limiter.

## Provider documentation checked

- https://twelvedata.com/docs/market-data/time-series — M15 interval and one credit per symbol.
- https://twelvedata.com/docs/introduction/quickstart — Authorization header authentication.
- https://support.twelvedata.com/en/articles/5713553-control-over-api-usage — usage endpoint and credit headers.
