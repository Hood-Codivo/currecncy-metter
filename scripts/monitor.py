"""Initialize or run the frozen v2 prospective paper monitor."""
import argparse
import fcntl
import json
from pathlib import Path
import sys
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from backend.app.services.monitoring import MONITOR_DIR, initialize, run_once
from backend.app.services.market_data import DataError


def main():
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--initialize',action='store_true')
    parser.add_argument('--refresh',action='store_true')
    parser.add_argument('--history-size',type=int,default=96,choices=[96,5000])
    args=parser.parse_args()
    MONITOR_DIR.mkdir(exist_ok=True)
    with (MONITOR_DIR/'run.lock').open('a') as lock:
        try:fcntl.flock(lock,fcntl.LOCK_EX|fcntl.LOCK_NB)
        except BlockingIOError:
            print('Another monitoring run is active; skipped.');return
        try:
            if args.initialize:initialize()
            report=run_once(refresh=args.refresh,history_size=args.history_size)
            account=report['account']
            print(json.dumps({k:report[k] for k in ('status','trial_start','checked_at','latest_saved_close','forward_observations','collection','collection_error')},indent=2))
            print(f"Closed trades: {account['closed_trades']}; equity: ${account['final_equity']:.2f}; drawdown: {account['max_drawdown_pct']:.4f}%")
            if report['collection_error']:sys.exit(1)
        except DataError as exc:
            # Keep an operational failure visible without rewriting the trial.
            from datetime import datetime,timezone
            (MONITOR_DIR/'last-error.json').write_text(json.dumps({'at':datetime.now(timezone.utc).isoformat(),'error':str(exc)},indent=2))
            parser.exit(1,f'Monitoring stopped: {exc}\n')


if __name__=='__main__':main()
