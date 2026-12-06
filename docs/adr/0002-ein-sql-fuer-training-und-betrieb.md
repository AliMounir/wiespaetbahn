# ADR 0002: Ein einziges SQL für die Merkmale in Training und Betrieb

**Status:** angenommen · 06.12.2026

**Kontext:** Die häufigste stille Fehlerquelle bei ML-Diensten: Im Training werden Merkmale anders berechnet als im Betrieb („training/serving skew“). Ein Beispiel sind Wochentage: DuckDB zählt ab Sonntag = 0, Python ab Montag = 0.

**Entscheidung:** `wsb.features.feature_sql(source, cutoff)` ist die einzige Stelle, die Merkmale berechnet. Das Training übergibt die Tabelle aller Ankünfte, die API eine einzeilige Anfrage-Tabelle und den festen Stichtag. Die Historien-Tabellen werden für den Betrieb vorab berechnet (`ml/build_serving.py`).

**Folgen:**
- `tests/test_parity.py` schickt 3.000 echte Trainingszeilen durch den Betriebsweg und vergleicht alle 83 Merkmale exakt.
- Die API startet nicht, wenn Modell und Code verschiedene Merkmalslisten haben.
- Preis: Die API braucht DuckDB auch im Container. Das ist klein, und dieselbe Datenbank beantwortet ohnehin die Suchanfragen.
