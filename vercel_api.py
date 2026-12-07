"""Einstieg für das API-Projekt auf Vercel (Python-Runtime, FastAPI-Erkennung über [tool.vercel] in pyproject.toml).

Macht die Pakete `app` (services/predictor) und `wsb` (ml) importierbar und zeigt auf die Artefakte, die der
Build-Schritt (ml/fetch_artifacts.py) geladen hat. Lokal und im Container wird die API wie gewohnt mit uvicorn
gestartet, diese Datei braucht es dort nicht.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
for path in (ROOT / 'ml', ROOT / 'services' / 'predictor'):
    if str(path) not in sys.path:
        sys.path.insert(0, str(path))
os.environ.setdefault('ARTIFACT_DIR', str(ROOT / 'artifacts'))

from app.main import app  # noqa: E402

__all__ = ['app']
