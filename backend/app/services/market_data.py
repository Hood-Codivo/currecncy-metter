"""Twelve Data adapter and atomic SQLite-backed basket cache.

Single-worker local service. Browser polling never calls the upstream provider.
"""
import json
import math
import sqlite3
import threading
import time
import uuid
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
import httpx
from ..config import api_key, DATA_DIR
from ..constants import CURRENCIES
from .strength import MODEL_SPEC, UNIT

SYMBOLS = ('AUD/CAD AUD/CHF AUD/JPY AUD/NZD AUD/USD CAD/CHF CAD/JPY '
           'CHF/JPY EUR/AUD EUR/CAD EUR/CHF EUR/GBP EUR/JPY EUR/NZD EUR/USD '
           'GBP/AUD GBP/CAD GBP/CHF GBP/JPY GBP/NZD GBP/USD NZD/CAD '
           'NZD/CHF NZD/JPY NZD/USD USD/CAD USD/CHF USD/JPY').split()
INTERVAL = 900
REQUEST_SPACING = 15.5  # <4 credits/minute; remaining allowance shared with bot
COOLDOWN = 900
DAILY_BUDGET = 280  # local cap; provider/bot usage may exhaust account earlier

class DataError(Exception):
    """Safe, user-facing error. Never include provider URLs or raw response bodies."""


def parse_candles(payload, symbol, now):
    if not isinstance(payload, dict) or payload.get('status') == 'error':
        code = payload.get('code') if isinstance(payload, dict) else None
        if code == 429:
            raise DataError('Twelve Data rate or daily limit reached. Wait before retrying; this key is shared with the bot.')
        if code in (401, 403):
            raise DataError('Twelve Data rejected credentials or plan access.')
        raise DataError(f'Twelve Data could not supply {symbol}.')
    meta = payload.get('meta', {})
    if meta.get('symbol') != symbol or meta.get('interval') != '15min':
        raise DataError(f'Unexpected symbol or interval for {symbol}.')
    candles = {}
    try:
        for row in payload.get('values', []):
            opened = datetime.fromisoformat(row['datetime'])
            if opened.tzinfo is None:
                opened = opened.replace(tzinfo=timezone.utc)
            opened = int(opened.timestamp())
            closed = opened + INTERVAL
            if opened % INTERVAL:
                raise ValueError('unaligned candle')
            if closed > now - 5:  # exclude forming candle, allow brief finalization delay
                continue
            values = [float(row[k]) for k in ('open', 'high', 'low', 'close')]
            if not all(math.isfinite(v) and v > 0 for v in values):
                raise ValueError('invalid price')
            o,h,l,c = values
            if l > min(o,c) or h < max(o,c) or l > h or closed in candles:
                raise ValueError('invalid OHLC or duplicate timestamp')
            candles[closed] = values
    except (KeyError, TypeError, ValueError, OverflowError):
        raise DataError(f'Invalid candle data for {symbol}.') from None
    if len(candles) < 2:
        raise DataError(f'Not enough completed M15 candles for {symbol}.')
    return candles


def calculate_history(basket, baseline='basket', lookback=4):
    from .study import observations
    if baseline not in ['basket', *CURRENCIES] or lookback not in (1,4,16):
        raise DataError('Unsupported baseline or smoothing window.')
    rows=observations(basket,lookback)
    if not rows:
        raise DataError('Not enough synchronized completed candles for the OHLC model.')
    points=[]
    for row in rows[-32:]:
        offset=0 if baseline=='basket' else row['values'][baseline]
        points.append({'timestamp':row['timestamp'],
                       'values':{c:v-offset for c,v in row['values'].items()},
                       'oscillator':row['oscillator'],'direction_state':row['direction_state'],
                       'model_ready':row['model_ready']})
    common=set.intersection(*(set(v) for v in basket.values()))
    union=set.union(*(set(v) for v in basket.values()))
    return {'points':points,'model':MODEL_SPEC['id'],'model_spec':MODEL_SPEC,
            'lookback_bars':lookback,'latest_close':rows[-1]['t'],
            'excluded_unaligned_timestamps':len(union-common),
            'gaps_in_window':sum(b['t']-a['t']!=INTERVAL for a,b in zip(rows[-32:],rows[-32:][1:]))}


class MarketDataService:
    def __init__(self, path=None, key_loader=api_key):
        self.path = Path(path) if path else DATA_DIR / 'market.sqlite3'
        self.key_loader = key_loader
        self.lock = threading.Lock()
        self.stop_event = threading.Event()
        self.thread = None
        self.progress = 0
        self.error = None
        self.running = False
        self.refresh_token = None

    @contextmanager
    def db(self):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        connection = sqlite3.connect(self.path, timeout=10)
        connection.execute('CREATE TABLE IF NOT EXISTS metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL)')
        connection.execute('CREATE TABLE IF NOT EXISTS candles (symbol TEXT, closed INTEGER, open REAL, high REAL, low REAL, close REAL, PRIMARY KEY(symbol,closed))')
        connection.execute('CREATE TABLE IF NOT EXISTS usage (day TEXT PRIMARY KEY, requests INTEGER NOT NULL)')
        try:
            with connection:
                yield connection
        finally:
            connection.close()

    def metadata(self, key, default=None):
        with self.db() as db:
            row=db.execute('SELECT value FROM metadata WHERE key=?',(key,)).fetchone()
        return json.loads(row[0]) if row else default

    @staticmethod
    def put(db,key,value):
        db.execute('INSERT OR REPLACE INTO metadata VALUES (?,?)',(key,json.dumps(value)))

    def requests_today(self):
        day=datetime.now(timezone.utc).date().isoformat()
        with self.db() as db:
            row=db.execute('SELECT requests FROM usage WHERE day=?',(day,)).fetchone()
        return row[0] if row else 0

    def status(self):
        return {'configured':bool(self.key_loader()),'provider':'twelvedata','running':self.running or self.metadata('refresh_lease',{}).get('expires',0)>time.time(),
                'completed_pairs':self.progress,'total_pairs':28,'error':self.error,
                'last_success':self.metadata('last_success'),'next_refresh_at':self.metadata('next_refresh_at',0),
                'requests_today':self.requests_today(),'daily_request_budget':DAILY_BUDGET,
                'request_spacing_seconds':REQUEST_SPACING,'has_snapshot':self.metadata('snapshot') is not None}

    def start(self, outputsize=96):
        if not isinstance(outputsize, int) or not 96 <= outputsize <= 5000:
            raise DataError("History size must be between 96 and 5000 candles per pair.")
        with self.lock:
            if self.running:
                return False
            if not self.key_loader():
                raise DataError('TWELVE_DATA_API_KEY is not configured on the backend.')
            now=time.time()
            token=uuid.uuid4().hex
            # Serialize refresh reservations across dashboard and scheduled processes.
            with self.db() as db:
                db.execute('BEGIN IMMEDIATE')
                def read(key,default):
                    value=db.execute('SELECT value FROM metadata WHERE key=?',(key,)).fetchone()
                    return json.loads(value[0]) if value else default
                lease=read('refresh_lease',{})
                if lease.get('expires',0)>now:
                    raise DataError('Another process is collecting the basket. Cached prices remain available.')
                if now<read('next_refresh_at',0):
                    raise DataError('Refresh cooldown is active. Existing cached prices remain available.')
                day=datetime.now(timezone.utc).date().isoformat()
                usage=db.execute('SELECT requests FROM usage WHERE day=?',(day,)).fetchone()
                if (usage[0] if usage else 0)+28>DAILY_BUDGET:
                    raise DataError('Currency meter daily request budget reached. Resets at midnight UTC.')
                self.put(db,'next_refresh_at',now+COOLDOWN)
                self.put(db,'refresh_lease',{'token':token,'expires':now+1800})
            self.refresh_token=token
            self.running=True
            self.progress=0
            self.error=None
            self.stop_event.clear()
            self.thread=threading.Thread(target=self.refresh,args=(outputsize,),daemon=True)
            self.thread.start()
            return True

    def refresh(self, outputsize=96):
        basket={}
        try:
            # Header authentication avoids credentials appearing in URLs/access logs.
            with httpx.Client(timeout=20,headers={'Authorization':'apikey '+self.key_loader()}) as client:
                for index,symbol in enumerate(SYMBOLS):
                    if index and self.stop_event.wait(REQUEST_SPACING):
                        raise DataError('Refresh interrupted; last complete snapshot retained.')
                    with self.db() as db:
                        day=datetime.now(timezone.utc).date().isoformat()
                        db.execute('INSERT INTO usage VALUES (?,1) ON CONFLICT(day) DO UPDATE SET requests=requests+1',(day,))
                    response=client.get('https://api.twelvedata.com/time_series',params={'symbol':symbol,'interval':'15min','outputsize':outputsize,'timezone':'UTC','order':'ASC'})
                    if response.status_code == 429:
                        raise DataError('Twelve Data rate limit reached; bot shares this key. Cached snapshot retained.')
                    if response.status_code != 200:
                        raise DataError(f'Twelve Data request failed (HTTP {response.status_code}).')
                    basket[symbol]=parse_candles(response.json(),symbol,time.time())
                    self.progress=index+1
            calculate_history(basket)  # validate complete aligned basket before publishing
            with self.db() as db:
                for symbol,rows in basket.items():
                    db.executemany('INSERT OR REPLACE INTO candles VALUES (?,?,?,?,?,?)',[(symbol,t,*values) for t,values in rows.items()])
                self.put(db,'snapshot',basket)
                self.put(db,'last_success',time.time())
        except DataError as error:
            self.error=str(error)
        except (httpx.HTTPError,ValueError,TypeError):
            self.error='Provider connection or response failed. Last complete snapshot retained.'
        except Exception:
            self.error='Refresh failed. Last complete snapshot retained; inspect local service configuration.'
        finally:
            if self.refresh_token:
                with self.db() as db:
                    db.execute('BEGIN IMMEDIATE')
                    row=db.execute("SELECT value FROM metadata WHERE key='refresh_lease'").fetchone()
                    if row and json.loads(row[0]).get('token')==self.refresh_token:
                        db.execute("DELETE FROM metadata WHERE key='refresh_lease'")
                self.refresh_token=None
            self.running=False

    def history(self,baseline,lookback=4):
        basket={s:{} for s in SYMBOLS}
        with self.db() as db:
            for symbol,t,o,h,l,c in db.execute('SELECT symbol,closed,open,high,low,close FROM candles WHERE closed <= ? ORDER BY closed',(int(time.time()),)):
                if symbol in basket: basket[symbol][t]=[o,h,l,c]
        if any(not v for v in basket.values()):
            raise DataError('No complete live basket cached yet. Use Fetch live prices.')
        result=calculate_history(basket,baseline,lookback)
        age=max(0,time.time()-result.pop('latest_close'))
        return {**result,'mode':'live','provider':'twelvedata','timeframe':'M15','baseline':baseline,'coverage':28,
                'unit':UNIT,'stale':age>1800,'age_seconds':round(age),
                'last_success':self.metadata('last_success')}

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=25)

market = MarketDataService()
