import pytest
from fastapi.testclient import TestClient
from backend.app.main import create_app

TOKEN='test-dashboard-secret-with-at-least-32-characters'

def test_production_requires_secret(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT','production')
    monkeypatch.delenv('DASHBOARD_ACCESS_TOKEN',raising=False)
    with pytest.raises(RuntimeError,match='DASHBOARD_ACCESS_TOKEN'):create_app()

def test_protected_api_and_public_health(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT','production')
    monkeypatch.setenv('DASHBOARD_ACCESS_TOKEN',TOKEN)
    monkeypatch.setenv('CORS_ORIGINS','https://currency-test.vercel.app')
    with TestClient(create_app()) as client:
        assert client.get('/api/health').json()=={'status':'ok'}
        assert client.get('/api/access').status_code==401
        assert client.post('/api/market/refresh').status_code==401
        assert client.get('/docs').status_code==404
        headers={'Authorization':'Bearer '+TOKEN,'Origin':'https://currency-test.vercel.app'}
        response=client.get('/api/access',headers=headers)
        assert response.status_code==200
        assert response.headers['access-control-allow-origin']=='https://currency-test.vercel.app'
        assert response.headers['cache-control']=='no-store'
        assert TOKEN not in response.text
        assert client.get('/api/access',headers={'Authorization':'Bearer wrong'}).status_code==401
        blocked=client.options('/api/access',headers={'Origin':'https://untrusted.example','Access-Control-Request-Method':'GET'})
        assert blocked.status_code==400
        allowed=client.options('/api/access',headers={'Origin':'https://currency-test.vercel.app','Access-Control-Request-Method':'GET','Access-Control-Request-Headers':'authorization'})
        assert allowed.status_code==200

def test_development_without_token(monkeypatch):
    monkeypatch.setenv('ENVIRONMENT','development')
    monkeypatch.delenv('DASHBOARD_ACCESS_TOKEN',raising=False)
    with TestClient(create_app()) as client:
        assert client.get('/api/access').status_code==200
