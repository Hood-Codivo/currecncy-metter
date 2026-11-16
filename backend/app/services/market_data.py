"""Twelve Data adapter and atomic SQLite-backed basket cache.

Single-worker local service. Browser polling never calls the upstream provider.
"""
import json
import math
import sqlite3
import threading
import time
from datetime import datetime, timezone
from contextlib import contextmanager
from pathlib import Path
import httpx
from ..config import api_key, DATA_DIR
from ..schemas import PairReturn
from .strength import strength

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


def calculate_history(basket, baseline='basket', reference='previous_candle'):
    if reference not in ('previous_candle', 'window_start'):
        raise DataError('Unsupported reference mode.')
    if set(basket) != set(SYMBOLS):
        raise DataError('Complete 28-pair coverage is required.')
    common = sorted(set.intersection(*(set(v) for v in basket.values())))
    if len(common) < 2:
        raise DataError('Not enough synchronized completed candles across all 28 pairs.')
    common = common[-33:]
    points = []
    for i, timestamp in enumerate(common[1:], 1):
        previous = common[i-1] if reference == 'previous_candle' else common[0]
        # Never label a weekend/data gap return as a single M15 return.
        if reference == 'previous_candle' and timestamp-previous != INTERVAL:
            continue
        pairs = [PairReturn(base=s[:3], quote=s[4:], reference=basket[s][previous][3], close=basket[s][timestamp][3]) for s in SYMBOLS]
        points.append({'timestamp':datetime.fromtimestamp(timestamp, timezone.utc).isoformat(), 'values':strength(pairs,baseline)})
    if not points:
        raise DataError('No consecutive completed M15 candles are available.')
    union = set.union(*(set(v) for v in basket.values()))
    return {'points':points, 'reference':reference, 'reference_timestamp':datetime.fromtimestamp(common[0],timezone.utc).isoformat() if reference=='window_start' else None,
            'latest_close':datetime.fromisoformat(points[-1]['timestamp']).timestamp(),
            'excluded_unaligned_timestamps':len(union-set.intersection(*(set(v) for v in basket.values()))),
            'gaps_in_window':sum(b-a != INTERVAL for a,b in zip(common,common[1:]))}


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
        return {'configured':bool(self.key_loader()),'provider':'twelvedata','running':self.running,
                'completed_pairs':self.progress,'total_pairs':28,'error':self.error,
                'last_success':self.metadata('last_success'),'next_refresh_at':self.metadata('next_refresh_at',0),
                'requests_today':self.requests_today(),'daily_request_budget':DAILY_BUDGET,
                'request_spacing_seconds':REQUEST_SPACING,'has_snapshot':self.metadata('snapshot') is not None}

    def start(self):
        with self.lock:
            if self.running:
                return False
            if not self.key_loader():
                raise DataError('TWELVE_DATA_API_KEY is not configured on the backend.')
            if time.time() < self.metadata('next_refresh_at',0):
                raise DataError('Refresh cooldown is active. Existing cached prices remain available.')
            if self.requests_today()+28 > DAILY_BUDGET:
                raise DataError('Currency meter daily request budget reached. Resets at midnight UTC.')
            with self.db() as db:
                self.put(db,'next_refresh_at',time.time()+COOLDOWN)
            self.running=True
            self.progress=0
            self.error=None
            self.stop_event.clear()
            self.thread=threading.Thread(target=self.refresh,daemon=True)
            self.thread.start()
            return True

    def refresh(self):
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
                    response=client.get('https://api.twelvedata.com/time_series',params={'symbol':symbol,'interval':'15min','outputsize':96,'timezone':'UTC','order':'ASC'})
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
            self.running=False

    def history(self,baseline,reference):
        snapshot=self.metadata('snapshot')
        if not snapshot:
            raise DataError('No complete live basket cached yet. Use Fetch live prices; initial collection takes about 7 minutes.')
        basket={s:{int(t):v for t,v in rows.items()} for s,rows in snapshot.items()}
        result=calculate_history(basket,baseline,reference)
        age=max(0,time.time()-result.pop('latest_close'))
        return {**result,'mode':'live','provider':'twelvedata','timeframe':'M15','baseline':baseline,'coverage':28,
                'unit':'log-return percentage units','stale':age>1800,'age_seconds':round(age),
                'last_success':self.metadata('last_success')}

    def stop(self):
        self.stop_event.set()
        if self.thread:
            self.thread.join(timeout=25)

market = MarketDataService()
