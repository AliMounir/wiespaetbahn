# WieSpätBahn 🚆

**“How late will my train *really* be?” A deliberately sarcastic delay oracle for German long-distance trains (ICE/IC/EC), trained on ~6 million real arrivals.**
Ground rule: **the model predicts, the code explains, the text bank jokes.** Every number on the page comes from the model or the data, never from a language model. And the model has to prove itself against honest baselines on months it has never seen.

![Python 3.12](https://img.shields.io/badge/Python_3.12-3776AB?style=flat-square&logo=python&logoColor=white)
![LightGBM](https://img.shields.io/badge/LightGBM-9ACD32?style=flat-square)
![DuckDB](https://img.shields.io/badge/DuckDB-FFF000?style=flat-square&logo=duckdb&logoColor=black)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?style=flat-square&logo=fastapi&logoColor=white)
![Next.js 16](https://img.shields.io/badge/Next.js_16-000000?style=flat-square&logo=nextdotjs&logoColor=white)
![Vercel](https://img.shields.io/badge/Vercel-000000?style=flat-square&logo=vercel&logoColor=white)
[![CI](https://github.com/AliMounir/wiespaetbahn/actions/workflows/ci.yml/badge.svg)](https://github.com/AliMounir/wiespaetbahn/actions/workflows/ci.yml)
![Data CC BY 4.0](https://img.shields.io/badge/Data-CC_BY_4.0-64748b?style=flat-square)

**Live:** [wiespaetbahn-vxb4.vercel.app](https://wiespaetbahn-vxb4.vercel.app) (German UI) · **API docs:** [wiespaetbahn-nine.vercel.app/docs](https://wiespaetbahn-nine.vercel.app/docs)

<p align="center">
  <img src="docs/img/prognose.png" alt="Forecast page for ICE 615 Stuttgart → Munich: realistic arrival 00:34 instead of 00:29, probability per delay class, three SHAP-based reasons and the last 30 real arrivals" width="820">
</p>

## What it does

- **Search** a connection (station autocomplete, keyboard-accessible) → all direct long-distance trains for that day.
- **Forecast per train:** a probability distribution over `on time (< 6 min) · 6–15 · 16–30 · 31–60 · > 60 · cancelled`, the “realistic” arrival (median), a 90 % bound, and the **three main reasons** from exact SHAP values, written as plain facts (“Munich Hbf: 50 % of long-distance arrivals on time in the last 91 days”).
- **History:** the last 30 real arrivals of that train at that station, as a chart with a table view.
- **Sarcasm, pre-written:** 48 lines in 6 moods, chosen deterministically from the forecast. Tests enforce that the templates contain no digits, so the jokes can never invent a number.
- **Self-assessment:** [“Wie gut ist das Orakel?”](https://wiespaetbahn-vxb4.vercel.app/orakel) shows the evaluation, including where the model is *not* better.

## Results (honest version)

Test months Oct–Nov 2026: **472,875 arrivals** the model never saw during training or tuning. Lower is better everywhere.

| Method | RPS | Log loss | Brier “> 15 min” | Calibration error |
|---|---|---|---|---|
| “The timetable is right” | 0.2150 | 17.2 | 0.2445 | 49.8 % |
| Network average, last 28 days | 0.1423 | 1.402 | 0.1852 | 3.0 % |
| This train's own history at this station (91 days, smoothed) | 0.1281 | 1.307 | 0.1618 | 3.2 % |
| **LightGBM, temperature-calibrated** | **0.1234** | **1.266** | **0.1562** | 3.6 % |

- **Beats the strong baseline, modestly:** 3.7 % lower RPS than the train's own history. For a pre-trip forecast without live data, a small, honest gain is realistic.
- **Strongest where it matters:** 9 % better for trains without their own history (new or renumbered after a timetable change).
- **Known weakness, shown on the site:** slightly too pessimistic when punctuality improves, because history arrives monthly and lags behind. Its calibration error is a bit *worse* than the simple baselines. → [Model card](docs/model_card.md)

<p align="center">
  <img src="docs/img/orakel.png" alt="Evaluation page: 3.7 % better than the train's own history, comparison table of all methods on the test months" width="820">
</p>

## Architecture

```mermaid
flowchart LR
    HF[("Hugging Face<br/>piebro/deutsche-bahn-data<br/>29 monthly files")] -->|fetch_data.py<br/>long-distance only| P["Data quality checks<br/>+ feature SQL (DuckDB)"]
    P -->|train.py| M["LightGBM, 6 classes<br/>+ temperature scaling<br/>+ baselines & evaluation"]
    M -->|GitHub Release| A["artifacts<br/>model 6 MB · serving.duckdb 12 MB"]
    A -->|downloaded at build| API["FastAPI on Vercel<br/>DuckDB + NumPy only"]
    API -->|server-side, cached| W["Next.js 16 website<br/>on Vercel"]
    W --> U([You, waiting on a platform])
    GH["GitHub Actions<br/>CI · monthly retrain"] -.-> M
    GH -.->|deploy hook| API
```

| Building block | Implementation |
|---|---|
| Data | ~6 M arrivals, 29 months, long-distance only. Traps found and handled: `delay_in_min` is the *departure* delay, runs without real-time data, collector outages, duplicates at month boundaries. → [Data quality report](docs/datenqualitaet.md) |
| Features | **One SQL** for training and serving (83 features: history of this train/station/time window/network over 28 and 91 days, calendar, holidays in all 16 states). A parity test checks all features on 3,000 real rows. |
| Model | LightGBM multiclass, early stopping, temperature calibration on a separate validation window. Metrics: RPS (ordinal), log loss, Brier, ECE. |
| Explanations | Exact TreeSHAP values for “on time”, grouped into human-readable reasons. |
| Serving | FastAPI + DuckDB (read-only) + NumPy. The LightGBM text model is evaluated by a **small pure-Python tree evaluator incl. TreeSHAP** that matches LightGBM to 1e-12. This keeps the function at ~170 MB instead of 618 MB and removes the OpenMP dependency, so it fits Vercel's Python runtime. → [ADR 0004](docs/adr/0004-api-auf-vercel-ohne-lightgbm.md) |
| Website | Next.js 16 (Cache Components, server-only API access), Tailwind CSS 4, own design (deliberately not DB branding), accessible charts with table views. |
| Operations | CI (tests, slim-runtime smoke test, lint, build), monthly retraining that publishes a release and triggers a redeploy. Runbook and ADRs. |

## Design decisions

- **Probabilities, not a single number.** “Pünktlich” is the most likely class almost every time, so accuracy is nearly worthless (~52 %). The value is in “28 % chance of more than 15 minutes”, which is why RPS and Brier are the main metrics.
- **No leakage by construction.** Features for a day in month *M* only use data from before the 1st of *M*, exactly as in production where data arrives monthly. → [ADR 0001](docs/adr/0001-historie-nur-aus-abgeschlossenen-monaten.md)
- **No training/serving skew.** Training and API run the very same feature SQL. → [ADR 0002](docs/adr/0002-ein-sql-fuer-training-und-betrieb.md)
- **Heavy libraries for training, a lean runtime for serving.** LightGBM, Polars and PyArrow live in a `train` dependency group. The API only needs DuckDB, NumPy and FastAPI. Equivalence is a test, not a hope (`tests/test_trees.py`).
- **No LLM at runtime.** Pre-written text keeps it free, fast and impossible to hallucinate numbers. The architecture leaves room for generated comments later, with the same no-digits check.
- **Honesty is a feature.** The site says when the model is only slightly better, where it is worse, and that this is entertainment, not travel planning.

## Run it locally

```bash
uv sync                                    # runtime + training + test dependencies
uv run python -I ml/fetch_artifacts.py     # model + serving DB from the latest release (~19 MB)
uv run pytest -q                           # 138 tests, incl. LightGBM parity and train/serve parity
ARTIFACT_DIR=artifacts uv run uvicorn app.main:app --app-dir services/predictor   # → http://localhost:8000/docs
cd apps/web && npm ci && API_URL=http://localhost:8000 npm run dev                  # → http://localhost:3000
```

Full pipeline from raw data (5.6 GB download, ~10 min training on 4 cores):

```bash
uv run python -I ml/fetch_data.py && uv run python -I ml/build_features.py
uv run python -I ml/train.py --final && uv run python -I ml/build_serving.py
```

## Project layout

```
ml/wsb/              shared package: data loading, feature SQL, metrics, model helpers, tree evaluator
ml/*.py              pipeline: fetch → features → train → serving artifacts, artifact download for deploys
services/predictor/  FastAPI service (+ Dockerfile), sarcasm text bank
vercel_api.py        entry point for the API on Vercel
apps/web/            Next.js website
tests/               unit, API, LightGBM-parity and training/serving-parity tests
docs/                data quality, model card, runbook, ADRs (in German)
infra/azure/         alternative hosting: Azure Container Apps (ADR 0003)
```

## Data and disclaimer

- **Data:** [piebro/deutsche-bahn-data](https://huggingface.co/datasets/piebro/deutsche-bahn-data), licensed **CC BY 4.0**, originally from the Deutsche Bahn Timetables API. Raw data is not stored in this repository.
- **Not affiliated with Deutsche Bahn.** For entertainment only, not for travel planning.
- **Code:** [MIT License](LICENSE).

---

<sub>Built with agentic coding (Claude Code). Not affiliated with Deutsche Bahn.</sub>
