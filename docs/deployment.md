# Manual deployment: Render + Vercel

Selected storage: **SQLite on a 1 GB Render persistent disk**. No MongoDB service is required. These files prepare deployment; no cloud resources have been created. The separate local monitoring timer is documented in [monitoring.md](monitoring.md); it is not deployed to Render by these files.

## 1. Upload the project

Create your private `Hood-Codivo/currency-meter` repository and push the contents of the `currency-meter/` directory. The repository root must contain `render.yaml`, `backend/`, and `frontend/`. Do not upload the entire parent AI_agent project.

Review staged files before pushing. Keep secrets, `.env` files, `.venv`, `node_modules`, and `backend/data/` out of Git; the supplied `.gitignore` excludes these.

## 2. Render backend

Select Godwin Bakpo's Workspace, choose **New → Blueprint**, and connect the repository. Use the root `render.yaml`; leave the service root directory blank.

The Blueprint configures Python, one instance, one Uvicorn worker, health check `/api/health`, and a 1 GB disk at `/var/data`. `DATA_DIR=/var/data` makes the database path `/var/data/market.sqlite3`.

Supply these values when prompted:

- `TWELVE_DATA_API_KEY`: your provider key, stored privately in Render.
- `CORS_ORIGINS`: the exact Vercel frontend origin, such as `https://currency-meter.vercel.app`. If it is not known yet, use `http://localhost:5173` temporarily and replace it after creating the frontend.

Render generates `DASHBOARD_ACCESS_TOKEN`. Retrieve it privately from the service's environment settings: this is the dashboard access code, not the Twelve Data key. Production requires at least 32 characters. The Blueprint also sets `ENVIRONMENT=production`.

Review charges before applying: the prepared compute and disk were priced at approximately $7/month plus $0.25/month for 1 GB, excluding taxes, additional usage, workspace charges, and market-data subscriptions. Check [current pricing](https://render.com/pricing) before deployment. Persistent disks require paid compute.

After deployment, record the backend origin, such as `https://currency-meter-api.onrender.com`. Its `/api/health` endpoint should return `{"status":"ok"}`. The backend does not serve the frontend or interactive API documentation in production.

## 3. Vercel frontend

Import the same repository with:

| Setting | Value |
|---|---|
| Root directory | `frontend` |
| Framework | Vite |
| Install command | `npm ci` |
| Build command | `npm run build` |
| Output directory | `dist` |

Before building, set `VITE_API_BASE_URL` to the Render backend origin, without `/api`. This variable is public. Never put either secret in frontend environment variables.

Deploy, then update Render's `CORS_ORIGINS` to the actual production Vercel origin and apply the environment change. Multiple origins can be comma-separated; wildcard origins are rejected. Preview URLs must be explicitly allowed if used.

Changing `VITE_API_BASE_URL` requires a frontend rebuild/redeployment.

## 4. Open and verify

Open the Vercel URL and enter the dashboard access code from Render. It is stored in browser session storage; **Lock dashboard** clears it. This is shared owner access, not individual accounts. Rotate the token in Render and redeploy to invalidate an old code.

Click **Fetch live prices** to populate the database; a basket takes about seven minutes under current rate limits. A fresh deployment starts without local history. Existing local candles are not migrated automatically.

Use **Study & replay** to inspect stored history. Viewing cached data does not consume provider credits. Collection remains manual. Scheduled collection, saved named experiments, a raw-data browser, CSV export, and automated application backups are not implemented.

## Persistence and inspection

History survives restarts and deployments while the attached disk is retained. Keep `DATA_DIR` and the mount path aligned, and retain one instance and worker. Deleting the disk can remove history.

Render has no spreadsheet-style SQLite browser. After the database is initialized, open the service's **Shell** and inspect counts with:

```bash
python - <<'PY'
import sqlite3
with sqlite3.connect('file:/var/data/market.sqlite3?mode=ro', uri=True) as db:
    for row in db.execute('SELECT symbol, COUNT(*), MIN(closed), MAX(closed) FROM candles GROUP BY symbol ORDER BY symbol'):
        print(row)
PY
```

The timestamps are Unix seconds in UTC. For a consistent manual backup, use SQLite's backup API:

```bash
python - <<'PY'
import sqlite3
with sqlite3.connect('file:/var/data/market.sqlite3?mode=ro', uri=True) as source:
    with sqlite3.connect('/var/data/market-backup.sqlite3') as destination:
        source.backup(destination)
print('Backup created at /var/data/market-backup.sqlite3')
PY
```

Download the backup to separate storage using [Render's file-transfer instructions](https://render.com/docs/disks), then open it locally in a SQLite viewer. A backup left only on the same disk does not protect against disk deletion. Do not commit database files to Git.

## Troubleshooting

- Startup failure: check the dashboard access token length and production environment settings.
- Frontend connection failure: check backend health, the frontend build-time API URL, and the exact CORS origin.
- Unauthorized response: enter the current Render dashboard access code.
- Missing history: verify `/var/data` is the disk mount and `DATA_DIR` value.
- Refresh unavailable: check the provider key, shared usage allowance, and persisted cooldown.

References: [Render disks](https://render.com/docs/disks), [Blueprint specification](https://render.com/docs/blueprint-spec), [Vite on Vercel](https://vercel.com/docs/frameworks/frontend/vite).
