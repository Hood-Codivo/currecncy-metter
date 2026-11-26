from copy import deepcopy
from datetime import datetime, timezone
import pytest
from backend.app.services.backtest import build_backtest, simulate, usd_rate
from backend.app.services.study import observations
from backend.app.services.market_data import DataError
from test_study import fixture, START, directional_rows


def test_execution_sizing_costs_conversion():
    b=fixture()
    result=simulate(directional_rows(b),b,10000,25,2,.5,0,2,0,4)
    trade=result['trades'][0]
    entry=int(datetime.fromisoformat(trade['entry_time']).timestamp())
    exit_=int(datetime.fromisoformat(trade['exit_time']).timestamp())
    assert entry==START+3*900
    assert exit_==entry+4*900
    assert trade['entry_price']==b[trade['symbol']][entry+900][0]
    assert trade['exit_price']==b[trade['symbol']][exit_+900][0]
    assert trade['notional_usd']==2500
    gross=trade['units']*(trade['exit_price']-trade['entry_price'])*usd_rate('NZD',b,exit_+900,0)
    assert trade['gross_pnl']==pytest.approx(gross)
    assert trade['costs']>0
    assert result['final_equity']==pytest.approx(10000+gross-trade['costs'])


def test_short_direction():
    b=fixture()
    for candles in b.values():
        for t,(o,h,l,c) in list(candles.items()): candles[t]=[1/o,1/l,1/h,1/c]
    result=simulate(directional_rows(b,'NZD','EUR'),b,10000,25,2,.5,0,2,0,3)
    assert result['trades'][0]['direction']=='short'
    assert result['trades'][0]['gross_pnl']>0


def test_future_prices_cannot_change_prior_equity():
    b=fixture(); cutoff=START+14*900
    original=build_backtest(b,as_of=cutoff)
    changed=deepcopy(b)
    for candles in changed.values():
        for t in candles:
            if t>cutoff: candles[t]=[v*2 for v in candles[t]]
    assert build_backtest(changed,as_of=cutoff)==original
    full=build_backtest(b)
    assert original['full']['equity_curve']==[p for p in full['full']['equity_curve'] if datetime.fromisoformat(p['timestamp']).timestamp()<=cutoff]


def test_gap_halts_exposure():
    b=fixture()
    for candles in b.values(): del candles[START+8*900]
    result=simulate(directional_rows(b),b,10000,25,2,.5,0,2,0,32)
    assert result['halted']
    assert result['open_position']
    assert result['closed_trades']==0
    assert result['end']==datetime.fromtimestamp(START+7*900,timezone.utc).isoformat()


def test_holdout_starts_flat():
    result=build_backtest(fixture(),lookback=1,maximum_hold=32)
    evaluation=result['evaluation']
    assert evaluation['initial_equity']==10000
    for trade in evaluation['trades']: assert trade['signal_time']>=result['evaluation_start']
    assert evaluation['equity_curve'][0]['equity']==10000


def test_costs_drawdown_and_open_equity():
    b=fixture()
    rows=directional_rows(b)
    low=simulate(rows,b,10000,25,0,0,0,2,0,8)
    high=simulate(rows,b,10000,25,100,10,0,2,0,8)
    assert high['final_equity']<low['final_equity']
    assert high['max_drawdown_pct']>0
    short=simulate(rows[:11],b,10000,25,2,.5,0,2,0,32)
    assert short['open_position'] and short['closed_trades']==0
    assert short['final_equity']!=10000


def test_cancel_and_next_open_exit():
    b=fixture(); rows=directional_rows(b)
    rows[2]['candidate_strong']='GBP'
    result=simulate(rows,b,10000,25,2,.5,0,2,0,4)
    assert all(t['signal_time']!=rows[1]['timestamp'] for t in result['trades'])
    b=fixture(); rows=directional_rows(b)
    rows[4]['direction_state']['EUR']=-1
    b['EUR/NZD'][START+6*900][0]*=.9
    result=simulate(rows,b,10000,25,0,0,0,2,0,32)
    assert result['trades'][0]['exit_price']==b['EUR/NZD'][START+6*900][0]
    assert result['trades'][0]['net_pnl']<0


def test_invalid_settings():
    for settings in ({'initial_equity':0},{'allocation_pct':101},{'spread_bps':float('nan')},{'evaluation_pct':0}):
        with pytest.raises(DataError): build_backtest(fixture(),**settings)
    with pytest.raises(DataError): build_backtest(fixture(5))


def test_api_contract(monkeypatch,tmp_path):
    from fastapi.testclient import TestClient
    from backend.app.main import app
    from backend.app import api
    from backend.app.services.market_data import MarketDataService
    service=MarketDataService(tmp_path/'history.db',key_loader=lambda:None)
    with service.db() as db:
        for s,candles in fixture().items():
            db.executemany('INSERT INTO candles VALUES (?,?,?,?,?,?)',[(s,t,*v) for t,v in candles.items()])
    monkeypatch.setattr(api,'market',service)
    client=TestClient(app)
    response=client.get('/api/backtest?as_of='+str(START+47*900))
    assert response.status_code==200
    assert response.json()['account_currency']=='USD'
    assert client.get('/api/backtest?allocation_pct=101').status_code==422
    assert client.get('/api/backtest?spread_bps=nan').status_code==422


def test_rotating_signals_never_overlap():
    b=fixture(80)
    rows=directional_rows(b)
    for i,row in enumerate(rows):
        if (i//4)%2:
            row['candidate_strong'],row['candidate_weak']='NZD','EUR'
            row['direction_state']['EUR'],row['direction_state']['NZD']=-1,1
    result=simulate(rows,b,10000,25,2,.5,0,1,0,8)
    assert len(result['trades'])>3
    for left,right in zip(result['trades'],result['trades'][1:]):
        assert left['exit_time']<=right['entry_time']
    if not result['open_position']:
        assert result['final_equity']==pytest.approx(10000+result['realized_net_pnl'])


def test_csv_validation(tmp_path):
    import importlib.util
    from pathlib import Path
    spec=importlib.util.spec_from_file_location('cli',Path(__file__).parents[2]/'scripts/backtest.py')
    cli=importlib.util.module_from_spec(spec); spec.loader.exec_module(cli)
    # Historical fixture avoids depending on wall clock for future validation.
    basket=fixture(12)
    for symbol,candles in basket.items():
        path=tmp_path/(symbol.replace('/','')+'.csv')
        lines=['timestamp,open,high,low,close']
        for t,v in candles.items():
            lines.append(datetime.fromtimestamp(t-7*86400,timezone.utc).isoformat()+','+','.join(map(str,v)))
        path.write_text('\n'.join(lines))
    loaded=cli.read_csv_history(tmp_path)
    assert len(loaded)==28
    path=tmp_path/'AUDCAD.csv'
    path.write_text('timestamp,open,high,low,close\n2026-11-09T08:00:00+00:00,1,0.5,2,1\n')
    with pytest.raises(DataError): cli.read_csv_history(tmp_path)


def test_history_fetch_size_validation(tmp_path):
    from backend.app.services.market_data import MarketDataService
    service=MarketDataService(tmp_path/'test.db',key_loader=lambda:None)
    with pytest.raises(DataError,match='History size'): service.start(outputsize=5001)


def test_weekend_exit_is_scheduled_before_shutdown():
    from zoneinfo import ZoneInfo
    start=int(datetime(2026,11,13,15,0,tzinfo=ZoneInfo('America/New_York')).timestamp())
    b={s:{start+(t-START):v for t,v in candles.items()} for s,candles in fixture(9).items()}
    rows=directional_rows(b)
    result=simulate(rows,b,10000,25,2,.5,0,2,0,32)
    assert result['trades'][0]['exit_reason']=='weekly market close'
    exit_=datetime.fromisoformat(result['trades'][0]['exit_time']).astimezone(ZoneInfo('America/New_York'))
    assert (exit_.hour,exit_.minute)==(16,45)
    assert not result['open_position']
