from itertools import combinations
from math import exp
import pytest
from fastapi.testclient import TestClient
from backend.app.main import app
from backend.app.services.strength import strength
from backend.app.schemas import PairReturn
from backend.app.constants import CURRENCIES
client = TestClient(app)
def fixture():
    levels=[.4,.3,.2,.1,-.1,-.2,-.3,-.4]
    return levels,[PairReturn(base=CURRENCIES[a],quote=CURRENCIES[b],reference=1,close=exp((levels[a]-levels[b])/100)) for a,b in combinations(range(8),2)]
def test_recover_known_strengths():
    levels,pairs=fixture()
    assert list(strength(pairs).values()) == pytest.approx(levels)
def test_reverse_pairs_and_baseline():
    _,pairs=fixture()
    reversed_pairs=[PairReturn(base=p.quote,quote=p.base,reference=1/p.reference,close=1/p.close) for p in pairs]
    assert strength(reversed_pairs)==pytest.approx(strength(pairs))
    result=strength(pairs,'GBP')
    assert result['GBP']==0
    assert result['EUR']-result['JPY']==pytest.approx(.3)
def test_reject_invalid_baskets():
    _,pairs=fixture()
    for bad in [pairs[:-1],pairs[:-1]+[pairs[0]]]:
        with pytest.raises(ValueError):strength(bad)
def test_endpoints():
    assert client.get('/api/health').json()['status'] == 'ok'
    result=client.get('/api/strength?baseline=USD').json()
    assert len(result['points'])==32
    assert all(p['values']['USD']==0 for p in result['points'])
    assert client.get('/api/strength?baseline=INVALID').status_code==422
    assert client.get('/api/strength?step=-1').status_code==422
    _,pairs=fixture()
    payload={'pairs':[p.model_dump() for p in pairs]}
    assert client.post('/api/calculate',json=payload).status_code==200
    payload['pairs'][0]['close']=0
    assert client.post('/api/calculate',json=payload).status_code==422
