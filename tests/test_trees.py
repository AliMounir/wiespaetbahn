"""Die API wertet das Modell ohne LightGBM aus (wsb.trees). Diese Tests sichern, dass dabei exakt dasselbe herauskommt:
Rohwerte, TreeSHAP-Beiträge und die Merkmalsmatrix. Außerdem: Die API lädt weder LightGBM noch Polars."""
import json
import os
import subprocess
import sys

import duckdb
import lightgbm as lgb
import numpy as np
import pytest

from conftest import ARTIFACTS, ROOT, needs_artifacts
from wsb.features import feature_sql
from wsb.model import rows_to_matrix, to_matrix
from wsb.trees import TreeModel


@pytest.fixture(scope='module')
def feature_rows():
    """Echte Anfragen: 300 Fahrprofile × 3 Reisetage, durch dasselbe Merkmals-SQL wie im Betrieb."""
    con = duckdb.connect(str(ARTIFACTS / 'serving.duckdb'), read_only=True)
    cutoff = json.loads(con.sql('SELECT json FROM meta').fetchall()[0][0])['cutoff']
    source = (f"(SELECT d.day, p.* FROM (SELECT * FROM stop_profile USING SAMPLE 300 ROWS (reservoir, 11)) p, "
              f"(SELECT unnest([DATE '{cutoff}' + 2, DATE '{cutoff}' + 20, DATE '2026-12-24']) AS day) d)")
    rel = con.sql(feature_sql(source, f"DATE '{cutoff}'"))
    meta = json.loads((ARTIFACTS / 'wsb-lgbm.json').read_text())
    return rel, meta['kategorien']


@needs_artifacts
def test_rows_to_matrix_equals_polars_version(feature_rows):
    rel, cats = feature_rows
    names = rel.columns
    rows = [dict(zip(names, r)) for r in rel.fetchall()]
    np.testing.assert_array_equal(rows_to_matrix(rows, cats), to_matrix(rel.pl(), cats))


@needs_artifacts
def test_tree_model_matches_lightgbm(feature_rows):
    rel, cats = feature_rows
    x = to_matrix(rel.pl(), cats)
    assert np.isnan(x).any(), 'Testdaten sollten auch fehlende Werte enthalten'
    booster = lgb.Booster(model_file=str(ARTIFACTS / 'wsb-lgbm.txt'))
    model = TreeModel(ARTIFACTS / 'wsb-lgbm.txt')

    np.testing.assert_allclose(model.raw_scores(x), booster.predict(x, raw_score=True), rtol=0, atol=1e-12)

    xs = x[:40]
    ref = np.asarray(booster.predict(xs, pred_contrib=True)).reshape(len(xs), model.per_iteration, -1)
    for cls in (0, 5):
        np.testing.assert_allclose(model.contributions(xs, cls), ref[:, cls, :-1], rtol=0, atol=1e-12)


def test_api_imports_without_training_libraries():
    code = ('import sys; import app.main; '
            'bad = [m for m in ("lightgbm", "polars", "pyarrow", "holidays", "scipy") if m in sys.modules]; '
            'print(bad); sys.exit(1 if bad else 0)')
    env = {**os.environ, 'PYTHONPATH': os.pathsep.join([str(ROOT / 'services' / 'predictor'), str(ROOT / 'ml')])}
    result = subprocess.run([sys.executable, '-c', code], env=env, capture_output=True, text=True)
    assert result.returncode == 0, result.stdout + result.stderr
