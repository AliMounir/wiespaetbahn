"""Modell-Hilfen, die Training und API gemeinsam nutzen: Merkmalsmatrix, Wahrscheinlichkeiten, Minuten-Quantile."""
from __future__ import annotations

from typing import TYPE_CHECKING, Any

import numpy as np

from wsb.features import FEATURES

if TYPE_CHECKING:  # Polars braucht nur das Training, die API kommt ohne aus
    import polars as pl

# Minutenbereich je Verspätungsklasse (untere Grenze inklusive, obere exklusive). „fällt aus“ hat keinen.
CLASS_MINUTES = [(0, 6), (6, 16), (16, 31), (31, 61), (61, 121)]


def to_matrix(df: pl.DataFrame, category_maps: dict[str, dict[str, int]]) -> np.ndarray:
    """Merkmale in der Reihenfolge von FEATURES. Kategorien → Codes, unbekannte Werte → fehlt (NaN)."""
    import polars as pl

    cols = [pl.col(c).replace_strict(category_maps[c], default=None).cast(pl.Float32) if c in category_maps
            else pl.col(c).cast(pl.Float32) for c in FEATURES]
    return df.select(cols).to_numpy()


def rows_to_matrix(rows: list[dict[str, Any]], category_maps: dict[str, dict[str, int]]) -> np.ndarray:
    """Dasselbe wie `to_matrix`, aber für Zeilen als Dicts (Betrieb, ohne Polars). Ein Test prüft die Gleichheit."""
    out = np.full((len(rows), len(FEATURES)), np.nan, dtype=np.float32)
    for r, row in enumerate(rows):
        for j, c in enumerate(FEATURES):
            v = category_maps[c].get(row[c]) if c in category_maps else row[c]
            if v is not None:
                out[r, j] = float(v)
    return out


def softmax(z: np.ndarray, t: float = 1.0) -> np.ndarray:
    z = z / t
    z = z - z.max(axis=1, keepdims=True)
    e = np.exp(z)
    return e / e.sum(axis=1, keepdims=True)


def delay_quantile(p: np.ndarray, q: float) -> float | None:
    """Verspätung in Minuten, die mit Wahrscheinlichkeit q nicht überschritten wird.

    Innerhalb einer Klasse wird linear interpoliert. Liegt das Quantil im Bereich „fällt aus“
    (der Zug kommt mit Wahrscheinlichkeit 1 − q gar nicht an), gibt es keine Minutenzahl: None.
    """
    cum = 0.0
    for c, (lo, hi) in enumerate(CLASS_MINUTES):
        if p[c] > 0 and cum + p[c] >= q:
            return lo + (q - cum) / p[c] * (hi - lo)
        cum += p[c]
    return None
