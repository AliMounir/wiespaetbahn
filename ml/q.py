"""Kleines Hilfsskript: SQL gegen eine Monatsdatei (View 'd') ausführen, Ergebnis vollständig ausgeben."""
import sys
import duckdb
import polars as pl

path, sql = sys.argv[1], sys.argv[2]
con = duckdb.connect()
con.execute(f"CREATE VIEW d AS SELECT * FROM read_parquet('{path}')")
with pl.Config(tbl_rows=-1, tbl_cols=-1, fmt_str_lengths=50, tbl_width_chars=250):
    for stmt in [s for s in sql.split(';') if s.strip()]:
        print(con.sql(stmt).pl())
