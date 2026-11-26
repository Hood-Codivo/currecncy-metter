# Active model: OHLC pressure v2

Replaced the close-only v1 formula on November 26, 2026 at the user's request. Active monitor, demo, calculation API, study, paper scenarios and account backtest all use `ohlc-pressure-v2`. Earlier reports remain historical records; there is no v1 runtime selector or fallback.

This is an experimental model inspired by [the supplied research](../research/twin-research-notes.md). The original workbook's exact equations are unknown. Every weight and threshold below is an explicit implementation assumption, fixed before running the v2 historical report. None is a verified T-WIN parameter or a profitability claim.

## Pair measurement

Use one completed candle's positive OHLC prices and the preceding contiguous candle close P. Define logarithms `o=ln(O)`, `h=ln(H)`, `l=ln(L)`, `c=ln(C)`, `p=ln(P)` and log range `R=h−l`.

```
Body     B = (c − o) / R
Wick     W = [(min(o,c) − l) − (h − max(o,c))] / R
Momentum M = (c − p) / [R + |o − p|]
Pair pressure Q = 100 × (0.4 B + 0.4 M + 0.2 W)
```

If R is at most 1e-12, B and W are zero. If the momentum denominator is at most 1e-12, M is zero. A flat candle with a gap can therefore have a nonzero momentum contribution. Inputs must satisfy `low <= min(open,close) <= max(open,close) <= high`; prices must be finite and positive.

Each feature is bounded approximately within [-1,1]. Log-space normalization makes the features invariant to multiplication of every price by a positive constant. Inverting a pair uses `(O,H,L,C,P) -> (1/O,1/L,1/H,1/C,1/P)` and negates the score, preserving base/quote symmetry. This avoids comparing raw EUR/USD price differences to raw USD/JPY differences.

These features are related, not three independent sources of evidence. In particular, body and momentum coincide when open equals previous close. The weights reflect an explicit model choice.

## Currency aggregation and smoothing

For each pair, add Q/8 to its base currency and subtract Q/8 from its quote currency. Require all 28 relationships across eight currencies. The aggregate is zero-sum. This keeps the signed aggregation structure of v1, but the input is now OHLC pressure, not a percentage return. It must not be interpreted as a recovered tradable currency price or account return.

The displayed score S is the arithmetic mean of the latest N contiguous per-bar aggregate scores. Default N=4 (one hour); monitor choices are 1, 4 or 16 M15 bars. Study/backtest APIs allow integer N between 1 and 16. Missing timestamps and excluded weekends reset continuity. No interpolation.

Units: **OHLC pressure points**. Basket-relative scores lie approximately within [-87.5,87.5]; their gap is at most 175. Scores relative to another currency can extend beyond those individual basket bounds.

The monitor baseline subtracts the selected currency score from all scores. Rankings and pairwise gaps do not change. Oscillators and trading gates always use basket-relative scores, independent of this display setting.

## Currency oscillator and causal turning signals

For each currency, compute EMA(8) of S, with alpha=2/9, seeded from the first score of each contiguous segment:

```
E_t = (2/9) S_t + (7/9) E_(t−1)
Oscillator A_t = S_t − E_t
Slope D_t = S_t − S_(t−1)
```

No entry is allowed until eight smoothed score observations exist in that segment. Descriptive scores remain available during warm-up. EMA is a finite-history estimate, not an assurance of full convergence at observation eight.

- Bullish crossover: previous A <=0 and current A >0.
- Bearish crossover: previous A >=0 and current A <0.
- Bullish endpoint divergence: S_t < S_(t−4) while A_t > A_(t−4).
- Bearish endpoint divergence: S_t > S_(t−4) while A_t < A_(t−4).

This endpoint definition is deliberately causal and explicit. It does not claim to reproduce discretionary swing/pivot divergence in the video. The current and preceding three observations form the recent-turn window. Segment gaps reset EMA, divergence history, recent turns and confirmation.

## AND-gated entries

A currency qualifies long only when all are true:

1. Eight-observation warm-up completed.
2. A >=1.
3. D >=0.5.
4. |S| <=60 (the chosen non-extension filter).
5. A bullish crossover or bullish endpoint divergence occurred within the last four observations.

Short qualification mirrors this: A <=−1, D <=−0.5, same magnitude limit and a recent bearish turn.

Among qualifying long/short combinations, select the pair with the largest **positive** `S_long − S_short`. Exact/near ties within 1e-10 result in no candidate. Apply a minimum candidate gap of 10 pressure points by default. This still requires a stronger long than short; it is not a pure contrarian model and does not claim to precisely define the presenter's “Trade What Is Not.”

Require the same qualifying pair for two consecutive closes, wait one further full M15 candle, revalidate, then fill at the following open. Only one candidate is emitted per qualifying run. It re-arms after a pair change, failed gate/gap or data break. Account candidates while already invested are ignored.

## Stored direction and exits

Currency direction state is +1 when A>=1, −1 when A<=−1, otherwise 0. Entry stores the long and short currencies. Exit when the stored long currency reaches −1 or the stored short currency reaches +1. A neutral state alone does not exit; changing rank alone does not exit.

An eight-bar (two-hour) maximum hold remains a safety/time limit. Account simulation also exits ahead of the known weekly close. Decisions use completed candles; fills use the following open only when that bar is available. No forming-candle or 2–3-minute replay is claimed.

## API migration

`POST /api/calculate` now requires each pair's `base, quote, reference, open, high, low, close`; reference is the previous close. Old close-only payloads are rejected. This endpoint calculates one unsmoothed aggregate candle; smoothing and oscillator require history and are provided by monitor/study endpoints.

`GET /api/market/strength?baseline=basket&lookback=4` replaces reference modes. Explicit old `reference` parameters return 422 with a migration message. The same retained SQLite history and model are used by monitor, study and backtest. Monitor returns the last 32 calculated observations; study/backtest use retained history.

Every calculation/history/report response identifies the active model; study and reports include the fixed model specification. Demo prices are synthetic OHLC and pass through the same model. No synthetic values substitute for failed live-data requests.

## Data and execution scope

Provider collection is paced, budgeted and atomic. Manual collection and the optional local three-hour forward monitor share a cross-process refresh lease. OHLC, synchronization and weekend checks remain in place. Cached data freshness is labelled. No orders, broker execution or live alerts are introduced. The user-authorized local scheduler performs periodic collection; see [monitoring.md](monitoring.md). Costs remain assumed rather than broker-calibrated; [account methodology](backtest.md) details the accounting limitations.
