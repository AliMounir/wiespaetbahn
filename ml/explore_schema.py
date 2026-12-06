"""Phase 0, Schritt 1: Schema und Grundzahlen einer Monatsdatei ansehen."""
import sys
import duckdb

path = sys.argv[1]
con = duckdb.connect()
con.execute(f"CREATE VIEW d AS SELECT * FROM read_parquet('{path}')")
print(con.sql("DESCRIBE d"))
print(con.sql("SELECT count(*) AS zeilen, min(time) AS von, max(time) AS bis FROM d"))
print(con.sql("SELECT train_type, count(*) n FROM d GROUP BY 1 ORDER BY n DESC LIMIT 40"))
print(con.sql("SELECT * FROM d USING SAMPLE 5 ROWS"))
