"""LightGBM-Modell ohne LightGBM auswerten: Text-Modell einlesen, Rohwerte und exakte TreeSHAP-Beiträge berechnen.

Warum: Die API soll schlank sein (Serverless, schnelle Kaltstarts) und keine OpenMP-Systembibliothek brauchen.
Training und Bewertung nutzen weiter LightGBM. Ein Test vergleicht diese Implementierung mit LightGBM
(`predict(raw_score=True)` und `predict(pred_contrib=True)`) auf echten Zeilen, die Abweichung liegt bei ~1e-12.

Die Entscheidungsregeln und TreeSHAP folgen LightGBM (src/io/tree.cpp, include/LightGBM/tree.h).
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

K_ZERO_THRESHOLD = 1e-35            # LightGBM: kZeroThreshold
MISSING_NONE, MISSING_ZERO, MISSING_NAN = 0, 1, 2


@dataclass
class Tree:
    num_leaves: int
    split_feature: list[int]
    threshold: list[float]
    decision_type: list[int]
    left_child: list[int]
    right_child: list[int]
    leaf_value: list[float]
    leaf_count: list[float]
    internal_count: list[float]
    cat_boundaries: list[int]
    cat_threshold: list[int]

    def decision(self, x: list[float], node: int) -> int:
        """Nächster Knoten für den Merkmalsvektor x (Kind-Index, negativ = Blatt ~i)."""
        fval = x[self.split_feature[node]]
        dt = self.decision_type[node]
        if dt & 1:  # kategorial
            if math.isnan(fval) or int(fval) < 0:
                return self.right_child[node]
            cat = int(fval)
            idx = int(self.threshold[node])
            lo, hi = self.cat_boundaries[idx], self.cat_boundaries[idx + 1]
            word = cat // 32
            if word < hi - lo and (self.cat_threshold[lo + word] >> (cat % 32)) & 1:
                return self.left_child[node]
            return self.right_child[node]
        missing = (dt >> 2) & 3
        if math.isnan(fval) and missing != MISSING_NAN:
            fval = 0.0
        if ((missing == MISSING_ZERO and -K_ZERO_THRESHOLD <= fval <= K_ZERO_THRESHOLD)
                or (missing == MISSING_NAN and math.isnan(fval))):
            return self.left_child[node] if dt & 2 else self.right_child[node]
        return self.left_child[node] if fval <= self.threshold[node] else self.right_child[node]

    def predict(self, x: list[float]) -> float:
        if self.num_leaves == 1:
            return self.leaf_value[0]
        node = 0
        while node >= 0:
            node = self.decision(x, node)
        return self.leaf_value[~node]

    def _count(self, node: int) -> float:
        return self.internal_count[node] if node >= 0 else self.leaf_count[~node]

    def shap(self, x: list[float], phi: list[float]) -> None:
        """Addiert die exakten TreeSHAP-Beiträge (Lundberg et al., Algorithmus 2) dieses Baums zu phi."""
        if self.num_leaves > 1:
            self._shap(x, phi, 0, 0, [], 1.0, 1.0, -1)

    def _shap(self, x, phi, node, depth, parent_path, zero, one, feature) -> None:
        # Pfad-Elemente: [Merkmal, Anteil „Merkmal unbekannt“, Anteil „Merkmal bekannt“, Gewicht]
        path = [e[:] for e in parent_path[:depth]]
        path.append([feature, zero, one, 1.0 if depth == 0 else 0.0])
        for i in range(depth - 1, -1, -1):
            path[i + 1][3] += one * path[i][3] * (i + 1) / (depth + 1)
            path[i][3] = zero * path[i][3] * (depth - i) / (depth + 1)

        if node < 0:
            value = self.leaf_value[~node]
            for i in range(1, depth + 1):
                el = path[i]
                phi[el[0]] += _unwound_sum(path, depth, i) * (el[2] - el[1]) * value
            return

        split = self.split_feature[node]
        hot = self.decision(x, node)
        cold = self.right_child[node] if hot == self.left_child[node] else self.left_child[node]
        w = self._count(node)
        in_zero, in_one = 1.0, 1.0
        for k in range(depth + 1):
            if path[k][0] == split:  # Merkmal schon auf dem Pfad: alten Split zurücknehmen
                in_zero, in_one = path[k][1], path[k][2]
                _unwind(path, depth, k)
                depth -= 1
                break
        self._shap(x, phi, hot, depth + 1, path, self._count(hot) / w * in_zero, in_one, split)
        self._shap(x, phi, cold, depth + 1, path, self._count(cold) / w * in_zero, 0.0, split)


def _unwind(path: list[list], depth: int, k: int) -> None:
    one, zero = path[k][2], path[k][1]
    nxt = path[depth][3]
    for i in range(depth - 1, -1, -1):
        if one != 0:
            tmp = path[i][3]
            path[i][3] = nxt * (depth + 1) / ((i + 1) * one)
            nxt = tmp - path[i][3] * zero * (depth - i) / (depth + 1)
        else:
            path[i][3] = path[i][3] * (depth + 1) / (zero * (depth - i))
    for i in range(k, depth):
        path[i][0], path[i][1], path[i][2] = path[i + 1][0], path[i + 1][1], path[i + 1][2]


def _unwound_sum(path: list[list], depth: int, k: int) -> float:
    one, zero = path[k][2], path[k][1]
    nxt = path[depth][3]
    total = 0.0
    for i in range(depth - 1, -1, -1):
        if one != 0:
            tmp = nxt * (depth + 1) / ((i + 1) * one)
            total += tmp
            nxt = path[i][3] - tmp * zero * ((depth - i) / (depth + 1))
        else:
            total += (path[i][3] / zero) / ((depth - i) / (depth + 1))
    return total


class TreeModel:
    """Ein mehrklassiges LightGBM-Modell aus der Textdatei (`booster.save_model`)."""

    def __init__(self, path: Path):
        header, trees = _parse(Path(path).read_text())
        self.num_class = int(header['num_class'])
        self.per_iteration = int(header['num_tree_per_iteration'])
        self.num_features = int(header['max_feature_idx']) + 1
        self.feature_names = header['feature_names'].split()
        self.trees = trees

    def raw_scores(self, x: np.ndarray) -> np.ndarray:
        """Wie `booster.predict(x, raw_score=True)`: eine Zeile je Eingabe, eine Spalte je Klasse."""
        out = np.zeros((len(x), self.per_iteration))
        for r, row in enumerate(np.asarray(x, dtype=np.float64).tolist()):
            for t, tree in enumerate(self.trees):
                out[r, t % self.per_iteration] += tree.predict(row)
        return out

    def contributions(self, x: np.ndarray, cls: int) -> np.ndarray:
        """Wie `booster.predict(x, pred_contrib=True)` für eine Klasse, ohne die Basis-Spalte."""
        out = np.zeros((len(x), self.num_features))
        for r, row in enumerate(np.asarray(x, dtype=np.float64).tolist()):
            phi = [0.0] * self.num_features
            for tree in self.trees[cls::self.per_iteration]:
                tree.shap(row, phi)
            out[r] = phi
        return out


def _parse(text: str) -> tuple[dict[str, str], list[Tree]]:
    blocks = text.split('end of trees')[0].split('\n\n')
    header: dict[str, str] = {}
    trees: list[Tree] = []
    for block in blocks:
        kv = dict(line.split('=', 1) for line in block.strip().splitlines() if '=' in line)
        if not kv:
            continue
        if 'Tree' not in kv:
            header.update(kv)
            continue
        ints = lambda k: [int(v) for v in kv[k].split()] if kv.get(k) else []  # noqa: E731
        floats = lambda k: [float(v) for v in kv[k].split()] if kv.get(k) else []  # noqa: E731
        if 'is_linear' in kv and kv['is_linear'] != '0':
            raise ValueError('Lineare Bäume werden nicht unterstützt.')
        trees.append(Tree(
            num_leaves=int(kv['num_leaves']), split_feature=ints('split_feature'), threshold=floats('threshold'),
            decision_type=ints('decision_type'), left_child=ints('left_child'), right_child=ints('right_child'),
            leaf_value=floats('leaf_value'), leaf_count=floats('leaf_count'), internal_count=floats('internal_count'),
            cat_boundaries=ints('cat_boundaries'), cat_threshold=ints('cat_threshold')))
    if int(header.get('num_tree_per_iteration', 0)) <= 0 or not trees:
        raise ValueError('Kein gültiges LightGBM-Textmodell.')
    return header, trees
