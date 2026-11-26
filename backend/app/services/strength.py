"""Experimental OHLC pressure model v2; not a reproduction of proprietary T-WIN."""
from math import log
from ..constants import CURRENCIES

MODEL_ID = 'ohlc-pressure-v2'
UNIT = 'OHLC pressure points'
MINIMUM_GAP = 10.0
MODEL_SPEC = {
    'id': MODEL_ID, 'unit': UNIT, 'experimental': True,
    'weights': {'body': .4, 'momentum': .4, 'wick': .2},
    'oscillator_ema_span': 8, 'warmup_strength_bars': 8,
    'turn_lookback_bars': 4, 'extension_limit': 60,
    'oscillator_threshold': 1, 'slope_threshold': .5,
    'default_minimum_gap': MINIMUM_GAP,
}


def pair_features(pair):
    """Log-range ratios are scale independent and negate under inverse quotes."""
    o,h,l,c,p = (log(v) for v in (pair.open,pair.high,pair.low,pair.close,pair.reference))
    span = h-l
    body = (c-o)/span if span > 1e-12 else 0.0
    wick = ((min(o,c)-l)-(h-max(o,c)))/span if span > 1e-12 else 0.0
    denominator = span + abs(o-p)
    momentum = (c-p)/denominator if denominator > 1e-12 else 0.0
    score = 100*(.4*body+.4*momentum+.2*wick)
    return {'body':body,'momentum':momentum,'wick':wick,'score':score}


def strength(pairs, baseline='basket'):
    if baseline not in ['basket', *CURRENCIES]:
        raise ValueError('Unknown baseline')
    values = dict.fromkeys(CURRENCIES, 0.0)
    seen = set()
    for pair in pairs:
        if pair.base not in values or pair.quote not in values or pair.base == pair.quote:
            raise ValueError('Each pair must contain two different supported currencies')
        key = tuple(sorted((pair.base, pair.quote)))
        if key in seen:
            raise ValueError('Duplicate pair, including inverse duplicates')
        seen.add(key)
        score = pair_features(pair)['score']
        values[pair.base] += score/8
        values[pair.quote] -= score/8
    if len(seen) != 28:
        raise ValueError('All 28 unique pairs are required; incomplete baskets are rejected')
    offset = 0 if baseline == 'basket' else values[baseline]
    return {currency:value-offset for currency,value in values.items()}
