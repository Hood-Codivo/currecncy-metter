"""Frozen prospective paper tracking, first-seen candles, local daily reports."""
from datetime import datetime,timezone,timedelta
from zoneinfo import ZoneInfo
from pathlib import Path
import hashlib
import json
import sqlite3
import time

from .market_data import SYMBOLS, DataError, market
from .strength import MODEL_SPEC
from .study import observations, iso
from .backtest import simulate

ROOT=Path(__file__).resolve().parents[3]
MONITOR_DIR=ROOT/'monitoring'
SETTINGS=dict(lookback=4,confirmation=2,minimum_gap=10,maximum_hold=8,
              initial_equity=10000,allocation_pct=25,spread_bps=2,slippage_bps=.5,commission_bps=0)
LAGOS=ZoneInfo('Africa/Lagos')


def fingerprint():
    files=['services/strength.py','services/signals.py','services/study.py',
           'services/backtest.py','constants.py','schemas.py']
    app=ROOT/'backend'/'app'
    digest=hashlib.sha256()
    for name in files:
        digest.update(name.encode());digest.update((app/name).read_bytes())
    return digest.hexdigest()


def atomic_json(path,value):
    temporary=path.with_suffix(path.suffix+'.tmp')
    temporary.write_text(json.dumps(value,indent=2,allow_nan=False))
    temporary.replace(path)


def initialize(directory=MONITOR_DIR,now=None):
    directory=Path(directory);directory.mkdir(parents=True,exist_ok=True)
    path=directory/'protocol.json'
    if path.exists():return json.loads(path.read_text())
    protocol={'model':MODEL_SPEC,'settings':SETTINGS,'started_at':iso(now if now is not None else time.time()),
              'code_sha256':fingerprint(),'timezone':'Africa/Lagos','refresh_every_hours':3,
              'type':'delayed prospective paper replay; no orders or real-time fills',
              'input_policy':'first-seen completed candles; later provider revisions ignored'}
    # Never reset the start date or model on a repeat invocation.
    with path.open('x') as handle:json.dump(protocol,handle,indent=2)
    return protocol


def check_protocol(directory):
    path=Path(directory)/'protocol.json'
    if not path.exists():raise DataError('Initialize the forward monitoring protocol first.')
    protocol=json.loads(path.read_text())
    if protocol['code_sha256']!=fingerprint() or protocol['settings']!=SETTINGS or protocol['model']!=MODEL_SPEC:
        raise DataError('Frozen model or settings changed. Monitoring stopped; explicitly start a new trial before using changed rules.')
    return protocol


def ingest(directory,service):
    directory=Path(directory)
    # First-seen candles are retained separately so upstream revisions cannot rewrite the trial.
    with service.db() as source, sqlite3.connect(directory/'candles.sqlite3') as target:
        target.execute('CREATE TABLE IF NOT EXISTS candles (symbol TEXT,closed INTEGER,open REAL,high REAL,low REAL,close REAL,PRIMARY KEY(symbol,closed))')
        rows=source.execute('SELECT symbol,closed,open,high,low,close FROM candles WHERE closed <= ?',(int(time.time()),)).fetchall()
        target.executemany('INSERT OR IGNORE INTO candles VALUES (?,?,?,?,?,?)',rows)
        basket={s:{} for s in SYMBOLS}
        for s,t,o,h,l,c in target.execute('SELECT symbol,closed,open,high,low,close FROM candles ORDER BY closed'):
            if s in basket:basket[s][t]=[o,h,l,c]
    return basket


def daily_reports(directory,protocol,account,now):
    directory=Path(directory);daily=directory/'daily';daily.mkdir(exist_ok=True)
    start=datetime.fromisoformat(protocol['started_at']).astimezone(LAGOS).date()
    today=datetime.fromtimestamp(now,LAGOS).date()
    latest=(datetime.fromisoformat(account['end']).astimezone(LAGOS) if account['end'] else None)
    day=start
    previous_equity=protocol['settings']['initial_equity']
    while day<=today:
        points=[p for p in account['equity_curve'] if (datetime.fromisoformat(p['timestamp']).astimezone(LAGOS)-timedelta(microseconds=1)).date()==day]
        trades=[t for t in account['trades'] if datetime.fromisoformat(t['exit_time']).astimezone(LAGOS).date()==day]
        ending=points[-1]['equity'] if points else previous_equity
        # A report with no observations is never represented as a successful zero-P&L day.
        status='provisional' if day==today else 'covered through day end' if latest and latest.date()>day and not account['halted'] else 'awaiting coverage'
        payload={'date':str(day),'timezone':'Africa/Lagos','status':status,'observations':len(points),
                 'starting_equity':previous_equity,'ending_equity':ending if points else None,
                 'equity_change':ending-previous_equity if points else None,
                 'closed_trades':len(trades),'realized_net_pnl':sum(t['net_pnl'] for t in trades),
                 'halted':account['halted'],'last_valued_close':account['end']}
        atomic_json(daily/f'{day}.json',payload)
        lines=[f'# Currency meter forward report — {day}', '',
               f"Timezone: Africa/Lagos. Status: {status}.",
               f"Model: {protocol['model']['id']}. Trial began {protocol['started_at']}.", '',
               f"Completed trades exiting today: {len(trades)}.",
               f"Net realized P&L from these trades: ${payload['realized_net_pnl']:.2f}.",
               f"Marked-to-market equity: ${ending:.2f}." if points else 'No forward observations available for this day; performance is not yet measurable.',
               f"Daily equity change: ${payload['equity_change']:.2f}." if points else '',
               f"Cumulative max M15 drawdown through latest observation: {account['max_drawdown_pct']:.4f}%.",
               f"Last valued candle: {account['end'] or 'none'}.", '',
               'Three-hour collection with delayed paper replay; costs and fills are modeled, not broker execution.',
               'Daily equity change includes unrealized P&L and estimated liquidation costs, so it can differ from realized P&L.',
               'Trading gaps with exposure halt the account; no missing exit is invented.' if account['halted'] else 'No account halt has been recorded.']
        (daily/f'{day}.md').write_text('\n'.join(lines)+'\n')
        previous_equity=ending;day+=timedelta(days=1)


def run_once(directory=MONITOR_DIR,service=market,refresh=False,history_size=96):
    directory=Path(directory);protocol=check_protocol(directory)
    refresh_status='not requested';error=None
    if refresh:
        try:
            service.start(outputsize=history_size)
            while service.running:
                service.thread.join(timeout=30)
                print(f'Monitor collection: {service.progress}/28 pairs',flush=True)
            if service.error:raise DataError(service.error)
            refresh_status='completed'
        except DataError as exc:
            error=str(exc);refresh_status='deferred or failed'
    check_protocol(directory)  # Catch edits made during a long provider request.
    basket=ingest(directory,service)
    settings=protocol['settings'];now=time.time()
    start=datetime.fromisoformat(protocol['started_at']).timestamp()
    try:
        all_rows=observations(basket,settings['lookback'])
    except DataError as exc:
        all_rows=[];error=error or str(exc)
    forward=[r for r in all_rows if r['t']>=start]
    account=simulate(forward,basket,settings['initial_equity'],settings['allocation_pct'],
                     settings['spread_bps'],settings['slippage_bps'],settings['commission_bps'],
                     settings['confirmation'],settings['minimum_gap'],settings['maximum_hold'])
    latest=all_rows[-1]['timestamp'] if all_rows else None
    report={'model':protocol['model'],'settings':settings,'trial_start':protocol['started_at'],
            'checked_at':iso(now),'latest_saved_close':latest,'forward_observations':len(forward),
            'collection':refresh_status,'collection_error':error,
            'status':'halted' if account['halted'] else 'tracking' if forward else 'waiting for new data',
            'code_sha256':protocol['code_sha256'],'account':account}
    atomic_json(directory/'latest.json',report)
    with (directory/'checks.jsonl').open('a') as log:
        log.write(json.dumps({k:v for k,v in report.items() if k not in ('account','model','settings')})+'\n')
    daily_reports(directory,protocol,account,now)
    return report
