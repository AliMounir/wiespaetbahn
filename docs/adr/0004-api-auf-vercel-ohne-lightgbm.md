# ADR 0004: API auf Vercel (Python-Runtime), Modell ohne LightGBM auswerten

**Status:** angenommen · 07.12.2026

**Kontext:** Die Website läuft auf Vercel. Für Azure (ADR 0003) fehlte noch das Konto, die Bewerbung sollte aber sofort
mit einer funktionierenden Demo raus. Vercel kann FastAPI direkt als Python-Funktion ausführen, mit zwei Hürden:
- **Größe:** Mit LightGBM, SciPy, Polars und PyArrow wäre das Funktionspaket unter Linux 618 MB groß. Erlaubt sind 500 MB.
- **OpenMP:** LightGBM braucht zur Laufzeit `libgomp`, das in der Serverless-Umgebung nicht garantiert vorhanden ist.

**Entscheidung:**
- **Training und Betrieb trennen:** Die Laufzeit-Abhängigkeiten sind nur noch DuckDB, NumPy und FastAPI. LightGBM, Polars,
  PyArrow und holidays stehen in der uv-Gruppe `train`.
- **Eigene Baum-Auswertung:** `ml/wsb/trees.py` liest das LightGBM-Textmodell und berechnet Rohwerte und exakte
  TreeSHAP-Beiträge in reinem Python (Entscheidungsregeln und Algorithmus wie im LightGBM-Quellcode).
  `tests/test_trees.py` vergleicht beides mit LightGBM auf echten Anfragen: Abweichung ≤ 1e-12, praktisch identisch.
- **Merkmale ohne Polars:** Die Anfrage ist eine Unterabfrage auf das Fahrprofil, das Merkmals-SQL bleibt dasselbe wie
  im Training (ADR 0002). `rows_to_matrix` ersetzt `to_matrix` und ist per Test bitgleich.
- **Deployment:** Zwei Vercel-Projekte aus einem Repo. Die API nutzt `[tool.vercel]` in `pyproject.toml`
  (Einstieg `vercel_api.py`, Build-Schritt `ml/fetch_artifacts.py` lädt Modell und Serving-Datenbank aus dem neuesten
  GitHub-Release). Die Website nutzt das Root Directory `apps/web`.

**Folgen:**
- Paketgröße 618 MB → ca. 170 MB, kein OpenMP nötig. Das Docker-Image wird ebenfalls kleiner, die Azure-Variante bleibt möglich.
- Eine Prognose mit Erklärung dauert ca. 0,2 s (TreeSHAP in Python, nur für die Klasse „pünktlich“), danach greift der Cache.
- Neues Risiko: Eine neue LightGBM-Version könnte das Textformat ändern. Der Paritätstest läuft in jeder CI und
  vor jedem Release (`retrain.yml`), ein Bruch fällt also vor dem Ausrollen auf.
- Nach einem neuen Modell-Release muss das API-Projekt neu bauen. Das erledigt ein Vercel-Deploy-Hook am Ende von `retrain.yml`.
