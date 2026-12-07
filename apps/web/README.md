# WieSpätBahn – Website

Next.js 16 (App Router, Cache Components) with Tailwind CSS 4. German UI, own design (not Deutsche Bahn branding).

```bash
npm ci
API_URL=http://localhost:8000 npm run dev    # API from the repo root: see docs/RUNBOOK.md
npm run lint && npm run build
```

## How it talks to the API
- All API calls run **on the server** (`src/lib/api.ts`, `server-only`). The browser never sees the API URL.
  The only browser-facing endpoint is `/api/stations` for autocomplete.
- Responses are cached with `"use cache"` + `cacheLife` (the model only changes monthly). 4xx answers
  (unknown train, date out of range) are returned as values, network errors and 5xx are thrown and land
  in `error.tsx` ("Störung im Betriebsablauf"), so they are never cached.
- Pages that need the API stream behind `<Suspense>`. The fallback explains the cold start of the
  scale-to-zero API.

## Pages
| Route | Content |
|---|---|
| `/` | search: stations with autocomplete (ARIA combobox), travel day, optional time |
| `/verbindungen` | direct long-distance trains A → B for that day, previous/next day |
| `/prognose` | realistic arrival, distribution over 6 classes, 3 SHAP reasons, last 30 runs, pre-written sarcastic comment |
| `/orakel` | honest evaluation: baselines, calibration, segments, top features |
| `/impressum`, `/datenschutz` | legal pages, contact data from env vars |

## Environment variables
| Variable | Purpose |
|---|---|
| `API_URL` | base URL of the predictor API, e.g. `https://wiespaetbahn-nine.vercel.app` (no trailing slash) |
| `IMPRESSUM_NAME`, `IMPRESSUM_ANSCHRIFT`, `IMPRESSUM_EMAIL` | contact data for Impressum/Datenschutz (address lines separated by `\|`). Kept out of the public repo on purpose. |

## Charts
Delay classes use one validated ordinal red ramp (light = on time, dark = very late) plus anthracite for
cancellations (`src/app/globals.css`). Every chart has text values or a table view, so nothing depends on
colour or hover alone.
