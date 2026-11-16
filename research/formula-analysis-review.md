# Review of Currency Strength Meter Formula Analysis

Reviewed 2026-11-16. Source PDF retained beside this note. The extracted text omits some mathematical notation; page 3 was also inspected visually.

## Conclusion

Useful survey of implementable currency-strength methods, not evidence that T-WIN uses any specific method. The report explicitly says its target playlist could not be accessed. Claims such as 'almost certainly' identifying the creator's formula are therefore too strong. No application calculation has been changed by this review.

## Useful contributions

- Eight currencies form 28 unique pairs, with seven relationships per currency.
- Pair direction must be handled consistently for base and quote exposure.
- Reference time (previous candle, session open, daily open, rolling window) must be distinct from sampling timeframe and refresh rate.
- Basket-return, oscillator, and volatility-normalized scores are different measures and should have different units and labels.
- Data alignment and explicit missing/stale-data handling are required.
- Baseline subtraction can be applied to comparable derived scores without changing their underlying inputs.

## Mathematical corrections and qualifications

1. For a simple decimal return r, the inverse-pair return is -r/(1+r), not exactly -r. Assigning opposite signed contributions is a legitimate scoring convention, but must not be described as exact inverse simple returns. Log returns obey exact sign inversion.
2. A seven-cross average and an eight-currency least-squares strength estimate have different scales. With a complete equally weighted matrix of log returns r_ij and the constraint sum(s_i)=0, minimizing sum over i<j of (r_ij-(s_i-s_j))^2 gives s_i=sum_j(r_ij)/8. The seven-cross average is sum_j(r_ij)/7. They have the same ordering for a complete basket, but their differences differ by 8/7. Neither is established as T-WIN's method.
3. Dynamically dividing by available pairs avoids a denominator error but changes basket composition and comparability. Show coverage and stale/missing inputs. An incomplete connected graph can instead use constrained least squares; disconnected components cannot be compared without further assumptions.
4. Raw products of exchange rates have arbitrary starting levels and amplify moves. A normalized geometric basket uses oriented price relatives and a 1/N exponent: I_i(t)=100*exp(mean_j(log(P_ij(t)/P_ij(t0)))). All inputs must use consistent orientation and timestamps. This remains a proposed index, not T-WIN.
5. MACD and CCI are not inherently bounded oscillators. Raw MACD has price units, so averaging it across differently quoted pairs requires normalization. 100-RSI(P) is a mirrored score; it is not generally RSI(1/P), because inverse-price changes have different magnitudes.
6. The document's arithmetic example lists unsigned +2.5,+5,-2,-1,+3, whose sum is +7.5. A stated -3.5 sum requires additional base/quote signs that the prose omits. Its warning against applying percentage scaling twice is nevertheless valid.
7. Thresholds such as 60/40 or +/-15 belong to particular score definitions, not universal trading rules. The displayed strength gap is not a probability or expected return.
8. Two positive currency scores do not necessarily imply a flat pair: the change in their difference matters. Strength rankings alone do not establish a profitable entry.
9. The blanket claim that currency-basket mathematics cannot apply to crypto is too strong. Relative-price models can apply to a sufficiently connected, synchronized price graph; coverage, liquidity, venue consistency, and quote-asset assumptions matter.
10. Pair candle highs/lows occur at potentially different times. Their independent aggregation is not the true high/low of a derived currency index.

## Source checks

- https://forexvitals.com/articles/currency-strength-methodology : inspected the provider's own methodology. It describes H1 midpoint data, range-normalized multi-horizon momentum and additional aggregation logic. It is evidence for that provider's design, not T-WIN. Its H1 windows must not silently become identical M15 bar counts because that changes elapsed horizons.
- https://www.tradingwithrayner.com/currency-strength-meter/ : inspected the author's own guide. Its basic example standardizes pairs to a USD quote and ranks 15-week ROC. This differs from an all-28-pair M15 decomposition. Comment-section basket recipes are not verified T-WIN specifications.
- Remaining PDF citations were not individually audited.

## Proposed implementation specification (not yet implemented)

Start with an explicitly documented log-return model across synchronized completed M15 candles. Offer previous-candle, selected-session-open and daily-open reference modes; keep the chosen reset timezone explicit. Use the full-matrix least-squares scale for derived strength, and label 100*log-return values as log-return percentage units, not exact simple percentages. Allow any currency as display baseline. Keep raw strength separate from optional 0-100 visualization scores. Validate on synthetic known currency paths, reversed symbols, baseline invariance, missing data and historical replay before adding trading rules.

Outstanding T-WIN details: actual pair transformation, reference/reset time, smoothing, OHLC-derived oscillators, aggregation weights, thresholds, intrabar behavior and entry/exit/sizing rules.
