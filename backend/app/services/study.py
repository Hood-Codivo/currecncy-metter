"""Descriptive strength research and explicit, unvalidated paper-rule experiments.

Never submits orders. All features use completed synchronized candles only.
"""
from collections import Counter
from datetime import datetime, timezone
from statistics import mean, median
from zoneinfo import ZoneInfo
import time

from ..constants import CURRENCIES
from ..schemas import PairOHLC
from .strength import strength, MODEL_SPEC, MINIMUM_GAP
from .signals import enrich, candidate, exit_reason
from .market_data import SYMBOLS, INTERVAL, DataError

SESSION_DEFS = [
    ('Sydney', 'Australia/Sydney', 7, 16),
    ('Tokyo / Asia', 'Asia/Tokyo', 9, 18),
    ('London', 'Europe/London', 8, 17),
    ('New York', 'America/New_York', 8, 17),
]
EPS = 1e-10


def iso(timestamp):
    return datetime.fromtimestamp(timestamp, timezone.utc).isoformat()


def sessions_at(timestamp):
    result = []
    for name, zone, opening, closing in SESSION_DEFS:
        local = datetime.fromtimestamp(timestamp, ZoneInfo(zone))
        hour = local.hour + local.minute / 60
        if local.weekday() < 5 and opening <= hour < closing:
            result.append(name)
    return result


def forex_week_open(timestamp):
    # Approximate spot-FX week; individual broker/holiday schedules can differ.
    local = datetime.fromtimestamp(timestamp, ZoneInfo('America/New_York'))
    return not (local.weekday()==5 or (local.weekday()==6 and local.hour<17) or (local.weekday()==4 and local.hour>=17))


def observations(basket, lookback):
    if set(basket) != set(SYMBOLS) or any(not values for values in basket.values()):
        raise DataError('Study requires stored candles for all 28 pairs. Fetch a complete basket first.')
    common = sorted(set.intersection(*(set(values) for values in basket.values())))
    common = [t for t in common if forex_week_open(t-INTERVAL/2)]
    raw={}
    for previous,timestamp in zip(common,common[1:]):
        if timestamp-previous != INTERVAL: continue
        pairs=[PairOHLC(base=s[:3],quote=s[4:],reference=basket[s][previous][3],
                        open=basket[s][timestamp][0],high=basket[s][timestamp][1],
                        low=basket[s][timestamp][2],close=basket[s][timestamp][3]) for s in SYMBOLS]
        raw[timestamp]=strength(pairs)
    result = []
    for index in range(lookback, len(common)):
        window = common[index-lookback:index+1]
        if any(b-a != INTERVAL for a,b in zip(window,window[1:])):
            continue
        timestamp, reference = window[-1], window[0]
        values = {c:mean(raw[t][c] for t in window[1:]) for c in CURRENCIES}
        ranks = {c:1+sum(v > values[c]+EPS for v in values.values()) for c in CURRENCIES}
        leaders = [c for c in CURRENCIES if abs(values[c]-max(values.values())) < EPS]
        laggards = [c for c in CURRENCIES if abs(values[c]-min(values.values())) < EPS]
        breadth = dict.fromkeys(CURRENCIES,0)
        for symbol in SYMBOLS:
            direction=basket[symbol][timestamp][3]-basket[symbol][reference][3]
            if direction>0: breadth[symbol[:3]]+=1
            if direction<0: breadth[symbol[4:]]+=1
        previous = result[-1] if result and timestamp-result[-1]['t']==INTERVAL else None
        row = {'t':timestamp,'timestamp':iso(timestamp),'values':values,'ranks':ranks,'breadth':breadth,
               'strongest':leaders[0] if len(leaders)==1 else None,
               'weakest':laggards[0] if len(laggards)==1 else None,
               'gap':max(values.values())-min(values.values()),
               'sessions':sessions_at(timestamp-INTERVAL/2),
               'rank_change':{c:previous['ranks'][c]-ranks[c] if previous else None for c in CURRENCIES},
               'strength_change':{c:values[c]-previous['values'][c] if previous else None for c in CURRENCIES},
               'zero_crossings':[],'leader_changed':False,'weakest_changed':False,'gap_change':None,
               'segment_start':previous is None}
        if previous:
            row['leader_changed']=row['strongest'] != previous['strongest']
            row['weakest_changed']=row['weakest'] != previous['weakest']
            row['gap_change']=row['gap']-previous['gap']
            row['zero_crossings']=[{'currency':c,'direction':'positive' if values[c]>0 else 'negative'} for c in CURRENCIES if previous['values'][c]*values[c]<0]
        result.append(row)
    return enrich(result)


def episodes(rows, field):
    runs=[]
    current=None
    for row in rows:
        interrupted = current is not None and row['t']-current['last_t'] != INTERVAL
        changed = current is not None and row[field] != current['currency']
        if current and (interrupted or changed):
            current['end']=iso(row['t']) if not interrupted else None
            current['elapsed_minutes']=(row['t']-current['start_t'])/60 if not interrupted else (current['last_t']-current['start_t'])/60
            current['end_observed']=not interrupted
            current['active']=False
            runs.append(current)
            current=None
        if current is None:
            current={'role':field,'currency':row[field],'start':row['timestamp'],'start_t':row['t'],'last_t':row['t'],
                     'closes':1,'start_observed':not row['segment_start'],'end_observed':False,'end':None,'active':True}
        else:
            current['closes']+=1
            current['last_t']=row['t']
    if current:
        current['elapsed_minutes']=(current['last_t']-current['start_t'])/60
        runs.append(current)
    return runs


def paper_events(rows, basket, confirmation, minimum_gap, maximum_hold, cost_bps):
    """One event on each new confirmed run. Events may overlap, not an equity backtest.

    Entry delayed one whole M15 bar after signal; fill is next bar's open after
    that delay. Cancel if setup fails at the delay close. Exit at the next available open after a stored direction flip or maximum hold;
    costs are a user-supplied round-trip model.
    """
    events=[]
    run_pair=None
    run_length=0
    emitted=False
    by_time={row['t']:row for row in rows}
    latest=rows[-1]['t']
    for row in rows:
        pair,qualifies=candidate(row,minimum_gap)
        if row['segment_start'] or pair != run_pair or not qualifies:
            run_length=0
            emitted=False
        run_pair=pair
        run_length=run_length+1 if qualifies else 0
        row['confirmation_closes']=run_length
        row['rule_state']='confirmed' if run_length>=confirmation else 'building' if qualifies else 'warming up' if not row['model_ready'] else 'candidate gap below threshold' if all(pair) else 'gates not aligned'
        if not qualifies or run_length<confirmation or emitted:
            continue
        emitted=True
        strong,weak=pair
        symbol=f'{strong}/{weak}'
        direction=1
        if symbol not in basket:
            symbol=f'{weak}/{strong}'
            direction=-1
        signal=row['t']
        entry_t=signal+INTERVAL
        event={'signal_time':iso(signal),'t':signal,'strong':strong,'weak':weak,'symbol':symbol,
               'direction':'long' if direction==1 else 'short','gap':row['candidate_gap'],
               'sessions':sessions_at(signal),'entry_time':None,'exit_time':None,'holding_minutes':None,
               'exit_reason':None,'return_pct':None,'entry_price':None,'exit_price':None,
               'status':'pending','forward_returns':{str(h):None for h in (15,30,60,120)}}
        events.append(event)
        check=by_time.get(entry_t)
        if check is None:
            event['status']='pending' if latest<entry_t else 'data gap'
            continue
        checked_pair,checked_valid=candidate(check,minimum_gap)
        still_valid=checked_valid and checked_pair==(strong,weak)
        if not still_valid:
            event['status']='cancelled before entry'
            continue
        # Stored candles are keyed by close; this open occurs at signal+15m.
        entry_bar=basket[symbol].get(entry_t+INTERVAL)
        if entry_bar is None or entry_t+INTERVAL not in by_time:
            event['status']='pending' if latest<entry_t+INTERVAL else 'data gap'
            continue
        entry_price=entry_bar[0]
        event.update(entry_time=iso(entry_t),entry_price=entry_price,status='open / incomplete')
        continuous=True
        for elapsed in range(1,9):
            t=entry_t+elapsed*INTERVAL
            if t not in by_time:
                continuous=False
            if elapsed*15 in (15,30,60,120) and continuous and t<=latest:
                price=basket[symbol][t][3]
                event['forward_returns'][str(elapsed*15)]=direction*(price/entry_price-1)*100-cost_bps/100
        for elapsed in range(1,maximum_hold+1):
            t=entry_t+elapsed*INTERVAL
            if t>latest:
                break
            point=by_time.get(t)
            if point is None:
                event['status']='data gap'
                break
            reason = exit_reason(point,strong,weak,elapsed,maximum_hold)
            if reason:
                if t+INTERVAL>latest or t+INTERVAL not in by_time:
                    break
                exit_price=basket[symbol][t+INTERVAL][0]
                event.update(status='closed',exit_time=iso(t),exit_price=exit_price,
                             holding_minutes=elapsed*15,exit_reason=reason,
                             return_pct=direction*(exit_price/entry_price-1)*100-cost_bps/100)
                break
    return events


def build_study(basket, lookback=4, confirmation=2, minimum_gap=MINIMUM_GAP, maximum_hold=8, cost_bps=0, as_of=None):
    all_rows=observations(basket,lookback)
    available=[r['timestamp'] for r in all_rows]
    rows=[r for r in all_rows if as_of is None or r['t']<=as_of]
    if not rows:
        raise DataError('Not enough contiguous synchronized history for this study window.')
    events=paper_events(rows,basket,confirmation,minimum_gap,maximum_hold,cost_bps)
    leaders=episodes(rows,'strongest')
    weak=episodes(rows,'weakest')
    durations=[]
    for currency in CURRENCIES:
        runs=[r for r in leaders if r['currency']==currency]
        completed=[r['elapsed_minutes'] for r in runs if r['start_observed'] and r['end_observed']]
        durations.append({'currency':currency,'leader_closes':sum(r['strongest']==currency for r in rows),
                          'share_pct':100*sum(r['strongest']==currency for r in rows)/len(rows),
                          'completed_runs':len(completed),'median_minutes':median(completed) if completed else None,
                          'longest_minutes':max(completed) if completed else None})
    sessions=[]
    groups=[s[0] for s in SESSION_DEFS]+['London + New York','Outside major sessions']
    for name in groups:
        selected=[r for r in rows if (('London' in r['sessions'] and 'New York' in r['sessions']) if name=='London + New York' else not r['sessions'] if name=='Outside major sessions' else name in r['sessions'])]
        counts=Counter(r['strongest'] for r in selected if r['strongest'])
        count=sum(counts.values())
        sessions.append({'session':name,'observations':len(selected),'mean_gap':mean(r['gap'] for r in selected) if selected else None,
                         'leader_counts':dict(counts),'most_frequent_leaders':[c for c,n in counts.items() if n==max(counts.values())] if counts else [],
                         'leader_changes':sum(r['leader_changed'] for r in selected)})
    horizons=[]
    for h in (15,30,60,120):
        values=[e['forward_returns'][str(h)] for e in events if e['forward_returns'][str(h)] is not None]
        horizons.append({'minutes':h,'samples':len(values),'mean_return_pct':mean(values) if values else None,
                         'median_return_pct':median(values) if values else None,
                         'positive_pct':100*sum(v>0 for v in values)/len(values) if values else None})
    last=rows[-1]
    closed=[e for e in events if e['status']=='closed']
    return {'model':MODEL_SPEC['id'],'model_spec':MODEL_SPEC,'lookback_bars':lookback,
            'confirmation':confirmation,'minimum_gap':minimum_gap,'maximum_hold_bars':maximum_hold,'cost_bps':cost_bps,
            'available_timestamps':available,'rows':rows,'current':last,
            'current_leader_run':leaders[-1],'current_weakest_run':weak[-1],
            'leader_episodes':leaders,'currency_durations':durations,'sessions':sessions,
            'events':events,'horizons':horizons,
            'summary':{'observations':len(rows),'excluded_weekend_closes':sum(not forex_week_open(t-INTERVAL/2) for t in set.intersection(*(set(v) for v in basket.values())) if as_of is None or t<=as_of),'start':rows[0]['timestamp'],'end':last['timestamp'],
                       'session_dates':len(set(datetime.fromtimestamp(r['t'],timezone.utc).date() for r in rows)),
                       'leader_changes':sum(r['leader_changed'] for r in rows),
                       'data_breaks':sum(r['segment_start'] for r in rows)-1,
                       'signals':len(events),'completed_paper_events':len(closed),
                       'median_paper_hold_minutes':median(e['holding_minutes'] for e in closed) if closed else None,
                       'stale':time.time()-all_rows[-1]['t']>1800,'replay':as_of is not None,
                       'latest_stored_close':all_rows[-1]['timestamp']}}
