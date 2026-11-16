from datetime import datetime, timezone, timedelta
from itertools import combinations
from math import exp, sin
from fastapi import APIRouter, HTTPException, Query
from .constants import CURRENCIES
from .schemas import PairReturn, Calculation
from .services.strength import strength

from .services.market_data import market, DataError

router = APIRouter()

@router.get('/api/health')
def health():
    return {'status':'ok'}

@router.post('/api/calculate')
def calculate(payload: Calculation):
    try:
        result = strength(payload.pairs, payload.baseline)
    except ValueError as error:
        raise HTTPException(422, str(error)) from error
    return {'strength':result,'unit':'log-return percentage units','coverage':28}

@router.get('/api/strength')
def history(baseline: str = 'basket', step: int = Query(0, ge=0, le=10000)):
    if baseline not in ['basket', *CURRENCIES]:
        raise HTTPException(422, 'Unknown baseline')
    # Fixed reproducible fixture, never labelled as current market prices.
    start = datetime(2026,11,6,8,tzinfo=timezone.utc)
    slopes = [.29,.17,.39,-.38,.04,-.09,-.17,-.25]
    points=[]
    for index in range(step,step+32):
        latent=[slopes[k]*sin(index/40)+.035*sin(index*.62+k) for k in range(8)]
        pairs=[PairReturn(base=CURRENCIES[a],quote=CURRENCIES[b],reference=1,close=exp((latent[a]-latent[b])/100)) for a,b in combinations(range(8),2)]
        points.append({'timestamp':(start+timedelta(minutes=15*index)).isoformat(),'values':strength(pairs,baseline)})
    return {'mode':'demo','timeframe':'M15','reference':'fixed fixture origin','baseline':baseline,'coverage':28,'unit':'log-return percentage units','points':points}


@router.get('/api/market/status')
def market_status():
    return market.status()

@router.post('/api/market/refresh', status_code=202)
def market_refresh():
    try:
        market.start()
    except DataError as error:
        raise HTTPException(409, str(error)) from None
    return market.status()

@router.get('/api/market/strength')
def market_strength(baseline: str = 'basket', reference: str = 'previous_candle'):
    if baseline not in ['basket', *CURRENCIES] or reference not in ['previous_candle','window_start']:
        raise HTTPException(422, 'Unsupported baseline or reference')
    try:
        return market.history(baseline,reference)
    except DataError as error:
        raise HTTPException(503,str(error)) from None

@router.get('/api/study')
def study(lookback: int = Query(4, ge=1, le=16), confirmation: int = Query(2, ge=1, le=8),
          minimum_gap: float = Query(.03, ge=0, le=5, allow_inf_nan=False),
          maximum_hold: int = Query(8, ge=1, le=32),
          cost_bps: float = Query(0, ge=0, le=100, allow_inf_nan=False),
          as_of: int | None = Query(None, ge=0)):
    from .services.study import build_study
    from .services.market_data import SYMBOLS
    # Read retained history, not just the latest 32 chart points. No provider call.
    with market.db() as db:
        rows=db.execute('SELECT symbol,closed,open,high,low,close FROM candles '
                        'WHERE closed IN (SELECT DISTINCT closed FROM candles ORDER BY closed DESC LIMIT 4096) '
                        'ORDER BY closed').fetchall()
    basket={s:{} for s in SYMBOLS}
    for symbol,closed,o,h,l,c in rows:
        if symbol in basket:
            basket[symbol][closed]=[o,h,l,c]
    try:
        return build_study(basket,lookback,confirmation,minimum_gap,maximum_hold,cost_bps,as_of)
    except DataError as error:
        raise HTTPException(503,str(error)) from None

@router.get('/api/access')
def access():
    return {'authorized':True}
