from copy import deepcopy
from math import exp,sin
from datetime import datetime
import pytest
from backend.app.constants import CURRENCIES
from backend.app.services.signals import enrich,candidate,exit_reason
from backend.app.services.study import observations,build_study
from backend.app.services.market_data import SYMBOLS,calculate_history,MarketDataService
from backend.app.services.backtest import build_backtest
from test_study import START


def pressure_rows(sequence):
    rows=[]
    for i,value in enumerate(sequence):
        values=dict.fromkeys(CURRENCIES,0.0);values['EUR']=value;values['NZD']=-value
        rows.append({'t':START+i*900,'values':values,'segment_start':i==0})
    return rows


def cyclic_basket(n=200):
    b={s:{} for s in SYMBOLS};level=0
    # Trend with recurring acceleration/deceleration; two opposing currencies.
    for i in range(n):
        prior=level;level+=.0003+.00025*sin(i*.25)
        before={c:(prior if c=='EUR' else -prior if c=='NZD' else 0) for c in CURRENCIES}
        after={c:(level if c=='EUR' else -level if c=='NZD' else 0) for c in CURRENCIES}
        for s in SYMBOLS:
            a,z=s.split('/');o=exp(before[a]-before[z]);c=exp(after[a]-after[z])
            b[s][START+i*900]=[o,max(o,c)*1.001,min(o,c)/1.001,c]
    return b


def test_warmup_recent_turn_and_gap_threshold():
    rows=enrich(pressure_rows([10,8,6,4,2,0,-2,-4,-1,3,7,10,13,16,19]))
    assert all(not r['model_ready'] for r in rows[:7])
    assert candidate(rows[10],10)==(('EUR','NZD'),True)
    assert rows[10]['gates']['EUR']['long']['pass']
    assert rows[10]['turns']['EUR']['crossing']==0
    assert not rows[-1]['gates']['EUR']['long']['recent_turn']
    assert not candidate(rows[-1],10)[1]
    assert not candidate(rows[10],30)[1]


def test_ema_endpoint_divergence_and_causality():
    raw=pressure_rows([0,10,20,30,25,22,21,20,19,18,17,16])
    rows=enrich(deepcopy(raw))
    assert rows[1]['oscillator']['EUR']==pytest.approx(10-20/9)
    for i,row in enumerate(rows):
        if i<4: assert row['turns']['EUR']['divergence']==0
        else:
            anchor=rows[i-4]
            expected=1 if row['values']['EUR']<anchor['values']['EUR'] and row['oscillator']['EUR']>anchor['oscillator']['EUR'] else -1 if row['values']['EUR']>anchor['values']['EUR'] and row['oscillator']['EUR']<anchor['oscillator']['EUR'] else 0
            assert row['turns']['EUR']['divergence']==expected
    assert enrich(deepcopy(raw[:9]))==rows[:9]


def test_gap_resets_oscillator_and_turn_memory():
    raw=pressure_rows([10,8,6,4,2,0,-2,-4,-1,3,7,10]);raw[9]['segment_start']=True
    rows=enrich(raw)
    assert rows[9]['oscillator']['EUR']==0
    assert all(not r['model_ready'] for r in rows[9:])
    assert not any(r['gates']['EUR']['long']['pass'] for r in rows[9:])


def test_extension_filter_and_state_exit():
    rows=enrich(pressure_rows([0,0,0,0,0,0,0,0,70]))
    assert not rows[-1]['gates']['EUR']['long']['not_extended']
    assert not candidate(rows[-1],0)[1]
    r={'direction_state':{'EUR':0,'NZD':0}}
    assert exit_reason(r,'EUR','NZD',1,8) is None
    r['direction_state']['EUR']=-1
    assert exit_reason(r,'EUR','NZD',1,8)=='currency direction flipped'


def test_real_pipeline_trades_causal_replay_and_entry_gates():
    b=cyclic_basket();full=build_backtest(b)
    assert full['model']=='ohlc-pressure-v2'
    assert full['full']['closed_trades']>0
    cutoff=START+100*900;prefix=build_backtest(b,as_of=cutoff)
    assert prefix['full']['equity_curve']==[p for p in full['full']['equity_curve'] if datetime.fromisoformat(p['timestamp']).timestamp()<=cutoff]
    altered=deepcopy(b)
    for candles in altered.values():
        for t,v in list(candles.items()):
            if t>cutoff:candles[t]=[x*2 for x in v]
    assert build_backtest(altered,as_of=cutoff)==prefix
    s1=build_study(b,as_of=cutoff);s2=build_study(altered,as_of=cutoff)
    assert s1['rows']==s2['rows'] and s1['events']==s2['events']
    by_time={r['t']:r for r in observations(b,4)}
    for trade in full['full']['trades']:
        t=int(datetime.fromisoformat(trade['signal_time']).timestamp());pair=(trade['strong'],trade['weak'])
        assert candidate(by_time[t],10)==(pair,True)
        assert candidate(by_time[t+900],10)==(pair,True)


def test_monitor_study_and_persisted_history_agree(tmp_path):
    b=cyclic_basket();study=build_study(b);monitor=calculate_history(b,lookback=4)
    assert monitor['points'][-1]['values']==study['current']['values']
    assert monitor['points'][-1]['oscillator']==study['current']['oscillator']
    service=MarketDataService(tmp_path/'history.db',key_loader=lambda:None)
    with service.db() as db:
        for s,candles in b.items():
            db.executemany('INSERT INTO candles VALUES (?,?,?,?,?,?)',[(s,t,*v) for t,v in candles.items()])
    assert service.history('basket',4)['points']==monitor['points']
