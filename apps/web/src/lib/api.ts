import "server-only";
import { cacheLife } from "next/cache";

/*
  Zugriff auf die WieSpätBahn-API, nur auf dem Server. Die Adresse kommt aus API_URL.
  Die Daten ändern sich nur mit einem neuen Monatsmodell, deshalb werden Antworten
  stundenweise zwischengespeichert. 4xx-Antworten sind normale Ergebnisse
  („Zug unbekannt“) und kommen als Wert zurück. Netzwerkfehler und 5xx werden geworfen,
  damit sie nicht im Cache landen.
*/

export type ApiResult<T> = { ok: true; data: T } | { ok: false; status: number; detail: string };

export class ApiUnavailable extends Error {
  constructor(message: string) {
    super(message);
    this.name = "ApiUnavailable";
  }
}

const TIMEOUT_MS = 25_000; // Kaltstart der Container App kann 5–15 s dauern

function baseUrl(): string {
  return (process.env.API_URL ?? "http://localhost:8000").replace(/\/+$/, "");
}

async function get<T>(path: string, params: Record<string, string | number | undefined>): Promise<ApiResult<T>> {
  const url = new URL(baseUrl() + path);
  for (const [k, v] of Object.entries(params)) {
    if (v !== undefined && v !== "") url.searchParams.set(k, String(v));
  }
  let res: Response;
  try {
    res = await fetch(url, { signal: AbortSignal.timeout(TIMEOUT_MS), headers: { accept: "application/json" } });
  } catch (e) {
    throw new ApiUnavailable(`API nicht erreichbar: ${(e as Error).message}`);
  }
  if (res.status >= 500 || res.status === 429) {
    throw new ApiUnavailable(`API antwortet mit ${res.status}`);
  }
  const body = await res.json().catch(() => ({}));
  if (!res.ok) {
    const detail = typeof body?.detail === "string" ? body.detail : "Anfrage nicht möglich.";
    return { ok: false, status: res.status, detail };
  }
  return { ok: true, data: body as T };
}

// ---------- Typen (siehe services/predictor/app) ----------

export type Health = {
  status: string;
  version: string;
  history_until: string;
  cutoff: string;
  max_date: string;
  model_created: string;
};

export type Station = { name: string; arrivals_91_days: number };

export type TrainOption = {
  train: string;
  train_type: string;
  train_number: string;
  planned_departure: string;
  planned_arrival: string;
  travel_minutes: number;
  runs_last_28_days: number;
  weekdays: number[];
};

export type TrainsResponse = { from: string; to: string; date: string | null; trains: TrainOption[]; note: string };

export type ClassKey = "on_time" | "6_15" | "16_30" | "31_60" | "over_60" | "cancelled";

export type Reason = {
  group: string;
  title: string;
  effect: "gegen Pünktlichkeit" | "für Pünktlichkeit";
  weight: number;
  text: string;
};

export type Prediction = {
  train: {
    name: string;
    type: string;
    number: string;
    from: string;
    to: string;
    date: string;
    planned_departure: string;
    planned_arrival: string;
    arrives_next_day: boolean;
    runs_last_28_days: number;
    runs_on_this_weekday: boolean;
  };
  prediction: {
    classes: { key: ClassKey; label: string; probability: number }[];
    p_on_time: number;
    p_over_15: number;
    p_cancelled: number;
    median_delay_min: number | null;
    p90_delay_min: number | null;
    realistic_arrival: string | null;
    arrival_90: string | null;
  };
  reasons: Reason[];
  comment?: { mood: string; title: string; text: string };
  basis: { history_until: string; model_created: string; note: string };
};

export type HistoryRun = { date: string; planned_arrival: string; delay_min: number | null; cancelled: boolean };

export type History = {
  runs: HistoryRun[];
  summary: {
    runs: number;
    on_time_pct: number;
    cancelled: number;
    mean_delay_min: number | null;
    worst_delay_min: number | null;
  };
};

export type MetricSet = {
  log_loss: number;
  rps: number;
  brier_ueber_15: number;
  brier_ausfall: number;
  ece_puenktlich: number;
  accuracy: number;
};

export type ModelInfo = {
  model_created: string;
  trained_on_months: [string, string];
  history_until: string;
  test_months: [string, string];
  test_rows: number;
  test: Record<string, MetricSet>;
  segments: Record<string, string>[];
  calibration_on_time: { bereich: string; n: number; vorhergesagt: number; eingetreten: number }[];
  top_features: Record<string, number>;
};

// ---------- Abfragen (zwischengespeichert) ----------

export async function getHealth() {
  "use cache";
  cacheLife("minutes");
  return get<Health>("/health", {});
}

export async function searchStations(q: string) {
  "use cache";
  cacheLife("days");
  return get<Station[]>("/v1/stations", { q, limit: 8 });
}

export async function getTrains(from: string, to: string, date: string, after?: string) {
  "use cache";
  cacheLife("hours");
  return get<TrainsResponse>("/v1/trains", { from, to, date, after });
}

export async function getPrediction(train: string, from: string, to: string, date: string) {
  "use cache";
  cacheLife("hours");
  return get<Prediction>("/v1/predict", { train, from, to, date });
}

export async function getHistory(train: string, station: string) {
  "use cache";
  cacheLife("hours");
  return get<History>("/v1/history", { train, station, limit: 30 });
}

export async function getModelInfo() {
  "use cache";
  cacheLife("hours");
  return get<ModelInfo>("/v1/model", {});
}
