"""API-Tests gegen die echten Artefakte (werden übersprungen, wenn artifacts/ fehlt)."""
import pytest
from fastapi.testclient import TestClient

from conftest import needs_artifacts

pytestmark = needs_artifacts
ROUTE = {'train': 'ICE 615', 'from': 'Stuttgart Hbf', 'to': 'München Hbf', 'date': '2026-12-09'}


@pytest.fixture(scope='module')
def client():
    from app.main import app
    with TestClient(app) as c:
        yield c


def test_health(client):
    r = client.get('/health')
    assert r.status_code == 200 and r.json()['status'] == 'ok'


def test_station_search_ignores_umlauts(client):
    names = [s['name'] for s in client.get('/v1/stations', params={'q': 'munchen'}).json()]
    assert names[0] == 'München Hbf'


def test_station_search_understands_hbf(client):
    names = [s['name'] for s in client.get('/v1/stations', params={'q': 'Berlin Hbf'}).json()]
    assert names[0] == 'Berlin Hauptbahnhof'


def test_trains_between_stations(client):
    r = client.get('/v1/trains', params={'from': 'Stuttgart Hbf', 'to': 'München Hbf', 'after': '22:00'}).json()
    assert 'ICE 615' in [t['train'] for t in r['trains']]


def test_predict_returns_valid_distribution(client):
    r = client.get('/v1/predict', params=ROUTE)
    assert r.status_code == 200
    body = r.json()
    probs = [c['probability'] for c in body['prediction']['classes']]
    assert len(probs) == 6 and sum(probs) == pytest.approx(1, abs=1e-3) and all(0 <= p <= 1 for p in probs)
    assert len(body['reasons']) == 3 and all(x['text'] for x in body['reasons'])
    assert body['train']['arrives_next_day'] is True  # 22:17 → 00:29
    assert body['comment']['text'] and '{' not in body['comment']['text']


def test_predict_accepts_number_only(client):
    a = client.get('/v1/predict', params=ROUTE).json()
    b = client.get('/v1/predict', params={**ROUTE, 'train': '615'}).json()
    assert a['prediction'] == b['prediction']


def test_unknown_connection_is_404(client):
    r = client.get('/v1/predict', params={**ROUTE, 'to': 'Köln Hbf'})  # ICE 615 fährt nicht Stuttgart → Köln
    assert r.status_code == 404


@pytest.mark.parametrize('params', [
    {**ROUTE, 'date': '2030-01-01'},                 # zu weit in der Zukunft
    {**ROUTE, 'date': '2026-11-15'},                 # vor dem Stichtag
    {**ROUTE, 'train': "615'; DROP TABLE x; --"},    # Eingabe außerhalb des erlaubten Musters
    {**ROUTE, 'from': 'S'},                          # zu kurz
])
def test_invalid_input_is_422(client, params):
    assert client.get('/v1/predict', params=params).status_code == 422


def test_history(client):
    r = client.get('/v1/history', params={'train': '615', 'station': 'München Hbf', 'limit': 5}).json()
    assert len(r['runs']) == 5 and r['summary']['runs'] == 5


def test_model_card_endpoint(client):
    m = client.get('/v1/model').json()
    assert m['test']['LightGBM (kalibriert)']['rps'] < m['test']['A: „Der Fahrplan stimmt“']['rps']


def test_cors_only_for_allowed_origin(client):
    ok = client.get('/health', headers={'Origin': 'https://wiespaetbahn.example'})
    bad = client.get('/health', headers={'Origin': 'https://evil.example'})
    assert ok.headers.get('access-control-allow-origin') == 'https://wiespaetbahn.example'
    assert 'access-control-allow-origin' not in bad.headers


def test_rate_limiter():
    from app.main import RateLimiter
    limiter = RateLimiter(per_minute=3)
    assert [limiter.allow('a') for _ in range(4)] == [True, True, True, False]
    assert limiter.allow('b')


def test_rate_limit_key_ignores_spoofed_forwarded_for():
    from app.main import client_key
    assert client_key('1.2.3.4, 203.0.113.9', '10.0.0.1') == '203.0.113.9'  # nur der Ingress-Eintrag zählt
    assert client_key('', '10.0.0.1') == '10.0.0.1'
