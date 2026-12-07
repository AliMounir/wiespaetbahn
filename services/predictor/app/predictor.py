"""Lädt Modell und Serving-Datenbank einmal beim Start und beantwortet Anfragen. Greift nur lesend zu.

Bewusst schlank: nur DuckDB und NumPy. Das LightGBM-Modell wertet `wsb.trees` aus (identische Ergebnisse,
siehe tests/test_trees.py), deshalb braucht die API weder LightGBM noch OpenMP noch Polars.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timedelta
from functools import lru_cache
from pathlib import Path

import duckdb
import numpy as np

from wsb.features import CLASS_NAMES, FEATURES, feature_sql
from wsb.model import delay_quantile, rows_to_matrix, softmax
from wsb.trees import TreeModel

from app.comments import comment, mood
from app.reasons import explain

CLASS_KEYS = ['on_time', '6_15', '16_30', '31_60', 'over_60', 'cancelled']


class NotFound(Exception):
    """Zug, Bahnhof oder Verbindung ist in der Historie nicht bekannt."""


class Predictor:
    def __init__(self, artifact_dir: Path):
        self._con = duckdb.connect(str(artifact_dir / 'serving.duckdb'), read_only=True)
        self.meta = json.loads(self._rows('SELECT json FROM meta')[0][0])
        self.cutoff = date.fromisoformat(self.meta['cutoff'])
        self.model_meta = json.loads((artifact_dir / 'wsb-lgbm.json').read_text())
        if self.model_meta['features'] != FEATURES:
            raise RuntimeError('Modell und Code passen nicht zusammen: die Merkmalslisten unterscheiden sich.')
        self.model = TreeModel(artifact_dir / 'wsb-lgbm.txt')
        if self.model.feature_names != FEATURES:
            raise RuntimeError('Die Modelldatei passt nicht zu den Merkmalen im Code.')
        self.metrics = json.loads((artifact_dir / 'metrics.json').read_text())
        # Dasselbe Merkmals-SQL wie im Training. Die Anfrage ist eine Zeile aus dem Fahrprofil plus Reisetag.
        query = '(SELECT ?::DATE AS day, * FROM stop_profile WHERE train_number = ? AND eva = ?)'
        self._sql = feature_sql(query, f"DATE '{self.cutoff}'")
        self.predict = lru_cache(maxsize=4096)(self._predict)  # Ergebnisse ändern sich nur mit neuen Artefakten

    # ---------- Datenbank-Hilfen: pro Aufruf ein eigener Cursor (thread-sicher) ----------

    def _records(self, sql: str, params: list | None = None) -> list[dict]:
        cur = self._con.cursor()
        try:
            cur.execute(sql, params or [])
            names = [d[0] for d in cur.description]
            return [dict(zip(names, row)) for row in cur.fetchall()]
        finally:
            cur.close()

    def _rows(self, sql: str, params: list | None = None) -> list[tuple]:
        cur = self._con.cursor()
        try:
            return cur.execute(sql, params or []).fetchall()
        finally:
            cur.close()

    # ---------- Suche ----------

    def stations(self, query: str, limit: int) -> list[dict]:
        # Umlaute egal, und „Hbf“ findet auch „Hauptbahnhof“ (z. B. „Berlin Hbf“ → „Berlin Hauptbahnhof“)
        norm = "replace(strip_accents(lower({})), 'hauptbahnhof', 'hbf')"
        return self._records(f"""
            SELECT name, sum(n_arrivals)::INT AS arrivals_91_days FROM stations
            WHERE contains({norm.format('name')}, {norm.format('?')})
            GROUP BY name
            ORDER BY starts_with({norm.format('name')}, {norm.format('?')}) DESC, arrivals_91_days DESC
            LIMIT ?""", [query, query, limit])

    def trains(self, from_name: str, to_name: str, day: date | None, after: str | None, min_runs: int) -> list[dict]:
        rows = self._records("""
            SELECT train_type, train_number, dep_time, arr_time, travel_minutes, n_runs, weekdays
            FROM connections
            WHERE from_name = ? AND to_name = ? AND n_runs >= ? AND dep_time >= ?
            QUALIFY row_number() OVER (PARTITION BY train_number ORDER BY n_runs DESC) = 1
            ORDER BY dep_time, train_number""", [from_name, to_name, min_runs, after or '00:00'])
        out = []
        for r in rows:
            if day is not None and day.isoweekday() not in r['weekdays']:
                continue
            out.append({'train': f'{r["train_type"]} {r["train_number"]}', 'train_type': r['train_type'],
                        'train_number': r['train_number'], 'planned_departure': r['dep_time'],
                        'planned_arrival': r['arr_time'], 'travel_minutes': r['travel_minutes'],
                        'runs_last_28_days': r['n_runs'], 'weekdays': r['weekdays']})
        return out

    def history(self, train_number: str, station: str, limit: int = 30) -> dict:
        rows = self._records("""
            SELECT r.day, r.arr_time, r.arr_delay, r.label FROM recent_runs r JOIN stations s USING (eva)
            WHERE r.train_number = ? AND s.name = ? ORDER BY r.day DESC LIMIT ?""", [train_number, station, limit])
        if not rows:
            raise NotFound(f'Keine Historie für Zug {train_number} in {station}.')
        runs = [{'date': r['day'].isoformat(), 'planned_arrival': r['arr_time'],
                 'delay_min': None if r['label'] == 5 else max(int(r['arr_delay']), 0), 'cancelled': r['label'] == 5}
                for r in rows]
        arrived = [r['delay_min'] for r in runs if not r['cancelled']]
        summary = {'runs': len(runs), 'on_time_pct': round(100 * sum(d < 6 for d in arrived) / len(runs)),
                   'cancelled': sum(r['cancelled'] for r in runs),
                   'mean_delay_min': round(float(np.mean(arrived)), 1) if arrived else None,
                   'worst_delay_min': max(arrived) if arrived else None}
        return {'runs': runs, 'summary': summary}

    # ---------- Prognose ----------

    def _predict(self, train_number: str, from_name: str, to_name: str, day: date) -> dict:
        conn = self._records("""SELECT * FROM connections WHERE train_number = ? AND from_name = ? AND to_name = ?
                           ORDER BY n_runs DESC LIMIT 1""", [train_number, from_name, to_name])
        if not conn:
            raise NotFound(f'Zug {train_number} fuhr im letzten Monat nicht direkt von {from_name} nach {to_name}.')
        c = conn[0]
        feats = self._records(self._sql, [day, train_number, c['to_eva']])
        if not feats:
            raise NotFound(f'Für Zug {train_number} in {to_name} fehlt das Fahrprofil.')
        x = rows_to_matrix(feats[:1], self.model_meta['kategorien'])
        p = softmax(self.model.raw_scores(x), self.model_meta['temperatur'])[0]
        contrib_on_time = self.model.contributions(x, 0)[0]  # exakte TreeSHAP-Werte für „pünktlich“

        dep = datetime.combine(day, datetime.strptime(c['dep_time'], '%H:%M').time())
        arr = datetime.combine(day, datetime.strptime(c['arr_time'], '%H:%M').time())
        if arr < dep:
            arr += timedelta(days=1)
        median, p90 = delay_quantile(p, 0.5), delay_quantile(p, 0.9)
        train_name = f'{c["train_type"]} {train_number}'
        reasons = explain(contrib_on_time, feats[0], {'train': train_name, 'station': to_name})

        def clock(minutes: float | None) -> str | None:
            return None if minutes is None else (arr + timedelta(minutes=round(minutes))).strftime('%H:%M')

        p_over_15, realistic = float(p[2:5].sum()), clock(median)
        stimmung = mood(float(p[0]), p_over_15, float(p[5]), median)
        kommentar = comment(f'{train_number}|{to_name}|{day.isoformat()}', {
            'zug': train_name, 'start': from_name, 'ziel': to_name, 'plan': c['arr_time'],
            'real': realistic or c['arr_time']}, stimmung)

        return {
            'train': {'name': train_name, 'type': c['train_type'], 'number': train_number,
                      'from': from_name, 'to': to_name, 'date': day.isoformat(),
                      'planned_departure': c['dep_time'], 'planned_arrival': c['arr_time'],
                      'arrives_next_day': arr.date() > day, 'runs_last_28_days': c['n_runs'],
                      'runs_on_this_weekday': day.isoweekday() in c['weekdays']},
            'prediction': {
                'classes': [{'key': k, 'label': n, 'probability': round(float(v), 4)}
                            for k, n, v in zip(CLASS_KEYS, CLASS_NAMES, p)],
                'p_on_time': round(float(p[0]), 4), 'p_over_15': round(p_over_15, 4),
                'p_cancelled': round(float(p[5]), 4),
                'median_delay_min': None if median is None else round(median),
                'p90_delay_min': None if p90 is None else round(p90),
                'realistic_arrival': realistic, 'arrival_90': clock(p90),
            },
            'reasons': reasons,
            'comment': kommentar,
            'basis': {'history_until': self.meta['data_until'], 'model_created': self.meta['model_created'],
                      'note': 'Vorab-Prognose aus der Historie bis zum Stichtag, ohne Live-Daten. Unterhaltung, '
                              'keine Reiseplanung.'},
        }
