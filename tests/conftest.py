"""Gemeinsame Test-Einstellungen. Tests, die echte Daten oder Artefakte brauchen, werden übersprungen, wenn diese fehlen
(z. B. in CI ohne Release-Assets)."""
import os
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
ARTIFACTS = ROOT / 'artifacts'
FEATURES_FILE = ROOT / 'data' / 'processed' / 'features.parquet'
INTERIM = ROOT / 'data' / 'interim'

os.environ.setdefault('ARTIFACT_DIR', str(ARTIFACTS))
os.environ.setdefault('RATE_LIMIT_PER_MINUTE', '0')
os.environ.setdefault('ALLOWED_ORIGINS', 'https://wiespaetbahn.example')

needs_artifacts = pytest.mark.skipif(not (ARTIFACTS / 'serving.duckdb').exists(), reason='artifacts/ fehlt')
needs_data = pytest.mark.skipif(not FEATURES_FILE.exists() or not any(INTERIM.glob('fv-*.parquet')),
                                reason='data/ fehlt')
