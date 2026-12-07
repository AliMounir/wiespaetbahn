"""Zielgröße und Merkmale für die Vorab-Prognose („Wie spät kommt Zug X morgen an Halt B an?“).

Grundregel gegen Leakage: Für eine Ankunft im Monat M nutzen alle Historien-Merkmale nur Daten
**vor dem 1. Tag von M**. Genau so ist es auch im Betrieb, denn der Datensatz erscheint monatlich.
Ein Zug am 30. eines Monats sieht also eine bis zu 30 Tage alte Historie. Das ist ehrlich, aber
etwas pessimistisch.

Eine Zeile = eine geplante Ankunft eines Fernzugs an einem Halt (nicht der Starthalt).
"""
from __future__ import annotations

from datetime import date
from typing import TYPE_CHECKING

import duckdb

from wsb.data import FULL_COVERAGE_FROM

if TYPE_CHECKING:  # Polars und holidays braucht nur das Training, die API kommt ohne aus
    import polars as pl

CLASS_NAMES = ['pünktlich (<6)', '6–15', '16–30', '31–60', '>60', 'fällt aus']
N_CLASSES = len(CLASS_NAMES)

# Historien-Schlüssel: Name → Spalten. Von sehr speziell bis ganz allgemein, damit das Modell
# nach dem Fahrplanwechsel (neue Zugnummern) auf Zeitfenster und Bahnhof ausweichen kann.
HISTORY_KEYS: dict[str, list[str]] = {
    'zug_halt': ['train_number', 'eva'],          # dieser Zug an diesem Halt
    'fenster': ['eva', 'dest', 'hour'],           # gleicher Halt, gleiche Richtung, gleiche Stunde
    'zug': ['train_number'],                      # dieser Zug auf der ganzen Strecke
    'halt': ['eva'],                              # dieser Bahnhof insgesamt
    'netz': [],                                   # das ganze Fernverkehrsnetz
}
WINDOWS = (28, 91)  # Tage vor dem Stichtag
HIST_STATS = ['n'] + [f'p{c}' for c in range(1, N_CLASSES)] + ['mean_delay']

CATEGORICAL = ['train_type', 'eva']
CALENDAR = ['hour', 'dow', 'month', 'is_weekend', 'hol_today', 'hol_tomorrow', 'hol_yesterday']
STATIC = ['stop_num', 'n_stops', 'run_minutes', 'full_coverage']


def history_feature_names() -> list[str]:
    return [f'{k}_{w}_{s}' for k in HISTORY_KEYS for w in WINDOWS for s in HIST_STATS]


FEATURES = CATEGORICAL + CALENDAR + STATIC + history_feature_names()


def holiday_table(first_year: int, last_year: int) -> pl.DataFrame:
    """Je Tag: in wie vielen Bundesländern ist Feiertag (0–16)? Fängt auch regionale Feiertage ab."""
    import holidays
    import polars as pl

    years = range(first_year, last_year + 1)
    per_state = [holidays.Germany(years=years, subdiv=s) for s in holidays.Germany.subdivisions]
    days = pl.date_range(date(first_year, 1, 1), date(last_year, 12, 31), eager=True)
    counts = [sum(d in h for h in per_state) for d in days]
    return pl.DataFrame({'day': days, 'hol_states': counts})


def build_events(con: duckdb.DuckDBPyConnection, interim_glob: str) -> None:
    """Liest alle Fernverkehrs-Monate, bereinigt sie und legt die Tabelle `events` an."""
    # 1) Monate zusammenführen. Halte an der Monatsgrenze stehen in zwei Dateien → nach id deduplizieren
    #    und die Zeile aus der Datei des passenden Monats behalten.
    con.execute(f"""
        CREATE OR REPLACE TABLE stops AS
        SELECT * EXCLUDE (filename, file_month) FROM (
            SELECT *, regexp_extract(filename, 'fv-([0-9]{{4}}-[0-9]{{2}})', 1) AS file_month
            FROM read_parquet('{interim_glob}', filename = true, union_by_name = true))
        QUALIFY row_number() OVER (
            PARTITION BY id
            ORDER BY (file_month = strftime(coalesce(arrival_planned_time, departure_planned_time), '%Y-%m')) DESC,
                     file_month DESC) = 1""")
    # 2) Fahrten: Start, Anzahl Halte, „lauter Nullen ohne Ausfall“ (= vermutlich keine Echtzeitdaten).
    con.execute("""
        CREATE OR REPLACE TABLE runs AS
        SELECT run_id, count(*) AS n_stops, min(departure_planned_time) AS run_start,
               (count(*) >= 3
                AND bool_and(coalesce(arr_delay, 0) = 0 AND coalesce(dep_delay, 0) = 0)
                AND NOT bool_or(coalesce(arrival_is_canceled, false) OR coalesce(departure_is_canceled, false))
               ) AS no_realtime
        FROM stops GROUP BY 1""")
    # 3) Stunden, in denen der Sammler offensichtlich ausgefallen ist (< 50 % des üblichen Volumens).
    con.execute("""
        CREATE OR REPLACE TABLE outage_hours AS
        WITH h AS (SELECT date_trunc('hour', coalesce(departure_planned_time, arrival_planned_time)) AS hr,
                          count(*) AS n FROM stops GROUP BY 1),
             m AS (SELECT strftime(hr, '%Y-%m') AS ym, hour(hr) AS hh, median(n) AS med FROM h GROUP BY 1, 2)
        SELECT hr FROM h JOIN m ON strftime(h.hr, '%Y-%m') = m.ym AND hour(h.hr) = m.hh
        WHERE n < 0.5 * med AND med >= 150""")
    # 4) Ankünfte mit Zielklasse.
    con.execute("""
        CREATE OR REPLACE TABLE events AS
        SELECT s.id, s.run_id, s.train_type, s.train_number, s.eva, s.station_name,
               s.final_destination_station AS dest, s.train_line_station_num AS stop_num, r.n_stops,
               s.arrival_planned_time AS t_plan,
               -- Betriebstag = Starttag der Fahrt. So landen alle Halte einer Fahrt im selben Monat, und eine
               -- Fahrt über Mitternacht am Monatsersten sieht ihre eigenen früheren Halte nicht als „Historie“.
               CAST(coalesce(r.run_start, s.arrival_planned_time) AS DATE) AS day,
               hour(s.arrival_planned_time) AS hour,
               date_diff('minute', r.run_start, s.arrival_planned_time) AS run_minutes,
               s.arr_delay,
               CASE WHEN coalesce(s.arrival_is_canceled, false) THEN 5
                    WHEN s.arr_delay < 6 THEN 0 WHEN s.arr_delay <= 15 THEN 1 WHEN s.arr_delay <= 30 THEN 2
                    WHEN s.arr_delay <= 60 THEN 3 ELSE 4 END AS label
        FROM stops s JOIN runs r USING (run_id)
        WHERE s.arrival_planned_time IS NOT NULL
          AND NOT r.no_realtime
          AND date_trunc('hour', coalesce(s.departure_planned_time, s.arrival_planned_time))
              NOT IN (SELECT hr FROM outage_hours)""")


def _history_sql(key: str, cols: list[str], window: int) -> str:
    sel = ''.join(f'e.{c}, ' for c in cols)
    shares = ', '.join(f'sum((e.label = {c})::INT) / count(*) AS {key}_{window}_p{c}' for c in range(1, N_CLASSES))
    return f"""
        SELECT c.cutoff, {sel}
               count(*) AS {key}_{window}_n, {shares},
               avg(least(e.arr_delay, 180)) FILTER (WHERE e.label < 5) AS {key}_{window}_mean_delay
        FROM cutoffs c JOIN events e
          ON e.day >= c.cutoff - INTERVAL {window} DAY AND e.day < c.cutoff
        GROUP BY ALL"""


# Spalten, die eine Eingabetabelle (Training: `events`, Betrieb: die Anfrage) haben muss.
INPUT_COLUMNS = ['day', 'hour', 'train_type', 'eva', 'train_number', 'dest', 'stop_num', 'n_stops', 'run_minutes']


def create_history_tables(con: duckdb.DuckDBPyConnection, cutoffs_sql: str) -> None:
    """Legt die Historien-Tabellen h_<schlüssel>_<fenster> für alle Stichtage aus `cutoffs_sql` an.

    Quelle ist die Tabelle `events`. Im Training gibt es einen Stichtag pro Monat, im Betrieb nur den neuesten.
    """
    con.execute(f'CREATE OR REPLACE TABLE cutoffs AS {cutoffs_sql}')
    for key, cols in HISTORY_KEYS.items():
        for w in WINDOWS:
            con.execute(f'CREATE OR REPLACE TABLE h_{key}_{w} AS {_history_sql(key, cols, w)}')


def create_holiday_table(con: duckdb.DuckDBPyConnection, first_year: int, last_year: int) -> None:
    con.register('hol_df', holiday_table(first_year, last_year))
    con.execute('CREATE OR REPLACE TABLE hol AS SELECT * FROM hol_df')
    con.unregister('hol_df')


def feature_sql(source: str, cutoff_expr: str) -> str:
    """Das EINE SQL, das aus Eingabezeilen Merkmale macht. Training und Betrieb rufen genau dieses SQL auf.

    source: Tabelle mit den Spalten aus INPUT_COLUMNS (Alias e).
    cutoff_expr: welcher Stichtag gilt, z. B. date_trunc('month', e.day)::DATE im Training
                 oder DATE '2026-12-01' im Betrieb.
    """
    joins, selects = [], []
    for key, cols in HISTORY_KEYS.items():
        for w in WINDOWS:
            alias = f'h_{key}_{w}'
            on = ' AND '.join([f'{alias}.cutoff = {cutoff_expr}'] + [f'{alias}.{c} = e.{c}' for c in cols])
            joins.append(f'LEFT JOIN {alias} ON {on}')
            # Fehlende Historie heißt „0 Fahrten gesehen“. Die Anteile bleiben dann leer (NULL → NaN).
            selects += [f'coalesce({alias}.{key}_{w}_n, 0) AS {key}_{w}_n' if s == 'n' else f'{alias}.{key}_{w}_{s}'
                        for s in HIST_STATS]
    return f"""
        SELECT e.*,
               dayofweek(e.day) AS dow, month(e.day) AS month, (dayofweek(e.day) IN (0, 6))::INT AS is_weekend,
               h0.hol_states AS hol_today, h1.hol_states AS hol_tomorrow, hm.hol_states AS hol_yesterday,
               (e.day >= DATE '{FULL_COVERAGE_FROM}-01')::INT AS full_coverage,
               {', '.join(selects)}
        FROM {source} e
        LEFT JOIN hol h0 ON h0.day = e.day
        LEFT JOIN hol h1 ON h1.day = e.day + 1
        LEFT JOIN hol hm ON hm.day = e.day - 1
        {' '.join(joins)}"""


def build_features(con: duckdb.DuckDBPyConnection, first_target_month: str) -> pl.DataFrame:
    """Merkmale für alle Ankünfte ab `first_target_month` (Monate davor dienen nur als Historie)."""
    create_history_tables(con, "SELECT DISTINCT date_trunc('month', day)::DATE AS cutoff FROM events")
    years = con.execute('SELECT year(min(day)), year(max(day)) + 1 FROM events').fetchall()[0]
    create_holiday_table(con, *years)
    sql = feature_sql('events', "date_trunc('month', e.day)::DATE")
    return con.sql(f"SELECT * FROM ({sql}) WHERE day >= DATE '{first_target_month}-01' ORDER BY t_plan, id").pl()
