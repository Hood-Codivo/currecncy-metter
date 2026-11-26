from itertools import combinations
from math import exp
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.strength import strength, pair_features, MODEL_ID
from backend.app.schemas import PairOHLC
from backend.app.constants import CURRENCIES
client = TestClient(app)


def fixture():
    levels=[.4,.3,.2,.1,-.1,-.2,-.3,-.4]
    return levels,[PairOHLC(base=CURRENCIES[a],quote=CURRENCIES[b],reference=1,
                            open=1,high=exp(.02),low=exp(-.02),close=exp((levels[a]-levels[b])/100))
                   for a,b in combinations(range(8),2)]


def test_known_ohlc_pressure_and_conservation():
    levels,pairs=fixture()
    assert list(strength(pairs).values())==pytest.approx([25*v for v in levels])
    assert sum(strength(pairs).values())==pytest.approx(0,abs=1e-10)


def test_reverse_pairs_scale_invariance_and_baseline():
    _,pairs=fixture()
    inverse=[PairOHLC(base=p.quote,quote=p.base,reference=1/p.reference,open=1/p.open,
                      high=1/p.low,low=1/p.high,close=1/p.close) for p in pairs]
    assert strength(inverse)==pytest.approx(strength(pairs))
    scaled=[PairOHLC(**{**p.model_dump(),**{k:getattr(p,k)*150 for k in ('reference','open','high','low','close')}}) for p in pairs]
    assert strength(scaled)==pytest.approx(strength(pairs))
    result=strength(pairs,'GBP')
    assert result['GBP']==0
    assert result['EUR']-result['JPY']==pytest.approx(7.5)


def test_wicks_matter_flat_and_gap_only_bars():
    p=PairOHLC(base='EUR',quote='USD',reference=1,open=1,high=exp(.02),low=exp(-.02),close=exp(.005))
    changed=p.model_copy(update={'high':exp(.04)})
    assert pair_features(changed)['score']!=pytest.approx(pair_features(p)['score'])
    flat=PairOHLC(base='EUR',quote='USD',reference=1,open=1,high=1,low=1,close=1)
    assert pair_features(flat)['score']==0
    gap=flat.model_copy(update={'reference':.9})
    assert pair_features(gap)['score']==pytest.approx(40)


def test_reject_invalid_baskets():
    _,pairs=fixture()
    for bad in [pairs[:-1],pairs[:-1]+[pairs[0]]]:
        with pytest.raises(ValueError):strength(bad)
    with pytest.raises(ValueError):PairOHLC(base='EUR',quote='USD',reference=1,open=1,high=.9,low=.8,close=1)


def test_endpoints_and_old_contract_rejected():
    assert client.get('/api/health').json()['status']=='ok'
    result=client.get('/api/strength?baseline=USD').json()
    assert result['model']==MODEL_ID
    assert len(result['points'])==32
    assert all(p['values']['USD']==0 for p in result['points'])
    assert client.get('/api/strength?baseline=INVALID').status_code==422
    assert client.get('/api/strength?step=-1').status_code==422
    assert client.get('/api/market/strength?reference=previous_candle').status_code==422
    _,pairs=fixture();payload={'pairs':[p.model_dump() for p in pairs]}
    assert client.post('/api/calculate',json=payload).json()['model']==MODEL_ID
    del payload['pairs'][0]['open']
    assert client.post('/api/calculate',json=payload).status_code==422
