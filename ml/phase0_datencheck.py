"""Phase 0: Datencheck für WieSpätBahn.

Prüft eine oder mehrere Monatsdateien aus piebro/deutsche-bahn-data (CC BY 4.0) darauf,
ob sie für eine Verspätungsprognose im Fernverkehr taugen.

Aufruf (aus dem Projektordner; braucht die Rohdateien, die fetch_data.py normalerweise löscht):
    uv run python -I ml/fetch_data.py 2025-10 2026-11 --keep-raw
    uv run python -I ml/phase0_datencheck.py data/raw/data-2025-10.parquet data/raw/data-2026-11.parquet

Erkenntnisse zur Datenstruktur (geprüft am 06.12.2026):
- `delay_in_min` ist die ABFAHRTS-Verspätung, wenn es eine Abfahrt gibt, sonst die Ankunftsverspätung.
  Für die Ankunft am Ziel rechnen wir deshalb selbst: arrival_change_time - arrival_planned_time.
- `train_line_ride_id` ist ein wiederkehrendes Zugmuster, KEINE einzelne Fahrt.
  Eine einzelne Fahrt (Zug an einem Tag) = `id` ohne das letzte Segment (Halt-Index).
"""
import sys
from pathlib import Path

import duckdb
import polars as pl

FERNVERKEHR = ('ICE', 'IC', 'EC', 'ECE', 'RJ', 'RJX', 'NJ', 'EN', 'TGV')
FV_SQL = ', '.join(f"'{t}'" for t in FERNVERKEHR)


def show(title: str, df: pl.DataFrame) -> None:
    print(f'\n### {title}')
    with pl.Config(tbl_rows=-1, tbl_cols=-1, fmt_str_lengths=45, tbl_width_chars=220,
                   tbl_hide_dataframe_shape=True, tbl_hide_column_data_types=True):
        print(df)


def check(path: str) -> None:
    con = duckdb.connect()
    con.execute(f"CREATE VIEW d AS SELECT * FROM read_parquet('{path}')")
    con.execute(f"""
        CREATE TEMP TABLE fv AS
        SELECT *,
               regexp_replace(id, '-[0-9]+$', '')                                   AS run_id,
               date_diff('minute', arrival_planned_time, arrival_change_time)       AS arr_delay,
               date_diff('minute', departure_planned_time, departure_change_time)   AS dep_delay
        FROM d WHERE train_type IN ({FV_SQL})""")
    q = lambda sql: con.sql(sql).pl()  # noqa: E731

    print(f'\n\n======== {Path(path).name} ========')
    show('1. Umfang: alle Züge vs. Fernverkehr', q(f"""
        SELECT (SELECT count(*) FROM d) AS halte_gesamt,
               count(*) AS halte_fv,
               round(100.0 * count(*) / (SELECT count(*) FROM d), 1) AS pct_fv,
               count(DISTINCT run_id) AS fahrten_fv,
               count(DISTINCT station_name) AS bahnhoefe_fv,
               min(coalesce(departure_planned_time, arrival_planned_time)) AS von,
               max(coalesce(departure_planned_time, arrival_planned_time)) AS bis
        FROM fv"""))

    show('2. Semantik der Verspätung (Anteile, 1.0 = 100 %)', q("""
        SELECT avg((delay_in_min = coalesce(dep_delay, arr_delay))::INT)              AS delay_ist_abfahrt_sonst_ankunft,
               avg((arrival_planned_time IS NOT NULL AND arrival_change_time IS NULL)::INT) AS ankunft_ohne_istzeit,
               avg((arr_delay = 0)::INT)                                              AS ankunft_exakt_0,
               avg((NOT has_plan_record)::INT)                                        AS ohne_planeintrag,
               avg(arrival_is_canceled::INT)                                          AS ankunft_ausgefallen,
               avg(departure_is_canceled::INT)                                        AS abfahrt_ausgefallen
        FROM fv"""))

    show('3. Ankunftsverspätung Fernverkehr (ohne Ausfälle), alle Halte', q("""
        SELECT CASE WHEN arr_delay < 0 THEN 'a: zu früh' WHEN arr_delay < 6 THEN 'b: 0-5 (pünktlich)'
                    WHEN arr_delay < 16 THEN 'c: 6-15' WHEN arr_delay < 31 THEN 'd: 16-30'
                    WHEN arr_delay < 61 THEN 'e: 31-60' ELSE 'f: >60' END AS klasse,
               count(*) AS n, round(100.0 * count(*) / sum(count(*)) OVER (), 1) AS pct
        FROM fv WHERE arr_delay IS NOT NULL AND NOT coalesce(arrival_is_canceled, false)
        GROUP BY 1 ORDER BY 1"""))

    show('4. Pünktlichkeit (< 6 Min. Ankunft) je Zugtyp', q("""
        SELECT train_type, count(*) AS ankuenfte,
               round(100 * avg((arr_delay < 6)::INT), 1) AS pct_puenktlich,
               round(100 * avg(arrival_is_canceled::INT), 1) AS pct_ausfall
        FROM fv WHERE arrival_planned_time IS NOT NULL
        GROUP BY 1 ORDER BY ankuenfte DESC"""))

    show('5. Lücken: Tage mit auffällig wenigen Fernverkehrs-Halten', q("""
        WITH t AS (SELECT CAST(coalesce(departure_planned_time, arrival_planned_time) AS DATE) AS tag,
                          count(*) AS halte FROM fv GROUP BY 1)
        SELECT tag, halte, round(halte / (SELECT median(halte) FROM t), 2) AS anteil_vom_median
        FROM t WHERE halte < 0.8 * (SELECT median(halte) FROM t) ORDER BY tag"""))

    show('6. Beispiel: Fernzüge Stuttgart Hbf → München Hbf ab 19 Uhr, mit ≥ 10 Fahrten', q("""
        WITH sm AS (
            SELECT a.train_type || ' ' || a.train_number AS zug, a.departure_planned_time AS ab_plan,
                   b.arr_delay AS an_delay, b.arrival_is_canceled AS an_ausfall
            FROM fv a JOIN fv b ON a.run_id = b.run_id AND b.train_line_station_num > a.train_line_station_num
            WHERE a.station_name = 'Stuttgart Hbf' AND b.station_name = 'München Hbf')
        SELECT zug, strftime(min(ab_plan), '%H:%M') AS ab, count(*) AS fahrten,
               round(100 * avg((an_delay < 6)::INT)) AS pct_puenktlich,
               median(an_delay) AS median_min, round(quantile_cont(an_delay, 0.9)) AS p90_min,
               sum(an_ausfall::INT) AS ausfaelle
        FROM sm WHERE hour(ab_plan) >= 19 GROUP BY zug HAVING count(*) >= 10 ORDER BY ab"""))

    # Ist "0 Minuten" echt oder eine fehlende Meldung? Komplette Fahrten mit lauter Nullen sind verdächtig.
    con.execute("""
        CREATE TEMP TABLE runs AS
        SELECT run_id, count(*) AS halte,
               sum((coalesce(arr_delay, 0) = 0 AND coalesce(dep_delay, 0) = 0)::INT) AS null_halte,
               bool_or(arrival_is_canceled OR departure_is_canceled) AS hat_ausfall
        FROM fv GROUP BY 1""")
    show('8. Fahrten (≥ 3 Halte), bei denen JEDER Halt exakt 0 Min. hat', q("""
        SELECT sum((halte >= 3)::INT) AS fahrten_3plus,
               sum((halte >= 3 AND null_halte = halte AND NOT hat_ausfall)::INT) AS alles_0_ohne_ausfall,
               round(100.0 * sum((halte >= 3 AND null_halte = halte AND NOT hat_ausfall)::INT)
                     / sum((halte >= 3)::INT), 2) AS pct
        FROM runs"""))

    show('9. Verteilung um 0 Minuten (Ankünfte ohne Ausfall)', q("""
        SELECT arr_delay AS minuten, count(*) AS n FROM fv
        WHERE arr_delay BETWEEN -3 AND 5 AND NOT arrival_is_canceled GROUP BY 1 ORDER BY 1"""))

    show('10. Lücken: Stunden mit < 50 % des üblichen Volumens dieser Tageszeit (nur Stunden mit Median ≥ 150 Halten)', q("""
        WITH h AS (SELECT date_trunc('hour', coalesce(departure_planned_time, arrival_planned_time)) AS stunde,
                          count(*) AS n FROM fv GROUP BY 1),
             m AS (SELECT hour(stunde) AS hh, median(n) AS med FROM h GROUP BY 1)
        SELECT strftime(stunde, '%Y-%m-%d %H:00') AS stunde, n AS halte, med AS ueblich, round(n / med, 2) AS anteil
        FROM h JOIN m ON hour(h.stunde) = m.hh
        WHERE n < 0.5 * med AND med >= 150 ORDER BY stunde"""))

    show('11. Große vs. kleine Bahnhöfe (groß = > 2.000 Fernverkehrs-Ankünfte im Monat)', q("""
        WITH s AS (SELECT station_name, count(*) AS n FROM fv WHERE arrival_planned_time IS NOT NULL GROUP BY 1)
        SELECT (s.n > 2000) AS gross, count(DISTINCT fv.station_name) AS bahnhoefe, count(*) AS ankuenfte,
               round(100 * avg((arr_delay < 6)::INT), 1) AS pct_puenktlich,
               round(100 * avg((arr_delay = 0)::INT), 1) AS pct_exakt_0
        FROM fv JOIN s USING (station_name)
        WHERE arr_delay IS NOT NULL AND NOT arrival_is_canceled GROUP BY 1 ORDER BY 1"""))

    out = Path('data/interim') / f"fv-{Path(path).stem.replace('data-', '')}.parquet"
    out.parent.mkdir(parents=True, exist_ok=True)
    con.execute(f"COPY (SELECT * FROM fv) TO '{out}' (FORMAT parquet, COMPRESSION zstd)")
    mb_in, mb_out = Path(path).stat().st_size / 1e6, out.stat().st_size / 1e6
    print(f'\n### 7. Größe: Monatsdatei {mb_in:.0f} MB → nur Fernverkehr {mb_out:.1f} MB ({out})')


if __name__ == '__main__':
    for p in sys.argv[1:]:
        check(p)
