# Currency meter backtest — November 16, 2026

The default strongest-versus-weakest rule lost money in this historical simulation, including the final chronological evaluation period. This result does not establish that every use of currency strength lacks value.

Downloaded up to 5000 M15 candles for each of 28 pairs. Analysis spans September 25–November 16, 2026. All three account runs completed without a gap halt or open position.

Assumptions: $10,000 initial USD equity; 25% notional allocation; 1-hour strength window; two confirming closes; 0.03 minimum gap; 2-hour maximum holding time; 2 bps round-trip spread plus 0.5 bps slippage per side; zero commission. Next-open fills and scheduled weekly exits. No optimization.

| Period | Closed trades | Net return | Ending equity | Max M15 drawdown | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|
| Full history | 201 | -1.72% | $9,828.49 | 1.72% | 22.9% | 0.27 |
| Earlier 70% | 143 | -1.22% | $9,877.51 | 1.23% | 21.0% | 0.26 |
| Final 30% evaluation | 57 | -0.48% | $9,952.06 | 0.49% | 28.1% | 0.30 |

Evaluation begins 2026-11-02T00:30:00+00:00. Each period starts independently at $10,000; period trade counts need not sum to the full-history count because confirmation and positions reset at the split.

Data quality: 3422 usable observations, 45 UTC dates, 8 observation gaps, 1540 weekend candles excluded, 2 timestamps missing at least one pair.

Costs are assumptions, not measured broker bid/ask spreads. No financing, lot rounding, or intrabar drawdown. The evaluation portion is only a chronological holdout, not evidence that it was previously unseen. The history is still shorter than the illustrative 60-date sample threshold.

Validation: 38 backend tests passed; production frontend build passed; desktop/mobile browser interaction checks passed. One existing upstream TestClient deprecation warning remains.

- [Full machine-readable results](../artifacts/account-backtest.json)
- [Methodology and commands](backtest.md)
