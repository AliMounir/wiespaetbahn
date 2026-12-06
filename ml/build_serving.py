"""Alles bauen, was die API im Betrieb braucht → artifacts/ (wird ins Container-Image kopiert).

Aufruf (aus dem Projektordner, nach fetch_data.py und train.py --final):
    uv run python -I ml/build_serving.py

artifacts/
  serving.duckdb    Historien-Tabellen für den neuesten Stichtag, Verbindungen, letzte Fahrten, Bahnhöfe, Metadaten
  wsb-lgbm.txt      Produktionsmodell (aus models/)
  wsb-lgbm.json     Merkmale, Kategorien, Temperatur
  metrics.json      Bewertung auf den Testmonaten (für die Seite „Wie gut ist das Orakel?“)
"""
import json
import shutil
import time
from datetime import date, datetime, timezone
from pathlib import Path

import duckdb

from wsb.data import INTERIM_DIR
from wsb.features import build_events, create_history_tables, create_holiday_table

OUT = Path('artifacts')
DB = OUT / 'serving.duckdb'
RECENT_DAYS = 28   # Verbindungen und Fahrprofile: was im letzten Monat gefahren ist
HISTORY_RUNS = 30  # letzte Fahrten je Zug und Halt für das Historien-Diagramm


def main() -> None:
    t0 = time.time()
    OUT.mkdir(exist_ok=True)
    tmp = DB.with_suffix('.duckdb.part')
    tmp.unlink(missing_ok=True)
    con = duckdb.connect()  # erst im Speicher rechnen, am Ende nur die nötigen Tabellen in die Datei kopieren
    build_events(con, str(INTERIM_DIR / 'fv-*.parquet'))

    data_until = con.execute('SELECT max(day) FROM events').fetchall()[0][0]
    cutoff = date(data_until.year + (data_until.month == 12), data_until.month % 12 + 1, 1)
    print(f'Daten bis {data_until}, Stichtag für Prognosen {cutoff}', flush=True)

    create_history_tables(con, f"SELECT DATE '{cutoff}' AS cutoff")
    create_holiday_table(con, cutoff.year - 1, cutoff.year + 1)

    # Wie hält ein Zug normalerweise an einem Bahnhof? (Merkmale, die im Fahrplan stehen)
    con.execute(f"""
        CREATE TABLE stop_profile AS
        SELECT train_number, eva, mode(train_type) AS train_type, mode(station_name) AS station_name,
               mode(dest) AS dest, mode(hour) AS hour, mode(stop_num) AS stop_num, mode(n_stops) AS n_stops,
               median(run_minutes)::INT AS run_minutes, count(*) AS n_runs
        FROM events WHERE day >= DATE '{cutoff}' - INTERVAL {RECENT_DAYS} DAY AND day < DATE '{cutoff}'
        GROUP BY 1, 2""")

    # Direkte Verbindungen A → B, die im letzten Monat gefahren sind.
    con.execute(f"""
        CREATE TABLE connections AS
        WITH s AS (
            SELECT run_id, train_type, train_number, eva, station_name, train_line_station_num AS stop_num,
                   arrival_planned_time AS arr, departure_planned_time AS dep,
                   CAST(min(departure_planned_time) OVER (PARTITION BY run_id) AS DATE) AS run_day
            FROM stops)
        SELECT a.train_type, a.train_number,
               a.eva AS from_eva, a.station_name AS from_name, b.eva AS to_eva, b.station_name AS to_name,
               -- häufigstes Paar aus Abfahrt und Ankunft (getrennte Modi könnten nicht zusammenpassen)
               split_part(mode(strftime(a.dep, '%H:%M') || '|' || strftime(b.arr, '%H:%M')), '|', 1) AS dep_time,
               split_part(mode(strftime(a.dep, '%H:%M') || '|' || strftime(b.arr, '%H:%M')), '|', 2) AS arr_time,
               median(date_diff('minute', a.dep, b.arr))::INT AS travel_minutes,
               count(DISTINCT a.run_id) AS n_runs,
               list_sort(list(DISTINCT isodow(a.run_day))) AS weekdays,
               max(a.run_day) AS last_seen
        FROM s a JOIN s b ON a.run_id = b.run_id AND b.stop_num > a.stop_num
        WHERE a.dep IS NOT NULL AND b.arr IS NOT NULL AND b.arr > a.dep  -- einzelne Fahrten haben eine kaputte Halt-Nummerierung
          AND a.run_day >= DATE '{cutoff}' - INTERVAL {RECENT_DAYS} DAY AND a.run_day < DATE '{cutoff}'
        GROUP BY ALL""")

    # Die letzten Fahrten je Zug und Halt (für das Diagramm und für ehrliche Begründungen).
    con.execute(f"""
        CREATE TABLE recent_runs AS
        SELECT train_number, eva, day, strftime(t_plan, '%H:%M') AS arr_time, arr_delay, label
        FROM events WHERE day >= DATE '{cutoff}' - INTERVAL 91 DAY AND day < DATE '{cutoff}'
        QUALIFY row_number() OVER (PARTITION BY train_number, eva ORDER BY t_plan DESC) <= {HISTORY_RUNS}""")

    con.execute(f"""
        CREATE TABLE stations AS
        SELECT eva, mode(station_name) AS name, count(*) AS n_arrivals, count(DISTINCT train_number) AS n_trains
        FROM events WHERE day >= DATE '{cutoff}' - INTERVAL 91 DAY AND day < DATE '{cutoff}'
        GROUP BY 1""")

    model_meta = json.loads(Path('models/wsb-lgbm.json').read_text())
    meta = {'data_until': data_until.isoformat(), 'cutoff': cutoff.isoformat(),
            'built_at': datetime.now(timezone.utc).isoformat(timespec='seconds'),
            'model_created': model_meta['erstellt'], 'model_trained_on': model_meta['splits']['train']}
    con.execute('CREATE TABLE meta AS SELECT * FROM (VALUES (?)) t(json)', [json.dumps(meta)])

    keep = [t for (t,) in con.execute("SELECT table_name FROM duckdb_tables() WHERE database_name = 'memory'").fetchall()
            if t not in {'stops', 'runs', 'outage_hours', 'events', 'cutoffs'}]
    con.execute(f"ATTACH '{tmp}' AS out")
    for t in keep:
        con.execute(f'CREATE TABLE out.{t} AS SELECT * FROM memory.{t}')
    sizes = con.execute("SELECT table_name, estimated_size FROM duckdb_tables() WHERE database_name = 'out' ORDER BY 1").fetchall()
    con.execute('DETACH out')
    con.close()
    tmp.rename(DB)

    for f in ['wsb-lgbm.txt', 'wsb-lgbm.json']:
        shutil.copy(Path('models') / f, OUT / f)
    shutil.copy('ml/reports/metrics.json', OUT / 'metrics.json')
    print('Tabellen:', ', '.join(f'{n} ({s:,})' for n, s in sizes))
    print(f'{DB} {DB.stat().st_size / 1e6:.1f} MB · fertig in {time.time() - t0:.0f} s')


if __name__ == '__main__':
    main()
