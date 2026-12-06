"""Trainingstabelle bauen: alle Fernverkehrs-Monate → data/processed/features.parquet.

Aufruf (aus dem Projektordner):
    uv run python -I ml/build_features.py
"""
import time
from pathlib import Path

import duckdb

from wsb.data import FIRST_MONTH, INTERIM_DIR, months
from wsb.features import build_events, build_features

OUT = Path('data/processed/features.parquet')


def main() -> None:
    t0 = time.time()
    con = duckdb.connect()
    build_events(con, str(INTERIM_DIR / 'fv-*.parquet'))
    stats = con.execute("""
        SELECT (SELECT count(*) FROM stops) AS halte,
               (SELECT count(*) FROM runs) AS fahrten,
               (SELECT count(*) FROM runs WHERE no_realtime) AS fahrten_ohne_echtzeit,
               (SELECT count(*) FROM outage_hours) AS ausfall_stunden,
               (SELECT count(*) FROM events) AS ankuenfte""").fetchall()[0]
    print('Halte {:,} · Fahrten {:,} · davon ohne Echtzeit {:,} · Sammler-Ausfallstunden {:,} · Ankünfte {:,}'.format(*stats))

    first_target = months(FIRST_MONTH)[1]  # der erste Monat dient nur als Historie
    df = build_features(con, first_target)
    OUT.parent.mkdir(parents=True, exist_ok=True)
    df.write_parquet(OUT, compression='zstd')
    print(f'{df.height:,} Zeilen × {df.width} Spalten → {OUT} ({OUT.stat().st_size / 1e6:.0f} MB, {time.time() - t0:.0f} s)')
    print(df.group_by(df['day'].dt.strftime('%Y-%m').alias('monat')).len().sort('monat'))


if __name__ == '__main__':
    main()
