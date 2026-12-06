# Runbook: WieSpätBahn-API

Für alle, die die API betreiben, aktualisieren oder reparieren müssen. Stand: 06.12.2026.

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
Docker-Image (GHCR)  →  Azure Container Apps  →  https://<app>.azurecontainerapps.io
```

| Endpunkt | Zweck |
|---|---|
| `GET /health` | Lebenszeichen, Datenstand, Modellversion |
| `GET /v1/stations?q=` | Bahnhofssuche (Umlaute egal) |
| `GET /v1/trains?from=&to=&date=&after=` | direkte Fernzüge A → B aus dem letzten Monat |
| `GET /v1/predict?train=&from=&to=&date=` | Verteilung über 6 Klassen, Median, 90-%-Wert, 3 Gründe |
| `GET /v1/history?train=&station=` | letzte 30 Ankünfte |
| `GET /v1/model` | Bewertung („Wie gut ist das Orakel?“) |
| `GET /docs` | interaktive API-Doku |

## Lokal

```bash
uv sync
uv run python -I -m pytest -q                       # 26 Tests, Daten-/Artefakt-Tests laufen nur lokal
ARTIFACT_DIR=artifacts uv run uvicorn app.main:app --app-dir services/predictor --reload
# → http://localhost:8000/docs
```
macOS ohne Homebrew-Schreibrechte: siehe Hinweis zu `libomp` in [model_card.md](model_card.md).

## Konfiguration (Umgebungsvariablen)

| Variable | Standard | Bedeutung |
|---|---|---|
| `ARTIFACT_DIR` | `artifacts` (im Image `/srv/artifacts`) | Ordner mit Modell und `serving.duckdb` |
| `ALLOWED_ORIGINS` | `http://localhost:3000` | Websites, die die API im Browser aufrufen dürfen (Komma-getrennt) |
| `RATE_LIMIT_PER_MINUTE` | `60` | Anfragen pro Client und Minute auf `/v1/*`, `0` = aus |
| `MAX_DAYS_AHEAD` | `90` | wie weit nach dem Stichtag Prognosen erlaubt sind |

Es gibt **keine Secrets**: Die API liest nur öffentliche Daten. Die Azure-Anmeldung in CI läuft über OIDC.

## Monatliches Update

**Automatisch:** `retrain.yml` läuft am 4. jedes Monats und erzeugt ein neues Release. Danach baut `deploy.yml` das Image und stellt die Container App um.

**Manuell** (z. B. wenn die Monatsdatei später kam):
```bash
uv run python -I ml/fetch_data.py && uv run python -I ml/build_features.py
PYTHONUNBUFFERED=1 uv run python -I ml/train.py --final     # ~10 Min. auf 4 Kernen
uv run python -I ml/build_serving.py && uv run python -I -m pytest -q
gh release create "model-$(date +%Y-%m-%d)" artifacts/* --notes-file ml/reports/bewertung.md
gh workflow run deploy.yml
```
**Prüfen:** In `ml/reports/bewertung.md` muss LightGBM die Baseline B weiter schlagen. Sonst nicht ausrollen: Ursache suchen (Datenbruch? siehe [datenqualitaet.md](datenqualitaet.md)).

## Einmalige Einrichtung (offen, braucht dich)

1. **GitHub:** Repo `wiespaetbahn` anlegen (öffentlich), pushen.
2. **Erstes Modell-Release** aus den lokalen Artefakten:
   `gh release create model-2026-12-06 artifacts/* --notes-file ml/reports/bewertung.md`
3. **Image bauen:** `gh workflow run deploy.yml`. Danach in GitHub unter *Packages → wiespaetbahn-api → Package settings* die Sichtbarkeit auf **Public** stellen. Dann kann Azure das Image ohne Zugangsdaten ziehen.
4. **Azure for Students** mit der Uni-Mail aktivieren, Azure CLI installieren, `az login`.
5. **API anlegen:** `IMAGE=ghcr.io/alimounir/wiespaetbahn-api:latest ALLOWED_ORIGINS=https://<vercel-domain> ./infra/azure/deploy.sh`
6. **Budget-Alarm** im Azure-Portal: *Cost Management → Budgets → 1 €, Warnung an deine Mail*.
7. **Automatisches Deployment (OIDC, ohne Passwort):**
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
   **Falls die Uni App-Registrierungen verbietet** (häufig bei Studentenkonten): Schritt 7 weglassen. `deploy.yml` baut dann nur das Image. Ausgerollt wird von Hand:
   `az containerapp update -n wiespaetbahn-api -g wiespaetbahn-rg --image ghcr.io/alimounir/wiespaetbahn-api:<commit-sha>`

## Störungen

| Symptom | Wahrscheinliche Ursache | Was tun |
|---|---|---|
| Erster Aufruf dauert 5–15 s | Kaltstart nach Leerlauf (skaliert auf 0) | Normal. Website zeigt „Orakel wird geweckt“ |
| Container startet nicht, Log: „Merkmalslisten unterscheiden sich“ | Code und Modell-Release passen nicht zusammen | Release passend zum Code neu bauen (Abschnitt „Monatliches Update“) |
| Viele 404 „fuhr im letzten Monat nicht direkt“ | Fahrplanwechsel (z. B. 13.12.2026), neue Zugnummern | Nach dem nächsten Monatsupdate sind die neuen Züge drin. Phase 3: Live-Fahrplan |
| 429 „Zu viele Anfragen“ | Rate-Limit (60/Min. pro Client) | Für die Website ok. Bei Bedarf `RATE_LIMIT_PER_MINUTE` erhöhen |
| `retrain.yml` scheitert beim Download | Monatsdatei noch nicht veröffentlicht | Ein paar Tage später manuell starten |
| `retrain.yml` bricht wegen Speicher ab | ~6 Mio. Zeilen auf einem 16-GB-Runner | `num_leaves`/`max_bin` in `ml/train.py` senken oder nur die letzten 18 Monate trainieren |

## Kosten und Sicherheit
- **Kosten:** Container Apps im Verbrauchsplan mit Freikontingent. Skaliert auf 0, höchstens 1 Replikat, kein Log Analytics, keine Azure Container Registry (Image liegt in GHCR). Erwartung: 0 €. Der Budget-Alarm meldet sich, falls nicht.
- **Sicherheit:**
  - Das Image läuft als Nicht-root-Benutzer, nur mit Lesezugriff und ohne Secrets.
  - Eingaben werden per Muster geprüft, alle SQL-Abfragen sind parametrisiert.
  - CORS gilt nur für die eigene Website.
  - Das Zugriffsprotokoll enthält **keine IP-Adressen**. Die IP dient nur im Speicher dem Rate-Limit.
  - CI meldet sich per OIDC an, mit Rechten nur auf die eine Ressourcengruppe.
