"""Rohdaten laden und auf den Fernverkehr reduzieren.

Quelle: piebro/deutsche-bahn-data auf Hugging Face (CC BY 4.0, Daten: Deutsche Bahn).
Eine Monatsdatei enthält alle Halte aller Züge. Wir behalten nur den Fernverkehr und ergänzen
den Fahrt-Schlüssel und die selbst berechneten Verspätungen (siehe docs/datenqualitaet.md).
"""
from __future__ import annotations

import shutil
import urllib.request
from datetime import date
from pathlib import Path

import duckdb

HF_BASE = 'https://huggingface.co/datasets/piebro/deutsche-bahn-data/resolve/main/monthly_processed_data'
FERNVERKEHR = ('ICE', 'IC', 'EC', 'ECE', 'RJ', 'RJX', 'NJ', 'EN', 'TGV')
FIRST_MONTH = '2024-07'
# Ab diesem Monat enthält der Datensatz alle Bahnhöfe, davor nur die ~100 größten.
FULL_COVERAGE_FROM = '2025-11'

RAW_DIR = Path('data/raw')
INTERIM_DIR = Path('data/interim')


def months(first: str = FIRST_MONTH, last: str | None = None) -> list[str]:
    """Alle Monate 'YYYY-MM' von first bis last (Standard: Vormonat von heute)."""
    if last is None:
        t = date.today()
        last = f'{t.year - (t.month == 1)}-{(t.month - 2) % 12 + 1:02d}'
    y, m = map(int, first.split('-'))
    ly, lm = map(int, last.split('-'))
    out = []
    while (y, m) <= (ly, lm):
        out.append(f'{y}-{m:02d}')
        y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return out


def fv_select_sql(source: str) -> str:
    """SQL, das aus einer Monatsdatei den Fernverkehr samt Fahrt-Schlüssel und Verspätungen holt."""
    types = ', '.join(f"'{t}'" for t in FERNVERKEHR)
    return f"""
        SELECT *,
               regexp_replace(id, '-[0-9]+$', '')                                 AS run_id,
               date_diff('minute', arrival_planned_time, arrival_change_time)     AS arr_delay,
               date_diff('minute', departure_planned_time, departure_change_time) AS dep_delay
        FROM read_parquet('{source}')
        WHERE train_type IN ({types})"""


def interim_path(month: str) -> Path:
    return INTERIM_DIR / f'fv-{month}.parquet'


def download(month: str, dest_dir: Path = RAW_DIR) -> Path:
    """Lädt eine Monatsdatei herunter (erst in eine .part-Datei, dann umbenennen)."""
    dest_dir.mkdir(parents=True, exist_ok=True)
    dest = dest_dir / f'data-{month}.parquet'
    if dest.exists():
        return dest
    tmp = dest.with_suffix('.parquet.part')
    req = urllib.request.Request(f'{HF_BASE}/data-{month}.parquet', headers={'User-Agent': 'wiespaetbahn-data-fetch'})
    with urllib.request.urlopen(req, timeout=60) as resp, open(tmp, 'wb') as f:
        shutil.copyfileobj(resp, f, length=8 * 1024 * 1024)
    tmp.rename(dest)
    return dest


def filter_fv(raw: Path, month: str) -> Path:
    """Schreibt den Fernverkehrs-Auszug einer Monatsdatei nach data/interim/."""
    out = interim_path(month)
    out.parent.mkdir(parents=True, exist_ok=True)
    tmp = out.with_suffix('.parquet.part')
    con = duckdb.connect()
    con.execute(f"COPY ({fv_select_sql(str(raw))}) TO '{tmp}' (FORMAT parquet, COMPRESSION zstd)")
    con.close()
    tmp.rename(out)
    return out
