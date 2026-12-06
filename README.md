# WieSpätBahn 🚆

**„Wie spät kommt mein Zug?“** A deliberately sarcastic delay oracle for German long-distance trains (ICE/IC/EC). Built as an end-to-end ML engineering project: data quality checks, leakage-safe evaluation against honest baselines, an explainable model behind an API, and boring-but-important operations.

> **Status: work in progress.** The data pipeline, model and API run and are tested locally. Still to come: cloud deployment (Azure Container Apps), website (Next.js on Vercel), a pre-written sarcasm text bank, and an MCP server.

## What it predicts
For a planned arrival of a long-distance train at a station, the model predicts a **probability distribution** over:

`on time (< 6 min, DB's official definition) · 6–15 · 16–30 · 31–60 · > 60 min · cancelled`

From that it derives a “realistic” arrival time (median), a 90 % bound, and the **three main reasons**, using exact SHAP values turned into plain-language facts. It is a pre-trip forecast from history, with no live data.

## Results (honest version)
Test months Oct–Nov 2026: 472,875 arrivals that the model never saw during training or tuning.

| Method | RPS ↓ | Log loss ↓ | Brier „> 15 min“ ↓ |
|---|---|---|---|
| “The timetable is right” | 0.2150 | 17.2 | 0.2445 |
| This train's own history at this station (91 days, smoothed) | 0.1281 | 1.307 | 0.1618 |
| **LightGBM, temperature-calibrated** | **0.1234** | **1.266** | **0.1562** |

- **Beats the strong baseline, modestly.** RPS is 3.7 % better than the train's own history. The gap is **9 %** for trains without their own history (new or renumbered after a timetable change), which is exactly when the model is needed most.
- **Known weakness:** the model is too pessimistic when punctuality is improving. History only arrives monthly, so it lags behind (see the model card).

## Engineering highlights
- **Data quality first:**
  - The dataset's punctuality is within 2.6 percentage points of DB's official figure for November 2026 (full station coverage).
  - Traps found and handled: `delay_in_min` is the *departure* delay, there are runs without real-time data, collector outages, and duplicates at month boundaries. → [`docs/datenqualitaet.md`](docs/datenqualitaet.md)
- **No leakage:** time-based split, and features come only from completed months, matching production. → [ADR 0001](docs/adr/0001-historie-nur-aus-abgeschlossenen-monaten.md)
- **No training/serving skew:** training and API use one SQL, and a parity test checks all 83 features on 3,000 real rows. → [ADR 0002](docs/adr/0002-ein-sql-fuer-training-und-betrieb.md)
- **Explainable:** LightGBM `pred_contrib` (TreeSHAP) values are grouped into human-readable reasons.
- **Operable:**
  - FastAPI service, read-only and non-root, with no secrets.
  - Input validation, parameterized SQL, CORS allow-list, rate limit, and an access log without IP addresses.
  - Monthly retraining and deployment via GitHub Actions, with OIDC to Azure Container Apps (scales to zero).
  - → [Runbook](docs/RUNBOOK.md) · [ADR 0003](docs/adr/0003-azure-container-apps-mit-ghcr.md) · [Model card](docs/model_card.md)

## Quickstart
```bash
uv sync
uv run python -I ml/fetch_data.py        # 29 monthly files, long-distance trains only (~205 MB kept)
uv run python -I ml/build_features.py    # ~6M arrivals → training table
uv run python -I ml/train.py --final     # baselines, LightGBM, evaluation → ml/reports/
uv run python -I ml/build_serving.py     # artifacts for the API
uv run python -I -m pytest -q
ARTIFACT_DIR=artifacts uv run uvicorn app.main:app --app-dir services/predictor   # → http://localhost:8000/docs
```

## Layout
```
ml/wsb/              shared package: data loading, features (one SQL), metrics, model helpers
ml/*.py              pipeline scripts (fetch → features → train → serving artifacts)
ml/reports/          generated evaluation (bewertung.md, metrics.json)
services/predictor/  FastAPI service + Dockerfile
infra/azure/         one-time Azure Container Apps setup
tests/               unit, API and training/serving parity tests
docs/                data quality, model card, runbook, ADRs (currently in German)
```

## Data and disclaimer
- **Data:** [piebro/deutsche-bahn-data](https://huggingface.co/datasets/piebro/deutsche-bahn-data), licensed **CC BY 4.0**, originally from the Deutsche Bahn Timetables API. Raw data is not stored in this repository.
- **Not affiliated with Deutsche Bahn.** For entertainment only, not for travel planning.
