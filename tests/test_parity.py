"""Training/Serving-Parität: Die API muss für dieselbe Eingabe exakt dieselben Merkmale berechnen wie das Training.

Der Test nimmt echte Zeilen aus der Trainingstabelle, schickt nur deren Eingabespalten durch den Betriebsweg
(registrierte Anfrage-Tabelle + fester Stichtag) und vergleicht alle Merkmale.
"""
import duckdb
import numpy as np
import polars as pl

from conftest import FEATURES_FILE, INTERIM, needs_data
from wsb.features import (FEATURES, INPUT_COLUMNS, build_events, create_history_tables, create_holiday_table,
                          feature_sql)


@needs_data
def test_serving_path_reproduces_training_features():
    month_start = pl.date(2026, 11, 1)
    train = (pl.scan_parquet(FEATURES_FILE).filter(pl.col('day').dt.truncate('1mo') == month_start)
             .collect().sample(3000, seed=7).with_row_index('row'))
    con = duckdb.connect()
    build_events(con, str(INTERIM / 'fv-*.parquet'))
    create_history_tables(con, "SELECT DATE '2026-11-01' AS cutoff")
    create_holiday_table(con, 2025, 2027)
    con.register('q', train.select(['row', *INPUT_COLUMNS]))
    served = con.sql(feature_sql('q', "DATE '2026-11-01'")).pl().sort('row')

    for col in FEATURES:
        a, b = train[col], served[col]
        if a.dtype == pl.String:
            assert a.to_list() == b.to_list(), col
        else:
            np.testing.assert_allclose(a.cast(pl.Float64).to_numpy(), b.cast(pl.Float64).to_numpy(),
                                       rtol=0, atol=1e-9, equal_nan=True, err_msg=col)
