"""Bewertungsmaße für Wahrscheinlichkeitsprognosen über geordnete Verspätungsklassen.

p: Array (n, K) mit Wahrscheinlichkeiten je Klasse, y: Array (n,) mit der wahren Klasse 0..K-1.
Für den RPS behandeln wir „fällt aus“ als schlechteste Klasse (aus Fahrgastsicht schlimmer als > 60 Min.).
"""
from __future__ import annotations

import numpy as np

EPS = 1e-15


def log_loss(p: np.ndarray, y: np.ndarray) -> float:
    return float(-np.mean(np.log(np.clip(p[np.arange(len(y)), y], EPS, 1.0))))


def rps(p: np.ndarray, y: np.ndarray) -> float:
    """Ranked Probability Score: bestraft Prognosen stärker, je weiter sie von der wahren Klasse weg liegen."""
    k = p.shape[1]
    cum_p = np.cumsum(p, axis=1)
    cum_y = (np.arange(k)[None, :] >= y[:, None]).astype(float)
    return float(np.mean(np.sum((cum_p - cum_y) ** 2, axis=1) / (k - 1)))


def brier(p_event: np.ndarray, y_event: np.ndarray) -> float:
    return float(np.mean((p_event - y_event) ** 2))


def accuracy(p: np.ndarray, y: np.ndarray) -> float:
    return float(np.mean(p.argmax(axis=1) == y))


def reliability(p_event: np.ndarray, y_event: np.ndarray, bins: int = 10) -> tuple[float, list[dict]]:
    """Kalibrierung: Expected Calibration Error und Tabelle „vorhergesagt vs. eingetreten“ je Bereich."""
    edges = np.linspace(0, 1, bins + 1)
    idx = np.clip(np.digitize(p_event, edges) - 1, 0, bins - 1)
    rows, ece = [], 0.0
    for b in range(bins):
        m = idx == b
        if not m.any():
            continue
        pred, obs = float(p_event[m].mean()), float(y_event[m].mean())
        ece += m.mean() * abs(pred - obs)
        rows.append({'bereich': f'{edges[b]:.1f}–{edges[b + 1]:.1f}', 'n': int(m.sum()),
                     'vorhergesagt': round(pred, 3), 'eingetreten': round(obs, 3)})
    return float(ece), rows


def all_metrics(p: np.ndarray, y: np.ndarray) -> dict[str, float]:
    late15 = (y >= 2) & (y <= 4)
    return {
        'log_loss': log_loss(p, y),
        'rps': rps(p, y),
        'brier_ueber_15': brier(p[:, 2:5].sum(axis=1), late15.astype(float)),
        'brier_ausfall': brier(p[:, 5], (y == 5).astype(float)),
        'ece_puenktlich': reliability(p[:, 0], (y == 0).astype(float))[0],
        'accuracy': accuracy(p, y),
    }
