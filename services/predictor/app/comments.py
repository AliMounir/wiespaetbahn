"""Sarkastischer Kommentar zur Prognose, aus einer vorab geschriebenen Textbank (keine Live-KI).

Die Stimmung folgt fest aus der vorhergesagten Verteilung. Welcher Text gewählt wird, hängt nur von
Zug, Ziel, Datum und Stimmung ab: dieselbe Anfrage bekommt immer denselben Text.
Verteilung der Stimmungen auf einer Stichprobe aus Nov. 2026: spät 24 %, sehr spät 23 %, Münzwurf 22 %,
zuversichtlich 19 %, pünktlich 11 %, Ausfall 2 %.
"""
from __future__ import annotations

import hashlib
import json
import string
from functools import cache
from pathlib import Path

PLATZHALTER = {'zug', 'start', 'ziel', 'plan', 'real'}
AUSFALL_AB = 0.12          # gut dreimal die übliche Ausfallquote (~4 %)
SEHR_SPAET_UEBER_15 = 0.40  # P(> 15 Min.) ab hier gilt der Zug als „sehr spät“
SEHR_SPAET_MEDIAN = 15


@cache
def textbank() -> dict:
    return json.loads((Path(__file__).with_name('textbank.json')).read_text(encoding='utf-8'))['stimmungen']


def mood(p_on_time: float, p_over_15: float, p_cancelled: float, median_delay_min: float | None) -> str:
    if p_cancelled >= AUSFALL_AB:
        return 'ausfall'
    if median_delay_min is None or median_delay_min > SEHR_SPAET_MEDIAN or p_over_15 >= SEHR_SPAET_UEBER_15:
        return 'sehr_spaet'
    if p_on_time >= 0.75:
        return 'puenktlich'
    if p_on_time >= 0.60:
        return 'zuversichtlich'
    if p_on_time >= 0.45:
        return 'muenzwurf'
    return 'spaet'


def placeholders(template: str) -> set[str]:
    return {name for _, name, _, _ in string.Formatter().parse(template) if name is not None}


def comment(key: str, values: dict[str, str], stimmung: str) -> dict:
    """`key` macht die Auswahl stabil (z. B. Zug|Ziel|Datum). `values` füllt die Platzhalter."""
    eintrag = textbank()[stimmung]
    texte = eintrag['texte']
    idx = int.from_bytes(hashlib.sha256(f'{key}|{stimmung}'.encode()).digest()[:4], 'big') % len(texte)
    return {'mood': stimmung, 'title': eintrag['titel'], 'text': texte[idx].format(**values)}
