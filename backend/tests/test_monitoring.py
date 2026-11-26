from unittest.mock import patch
import json
import pytest
from backend.app.services import monitoring
from backend.app.services.market_data import MarketDataService,DataError
from test_signals_v2 import cyclic_basket
from test_study import START


def source(tmp_path):
    service=MarketDataService(tmp_path/'market.db',key_loader=lambda:None)
    with service.db() as db:
        for s,candles in cyclic_basket().items():
            db.executemany('INSERT INTO candles VALUES (?,?,?,?,?,?)',[(s,t,*v) for t,v in candles.items()])
    return service


def test_protocol_idempotent_and_model_change_blocks(tmp_path):
    original=monitoring.initialize(tmp_path,now=START)
    assert monitoring.initialize(tmp_path,now=START+1000)==original
    with patch.object(monitoring,'fingerprint',return_value='changed'):
        with pytest.raises(DataError,match='Frozen model'):monitoring.check_protocol(tmp_path)
    assert json.loads((tmp_path/'protocol.json').read_text())==original


def test_forward_only_and_first_seen_candles(tmp_path):
    service=source(tmp_path);directory=tmp_path/'trial'
    monitoring.initialize(directory,now=START+50*900)
    with patch.object(monitoring.time,'time',return_value=START+201*900):
        first=monitoring.run_once(directory,service)
        assert first['account']['closed_trades']>0
        assert all(t['signal_time']>=first['trial_start'] for t in first['account']['trades'])
        assert first['account']['initial_equity']==10000
        with service.db() as db:db.execute('UPDATE candles SET open=open*2,high=high*2,low=low*2,close=close*2')
        again=monitoring.run_once(directory,service)
        assert again['account']==first['account']
    assert list((directory/'daily').glob('*.md'))
    assert len((directory/'checks.jsonl').read_text().splitlines())==2


def test_old_data_waits_without_claiming_performance(tmp_path):
    service=source(tmp_path);directory=tmp_path/'trial'
    monitoring.initialize(directory,now=START+300*900)
    with patch.object(monitoring.time,'time',return_value=START+301*900):
        report=monitoring.run_once(directory,service)
    assert report['status']=='waiting for new data'
    assert report['forward_observations']==0
    assert report['account']['closed_trades']==0
    day=json.loads(next((directory/'daily').glob('*.json')).read_text())
    assert day['equity_change'] is None and day['ending_equity'] is None


def test_refresh_failure_still_reports(tmp_path):
    service=source(tmp_path);directory=tmp_path/'trial'
    monitoring.initialize(directory,now=START)
    with patch.object(service,'start',side_effect=DataError('budget exhausted')):
        report=monitoring.run_once(directory,service,refresh=True)
    assert report['collection_error']=='budget exhausted'
    assert (directory/'latest.json').exists()


def test_shared_refresh_lease_and_release(tmp_path):
    a=MarketDataService(tmp_path/'shared.db',key_loader=lambda:'fake')
    b=MarketDataService(tmp_path/'shared.db',key_loader=lambda:'fake')
    with patch('threading.Thread'):
        assert a.start()
        assert b.status()['running']
        with b.db() as db:b.put(db,'next_refresh_at',0)
        with pytest.raises(DataError,match='Another process'):b.start()
    with patch('httpx.Client',side_effect=ValueError('redacted')):a.refresh()
    assert b.metadata('refresh_lease') is None
    assert not b.status()['running']
