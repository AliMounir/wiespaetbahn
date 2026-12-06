"""„Warum?“: SHAP-Beiträge des Modells zu Merkmalsgruppen zusammenfassen und mit echten Zahlen erklären.

Die Beiträge stammen aus LightGBM (`pred_contrib`, exakte TreeSHAP-Werte) für die Klasse „pünktlich“.
Negativ heißt: Dieses Merkmal macht Pünktlichkeit unwahrscheinlicher. Die Texte nennen nur Fakten aus der
Historie, den Sarkasmus liefert später die Textbank.
"""
from __future__ import annotations

import math

import numpy as np

from wsb.features import FEATURES

WOCHENTAGE = ['Sonntag', 'Montag', 'Dienstag', 'Mittwoch', 'Donnerstag', 'Freitag', 'Samstag']  # DuckDB: 0 = Sonntag

GROUP_TITLES = {
    'zug_halt': 'Dieser Zug an diesem Bahnhof',
    'fenster': 'Andere Züge zur gleichen Zeit',
    'zug': 'Dieser Zug auf der ganzen Strecke',
    'halt': 'Der Zielbahnhof',
    'netz': 'Lage im ganzen Netz',
    'tageszeit': 'Uhrzeit',
    'kalender': 'Wochentag und Feiertage',
    'strecke': 'Wie lange der Zug schon unterwegs ist',
    'zugart': 'Zugart',
}


def group_of(feature: str) -> str:
    for prefix in ('zug_halt', 'fenster', 'zug', 'halt', 'netz'):
        if feature.startswith(prefix + '_'):
            return prefix
    return {'eva': 'halt', 'hour': 'tageszeit', 'train_type': 'zugart', 'run_minutes': 'strecke',
            'stop_num': 'strecke', 'n_stops': 'strecke'}.get(feature, 'kalender' if feature in {
                'dow', 'month', 'is_weekend', 'hol_today', 'hol_tomorrow', 'hol_yesterday'} else 'sonstiges')


def _num(v) -> float | None:
    return None if v is None or (isinstance(v, float) and math.isnan(v)) else float(v)


def _shares(f: dict, prefix: str) -> dict[str, float] | None:
    p = [_num(f.get(f'{prefix}_p{c}')) for c in range(1, 6)]
    if any(v is None for v in p):
        return None
    return {'on_time': 100 * (1 - sum(p)), 'over_15': 100 * (p[1] + p[2] + p[3]), 'cancelled': 100 * p[4]}


def _text(group: str, f: dict, ctx: dict) -> str:
    train, station = ctx['train'], ctx['station']
    if group == 'zug_halt':
        s, n, mean = _shares(f, 'zug_halt_91'), int(f['zug_halt_91_n']), _num(f['zug_halt_91_mean_delay'])
        if not n or s is None:
            return (f'Für {train} gibt es in {station} noch keine eigene Historie (neuer oder umbenannter Zug). '
                    'Deshalb zählen ähnliche Züge zur gleichen Zeit.')
        return (f'{train} kam in den letzten 91 Tagen {n}-mal in {station} an: im Schnitt {mean or 0:.0f} Min. '
                f'zu spät, {s["over_15"]:.0f} % davon mehr als 15 Min.')
    if group == 'fenster':
        mean = _num(f['fenster_91_mean_delay'])
        if not f['fenster_91_n'] or mean is None:
            return f'Zu dieser Uhrzeit kommen in {station} sonst kaum Fernzüge an.'
        return (f'Fernzüge, die gegen {f["hour"]} Uhr in {station} ankommen: '
                f'im Schnitt {mean:.0f} Min. zu spät (letzte 91 Tage).')
    if group == 'zug':
        s, mean = _shares(f, 'zug_91'), _num(f['zug_91_mean_delay'])
        if s is None or mean is None:
            return f'Für {train} gibt es noch keine Streckenhistorie.'
        return (f'{train} auf der ganzen Strecke: im Schnitt {mean:.0f} Min. Verspätung je Halt, '
                f'{s["cancelled"]:.0f} % ausgefallene Halte (91 Tage).')
    if group == 'halt':
        s = _shares(f, 'halt_91')
        if s is None:
            return f'{station} hat noch keine Historie.'
        return f'{station}: {s["on_time"]:.0f} % der Fernzug-Ankünfte pünktlich (91 Tage).'
    if group == 'netz':
        s = _shares(f, 'netz_28')
        return f'Fernverkehr bundesweit im letzten Monat: {s["on_time"]:.0f} % pünktlich.' if s else 'Netzlage unbekannt.'
    if group == 'tageszeit':
        h = int(f['hour'])
        late = ' Späte Züge sammeln die Verspätungen des ganzen Tages ein.' if h >= 18 or h < 4 else ''
        return f'Ankunft gegen {h} Uhr.{late}'
    if group == 'kalender':
        parts = [WOCHENTAGE[int(f['dow'])]]
        if f['hol_today']:
            parts.append(f'Feiertag in {int(f["hol_today"])} Bundesländern')
        if f['hol_tomorrow']:
            parts.append('Tag vor einem Feiertag')
        if f['hol_yesterday'] and not f['hol_today']:
            parts.append('Tag nach einem Feiertag')
        return ', '.join(parts) + '.'
    if group == 'strecke':
        m = int(f['run_minutes'] or 0)
        return (f'Bei Ankunft ist der Zug schon {m // 60} h {m % 60:02d} Min. unterwegs '
                f'(Halt {f["stop_num"]} von {f["n_stops"]}).')
    if group == 'zugart':
        return f'Zugart {f["train_type"]}.'
    return ''


def explain(contrib_on_time: np.ndarray, features: dict, ctx: dict, top: int = 3) -> list[dict]:
    sums: dict[str, float] = {}
    for name, value in zip(FEATURES, contrib_on_time):
        g = group_of(name)
        if g != 'sonstiges':
            sums[g] = sums.get(g, 0.0) + float(value)
    ranked = sorted(sums.items(), key=lambda kv: -abs(kv[1]))[:top]
    return [{'group': g, 'title': GROUP_TITLES[g], 'effect': 'gegen Pünktlichkeit' if w < 0 else 'für Pünktlichkeit',
             'weight': round(w, 3), 'text': _text(g, features, ctx)} for g, w in ranked]
