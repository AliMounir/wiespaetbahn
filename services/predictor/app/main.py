"""WieSpätBahn-API: Vorab-Prognosen für die Ankunftsverspätung von Fernzügen.

Start lokal (aus dem Projektordner):
    ARTIFACT_DIR=artifacts uv run uvicorn app.main:app --app-dir services/predictor --reload
Doku: http://localhost:8000/docs
"""
from __future__ import annotations

import json
import logging
import sys
import threading
import time
from contextlib import asynccontextmanager
from datetime import date, datetime, timedelta, timezone

from fastapi import FastAPI, HTTPException, Query, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.predictor import NotFound, Predictor
from app.settings import Settings

VERSION = '0.1.0'
TRAIN_PATTERN = r'^(?:[A-Za-z]{1,4}\s*)?\d{1,5}$'  # „ICE 615“, „ice615“ oder „615“

settings = Settings()
logging.basicConfig(level=logging.INFO, format='%(message)s', stream=sys.stdout)
log = logging.getLogger('wsb')
state: dict[str, Predictor] = {}
_loading = threading.Lock()


def predictor() -> Predictor:
    """Lädt Modell und Datenbank beim ersten Bedarf, falls die Plattform kein Lifespan-Event schickt (Serverless)."""
    if 'predictor' not in state:
        with _loading:
            if 'predictor' not in state:
                state['predictor'] = Predictor(settings.artifact_dir)
                log.info(json.dumps({'event': 'startup', 'version': VERSION, **state['predictor'].meta}))
    return state['predictor']


@asynccontextmanager
async def lifespan(_: FastAPI):
    predictor()
    yield
    state.clear()


app = FastAPI(
    title='WieSpätBahn API', version=VERSION, lifespan=lifespan,
    description='Sagt vorher, wie spät ein Fernzug ankommt, als Wahrscheinlichkeitsverteilung. '
                'Daten: piebro/deutsche-bahn-data (CC BY 4.0, Quelle: Deutsche Bahn). Nur zur Unterhaltung.')
app.add_middleware(CORSMiddleware, allow_origins=settings.allowed_origins, allow_methods=['GET'], allow_headers=['*'])


class RateLimiter:
    """Festes Zeitfenster pro Client und Minute, nur im Speicher. Die IP wird nie gespeichert oder geloggt."""

    def __init__(self, per_minute: int):
        self.per_minute, self.counts, self.window = per_minute, {}, 0

    def allow(self, client: str) -> bool:
        window = int(time.time() // 60)
        if window != self.window:
            self.counts, self.window = {}, window
        self.counts[client] = self.counts.get(client, 0) + 1
        return self.counts[client] <= self.per_minute


limiter = RateLimiter(settings.rate_limit_per_minute)


def client_key(forwarded_for: str, peer: str | None) -> str:
    """Schlüssel fürs Rate-Limit. Der letzte X-Forwarded-For-Eintrag ist die Adresse, die der Ingress (Azure)
    selbst gesehen hat. Frühere Einträge schreibt der Client und könnte sie fälschen, um das Limit zu umgehen."""
    return forwarded_for.split(',')[-1].strip() or peer or '-'


@app.middleware('http')
async def limit_and_log(request: Request, call_next):
    t0 = time.perf_counter()
    client = client_key(request.headers.get('x-forwarded-for', ''), request.client.host if request.client else None)
    if settings.rate_limit_per_minute and request.url.path.startswith('/v1/') and not limiter.allow(client):
        response = JSONResponse({'detail': 'Zu viele Anfragen. Bitte eine Minute warten, die Bahn wartet ja auch.'},
                                status_code=429)
    else:
        response = await call_next(request)
    # Zugriffsprotokoll ohne personenbezogene Daten: Pfad, Parameter (Züge/Bahnhöfe), Status, Dauer.
    log.info(json.dumps({'ts': datetime.now(timezone.utc).isoformat(timespec='seconds'), 'method': request.method,
                         'path': request.url.path, 'query': dict(request.query_params), 'status': response.status_code,
                         'ms': round(1000 * (time.perf_counter() - t0), 1)}, ensure_ascii=False))
    return response


def train_number(train: str) -> str:
    return ''.join(ch for ch in train if ch.isdigit()).lstrip('0') or '0'


def check_date(day: date) -> None:
    first, last = predictor().cutoff, predictor().cutoff + timedelta(days=settings.max_days_ahead)
    if not first <= day <= last:
        raise HTTPException(422, f'Datum muss zwischen {first:%d.%m.%Y} und {last:%d.%m.%Y} liegen. '
                                 'Für die Vergangenheit gibt es /v1/history, für die ferne Zukunft eine Glaskugel.')


@app.get('/health', tags=['Betrieb'])
def health() -> dict:
    p = predictor()
    return {'status': 'ok', 'version': VERSION, 'history_until': p.meta['data_until'], 'cutoff': p.meta['cutoff'],
            'max_date': (p.cutoff + timedelta(days=settings.max_days_ahead)).isoformat(),
            'model_created': p.meta['model_created']}


@app.get('/v1/stations', tags=['Suche'])
def stations(q: str = Query(min_length=2, max_length=60), limit: int = Query(8, ge=1, le=20)) -> list[dict]:
    """Bahnhöfe mit Fernverkehr, für die Autovervollständigung."""
    return predictor().stations(q, limit)


@app.get('/v1/trains', tags=['Suche'])
def trains(from_: str = Query(alias='from', min_length=2, max_length=80), to: str = Query(min_length=2, max_length=80),
           date_: date | None = Query(None, alias='date'), after: str | None = Query(None, pattern=r'^\d{2}:\d{2}$'),
           min_runs: int = Query(4, ge=1, le=31)) -> dict:
    """Direkte Fernzüge von A nach B, die im letzten Monat regelmäßig gefahren sind."""
    found = predictor().trains(from_, to, date_, after, min_runs)
    return {'from': from_, 'to': to, 'date': date_, 'trains': found,
            'note': 'Fahrplan aus der Historie des letzten Monats. Nach einem Fahrplanwechsel kann er abweichen.'}


@app.get('/v1/predict', tags=['Prognose'])
def predict(train: str = Query(pattern=TRAIN_PATTERN), from_: str = Query(alias='from', min_length=2, max_length=80),
            to: str = Query(min_length=2, max_length=80), date_: date = Query(alias='date')) -> dict:
    """Wahrscheinlichkeiten je Verspätungsklasse bei Ankunft in `to`, mit Gründen."""
    check_date(date_)
    try:
        return predictor().predict(train_number(train), from_, to, date_)
    except NotFound as e:
        raise HTTPException(404, str(e)) from e


@app.get('/v1/history', tags=['Prognose'])
def history(train: str = Query(pattern=TRAIN_PATTERN), station: str = Query(min_length=2, max_length=80),
            limit: int = Query(30, ge=1, le=30)) -> dict:
    """Die letzten Ankünfte dieses Zugs an diesem Bahnhof."""
    try:
        return predictor().history(train_number(train), station, limit)
    except NotFound as e:
        raise HTTPException(404, str(e)) from e


@app.get('/v1/model', tags=['Betrieb'])
def model() -> dict:
    """Wie gut ist das Orakel? Bewertung auf Testmonaten, die das Modell beim Training nicht gesehen hat."""
    p = predictor()
    m = p.metrics
    return {'model_created': p.meta['model_created'], 'trained_on_months': p.meta['model_trained_on'],
            'history_until': p.meta['data_until'], 'test_months': m['splits']['test'], 'test_rows': m['zeilen']['test'],
            'test': m['test'], 'segments': m['segmente'], 'calibration_on_time': m['kalibrierung_puenktlich'],
            'top_features': m['top_features_gain_pct']}
