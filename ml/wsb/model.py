"""Modell-Hilfen, die Training und API gemeinsam nutzen: Merkmalsmatrix, Wahrscheinlichkeiten, Minuten-Quantile."""
from __future__ import annotations

import numpy as np
import polars as pl

from wsb.features import FEATURES

# Minutenbereich je Verspätungsklasse (untere Grenze inklusive, obere exklusive). „fällt aus“ hat keinen.
CLASS_MINUTES = [(0, 6), (6, 16), (16, 31), (31, 61), (61, 121)]


def to_matrix(df: pl.DataFrame, category_maps: dict[str, dict[str, int]]) -> np.ndarray:
    """Merkmale in der Reihenfolge von FEATURES. Kategorien → Codes, unbekannte Werte → fehlt (NaN)."""
    cols = [pl.col(c).replace_strict(category_maps[c], default=None).cast(pl.Float32) if c in category_maps
            else pl.col(c).cast(pl.Float32) for c in FEATURES]
    return df.select(cols).to_numpy()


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
