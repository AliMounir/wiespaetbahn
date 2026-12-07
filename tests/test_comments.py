"""Textbank: Regeln für die vorab geschriebenen Kommentare."""
import re

import pytest

from app.comments import PLATZHALTER, comment, mood, placeholders, textbank

WERTE = {'zug': 'ICE 615', 'start': 'Stuttgart Hbf', 'ziel': 'München Hbf', 'plan': '00:29', 'real': '00:41'}
ALLE = [(s, t) for s, e in textbank().items() for t in e['texte']]


def test_every_mood_has_enough_texts():
    for name, eintrag in textbank().items():
        assert eintrag['titel'] and len(eintrag['texte']) >= 6, name
        assert len(set(eintrag['texte'])) == len(eintrag['texte']), f'Doppelter Text in {name}'


@pytest.mark.parametrize('stimmung,text', ALLE)
def test_templates_contain_no_numbers(stimmung, text):
    assert not re.search(r'\d', text), 'Zahlen kommen nur aus dem Modell, nie aus der Textbank'


@pytest.mark.parametrize('stimmung,text', ALLE)
def test_placeholders_are_known_and_fill(stimmung, text):
    assert placeholders(text) <= PLATZHALTER
    assert '{' not in text.format(**WERTE)


def test_cancellation_texts_do_not_promise_an_arrival_time():
    for text in textbank()['ausfall']['texte']:
        assert not placeholders(text) & {'real', 'plan'}


def test_choice_is_deterministic_and_varies():
    a = comment('615|München Hbf|2026-12-12', WERTE, 'spaet')
    assert a == comment('615|München Hbf|2026-12-12', WERTE, 'spaet')
    texte = {comment(f'615|München Hbf|2026-12-{d:02d}', WERTE, 'spaet')['text'] for d in range(1, 29)}
    assert len(texte) >= 4


@pytest.mark.parametrize('args,erwartet', [
    ((0.80, 0.05, 0.02, 0), 'puenktlich'),
    ((0.65, 0.10, 0.03, 2), 'zuversichtlich'),
    ((0.50, 0.20, 0.04, 5), 'muenzwurf'),
    ((0.30, 0.30, 0.04, 9), 'spaet'),
    ((0.25, 0.45, 0.04, 12), 'sehr_spaet'),
    ((0.20, 0.30, 0.05, 22), 'sehr_spaet'),
    ((0.60, 0.10, 0.15, 3), 'ausfall'),
    ((0.10, 0.10, 0.60, None), 'ausfall'),
])
def test_mood_thresholds(args, erwartet):
    assert mood(*args) == erwartet
