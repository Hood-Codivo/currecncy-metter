"""Causal currency oscillator, recent turns, AND gates and position state exits."""
from ..constants import CURRENCIES
from .strength import MODEL_SPEC


def enrich(rows):
    segment=[]
    ema=None
    alpha=2/(MODEL_SPEC['oscillator_ema_span']+1)
    for row in rows:
        if row['segment_start']:
            segment=[]
            ema=None
        values=row['values']
        ema=dict(values) if ema is None else {c:alpha*values[c]+(1-alpha)*ema[c] for c in CURRENCIES}
        row['oscillator']={c:values[c]-ema[c] for c in CURRENCIES}
        row['model_ready']=len(segment)+1>=MODEL_SPEC['warmup_strength_bars']
        previous=segment[-1] if segment else None
        anchor=segment[-4] if len(segment)>=4 else None
        row['turns']={}
        row['gates']={}
        row['direction_state']={}
        for c in CURRENCIES:
            osc=row['oscillator'][c]
            slope=values[c]-previous['values'][c] if previous else 0
            crossing=(1 if previous and previous['oscillator'][c]<=0<osc else
                      -1 if previous and previous['oscillator'][c]>=0>osc else 0)
            divergence=(1 if anchor and values[c]<anchor['values'][c] and osc>anchor['oscillator'][c] else
                        -1 if anchor and values[c]>anchor['values'][c] and osc<anchor['oscillator'][c] else 0)
            row['turns'][c]={'crossing':crossing,'divergence':divergence}
            # Direction memory remains a separate oscillator state; zero is neutral.
            row['direction_state'][c]=1 if osc>=1 else -1 if osc<=-1 else 0
            recent=[row['turns'][c]]+[r['turns'][c] for r in segment[-3:]]
            row['gates'][c]={}
            for name,sign in [('long',1),('short',-1)]:
                checks={'ready':row['model_ready'], 'oscillator':sign*osc>=1,
                        'slope':sign*slope>=.5,'not_extended':abs(values[c])<=60,
                        'recent_turn':any(v['crossing']==sign or v['divergence']==sign for v in recent)}
                row['gates'][c][name]={**checks,'pass':all(checks.values())}
        longs=[c for c in CURRENCIES if row['gates'][c]['long']['pass']]
        shorts=[c for c in CURRENCIES if row['gates'][c]['short']['pass']]
        candidates=[(values[a]-values[b],a,b) for a in longs for b in shorts if a!=b and values[a]>values[b]]
        candidates.sort(reverse=True)
        unique=bool(candidates) and (len(candidates)==1 or abs(candidates[0][0]-candidates[1][0])>1e-10)
        row['candidate_strong']=candidates[0][1] if unique else None
        row['candidate_weak']=candidates[0][2] if unique else None
        row['candidate_gap']=candidates[0][0] if unique else None
        segment.append(row)
    return rows


def candidate(row, minimum_gap):
    pair=(row['candidate_strong'],row['candidate_weak'])
    return pair, all(pair) and row['candidate_gap']>=minimum_gap


def exit_reason(row, strong, weak, elapsed, maximum_hold):
    if row['direction_state'][strong]==-1 or row['direction_state'][weak]==1:
        return 'currency direction flipped'
    if elapsed>=maximum_hold:
        return 'maximum holding time'
    return None
