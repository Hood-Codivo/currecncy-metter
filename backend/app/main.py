"""FastAPI entry point for local use or a separate Render deployment."""
import os
import secrets
from contextlib import asynccontextmanager
from pathlib import Path
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from .api import router
from .services.market_data import market

@asynccontextmanager
async def lifespan(app):
    yield
    market.stop()

def create_app():
    production = os.environ.get('ENVIRONMENT', 'development') == 'production'
    access_token = os.environ.get('DASHBOARD_ACCESS_TOKEN', '')
    if production and len(access_token) < 32:
        raise RuntimeError('Production requires DASHBOARD_ACCESS_TOKEN with at least 32 characters.')
    app = FastAPI(title='Currency Pulse API', version='0.4.0', lifespan=lifespan,
                  docs_url=None if production else '/docs',
                  redoc_url=None if production else '/redoc',
                  openapi_url=None if production else '/openapi.json')

    @app.middleware('http')
    async def protect_api(request: Request, call_next):
        protected = request.url.path.startswith('/api/') and request.url.path != '/api/health'
        if access_token and protected and request.method != 'OPTIONS':
            provided = request.headers.get('Authorization', '').removeprefix('Bearer ')
            if not secrets.compare_digest(provided.encode(), access_token.encode()):
                return JSONResponse({'detail':'Dashboard access code required.'},status_code=401,
                                    headers={'Cache-Control':'no-store'})
        response = await call_next(request)
        if protected:
            response.headers['Cache-Control'] = 'no-store'
        return response

    origins = [v.strip().rstrip('/') for v in os.environ.get(
        'CORS_ORIGINS', 'http://localhost:5173,http://127.0.0.1:5173').split(',') if v.strip()]
    if '*' in origins:
        raise RuntimeError('CORS_ORIGINS must list explicit frontend origins, not *.')
    app.add_middleware(CORSMiddleware, allow_origins=origins,
                       allow_methods=['GET','POST','OPTIONS'],
                       allow_headers=['Authorization','Content-Type'])
    app.include_router(router)
    dist = Path(__file__).resolve().parents[2] / 'frontend' / 'dist'
    if dist.is_dir() and not production:
        app.mount('/', StaticFiles(directory=dist,html=True),name='frontend')
    return app

app = create_app()
