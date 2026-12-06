import numpy as np
import pytest

from wsb.metrics import all_metrics, log_loss, rps
from wsb.model import delay_quantile, softmax


def test_rps_perfect_and_worst():
    y = np.array([0, 5])
    perfect = np.eye(6)[y]
    assert rps(perfect, y) == 0
    worst = np.eye(6)[[5, 0]]
    assert rps(worst, y) == pytest.approx(1.0)


def test_rps_rewards_near_misses():
    y = np.array([0])
    near, far = np.eye(6)[[1]], np.eye(6)[[4]]
    assert rps(near, y) < rps(far, y)


def test_log_loss_uniform():
    p = np.full((3, 6), 1 / 6)
    assert log_loss(p, np.array([0, 3, 5])) == pytest.approx(np.log(6))


def test_all_metrics_keys():
    p = softmax(np.random.default_rng(0).normal(size=(50, 6)))
    m = all_metrics(p, np.random.default_rng(1).integers(0, 6, 50))
    assert set(m) == {'log_loss', 'rps', 'brier_ueber_15', 'brier_ausfall', 'ece_puenktlich', 'accuracy'}


def test_softmax_rows_sum_to_one():
    p = softmax(np.array([[1.0, 2.0, 3.0, 0, 0, 0]]), t=1.3)
    assert p.sum() == pytest.approx(1.0)


@pytest.mark.parametrize('p, q, expected', [
    ([1, 0, 0, 0, 0, 0], 0.5, 3.0),          # sicher pünktlich: Mitte von 0–6
    ([0.5, 0.5, 0, 0, 0, 0], 0.75, 11.0),    # halb in 6–16
    ([0, 0, 0, 0, 1, 0], 0.5, 91.0),         # sicher > 60: Mitte von 61–121
    ([0.5, 0, 0, 0, 0, 0.5], 0.9, None),     # 50 % Ausfall: 90-%-Quantil gibt es nicht
])
def test_delay_quantile(p, q, expected):
    got = delay_quantile(np.array(p, dtype=float), q)
    assert got == (pytest.approx(expected) if expected is not None else None)
