from datetime import datetime, timezone, timedelta
from itertools import combinations
from math import exp, sin
from fastapi import APIRouter, HTTPException, Query
from .constants import CURRENCIES
from .schemas import PairOHLC, Calculation
from .services.strength import strength, MODEL_SPEC, UNIT, MINIMUM_GAP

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
    return {'strength':result,'unit':UNIT,'model':MODEL_SPEC['id'],'model_spec':MODEL_SPEC,'coverage':28}

@router.get('/api/strength')
def history(baseline: str = 'basket', step: int = Query(0, ge=0, le=10000)):
    if baseline not in ['basket', *CURRENCIES]:
        raise HTTPException(422, 'Unknown baseline')
    from .services.market_data import SYMBOLS, calculate_history
    # Reproducible OHLC fixture, explicitly synthetic, never a live-data fallback.
    start = datetime(2026,11,2,8,tzinfo=timezone.utc)
    basket={s:{} for s in SYMBOLS}
    for index in range(step,step+320):
        prior=[.002*sin((index-1)*.15+k) for k in range(8)]
        current=[.002*sin(index*.15+k) for k in range(8)]
        levels=dict(zip(CURRENCIES,current)); before=dict(zip(CURRENCIES,prior))
        for symbol in SYMBOLS:
            a,b=symbol.split('/')
            o=exp(before[a]-before[b]); c=exp(levels[a]-levels[b])
            basket[symbol][int((start+timedelta(minutes=15*index)).timestamp())]=[o,max(o,c)*1.0001,min(o,c)/1.0001,c]
    try:
        result=calculate_history(basket,baseline,4)
    except DataError as error:
        raise HTTPException(503,str(error)) from None
    return {**result,'mode':'demo','timeframe':'M15','baseline':baseline,'coverage':28,'unit':UNIT}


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
def market_strength(baseline: str = 'basket', lookback: int = Query(4, ge=1, le=16), reference: str | None = None):
    if reference is not None:
        raise HTTPException(422, 'The OHLC model replaces return-reference modes; use lookback=1,4,16.')
    if baseline not in ['basket', *CURRENCIES] or lookback not in (1,4,16):
        raise HTTPException(422, 'Unsupported baseline or smoothing window')
    try:
        return market.history(baseline,lookback)
    except DataError as error:
        raise HTTPException(503,str(error)) from None

@router.get('/api/study')
def study(lookback: int = Query(4, ge=1, le=16), confirmation: int = Query(2, ge=1, le=8),
          minimum_gap: float = Query(MINIMUM_GAP, ge=0, le=175, allow_inf_nan=False),
          maximum_hold: int = Query(8, ge=1, le=32),
          cost_bps: float = Query(0, ge=0, le=100, allow_inf_nan=False),
          as_of: int | None = Query(None, ge=0)):
    from .services.study import build_study
    from .services.market_data import SYMBOLS
    # Read retained history, not just the latest 32 chart points. No provider call.
    with market.db() as db:
        rows=db.execute('SELECT symbol,closed,open,high,low,close FROM candles '
                        'WHERE closed <= ? ORDER BY closed',(int(datetime.now(timezone.utc).timestamp()),)).fetchall()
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

@router.get('/api/backtest')
def backtest(lookback: int = Query(4, ge=1, le=16),
             confirmation: int = Query(2, ge=1, le=8),
             minimum_gap: float = Query(MINIMUM_GAP, ge=0, le=175, allow_inf_nan=False),
             maximum_hold: int = Query(8, ge=1, le=32),
             initial_equity: float = Query(10000, gt=0, le=1e9, allow_inf_nan=False),
             allocation_pct: float = Query(25, gt=0, le=100, allow_inf_nan=False),
             spread_bps: float = Query(2, ge=0, le=100, allow_inf_nan=False),
             slippage_bps: float = Query(.5, ge=0, le=100, allow_inf_nan=False),
             commission_bps: float = Query(0, ge=0, le=100, allow_inf_nan=False),
             evaluation_pct: int = Query(30, ge=10, le=50),
             as_of: int | None = Query(None, ge=0)):
    from .services.backtest import build_backtest
    from .services.market_data import SYMBOLS
    with market.db() as db:
        stored = db.execute('SELECT symbol,closed,open,high,low,close FROM candles '
                            'WHERE closed <= ? ORDER BY closed',
                            (as_of if as_of is not None else int(datetime.now(timezone.utc).timestamp()),)).fetchall()
    basket = {s: {} for s in SYMBOLS}
    for symbol, t, o, h, l, c in stored:
        if symbol in basket:
            basket[symbol][t] = [o, h, l, c]
    try:
        return build_backtest(basket, lookback, confirmation, minimum_gap, maximum_hold,
                              initial_equity, allocation_pct, spread_bps, slippage_bps,
                              commission_bps, evaluation_pct, as_of)
    except DataError as error:
        raise HTTPException(503, str(error)) from None
