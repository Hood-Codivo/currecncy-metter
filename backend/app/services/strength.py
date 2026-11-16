from math import log
from ..constants import CURRENCIES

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
        value = 100 * (log(pair.close) - log(pair.reference))
        values[pair.base] += value / 8
        values[pair.quote] -= value / 8
    if len(seen) != 28:
        raise ValueError('All 28 unique pairs are required; incomplete baskets are rejected')
    offset = 0 if baseline == 'basket' else values[baseline]
    return {currency: value-offset for currency,value in values.items()}

