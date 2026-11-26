# Currency meter full analysis

Reviewed November 26, 2026. Historical data ends November 16, 2026 at 19:00 UTC (20:00 Lagos). No new provider download or parameter optimization was performed. The stored results were independently recomputed from SQLite and reproduced exactly.

## Finding

The implemented default strongest-versus-weakest trading rule lost money over the available sample. The strength calculation is internally consistent with its specified model; that does not establish a predictive trading edge. Losses persist without modeled transaction costs.

## Calculation and strategy

Each pair return is 100 × ln(close / close four M15 bars earlier). Add return/8 to the base currency and subtract return/8 from the quote currency. The basket scores sum to zero. All 28 pair relationships across EUR, USD, GBP, JPY, CHF, CAD, AUD and NZD are required. These are relative log-return percentage units; this is not verified T-WIN mathematics.

Trade the unique strongest against the unique weakest after two consecutive qualifying closes, a minimum gap of 0.03, and one further M15 delay with revalidation. One open position maximum; one candidate per qualifying run. Entry uses the next open. Exit decisions use completed candles and execution uses the next open after leadership loss, gap reversal/failure, a two-hour maximum hold or the scheduled weekly close.

USD account starts at $10,000; exposure is 25% of current equity, not 25% risk at a stop. No leverage or intrabar stop. Costs: 2 bps round-trip spread plus 0.5 bps slippage per side, totaling approximately 3 bps of traded notional; no commission. Mark-to-market equity includes estimated exit costs.

## Main results

| Metric | Full history | Earlier 70% | Final 30% evaluation |
|---|---:|---:|---:|
| Trades | 201 | 143 | 57 |
| Ending equity USD | 9,828.49 | 9,877.51 | 9,952.06 |
| Net return % | -1.715 | -1.225 | -0.479 |
| Maximum M15 drawdown % | 1.716 | 1.226 | 0.486 |
| Win rate % | 22.89 | 20.98 | 28.07 |
| Profit factor | 0.268 | 0.257 | 0.300 |

Evaluation starts November 2, 2026 at 00:30 UTC. Each period starts independently with $10,000 and no open position. Trade counts need not add to the full run because confirmation resets at the split. This is a chronological holdout, not certified unseen data. All runs ended without open exposure or a data-gap halt.

## Trade economics

| Metric | Full sample |
|---|---:|
| wins | 46.00 |
| losses | 155.00 |
| gross pnl | -21.97 |
| costs | 149.53 |
| net pnl | -171.51 |
| mean net | -0.85 |
| median net | -0.94 |
| avg win | 1.36 |
| avg loss | -1.51 |
| best | 3.63 |
| worst | -6.87 |
| average hold minutes | 22.24 |
| median hold minutes | 15.00 |
| max losing streak | 17.00 |

P&L and costs above are USD; holding times are minutes. Profit factor below 1 means total net winning dollars were smaller than total net losing dollars. The 17-trade losing streak refers to consecutive trades in the complete account sequence.

## Cost sensitivity

Same rules, timestamps, allocation and data; only cost assumptions change. This is a diagnostic, not parameter selection.

| Assumed round-trip costs | Full return | Evaluation return |
|---|---:|---:|
| 0 bps | -0.222% | -0.053% |
| 3 bps | -1.715% | -0.479% |
| 6 bps | -3.186% | -0.904% |

In the default run, gross trading P&L was -$21.97 and modeled costs were $149.53, giving -$171.51 net. A separate zero-cost run loses $22.21; its position sizes differ slightly because its equity compounds without deductions. Costs explain most of the loss, but removing them does not make the strategy profitable.

## Exit behavior

| Exit reason | Trades | Share | Net P&L USD |
|---|---:|---:|---:|
| leadership lost | 165 | 82.1% | -92.84 |
| strength gap reversed | 36 | 17.9% | -78.67 |

Median holding time was 15 minutes and mean 22.24 minutes. No completed trade reached the maximum-hold, threshold-only or weekly-close exit reason in this sample. The short holding times and frequent leadership exits are consistent with unstable ranking-based entries. This does not prove that changing the delay or exit would improve performance.

## Month and direction breakdown

| Group | Trades | Net P&L USD |
|---|---:|---:|
| 2026-09 | 17 | -10.55 |
| 2026-10 | 126 | -111.94 |
| 2026-11 | 58 | -49.01 |
| long | 91 | -81.72 |
| short | 110 | -89.79 |

September and November are partial months. Monthly groups use entry month; all figures come from the continuous full account.

## All pairs

| Pair | Trades | Wins | Win rate | Gross USD | Costs USD | Net USD |
|---|---:|---:|---:|---:|---:|---:|
| AUD/CAD | 1 | 0 | 0.0% | 0.68 | 0.75 | -0.07 |
| AUD/CHF | 32 | 11 | 34.4% | 1.94 | 23.77 | -21.83 |
| AUD/JPY | 29 | 6 | 20.7% | -6.99 | 21.54 | -28.54 |
| AUD/NZD | 9 | 3 | 33.3% | -5.30 | 6.67 | -11.97 |
| AUD/USD | 4 | 1 | 25.0% | -0.11 | 2.97 | -3.08 |
| CAD/CHF | 4 | 0 | 0.0% | -0.93 | 2.98 | -3.90 |
| CAD/JPY | 6 | 1 | 16.7% | -1.01 | 4.46 | -5.47 |
| CHF/JPY | 4 | 0 | 0.0% | -2.88 | 2.98 | -5.86 |
| EUR/AUD | 2 | 0 | 0.0% | 0.07 | 1.48 | -1.42 |
| EUR/CAD | 1 | 1 | 100.0% | 4.04 | 0.74 | 3.30 |
| EUR/CHF | 0 | 0 | — | 0.00 | 0.00 | 0.00 |
| EUR/GBP | 0 | 0 | — | 0.00 | 0.00 | 0.00 |
| EUR/JPY | 8 | 1 | 12.5% | -10.49 | 5.98 | -16.47 |
| EUR/NZD | 2 | 0 | 0.0% | -1.61 | 1.49 | -3.10 |
| EUR/USD | 2 | 1 | 50.0% | 4.53 | 1.49 | 3.03 |
| GBP/AUD | 2 | 0 | 0.0% | -2.43 | 1.48 | -3.91 |
| GBP/CAD | 1 | 0 | 0.0% | 0.33 | 0.75 | -0.41 |
| GBP/CHF | 2 | 1 | 50.0% | 1.74 | 1.50 | 0.24 |
| GBP/JPY | 3 | 0 | 0.0% | 1.01 | 2.23 | -1.21 |
| GBP/NZD | 1 | 0 | 0.0% | 0.20 | 0.74 | -0.54 |
| GBP/USD | 2 | 1 | 50.0% | 0.77 | 1.48 | -0.71 |
| NZD/CAD | 9 | 0 | 0.0% | -7.32 | 6.71 | -14.03 |
| NZD/CHF | 5 | 0 | 0.0% | -3.07 | 3.72 | -6.79 |
| NZD/JPY | 23 | 8 | 34.8% | 14.40 | 17.13 | -2.72 |
| NZD/USD | 27 | 7 | 25.9% | 0.12 | 20.12 | -19.99 |
| USD/CAD | 3 | 0 | 0.0% | -4.05 | 2.23 | -6.27 |
| USD/CHF | 12 | 3 | 25.0% | -1.43 | 8.93 | -10.36 |
| USD/JPY | 7 | 1 | 14.3% | -4.19 | 5.21 | -9.41 |

Only EUR/CAD, EUR/USD and GBP/CHF were net positive, on one, two and two trades respectively. Those samples are too small to identify a dependable profitable subset. Pair contributions describe the shared account; they are not standalone pair backtests.

## Currency ranking frequency

| Currency | Strongest observations | Weakest observations |
|---|---:|---:|
| EUR | 224 | 292 |
| USD | 532 | 460 |
| GBP | 225 | 165 |
| JPY | 539 | 626 |
| CHF | 476 | 499 |
| CAD | 297 | 268 |
| AUD | 547 | 614 |
| NZD | 582 | 498 |

These overlapping one-hour observations describe relative price movement, not trade win rates or independent samples.

## Last saved strength snapshot — not current

At November 16, 2026, 20:00 Lagos, one-hour lookback:

| Rank | Currency | Strength | Positive crosses / 7 |
|---|---|---:|---:|
| 1 | JPY | +0.07479 | 7 |
| 2 | USD | +0.03982 | 6 |
| 3 | CAD | +0.03080 | 5 |
| 4 | GBP | -0.00247 | 4 |
| 5 | CHF | -0.00686 | 3 |
| 6 | EUR | -0.01837 | 2 |
| 7 | NZD | -0.05693 | 1 |
| 8 | AUD | -0.06079 | 0 |

JPY was strongest, AUD weakest; gap 0.13558. These are stale historical measurements, not a current trading signal.

## Data quality and scope

- 4,998 synchronized candles, 3,422 usable rolling-strength observations across 45 UTC dates.
- 1,540 weekend timestamps were excluded. Their presence in the provider history merits independent source verification; filtering alone does not validate every remaining price.
- Two timestamps lacked complete pair coverage.
- Eight gaps in the filtered timeline all align with weekly closures, including the DST change; these are not eight unexplained intraday outages.
- Complete-basket alignment, positive/finite OHLC checks and causal timing are implemented. They do not independently verify provider prices against another feed.
- Uniform assumed costs do not capture pair-specific spreads or news/session effects. No financing, broker lot rounding or intrabar drawdown.
- Low observed account drawdown reflects small unleveraged exposure and this short sample; it is not a risk guarantee.
- The test assesses one explicit trading rule. It does not establish whether strength helps a separate strategy as a filter.

## Validation and files

38 backend tests passed on this review, including causal replay, fill timing, conversion, costs, gaps and holdout handling. One upstream TestClient deprecation warning remains. No production strategy rules or settings were changed.

- [Equity and drawdown chart](equity-drawdown.png)
- [Every trade CSV](trades.csv)
- [All pairs CSV](pair-results.csv)
- [Detailed analysis JSON](analysis.json)
- [Recomputed account backtest JSON](backtest.json)
