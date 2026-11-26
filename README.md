# Currency Pulse

**Active model: OHLC pressure v2.** Replaced the close-only formula on November 26, 2026. Includes body/momentum/wick scores, currency EMA oscillators, causal turn gates and stored-direction exits. See [the exact model specification](docs/model.md). Experimental research assumptions; not verified T-WIN.


React frontend and Python/FastAPI backend. Run all commands below from the project root.

## Folder structure

```text
currency-meter/
├── frontend/
│   ├── src/
│   │   ├── main.jsx           # React entry point
│   │   ├── App.jsx            # Dashboard
│   │   ├── sessions.js        # Session clock calculations/display
│   │   └── style.css
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   ├── vite.config.js         # Development API proxy
│   └── dist/                  # Generated production build
├── backend/
│   ├── app/
│   │   ├── main.py            # FastAPI application and frontend serving
│   │   ├── api.py             # API endpoints
│   │   ├── schemas.py         # Request validation
│   │   ├── constants.py
│   │   ├── config.py          # Server-only key discovery
│   │   └── services/          # Strength engine and Twelve Data adapter
│   ├── data/                 # Ignored SQLite cache and request counters
│   ├── tests/
│   ├── requirements.txt
│   └── requirements.lock.txt
├── scripts/start-local.sh
├── docs/model.md
├── research/                 # PDFs and research reviews
├── legacy/                   # Original static prototype
└── .venv/                    # Local Python environment (not committed)
```

## Open locally

Local development requires no access code unless `DASHBOARD_ACCESS_TOKEN` is set. Production requires a shared dashboard access code; individual user accounts are not implemented.

```bash
cd /home/godwin/Downloads/AI_agent/currency-meter
./scripts/start-local.sh
```

Open **http://127.0.0.1:8000** for the dashboard or **http://127.0.0.1:8000/docs** for API documentation. Keep the terminal running; Ctrl+C stops the server. Select Twelve Data for cached real prices, or explicitly select Simulated demo. Click Fetch live prices to collect a new basket; allow about 7 minutes on the shared account.

## First-time installation on another machine

Requires Node.js 18+ and Python 3.10+ (the dependency lock was generated with Python 3.13).

```bash
python3 -m venv .venv
.venv/bin/pip install -r backend/requirements.lock.txt
npm --prefix frontend ci
./scripts/start-local.sh
```

## Development with hot reload

Terminal 1, from the root:

```bash
.venv/bin/python -m uvicorn backend.app.main:app --reload --host 127.0.0.1 --port 8000
```

Terminal 2, from the root:

```bash
npm --prefix frontend run dev
```

Use the URL printed by Vite (normally http://127.0.0.1:5173). Its `/api` requests proxy to FastAPI on port 8000. No CORS configuration is needed.

## Verification

```bash
.venv/bin/python -m pytest backend/tests -q
npm --prefix frontend run build
```

## Hosting

The prepared deployment uses React on Vercel, FastAPI on Render, and SQLite on a 1 GB Render persistent disk. Follow [the manual deployment guide](docs/deployment.md). Nothing is deployed automatically by preparing these files. Render stores the database at `/var/data/market.sqlite3`; keep one worker and one instance because refresh locking is in-process. Production requires a server-only dashboard access code and explicit frontend CORS origins. API documentation at `/docs` is available only in development.

The `.openai/hosting.json` belongs to the historical Sites preview, which is unchanged online and cannot host this Python backend. Do not deploy the full stack as a static Sites bundle. Calculation details and pending live-data work are in [docs/model.md](docs/model.md).

## Twelve Data configuration

Key precedence: process `TWELVE_DATA_API_KEY`, then `backend/.env`, then the parent AI_agent `.env`, then parent `hermes.env`. Set `CURRENCY_METER_ENV_FILE` to use a different explicit file. Only the required key is read; other bot variables are not loaded, and no bot module is imported. The key is not copied to frontend code or returned by the API. A different deployment should use an environment secret rather than rely on the parent directory.

The current account reported 8 credits/minute. Requests are sequential at least 15.5 seconds apart (under 4/minute) to leave headroom for the Telegram bot; concurrent bot usage can still exhaust shared limits. A basket costs 28 time-series credits. Fetch is on demand, with a persisted 15-minute cooldown and a local cap of 280 requests/day UTC. Failed requests count conservatively. Page reloads, status polling, baseline changes and smoothing changes cost no provider credits. There is no automatic upstream polling.

A complete basket is atomically saved in `backend/data/market.sqlite3`; partial failures never replace the last successful snapshot. Status, cooldown and request counts are independent of UI sessions. Requests are stopped on server shutdown. The database and credentials are git-ignored.

API: `GET /api/market/status`, `POST /api/market/refresh`, `GET /api/market/strength?baseline=basket&lookback=4`. Refresh returns immediately and progress is polled locally. API documentation is at `/docs`.

## Study and replay

The default **Study & replay** view adds rank-change history, leadership durations, session summaries, historical replay and an experimental entry/exit lab. It uses saved candles without provider requests. Read [docs/study.md](docs/study.md) for formulas, causal timing, limitations and a step-by-step study workflow. These are research observations and paper scenarios, not live trade recommendations.

## Account backtest

**Study & replay → Account backtest** adds single-position USD accounting, configurable allocation and costs, marked-to-market equity/drawdown, and a chronological evaluation split. Run `.venv/bin/python scripts/backtest.py` for a saved report, or use `--fetch-history` for a paced larger provider basket. See [the backtest guide](docs/backtest.md) for execution assumptions, CSV input and limitations.

## Forward monitoring

Local three-hour monitoring and daily Lagos-time reports are configured for the frozen v2 trial. See [monitoring.md](docs/monitoring.md) for schedule, requirements, report paths and stop/resume commands. This is delayed paper tracking, not live order execution or chat notifications.
