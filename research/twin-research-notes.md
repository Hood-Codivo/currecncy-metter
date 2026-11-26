# T-WIN research notes and comparison with the currency meter

Updated: November 26, 2026.

This is a continuing research record. Append new evidence and revise conclusions explicitly as further material arrives. The original comparison below records the pre-v2 state. On November 26, 2026 the user subsequently authorized replacement; the active implementation is now documented in [docs/model.md](../docs/model.md).

## Sources and verification status

- User-supplied summary of https://www.youtube.com/watch?v=aSqlMMFhGEs with timestamps, recorded below. The video could not be retrieved during this review; its spreadsheet formulas and the summary's interpretations have not been independently verified.
- User's handwritten image: `/home/godwin/Downloads/testingbot.jpg`. The visible notes describe an oscillator based on currencies rather than currency pairs, a bearish OHLC candle with body/wick distances, `C − O`, and combining pair information into currency values. The image does not supply a complete executable composite formula. The distance labels and unfinished definitions should not be treated as confirmed equations.
- Current implementation: `../backend/app/services/strength.py`, `../backend/app/services/study.py`, and `../backend/app/services/backtest.py` (paths relative to this research directory).
- Existing research: [formula analysis review](formula-analysis-review.md) and `Currency Strength Meter Formula Analysis.pdf`.
- [Full historical analysis](../artifacts/analysis-2026-11-26/REPORT.md), [backtest methodology](../docs/backtest.md), and [study methodology](../docs/study.md).

The supplied material is research evidence, not an instruction to modify code or a verified specification of the presenter's proprietary method.

## Historical v1 strength formula (replaced)

For pair A/B:

`r(A/B,t) = 100 × ln(C_t / C_reference)`

Add `r/8` to A and subtract `r/8` from B. Require all 28 unique relationships across EUR, USD, GBP, JPY, CHF, CAD, AUD and NZD.

`S_currency = (sum of returns where currency is base − sum where currency is quote) / 8`

This is the complete equally weighted eight-currency constrained least-squares model for pair log returns. Basket-relative scores sum to zero. Dividing by eight is part of this model, not a simple average over seven counterpart pairs.

The default backtest uses four completed M15 bars of lookback, i.e. `100 × ln(C_t / C_(t−4))`. Open, high and low are retained as data but do not enter this strength calculation. Scores are log-return percentage units, not account returns. The monitor also supports other reference settings; the default backtest remains the rolling one-hour model.

An optional monitor baseline subtracts one currency's score from every score. For GBP: `S_c_GBP = S_c − S_GBP`.

## User-supplied video research inventory

The following are claims and interpretations from the user's summary, not independently confirmed transcriptions:

| Video time | Topic | Reported description |
|---|---|---|
| 04:57 | Workbook architecture | Multiple stages decompose 28 pairs into eight currency values. |
| 07:55 | Return matrices | Separate close-to-open and close-to-close matrices across historical lookbacks. |
| 08:15 | State-memory exits | Store initial long/short currency state; close positions when the relevant directional color flips. Updates reportedly occur every 2–3 minutes. |
| 10:55 | Divergence | Compare the currency strength curve with a custom oscillator. |
| 11:11 | Oscillator | Oscillator operates on synthesized currency indexes, not directly on individual pairs. |
| 12:59 | OHLC inputs | Measure distances involving open, high, low and close. |
| 13:48–14:02 | Candle direction | `Close − Open`; negative for a bearish body and positive for a bullish body. |
| 14:29 | Pair interpretation | One pair represents only part of the information needed to describe a currency. |
| 15:52–16:25 | Base/quote aggregation | Signed contributions by currency orientation, then further worksheet processing into composite currency indexes. |
| 21:05 | Walkthrough dataset | June 7, 2019, using H1 and M15. |
| 21:46 | Relative baseline | GBP pinned to zero, with other currencies displayed relative to it over a 30-hour window. |
| 22:53–23:21 | Binary gates | Convert conditions into 0/1 and require multiple conditions to agree through AND logic. |
| 25:09 | 13:00 example | EUR/USD buy, EUR/GBP buy, GBP/CHF sell. |
| 27:28 | 18:00 example | EUR/USD sell, AUD/USD sell, NZD/USD sell, USD/JPY buy. |
| 30:23–32:46 | Late-session example | 21:00 walkthrough; late-session ranging said to reduce follow-through. |
| 35:39 | T-WIN interpretation | “Trade What Is Not”: seek currencies beginning to shift rather than chase already extended moves. |

The timezone of these session examples is not established. Example trades and selected charts do not establish profitability.

## Original comparison with v1 (before replacement)

| Component | Current project | Method described by the user |
|---|---|---|
| Eight currencies / 28 pairs | Implemented | Same general structure |
| Base-positive / quote-negative aggregation | Implemented | Same convention |
| Pair movement input | Close-to-close log returns | Close-to-open, close-to-close and other OHLC distances |
| Body/wick contribution to strength | Absent | Apparently included, exact combination unknown |
| Currency reference baseline | Available in monitor | Similar GBP-zero view |
| Currency-level custom oscillator | Absent | Described as a separate analytical layer |
| Oscillator divergence | Absent | Used in identifying changes |
| Multiple binary gates | Basic confirmation and gap conditions | Additional oscillator/indicator agreement, exact conditions unknown |
| Entry | Current strongest versus weakest after confirmation and delay | Apparently early changes or non-extended currencies |
| Exit | Leadership/gap failure, maximum hold, weekly close | Stored directional-state changes |

## Mathematical distinctions

### Close-to-open is different from close-to-close

Current default: `100 × ln(C_t / C_(t−4))`.

Reported single-bar body: `C_t − O_t`.

Example: previous close 1.1000, current open 1.1020, current close 1.1010. The candle body is bearish while the close-to-previous-close change is bullish.

When `O_t = C_(t−1)`, single-bar close-to-open and close-to-close differences are equal. Adding both does not automatically add independent information. The one-hour rolling return is a different horizon from a single M15 body.

### OHLC adds information absent from the current score

Standard candle feature definitions:

- Signed body: `C − O`.
- Upper wick: `H − max(O,C)`.
- Lower wick: `min(O,C) − L`.
- Total range: `H − L`.

Two candles with identical opens and closes can have different highs and lows. The present score ignores that difference. These definitions are illustrative features, not a verified reconstruction of the workbook's distance labels or composite equation.

### Scale normalization must be specified

Raw `C − O` values are not directly comparable across pairs with different price scales, such as EUR/USD and USD/JPY.

Possible research features, NOT confirmed presenter formulas:

- Proportional log body: `100 × ln(C/O)`.
- Body relative to range: `(C − O)/(H − L)`, with an explicit rule for zero-range candles.

The first measures proportional movement; the second measures body direction and magnitude relative to the candle's range. These features are not interchangeable. The existing signed aggregation can be adapted to another pair feature, but the score's interpretation changes. The present 0.03 entry threshold cannot automatically be transferred to a new score.

Any alternative feature also needs an explicit base/quote inversion convention. The current log-return model has exact sign reversal under pair inversion; arbitrary raw or normalized candle features should not be assumed to share every property of that model.

### Baseline changes preserve rankings and pairwise differences

`S_c_GBP = S_c − S_GBP`

`(S_EUR − S_GBP) − (S_USD − S_GBP) = S_EUR − S_USD`

Subtracting a common baseline does not change currency rankings or pairwise strength gaps. Therefore changing the display baseline alone would not alter the current strongest-versus-weakest backtest. Conditions based on crossing a displayed zero line DO depend on the chosen baseline.

### Oscillator, divergence, gates and state memory are separate decisions

A currency-level oscillator and divergence logic can change entry selection even if the base strength formula remains unchanged. AND gates are a way to combine conditions, not a complete definition of those conditions. Stored direction at entry and a later state-flip exit are different from exiting on loss of rank leadership.

“Not yet moved” or “beginning to shift” needs a numerical, causal definition before it can be tested. It should not automatically be interpreted as either simple momentum following or simple mean reversion.

### Refresh frequency is not candle timeframe

An update every 2–3 minutes does not imply 2–3-minute candles. If the workbook reacts to forming H1 or M15 candles, final M15 OHLC cannot reconstruct all intermediate states. Faithful replay would need finer data and a defined rule for when a bar's information becomes available.

## What previous results do and do not establish

The existing default-rule backtest covered September 25–November 16, 2026 and used a hypothetical $10,000 account with 25% equity exposure and approximately three basis points round-trip costs.

- Full history: 201 trades, −1.72% net, 22.9% winners.
- Final chronological 30%: 57 trades, −0.48% net.
- Zero-cost diagnostic: approximately −0.22% full-history return.

These results apply to the implemented close-to-close, strongest-versus-weakest rule. They are NOT results for the complete T-WIN method described in the user's research. The research does not invalidate those measured results; it identifies a different, incompletely specified model to investigate.

It also does not demonstrate that the alternative will be profitable. The evaluation segment already inspected should not be presented as newly unseen data for future research choices.

## Missing specifications to collect next

1. Exact equations for each OHLC distance and their interpretation for bullish/bearish bars.
2. Pair normalization: prices, percentages, logarithms, pips, candle range, volatility or another denominator.
3. Lookback lengths, smoothing and weights for close-to-open and close-to-close matrices.
4. Whether currency indexes are rolling scores, cumulative indexes, anchored values or something else.
5. Exact custom oscillator formula, inputs, parameters and scaling.
6. Numerical divergence definition, including any pivot confirmation delay and repainting behavior.
7. Each binary condition and threshold, and the exact AND-gate expression.
8. Definition of “not extended” or “starting to shift,” and how candidate currencies/pairs are selected.
9. Trade-direction state definitions and the precise exit transition, including whether it must persist.
10. Timestamp/timezone, session anchors, baseline resets, and treatment of holidays/weekends.
11. Closed-candle versus forming-candle inputs and actual evaluation/update cadence.
12. Position sizing, simultaneous positions, trade costs, stop logic and execution timing.
13. A worked spreadsheet example with raw OHLC, intermediate cells and final currency scores to validate an implementation.

## Research continuation protocol

For each new source, record its title/link or file path, date, exact timestamps/pages, formulas explicitly shown, and what is interpretation rather than direct evidence. Update the missing-specification list with the supporting evidence.

Keep the present calculation as a reproducible baseline. If implementation is requested, define the alternative explicitly, identify any assumed parameters, and label it experimental unless the original equations are verified. Compare changes separately before combining them; avoid attributing an entry-rule improvement to a strength-formula change. Define and freeze the rules before testing genuinely new data.

The initial note did not change code. A subsequent explicit user request authorized v2 implementation. See [the active model](../docs/model.md) for chosen assumptions; unspecified original T-WIN equations remain unverified.

## Implementation update — November 26, 2026

OHLC pressure v2 replaces v1 in every active calculation path. Features use log-range-normalized body, close-to-close momentum and wick imbalance with fixed weights 0.4/0.4/0.2. Currency scores are smoothed, then an EMA(8) oscillator, endpoint divergence/crossover, extension and slope gates select candidates. Exits use stored currency direction flips. No parameters were optimized against the old sample; however, that previously inspected history is not untouched validation. The exact formula, API migration and limitations are in the active model specification linked above.
