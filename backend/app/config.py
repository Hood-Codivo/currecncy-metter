"""Read only the required secret; never import the trading bot or execute env files."""
import os
from pathlib import Path
from dotenv import dotenv_values

ROOT = Path(__file__).resolve().parents[2]
DATA_DIR = Path(os.environ.get('DATA_DIR', str(ROOT / 'backend' / 'data')))

def api_key():
    if os.environ.get('TWELVE_DATA_API_KEY'):
        return os.environ['TWELVE_DATA_API_KEY']
    explicit = os.environ.get('CURRENCY_METER_ENV_FILE')
    paths = [Path(explicit)] if explicit else [ROOT / 'backend' / '.env', ROOT.parent / '.env', ROOT.parent / 'hermes.env']
    for path in paths:
        if path.is_file():
            value = dotenv_values(path, interpolate=False).get('TWELVE_DATA_API_KEY')
            if value:
                return value
    return None
