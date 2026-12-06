"""Baselines und LightGBM trainieren und auf zeitlich getrennten Monaten ehrlich vergleichen.

Aufruf (aus dem Projektordner):
    uv run python -I ml/train.py            # Bewertung: Training bis 07/2026, Validierung 08–09, Test 10–11/2026
    uv run python -I ml/train.py --final    # zusätzlich Produktionsmodell auf allen Monaten trainieren

Ergebnisse: ml/reports/metrics.json und ml/reports/bewertung.md (in Git), Modelle in models/ (nicht in Git).
"""
from __future__ import annotations

import json
import sys
import time
from datetime import date
from pathlib import Path

import lightgbm as lgb
import numpy as np
import polars as pl
from scipy.optimize import minimize_scalar

from wsb.features import CATEGORICAL, CLASS_NAMES, FEATURES, N_CLASSES
from wsb.metrics import all_metrics, reliability, rps
from wsb.model import softmax, to_matrix

DATA = Path('data/processed/features.parquet')
MODELS, REPORTS = Path('models'), Path('ml/reports')
SPLITS = {'train': ('2024-08', '2026-07'), 'val': ('2026-08', '2026-09'), 'test': ('2026-10', '2026-11')}
# Bewusst schlank: läuft auf einem 4-Kern-Laptop und auf einem GitHub-Actions-Runner in vertretbarer Zeit.
PARAMS = dict(objective='multiclass', num_class=N_CLASSES, learning_rate=0.1, num_leaves=63,
              min_data_in_leaf=1000, feature_fraction=0.7, bagging_fraction=0.5, bagging_freq=1, max_bin=63,
              lambda_l2=1.0, cat_smooth=10, max_cat_to_onehot=4, verbose=-1, num_threads=4, seed=42)


# ---------- Daten ----------

def split(df: pl.DataFrame, name: str) -> pl.DataFrame:
    a, b = SPLITS[name]
    ym = pl.col('day').dt.strftime('%Y-%m')
    return df.filter((ym >= a) & (ym <= b))


def category_maps(train: pl.DataFrame) -> dict[str, dict[str, int]]:
    """Kategorien → fortlaufende Codes (nach Häufigkeit). Unbekannte Werte werden später zu „fehlt“."""
    return {c: {v: i for i, v in enumerate(train[c].value_counts(sort=True)[c].to_list())} for c in CATEGORICAL}


# ---------- Baselines ----------

def shares(df: pl.DataFrame, prefix: str) -> np.ndarray:
    """Klassenanteile aus den Historien-Spalten (p0 = Rest). Ohne Historie: NaN."""
    rest = np.stack([df[f'{prefix}_p{c}'].to_numpy() for c in range(1, N_CLASSES)], axis=1).astype(float)
    return np.column_stack([1 - rest.sum(axis=1), rest])


def baseline_fahrplan(n: int) -> np.ndarray:
    p = np.zeros((n, N_CLASSES))
    p[:, 0] = 1.0
    return p


def baseline_netz(df: pl.DataFrame) -> np.ndarray:
    return shares(df, 'netz_28')


def baseline_historie(df: pl.DataFrame, alpha: float) -> np.ndarray:
    """Historie dieses Zugs an diesem Halt (91 Tage), geglättet Richtung Bahnhof und Netz."""
    netz = shares(df, 'netz_91')
    halt_n = df['halt_91_n'].to_numpy()[:, None].astype(float)
    halt = np.where(halt_n > 0, np.nan_to_num(shares(df, 'halt_91')), 0)
    p_halt = (halt * halt_n + alpha * netz) / (halt_n + alpha)
    zug_n = df['zug_halt_91_n'].to_numpy()[:, None].astype(float)
    zug = np.where(zug_n > 0, np.nan_to_num(shares(df, 'zug_halt_91')), 0)
    return (zug * zug_n + alpha * p_halt) / (zug_n + alpha)


# ---------- Modell ----------

def fit_temperature(raw: np.ndarray, y: np.ndarray) -> float:
    """Temperatur-Skalierung auf den Validierungsdaten: ein einziger Parameter, ändert die Rangfolge nicht."""
    def nll(t: float) -> float:
        p = softmax(raw, t)
        return float(-np.mean(np.log(np.clip(p[np.arange(len(y)), y], 1e-15, 1))))
    return float(minimize_scalar(nll, bounds=(0.5, 3.0), method='bounded').x)


def progress(every: int = 25):
    """Fortschritt mit Laufzeit ausgeben (sofort sichtbar, auch wenn die Ausgabe umgeleitet wird)."""
    t0 = time.time()

    def callback(env: lgb.callback.CallbackEnv) -> None:
        if env.iteration % every == 0 and env.evaluation_result_list:
            _, metric, value, _ = env.evaluation_result_list[0][:4]
            print(f'Runde {env.iteration}: Validierung {metric} {value:.5f} ({time.time() - t0:.0f} s)', flush=True)
    return callback


def train_lgbm(x_tr, y_tr, x_va, y_va, rounds: int | None = None) -> lgb.Booster:
    cat_idx = [FEATURES.index(c) for c in CATEGORICAL]
    dtr = lgb.Dataset(x_tr, y_tr, feature_name=FEATURES, categorical_feature=cat_idx, free_raw_data=False)
    if rounds:  # Endmodell: feste Rundenzahl, keine Validierung
        return lgb.train(PARAMS, dtr, num_boost_round=rounds)
    dva = lgb.Dataset(x_va, y_va, reference=dtr)
    return lgb.train(PARAMS, dtr, num_boost_round=1500, valid_sets=[dva], valid_names=['val'],
                     callbacks=[lgb.early_stopping(50, verbose=False), progress(25)])


# ---------- Auswertung ----------

def segments(test: pl.DataFrame) -> dict[str, np.ndarray]:
    h = test['hour'].to_numpy()
    tt = test['train_type'].to_numpy()
    own = test['zug_halt_91_n'].to_numpy() > 0
    big = test['halt_28_n'].to_numpy() > 2000
    return {
        'früh (5–9 Uhr)': (h >= 5) & (h < 9), 'tagsüber (9–16)': (h >= 9) & (h < 16),
        'abends (16–21)': (h >= 16) & (h < 21), 'spät (21–5)': (h >= 21) | (h < 5),
        'ICE': tt == 'ICE', 'IC': tt == 'IC', 'andere (EC, RJ, NJ, TGV …)': ~np.isin(tt, ['ICE', 'IC']),
        'mit eigener Zughistorie': own, 'ohne eigene Zughistorie (neu/umbenannt)': ~own,
        'große Bahnhöfe': big, 'kleinere Bahnhöfe': ~big,
    }


def fmt_table(rows: list[dict]) -> str:
    cols = list(rows[0])
    out = ['| ' + ' | '.join(cols) + ' |', '|' + '---|' * len(cols)]
    out += ['| ' + ' | '.join(str(r[c]) for c in cols) + ' |' for r in rows]
    return '\n'.join(out)


def main() -> None:
    t0 = time.time()
    final = '--final' in sys.argv
    df = pl.read_parquet(DATA)
    tr, va, te = split(df, 'train'), split(df, 'val'), split(df, 'test')
    print(f'Zeilen: Training {tr.height:,} · Validierung {va.height:,} · Test {te.height:,}', flush=True)
    maps = category_maps(tr)
    x_tr, x_va, x_te = (to_matrix(d, maps) for d in (tr, va, te))
    y_tr, y_va, y_te = (d['label'].to_numpy() for d in (tr, va, te))

    # Baseline B: Glättung auf der Validierung wählen (fair gegenüber dem Gegner)
    alpha = min([1, 3, 10, 30, 100], key=lambda a: rps(baseline_historie(va, a), y_va))

    booster = train_lgbm(x_tr, y_tr, x_va, y_va)
    best = booster.best_iteration
    temp = fit_temperature(booster.predict(x_va, num_iteration=best, raw_score=True), y_va)
    p_model = softmax(booster.predict(x_te, num_iteration=best, raw_score=True), temp)

    preds = {
        'A: „Der Fahrplan stimmt“': baseline_fahrplan(te.height),
        'Netz-Durchschnitt (letzte 28 Tage)': baseline_netz(te),
        f'B: Historie dieses Zugs (91 Tage, α={alpha})': baseline_historie(te, alpha),
        'LightGBM (kalibriert)': p_model,
    }
    results = {name: all_metrics(p, y_te) for name, p in preds.items()}
    hist_name = next(n for n in preds if n.startswith('B:'))

    seg_rows = []
    for seg, m in segments(te).items():
        r_b, r_m = rps(preds[hist_name][m], y_te[m]), rps(p_model[m], y_te[m])
        seg_rows.append({'Segment': seg, 'Ankünfte': f'{m.sum():,}', 'RPS Historie': f'{r_b:.4f}',
                         'RPS Modell': f'{r_m:.4f}', 'Verbesserung': f'{100 * (1 - r_m / r_b):.1f} %'})

    _, calib = reliability(p_model[:, 0], (y_te == 0).astype(float))
    gain = booster.feature_importance('gain', iteration=best)
    top = sorted(zip(FEATURES, gain), key=lambda t: -t[1])[:15]
    total = gain.sum()

    # Beispiel aus der Phase-0-Analyse: ICE 615 Stuttgart → München, Ankunft München Hbf im Testzeitraum
    ex = (te['train_number'] == '615').to_numpy() & (te['station_name'] == 'München Hbf').to_numpy()
    example = None
    if ex.any():
        example = {'fahrten': int(ex.sum()),
                   'modell_mittel': [round(float(v), 3) for v in p_model[ex].mean(axis=0)],
                   'historie_mittel': [round(float(v), 3) for v in preds[hist_name][ex].mean(axis=0)],
                   'eingetreten': [round(float(np.mean(y_te[ex] == c)), 3) for c in range(N_CLASSES)]}

    MODELS.mkdir(exist_ok=True)
    REPORTS.mkdir(parents=True, exist_ok=True)
    booster.save_model(MODELS / 'wsb-lgbm-eval.txt', num_iteration=best)
    meta = {'erstellt': date.today().isoformat(), 'splits': SPLITS, 'beste_runde': best, 'temperatur': temp,
            'klassen': CLASS_NAMES, 'features': FEATURES, 'kategorien': maps, 'params': PARAMS,
            'zeilen': {'train': tr.height, 'val': va.height, 'test': te.height}}
    (MODELS / 'wsb-lgbm-eval.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
    report = {'test': results, 'segmente': seg_rows, 'kalibrierung_puenktlich': calib, 'baseline_alpha': alpha,
              'temperatur': temp, 'beste_runde': best, 'top_features_gain_pct':
              {f: round(100 * g / total, 1) for f, g in top}, 'beispiel_ice615_muenchen': example,
              'zeilen': meta['zeilen'], 'splits': SPLITS}
    (REPORTS / 'metrics.json').write_text(json.dumps(report, ensure_ascii=False, indent=1))

    main_rows = [{'Verfahren': n, **{k: f'{v:.4f}' if np.isfinite(v) else '∞' for k, v in r.items()}}
                 for n, r in results.items()]
    md = [f'# Modellbewertung (automatisch erzeugt am {date.today():%d.%m.%Y})', '',
          f'Training {SPLITS["train"][0]}–{SPLITS["train"][1]} ({tr.height:,} Ankünfte) · '
          f'Validierung {SPLITS["val"][0]}–{SPLITS["val"][1]} ({va.height:,}) · '
          f'**Test {SPLITS["test"][0]}–{SPLITS["test"][1]} ({te.height:,})**. '
          f'Beste Runde {best}, Temperatur {temp:.3f}. Kleiner ist besser, außer bei accuracy.', '',
          '## Test: alle Verfahren', fmt_table(main_rows), '',
          '## Test: Modell gegen Baseline B nach Segment (RPS)', fmt_table(seg_rows), '',
          '## Kalibrierung von P(pünktlich) im Test', fmt_table(calib), '',
          '## Wichtigste Merkmale (Anteil am Gain)', fmt_table([{'Merkmal': f, 'Anteil': f'{100 * g / total:.1f} %'}
                                                          for f, g in top])]
    if example:
        md += ['', f'## Beispiel: ICE 615 → München Hbf, {example["fahrten"]} Fahrten im Test',
               fmt_table([{'Klasse': CLASS_NAMES[c], 'Modell (Mittel)': example['modell_mittel'][c],
                           'Historie (Mittel)': example['historie_mittel'][c],
                           'eingetreten': example['eingetreten'][c]} for c in range(N_CLASSES)])]
    (REPORTS / 'bewertung.md').write_text('\n'.join(md) + '\n')
    print('\n'.join(md), flush=True)
    print(f'\nBewertung fertig nach {time.time() - t0:.0f} s', flush=True)

    if final:
        everything = pl.concat([tr, va, te])
        maps_all = category_maps(everything)
        x_all, y_all = to_matrix(everything, maps_all), everything['label'].to_numpy()
        rounds = int(best * 1.1)  # etwas mehr Daten → etwas mehr Runden
        final_booster = train_lgbm(x_all, y_all, None, None, rounds=rounds)
        final_booster.save_model(MODELS / 'wsb-lgbm.txt')
        meta.update({'splits': {'train': (SPLITS['train'][0], SPLITS['test'][1])}, 'runden': rounds,
                     'kategorien': maps_all, 'zeilen': {'train': everything.height}})
        (MODELS / 'wsb-lgbm.json').write_text(json.dumps(meta, ensure_ascii=False, indent=1))
        print(f'Produktionsmodell gespeichert ({rounds} Runden, {time.time() - t0:.0f} s gesamt)', flush=True)


if __name__ == '__main__':
    main()
