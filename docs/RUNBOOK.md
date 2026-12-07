# Runbook: WieSpätBahn-API

Für alle, die die API betreiben, aktualisieren oder reparieren müssen. Stand: 07.12.2026.

## Überblick

```
Hugging Face (monatliche Parquet-Dateien)
   │  ml/fetch_data.py         nur Fernverkehr behalten, Rohdateien löschen
   ▼
data/interim/fv-YYYY-MM.parquet (~7 MB/Monat)
   │  ml/build_features.py     Trainingstabelle (~6 Mio. Ankünfte)
   │  ml/train.py --final      Baselines, LightGBM, Bewertung, Produktionsmodell
   │  ml/build_serving.py      Historie für den neuesten Stichtag, Verbindungen, letzte Fahrten
   ▼
artifacts/  (serving.duckdb 12 MB · wsb-lgbm.txt 6 MB · wsb-lgbm.json · metrics.json)
   │  GitHub Release „model-YYYY-MM-DD“
   ▼
Vercel, Projekt „API“ (Python-Funktion, lädt das Release beim Build)   →  https://wiespaetbahn-nine.vercel.app
   ▲ serverseitige Aufrufe
Vercel, Projekt „Website“ (Next.js, Root Directory apps/web)            →  https://wiespaetbahn-vxb4.vercel.app

Alternative (ADR 0003): Docker-Image (GHCR) → Azure Container Apps
```

Die API braucht zur Laufzeit nur DuckDB, NumPy und FastAPI. Das LightGBM-Modell wertet `ml/wsb/trees.py` aus,
identisch zu LightGBM (siehe [ADR 0004](adr/0004-api-auf-vercel-ohne-lightgbm.md)).

| Endpunkt | Zweck |
|---|---|
| `GET /health` | Lebenszeichen, Datenstand, Modellversion, letztes erlaubtes Reisedatum |
| `GET /v1/stations?q=` | Bahnhofssuche (Umlaute egal) |
| `GET /v1/trains?from=&to=&date=&after=` | direkte Fernzüge A → B aus dem letzten Monat |
| `GET /v1/predict?train=&from=&to=&date=` | Verteilung über 6 Klassen, Median, 90-%-Wert, 3 Gründe, Kommentar aus der Textbank |
| `GET /v1/history?train=&station=` | letzte 30 Ankünfte |
| `GET /v1/model` | Bewertung („Wie gut ist das Orakel?“) |
| `GET /docs` | interaktive API-Doku |

## Lokal

```bash
uv sync                                             # Laufzeit + Training + Tests (Gruppen dev und train)
uv run python -I -m pytest -q                       # Daten-/Artefakt-Tests laufen nur lokal
ARTIFACT_DIR=artifacts uv run uvicorn app.main:app --app-dir services/predictor --reload
# → http://localhost:8000/docs
cd apps/web && npm ci && API_URL=http://localhost:8000 npm run dev
# → http://localhost:3000
```
Nur das Training braucht LightGBM. macOS ohne Homebrew-Schreibrechte: siehe Hinweis zu `libomp` in [model_card.md](model_card.md).

## Konfiguration (Umgebungsvariablen)

| Variable | Standard | Bedeutung |
|---|---|---|
| `ARTIFACT_DIR` | `artifacts` (im Image `/srv/artifacts`, auf Vercel `<Projekt>/artifacts`) | Ordner mit Modell und `serving.duckdb` |
| `MODEL_RELEASE` | neuestes Release | nur Vercel-Build: bestimmtes Release laden, z. B. `model-2026-12-06` |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | Websites, die die API im Browser aufrufen dürfen (Komma-getrennt) |
| `RATE_LIMIT_PER_MINUTE` | `60` | Anfragen pro Client und Minute auf `/v1/*`, `0` = aus |
| `MAX_DAYS_AHEAD` | `90` | wie weit nach dem Stichtag Prognosen erlaubt sind |

Es gibt **keine Secrets**: Die API liest nur öffentliche Daten. Einziges optionales Secret im Repo: `VERCEL_DEPLOY_HOOK_API` (siehe unten).

**Website (Vercel):**

| Variable | Bedeutung |
|---|---|
| `API_URL` | Adresse der API, derzeit `https://wiespaetbahn-nine.vercel.app` (ohne `/` am Ende) |
| `IMPRESSUM_NAME`, `IMPRESSUM_ANSCHRIFT`, `IMPRESSUM_EMAIL` | Kontaktangaben für Impressum und Datenschutz. Anschrift-Zeilen mit `\|` trennen. Absichtlich nicht im öffentlichen Repo. |

Die Website ruft die API nur vom Server aus auf. Für die API ist sie deshalb **ein** Client: Das Rate-Limit (60/Min.) gilt für alle Besucher zusammen, abgefedert durch den Cache der Website (Antworten stundenweise).

## Monatliches Update

**Automatisch:** `retrain.yml` läuft am 4. jedes Monats, erzeugt ein neues Release und ruft danach den Deploy-Hook des API-Projekts auf Vercel auf. Der neue Build lädt das neue Release. (`deploy.yml` baut zusätzlich das Docker-Image für die Azure-Variante.)

**Manuell** (z. B. wenn die Monatsdatei später kam):
```bash
uv run python -I ml/fetch_data.py && uv run python -I ml/build_features.py
PYTHONUNBUFFERED=1 uv run python -I ml/train.py --final     # ~10 Min. auf 4 Kernen
uv run python -I ml/build_serving.py && uv run python -I -m pytest -q
gh release create "model-$(date +%Y-%m-%d)" artifacts/* --notes-file ml/reports/bewertung.md
# danach in Vercel: API-Projekt → Deployments → Redeploy (ohne Build-Cache)
```
**Prüfen:** In `ml/reports/bewertung.md` muss LightGBM die Baseline B weiter schlagen. Sonst nicht ausrollen: Ursache suchen (Datenbruch? siehe [datenqualitaet.md](datenqualitaet.md)).

## Einmalige Einrichtung

1. ✅ **GitHub:** öffentliches Repo [AliMounir/wiespaetbahn](https://github.com/AliMounir/wiespaetbahn) (06.12.2026).
2. ✅ **Erstes Modell-Release:** `model-2026-12-06` (Modell, Serving-Datenbank, Bewertung).
3. ✅ **Vercel, Projekt „API“** (07.12.2026, https://wiespaetbahn-nine.vercel.app): *Add New → Project →* dieses Repo importieren.
   *Root Directory* bleibt die Repo-Wurzel, *Framework Preset* „FastAPI“ wird erkannt. Vercel liest `[tool.vercel]`
   in `pyproject.toml`: Einstieg `vercel_api.py`, Build-Schritt `ml/fetch_artifacts.py`. Umgebungsvariablen sind
   nicht nötig. Prüfen: `https://wiespaetbahn-nine.vercel.app/health` antwortet mit `"status":"ok"`.
4. ✅ **Vercel, Projekt „Website“** (07.12.2026, https://wiespaetbahn-vxb4.vercel.app): dasselbe Repo noch einmal importieren (oder ein bestehendes Projekt umstellen),
   *Root Directory* `apps/web`, *Framework* Next.js. Umgebungsvariablen: `API_URL` (Adresse aus Schritt 3) und
   `IMPRESSUM_NAME`, `IMPRESSUM_ANSCHRIFT`, `IMPRESSUM_EMAIL` (**Impressum noch offen**). Danach neu deployen.
5. **Deploy-Hook für das Monatsupdate:** im API-Projekt *Settings → Git → Deploy Hooks* einen Hook für `main` anlegen
   und als Secret speichern: `gh secret set VERCEL_DEPLOY_HOOK_API` (URL einfügen).
6. *Optional, Azure-Variante (ADR 0003):* Azure for Students aktivieren, Azure CLI, `az login`, dann
   `IMAGE=ghcr.io/alimounir/wiespaetbahn-api:latest ALLOWED_ORIGINS=https://<website> ./infra/azure/deploy.sh`.
   Für automatisches Ausrollen per OIDC:
   ```bash
   APP_ID=$(az ad app create --display-name wiespaetbahn-github --query appId -o tsv)
   az ad sp create --id "$APP_ID"
   az role assignment create --assignee "$APP_ID" --role Contributor \
     --scope "$(az group show -n wiespaetbahn-rg --query id -o tsv)"      # nur diese Ressourcengruppe
   az ad app federated-credential create --id "$APP_ID" --parameters '{"name":"github-main",
     "issuer":"https://token.actions.githubusercontent.com","subject":"repo:AliMounir/wiespaetbahn:ref:refs/heads/main",
     "audiences":["api://AzureADTokenExchange"]}'
   gh variable set AZURE_CLIENT_ID --body "$APP_ID"
   gh variable set AZURE_TENANT_ID --body "$(az account show --query tenantId -o tsv)"
   gh variable set AZURE_SUBSCRIPTION_ID --body "$(az account show --query id -o tsv)"
   ```

## Störungen

| Symptom | Wahrscheinliche Ursache | Was tun |
|---|---|---|
| Erster Aufruf dauert ein paar Sekunden | Kaltstart der Funktion nach Leerlauf | Normal. Website zeigt „Orakel wird geweckt“ |
| Vercel-Build der API scheitert bei `fetch_artifacts.py` | Release fehlt oder GitHub nicht erreichbar | Releases prüfen, `MODEL_RELEASE` setzen, Redeploy |
| Vercel: „No FastAPI entrypoint found“ | Projekt baut nicht aus der Repo-Wurzel | *Root Directory* leer lassen (API) bzw. `apps/web` (Website) |
| API startet nicht, Log: „Merkmalslisten unterscheiden sich“ | Code und Modell-Release passen nicht zusammen | Release passend zum Code neu bauen (Abschnitt „Monatliches Update“) |
| Viele 404 „fuhr im letzten Monat nicht direkt“ | Fahrplanwechsel (z. B. 13.12.2026), neue Zugnummern | Nach dem nächsten Monatsupdate sind die neuen Züge drin. Phase 3: Live-Fahrplan |
| 429 „Zu viele Anfragen“ | Rate-Limit (60/Min. pro Client und Instanz; die Website zählt als ein Client) | Website zeigt „Störung im Betriebsablauf“. Bei Andrang `RATE_LIMIT_PER_MINUTE` im API-Projekt erhöhen |
| Website: „Kontaktangaben noch nicht hinterlegt“ | `IMPRESSUM_*` fehlen in Vercel | Variablen setzen, neu deployen |
| `retrain.yml` scheitert beim Download | Monatsdatei noch nicht veröffentlicht | Ein paar Tage später manuell starten |
| `retrain.yml` bricht wegen Speicher ab | ~6 Mio. Zeilen auf einem 16-GB-Runner | `num_leaves`/`max_bin` in `ml/train.py` senken oder nur die letzten 18 Monate trainieren |

## Kosten und Sicherheit
- **Kosten:** Vercel Hobby (kostenlos) für Website und API. Eine Prognose kostet ~0,2 s Rechenzeit, die Website cached Antworten stundenweise. Azure-Variante: Container Apps im Verbrauchsplan mit Freikontingent, skaliert auf 0.
- **Sicherheit:**
  - Die API braucht keine Secrets und liest nur (DuckDB im Read-only-Modus). Das Docker-Image läuft als Nicht-root-Benutzer.
  - Eingaben werden per Muster geprüft, alle SQL-Abfragen sind parametrisiert.
  - CORS gilt nur für die eigene Website.
  - Das Zugriffsprotokoll enthält **keine IP-Adressen**. Die IP dient nur im Speicher dem Rate-Limit.
  - Azure-Variante: CI meldet sich per OIDC an, mit Rechten nur auf die eine Ressourcengruppe.
