# OHLC pressure v2 study and replay

The Study & replay view uses the active [OHLC pressure model](model.md). It replaces the previous close-return experiment. Historical v1 reports do not describe current calculations.

## Workflow

1. Choose a 1-, 4- or 16-bar smoothing window, confirmation count, candidate pressure gap and maximum holding time. Defaults are 4, 2, 10 and 8 respectively.
2. Inspect descriptive strongest/weakest ranks and leadership duration. These do not themselves authorize an entry.
3. Inspect **Currency oscillator and entry gates**. It shows pressure, EMA oscillator, direction state, current turns, and the conditions blocking each long/short candidate.
4. Replay completed M15 observations. Oscillator, turn detection, gates, event outcomes and account simulation use only data up to the selected close. The date selector may list later saved observations; they do not enter the selected calculation.
5. Compare overlapping paper examples and the separate one-position account simulation. They are different experiments; paper event returns are not an equity curve.

## Measurements

Scores are OHLC pressure points, not returns. Descriptive breadth counts how many of a currency's seven counterpart close-to-close prices increased in its favor over the smoothing horizon; breadth is contextual and is not an entry gate. Ranks, strength changes and zero crossings refer to the pressure score.

All 28 pairs must be present at synchronized timestamps. Approximate FX weekends are excluded. Missing timestamps break smoothing/confirmation runs and reset oscillator/turn memory. Sessions retain timezone/DST-aware city windows, without a broker holiday calendar. Overlap candles can occur in multiple session summaries.

Leadership episodes are descriptive. Runs already underway at the start of a contiguous segment, runs interrupted by gaps, and still-active runs are excluded from complete-duration statistics. Current streaks are elapsed observations, not estimates of time remaining.

## Paper-event lab

Candidates come from the same v2 gates as the account backtest. Confirm the pair, delay one full M15 bar, revalidate and fill at the following open. Each qualifying run emits one event; separate paper events may overlap.

Exit when the stored long/short currency oscillator direction flips against the position, or maximum hold is reached. Use the following open, requiring that next bar to be available. Missing history leaves the event incomplete. The account simulation additionally has a scheduled weekly exit and permits only one open position.

Paper long return is `(exit/entry−1)×100`; short return is its negative. Subtract configured round-trip cost in bps divided by 100. These are pair-notional hypothetical returns, not converted USD account returns. Separate 15/30/60/120-minute fixed-horizon returns ignore the state-based exit, use completed closes, and require continuous history.

## Limits and API

The model is experimental and does not reproduce verified proprietary T-WIN equations. Its thresholds and weights are assumptions, not fitted or validated parameters. Earlier inspected history is not newly unseen evaluation data. No recommendations or orders are generated.

`GET /api/study?lookback=4&confirmation=2&minimum_gap=10&maximum_hold=8&cost_bps=0`

Optional `as_of` is a UTC Unix timestamp. Invalid/missing data never falls back to demo prices. Study, filters and replay use retained candles without provider requests. Account sizing, currency conversion, costs and drawdown are documented in [backtest.md](backtest.md).
