import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / 'services' / 'predictor'))

from app.reasons import GROUP_TITLES, group_of  # noqa: E402
from wsb.features import FEATURES  # noqa: E402


def test_every_feature_belongs_to_an_explainable_group():
    unexplained = [f for f in FEATURES if group_of(f) not in GROUP_TITLES]
    assert unexplained == ['full_coverage']  # konstant 1 im Betrieb, daher bewusst ohne Text


def test_prefixes_do_not_collide():
    assert group_of('zug_halt_91_n') == 'zug_halt'
    assert group_of('zug_91_n') == 'zug'
    assert group_of('halt_91_n') == 'halt'
