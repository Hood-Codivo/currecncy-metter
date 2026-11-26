from datetime import datetime, timezone
from math import exp
from unittest.mock import patch
import pytest
from backend.app.services.market_data import MarketDataService, SYMBOLS, parse_candles, calculate_history, DataError
from backend.app.constants import CURRENCIES

NOW = datetime(2026,11,16,12,0,10,tzinfo=timezone.utc).timestamp()

def payload(symbol='EUR/USD'):
    return {'meta':{'symbol':symbol,'interval':'15min'},'values':[
        {'datetime':f'2026-11-16 {hour}', 'open':'1.10','high':'1.12','low':'1.09','close':'1.11'}
        for hour in ['10:15:00','10:30:00','10:45:00','11:00:00','11:15:00','11:30:00','11:45:00','12:00:00']]}

def basket():
    anchor=int(NOW)//900*900-900*40
    result={s:{} for s in SYMBOLS}
    for n in range(36):
        values={c:(i-3.5)*.001*n for i,c in enumerate(CURRENCIES)}
        for s in SYMBOLS:
            price=exp(values[s[:3]]-values[s[4:]])
            result[s][anchor+n*900]=[price,price,price,price]
    return result

def test_only_completed_utc_candles():
    rows=parse_candles(payload(),'EUR/USD',NOW)
    assert len(rows)==7
    assert max(rows)==NOW-10
    with pytest.raises(DataError):parse_candles(payload(),'USD/JPY',NOW)
    p=payload();p['values'][0]['close']='NaN'
    with pytest.raises(DataError):parse_candles(p,'EUR/USD',NOW)

def test_ohlc_smoothing_and_baseline():
    result=calculate_history(basket(),lookback=4)
    assert len(result['points'])==32
    assert result['model']=='ohlc-pressure-v2'
    result=calculate_history(basket(),baseline='USD',lookback=4)
    assert all(p['values']['USD']==0 for p in result['points'])


def test_missing_pair_and_timestamp_alignment():
    b=basket();del b[SYMBOLS[0]]
    with pytest.raises(DataError):calculate_history(b)
    b=basket();missing=sorted(b[SYMBOLS[0]])[-5];del b[SYMBOLS[0]][missing]
    result=calculate_history(b)
    assert result['excluded_unaligned_timestamps']==1
    assert result['gaps_in_window']==0  # missing window leaves no post-gap point yet
    assert all(datetime.fromisoformat(p['timestamp']).timestamp()!=missing for p in result['points'])
    # Never calculate a 30-minute gap return and call it one M15 return.
    assert all(p['values']['EUR']<0 for p in result['points'])

def test_cache_restart_and_status_no_upstream(tmp_path):
    path=tmp_path/'cache.sqlite3'
    first=MarketDataService(path,key_loader=lambda:'fake')
    with first.db() as db:
        first.put(db,'snapshot',basket());first.put(db,'last_success',NOW)
    second=MarketDataService(path,key_loader=lambda:'fake')
    with patch('httpx.Client',side_effect=AssertionError('unexpected upstream request')):
        assert len(calculate_history(basket())['points'])==32
        assert second.status()['has_snapshot']
        assert 'fake' not in str(second.status())

def test_failure_preserves_last_snapshot_and_redacts(tmp_path):
    service=MarketDataService(tmp_path/'cache.sqlite3',key_loader=lambda:'private-key')
    b=basket()
    with service.db() as db:service.put(db,'snapshot',b)
    with patch('httpx.Client',side_effect=ValueError('private-key')):
        service.refresh()
    assert 'private-key' not in service.error
    assert len(service.metadata('snapshot'))==28

def test_cooldown_and_missing_key(tmp_path):
    s=MarketDataService(tmp_path/'cache.sqlite3',key_loader=lambda:None)
    with pytest.raises(DataError):s.start()
    s.key_loader=lambda:'fake'
    with s.db() as db:s.put(db,'next_refresh_at',9999999999)
    with pytest.raises(DataError):s.start()

@pytest.mark.parametrize("outputsize", [96, 5000])
def test_successful_refresh_is_atomic_and_persists_ohlc(tmp_path, outputsize):
    service=MarketDataService(tmp_path/'market.sqlite3',key_loader=lambda:'private-key')
    class Response:
        status_code=200
        def __init__(self,symbol):self.symbol=symbol
        def json(self):return payload(self.symbol)
    class Provider:
        calls=[]
        def __init__(self,**kwargs):
            assert kwargs['headers']['Authorization']=='apikey private-key'
        def __enter__(self):return self
        def __exit__(self,*args):pass
        def get(self,url,params):
            assert 'apikey' not in params and 'private-key' not in url
            assert params['outputsize']==outputsize
            self.calls.append(params['symbol'])
            return Response(params['symbol'])
    with patch('httpx.Client',Provider), patch.object(service.stop_event,'wait',return_value=False), patch('backend.app.services.market_data.time.time',return_value=NOW):
        service.refresh(outputsize=outputsize)
    assert service.error is None
    assert service.progress==28
    assert len(Provider.calls)==28
    assert service.requests_today()==28
    with service.db() as db:
        assert db.execute('SELECT COUNT(*) FROM candles').fetchone()[0]==196
    assert service.history('USD',4)['points'][-1]['values']['USD']==0

def test_rate_limit_and_daily_budget(tmp_path):
    service=MarketDataService(tmp_path/'market.sqlite3',key_loader=lambda:'private-key')
    with pytest.raises(DataError,match='rate or daily'):
        parse_candles({'status':'error','code':429,'message':'sensitive remote text'},'EUR/USD',NOW)
    with service.db() as db:
        db.execute('INSERT INTO usage VALUES (?,?)',(datetime.now(timezone.utc).date().isoformat(),260))
    with pytest.raises(DataError,match='daily request budget'):service.start()
