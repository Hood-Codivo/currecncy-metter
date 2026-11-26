"""Backtest retained candles or 28 CSV files named EURUSD.csv etc."""
import argparse
import csv
from datetime import datetime, timezone
import json
import math
from pathlib import Path
import sys
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from backend.app.services.backtest import build_backtest
from backend.app.services.market_data import market, SYMBOLS, DataError


def read_csv_history(directory):
    basket = {s: {} for s in SYMBOLS}
    for symbol in SYMBOLS:
        path = Path(directory) / (symbol.replace('/', '') + '.csv')
        with path.open() as handle:
            for row in csv.DictReader(handle):
                stamp = datetime.fromisoformat(row['timestamp'].replace('Z', '+00:00'))
                if stamp.tzinfo is None:
                    raise DataError(f'{path.name}: timestamp must include UTC offset.')
                seconds = stamp.timestamp()
                if seconds % 900 or seconds > datetime.now(timezone.utc).timestamp():
                    raise DataError(f'{path.name}: expected completed M15 close timestamps.')
                t = int(seconds)
                o,h,l,c = (float(row[k]) for k in ('open','high','low','close'))
                if not all(math.isfinite(v) and v>0 for v in (o,h,l,c)) or not l<=min(o,c)<=max(o,c)<=h:
                    raise DataError(f'{path.name}: invalid OHLC.')
                if t in basket[symbol]: raise DataError(f'{path.name}: duplicate timestamp.')
                basket[symbol][t] = [o,h,l,c]
    return basket


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--csv-dir',type=Path)
    parser.add_argument('--fetch-history',action='store_true',help='Fetch up to 5000 M15 candles per pair, using existing cooldown and request budget. Stop local server first.')
    parser.add_argument('--output',type=Path,default=Path('artifacts/ohlc-v2-backtest.json'))
    for key,default,kind in [('lookback',4,int),('confirmation',2,int),('minimum-gap',10,float),('maximum-hold',8,int),('initial-equity',10000,float),('allocation-pct',25,float),('spread-bps',2,float),('slippage-bps',.5,float),('commission-bps',0,float),('evaluation-pct',30,int)]:
        parser.add_argument('--'+key,type=kind,default=default)
    args=parser.parse_args()
    try:
        if args.fetch_history:
            if args.csv_dir: raise DataError('Choose CSV history or provider download, not both.')
            market.start(outputsize=5000)
            while market.running:
                market.thread.join(timeout=30)
                print(f'Historical download: {market.progress}/28 pairs',flush=True)
            if market.error: raise DataError(market.error)
        if args.csv_dir: basket=read_csv_history(args.csv_dir)
        else:
            basket={s:{} for s in SYMBOLS}
            with market.db() as db:
                for s,t,o,h,l,c in db.execute('SELECT symbol,closed,open,high,low,close FROM candles WHERE closed <= ?', (int(datetime.now(timezone.utc).timestamp()),)):
                    if s in basket: basket[s][t]=[o,h,l,c]
        report=build_backtest(basket,**{k:v for k,v in vars(args).items() if k not in ('csv_dir','output','fetch_history')})
        report['source']=str(args.csv_dir) if args.csv_dir else 'retained Twelve Data SQLite candles'
        args.output.parent.mkdir(parents=True,exist_ok=True)
        args.output.write_text(json.dumps(report,indent=2,allow_nan=False))
        print(json.dumps({name:{k:v for k,v in report[name].items() if k not in ('equity_curve','trades','open_position')} for name in ('full','development','evaluation')},indent=2))
        print(f'Saved {args.output}')
    except (DataError,ValueError,KeyError,OSError) as error: parser.exit(1,f'Backtest failed: {error}\n')


if __name__=='__main__': main()
