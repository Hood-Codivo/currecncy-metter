from copy import deepcopy
from datetime import datetime, timezone
from math import exp
import pytest
from backend.app.services.study import observations, episodes, paper_events, build_study, sessions_at
from backend.app.services.market_data import SYMBOLS, DataError
from backend.app.constants import CURRENCIES

START=int(datetime(2026,11,16,8,tzinfo=timezone.utc).timestamp())

def fixture(n=48):
    basket={s:{} for s in SYMBOLS}
    slopes={c:(3.5-i)*.0001 for i,c in enumerate(CURRENCIES)}
    for i in range(n):
        for s in SYMBOLS:
            slope=slopes[s[:3]]-slopes[s[4:]]
            close=exp(i*slope)
            opened=exp((i-1)*slope)
            basket[s][START+i*900]=[opened,max(opened,close),min(opened,close),close]
    return basket

def directional_rows(basket, strong='EUR', weak='NZD'):
    rows=observations(basket,1)
    for row in rows:
        row.update(candidate_strong=strong,candidate_weak=weak,candidate_gap=40,model_ready=True)
        row['direction_state'][strong]=1
        row['direction_state'][weak]=-1
    return rows


def test_roll_window_direction_and_ties():
    b=fixture()
    rows=observations(b,4)
    assert len(rows)==44
    assert rows[-1]['strongest']=='EUR'
    assert rows[-1]['weakest']=='NZD'
    assert rows[-1]['breadth']['EUR']==7
    assert rows[-1]['values']['EUR']==pytest.approx(70)
    flat={s:{t:[1,1,1,1] for t in r} for s,r in b.items()}
    report=build_study(flat)
    assert report['current']['strongest'] is None
    assert report['events']==[]

def test_missing_windows_reset_history_and_confirmation():
    b=fixture()
    del b[SYMBOLS[0]][START+20*900]
    rows=observations(b,4)
    assert all(r['t'] not in [START+i*900 for i in range(20,25)] for r in rows)
    resume=next(r for r in rows if r['t']==START+25*900)
    assert resume['segment_start']
    assert all(v is None for v in resume['rank_change'].values())
    with pytest.raises(DataError):build_study({})

def test_episode_censoring_and_duration():
    rows=[{'t':START+i*900,'timestamp':datetime.fromtimestamp(START+i*900,timezone.utc).isoformat(),
           'strongest':c,'segment_start':i==0} for i,c in enumerate(['EUR','EUR','GBP','GBP','USD'])]
    runs=episodes(rows,'strongest')
    assert not runs[0]['start_observed'] and runs[0]['end_observed']
    assert runs[1]['elapsed_minutes']==30 and runs[1]['start_observed'] and runs[1]['end_observed']
    assert runs[2]['active'] and not runs[2]['end_observed'] and runs[2]['elapsed_minutes']==0
    rows[-1]['t']+=900
    assert not episodes(rows,'strongest')[1]['end_observed']

def test_delayed_entry_cost_and_hold_limit():
    b=fixture()
    events=paper_events(directional_rows(b),b,2,0,4,2)
    event=events[0]
    signal=datetime.fromisoformat(event['signal_time']).timestamp()
    entry=datetime.fromisoformat(event['entry_time']).timestamp()
    assert entry==signal+900
    assert event['entry_price']==b[event['symbol']][entry+900][0]
    assert event['holding_minutes']==60
    assert event['exit_reason']=='maximum holding time'
    gross=(event['exit_price']/event['entry_price']-1)*100
    assert event['return_pct']==pytest.approx(gross-.02)
    assert event['forward_returns']['120'] is not None

def test_confirmation_is_causal_and_future_data_does_not_leak():
    b=fixture()
    cutoff=START+12*900
    first=build_study(b,as_of=cutoff)
    changed=deepcopy(b)
    for s,rows in changed.items():
        for t in rows:
            if t>cutoff:rows[t]=[v*1.3 for v in rows[t]]
    second=build_study(changed,as_of=cutoff)
    assert first['rows']==second['rows']
    assert first['events']==second['events']
    assert first['horizons']==second['horizons']
    assert first['horizons'][-1]['samples']==0

def test_cancel_before_fill_and_exit_reversal():
    b=fixture()
    rows=directional_rows(b)
    original=deepcopy(rows)
    rows[2]['candidate_strong']='GBP'
    events=paper_events(rows,b,2,0,8,0)
    assert events[0]['status']=='cancelled before entry'
    assert events[0]['entry_price'] is None
    rows=original
    rows[3]['direction_state']['EUR']=-1
    events=paper_events(rows,b,2,0,8,0)
    assert events[0]['exit_reason']=='currency direction flipped'
    assert events[0]['holding_minutes']==15

def test_dst_session_assignments():
    def t(s):return datetime.fromisoformat(s).timestamp()
    assert 'New York' not in sessions_at(t('2026-11-16T12:30:00+00:00'))
    assert 'New York' in sessions_at(t('2026-07-06T12:30:00+00:00'))
    assert 'London' in sessions_at(t('2026-07-06T07:30:00+00:00'))
    assert 'London' not in sessions_at(t('2026-11-16T07:30:00+00:00'))
    assert sessions_at(t('2026-11-14T12:30:00+00:00'))==[]

def test_short_direction_and_pending_future():
    b=fixture()
    for s,rows in b.items():
        for t,vals in list(rows.items()):
            o,h,l,c=vals;rows[t]=[1/o,1/l,1/h,1/c]
    rows=directional_rows(b,'NZD','EUR')
    event=paper_events(rows,b,2,0,1,0)[0]
    assert event['symbol']=='EUR/NZD' and event['direction']=='short'
    assert event['return_pct']==pytest.approx(-(event['exit_price']/event['entry_price']-1)*100)
    early=paper_events(rows[:2],b,2,0,1,0)
    assert early[0]['status']=='pending'
    assert all(v is None for v in early[0]['forward_returns'].values())

def test_closed_weekend_records_are_excluded():
    from backend.app.services.study import forex_week_open
    sunday=int(datetime(2026,11,15,12,tzinfo=timezone.utc).timestamp())
    assert not forex_week_open(sunday)
    assert forex_week_open(sunday+11*3600)
    b=fixture()
    for symbol in SYMBOLS:b[symbol][sunday]=[1,1,1,1]
    result=build_study(b)
    assert result['summary']['excluded_weekend_closes']==1
    assert all(r['t']!=sunday for r in result['rows'])


def test_paper_entry_requires_complete_basket_at_fill():
    b=fixture()
    rows=directional_rows(b)
    # Signal at bar 2, revalidate at 3, but fill bar 4 has incomplete basket.
    rows=[r for r in rows if r['t']!=START+4*900]
    events=paper_events(rows,b,2,0,8,0)
    assert events[0]['entry_price'] is None
    assert events[0]['status']=='data gap'
