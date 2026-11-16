# Strength study and replay

Open **Study & replay** in the local dashboard. This is a descriptive research tool with an explicitly experimental paper-rule model. It does not place orders, replicate verified T-WIN rules, or recommend a holding period.

## Study workflow

1. Choose a 15-minute, 1-hour, or 4-hour strength lookback. Every observation is still a completed M15 candle; the lookback is the horizon for the return calculation.
2. Read the strongest/weakest cards and consecutive-close counts. The duration shown for the current streak is time observed since first detection, not an estimate of time remaining.
3. Inspect rank changes, strength changes and breadth (positive crosses out of seven). Use the change journal to find leadership rotations and zero crossings.
4. Replay observations with Previous/Next M15 or the slider. Statistics, rule signals and outcomes are recalculated using only history up to that close. The list of available replay dates still spans all saved data.
5. Compare session patterns. The same overlap candle can belong to two sessions; these summaries cannot establish causation.
6. Examine delayed paper entries, cancellations and exits, then compare the separate 15/30/60/120-minute fixed-horizon outcomes. Sample counts matter; overlapping signals are not independent trades.

## Measurements

The study uses all retained synchronized candles (up to the latest 4096 distinct timestamps), rather than only the 32 points in the monitor chart. It requires all 28 pairs and contiguous observations within each lookback. Stored candles outside the approximate spot-FX week (Sunday 17:00 through Friday 17:00 America/New_York) are excluded and counted in a data-quality notice. This filter is not a broker holiday calendar. Missing timestamps and weekend gaps break runs and reset confirmation; no interpolation or fill-forward is used.

Strength is the existing complete-matrix log-return model with a basket baseline. A strength lookback of four bars measures each pair's close versus its close four M15 bars earlier. Values are log-return percentage units, not trade/account returns. Study settings are independent of the monitor's baseline/reference.

Rank 1 is strongest. Numeric ties within a small tolerance do not receive an arbitrary unique leader. Rank change is previous rank minus current rank; a positive number means moving up. Positive breadth counts pair returns for which the currency strengthened against its counterparty.

Leader episodes begin at the first observed leading close and end at the first close with a different leader. Completed duration is that time difference in minutes. Current episodes and gap-ended episodes have only an observed lower bound. Runs already underway at the start of a contiguous data segment and runs without observed endings are excluded from median/longest completed-duration statistics. Boundary exclusion avoids pretending the sample reveals an entire episode.

Session assignment uses the candle midpoint with IANA timezone rules: Sydney 07:00–16:00, Tokyo 09:00–18:00, London 08:00–17:00, New York 08:00–17:00, local weekdays. No holiday calendar. London/New York overlap is listed separately and also counted in each underlying session. Mean gap and leader-change counts are descriptive; session sample sizes differ.

## Experimental paper rules

Defaults are research assumptions, not optimized or verified parameters: four-bar strength lookback, two confirming closes, minimum gap 0.03, maximum holding time eight M15 bars, zero assumed costs.

- Emit one candidate when the same unique strongest and weakest currencies satisfy the minimum gap for the confirmation count. Re-arm after the pair changes, the gap fails, or a data gap occurs.
- Select the canonical broker pair: long if the strongest currency is its base, short if it is its quote.
- Delay entry one full M15 bar after the signal close. At the end of the delay require that leadership and the gap still qualify; otherwise cancel. Fill at the following bar's open, after that delay. An entry is reported only when that bar is available as a completed candle.
- Exit at the first subsequent completed close with gap reversal, loss of leadership, a gap below threshold, or maximum elapsed holding time. No intrabar stop is simulated. If a history gap intervenes, mark the event incomplete rather than invent an exit.
- Long return is `(exit/entry - 1) * 100`; short return is its negative, measured against the entry notional. Subtract user-entered round-trip basis points divided by 100. This is a simple hypothetical price return, not leveraged account return. Slippage, financing and actual bid/ask execution are absent.
- Fixed-horizon outcomes start from the same delayed entry and ignore the rule exit to compare holding periods. Each horizon requires complete intervening observations. They may overlap, have different mature sample counts, and do not form an equity backtest.

No selection of the 'best' holding period is automated. In-sample comparison and changing settings can overfit history. The UI flags fewer than 20 observed UTC dates or 30 completed paper examples as a limited sample; exceeding those illustrative thresholds does NOT validate a strategy. Out-of-sample evaluation remains necessary.

## Freshness, persistence and scope

Candles are persisted in SQLite; study journals are deterministically reconstructed from them and the selected settings. No additional Twelve Data credits are used by study, filters or replay. Collection remains manual and paced. New changes can only be detected when a complete refreshed basket arrives. Stale snapshots are labelled; they are not current entry/exit alerts.

No news/calendar filter, account equity stop, position sizing, broker execution, Telegram alerts or automated trading is implemented.

## API

`GET /api/study?lookback=4&confirmation=2&minimum_gap=0.03&maximum_hold=8&cost_bps=0`

Optional `as_of` is a UTC Unix timestamp. Input bounds are enforced by FastAPI. Data unavailable or too short returns a descriptive 503, never demo values.

## Research connection

The supplied PDF describes signed pair aggregation, model-dependent thresholds, strong/weak comparisons and the limits of strength as a timing signal. This study operationalizes those ideas transparently; it does not claim that they reveal the creator's original formula.

- https://www.tradingwithrayner.com/currency-strength-meter/ — strength alone does not time an entry.
- https://forexvitals.com/articles/currency-strength-methodology — an example of a separately documented scoring methodology, not T-WIN.
