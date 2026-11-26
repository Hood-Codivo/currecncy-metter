# OHLC pressure v2 implementation and first backtest

Implemented November 26, 2026. This replaces v1 in active code; historical v1 artifacts remain unchanged.

Model assumptions and API migration: [model.md](model.md). Research provenance: [T-WIN research notes](../research/twin-research-notes.md).

The fixed v2 model was run on the existing September 25–November 16, 2026 history. This dataset was already inspected during v1 research; the final chronological segment is not untouched validation of the new model. No parameter search was performed.

| Period | Trades | Ending USD equity | Net return | Max M15 drawdown | Win rate | Profit factor |
|---|---:|---:|---:|---:|---:|---:|
| full | 13 | $9,994.09 | -0.0591% | 0.1028% | 15.38% | 0.511 |
| development | 8 | $9,996.13 | -0.0387% | 0.0741% | 12.50% | 0.522 |
| evaluation | 5 | $9,997.97 | -0.0203% | 0.0294% | 20.00% | 0.486 |

Account assumptions: $10,000 initial equity, 25% exposure, 2 bps round-trip spread, 0.5 bps slippage each side, no commission. One position at a time; next-open fills and USD mark-to-market accounting.

The model is selective: only 13 full-period trades and five evaluation trades. The small loss is not evidence of a profitable edge or statistical improvement. The v1 result of −1.72% came from 201 trades under a different formula and exit policy; fewer trades and different exposure time prevent attributing the difference to one feature.

Implementation checks cover feature scaling/inversion, zero-sum aggregation, OHLC effects, flat/gap-only bars, input migration, EMA/turn/gate logic, warm-up reset, direction exits, execution costs and timing, causal replay, and monitor/study/backtest consistency.

[Full v2 report JSON](../artifacts/ohlc-v2-backtest.json)

Validation completed: 46 backend tests passed; production frontend build passed; Chromium checks passed for the gate table, account results, smoothing and baseline controls, demo/live switching, and desktop/mobile layout. One upstream TestClient deprecation warning remains.
