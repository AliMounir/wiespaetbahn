import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { Distribution } from "@/components/Distribution";
import { HistoryChart } from "@/components/HistoryChart";
import { Reasons } from "@/components/Reasons";
import { BackLink, Notice, TrainBadge, WakingOracle } from "@/components/ui";
import { getHistory, getPrediction, type History, type Prediction } from "@/lib/api";
import { classOfRun } from "@/lib/classes";
import { clockMinutes, deNumber, first, formatDateLong, formatDateShort, pct, weekdayShort } from "@/lib/format";
import { pickDate, travelWindow } from "@/lib/travel";

export const metadata: Metadata = { title: "Prognose" };

type SP = Promise<Record<string, string | string[] | undefined>>;
const TRAIN = /^(?:[A-Za-z]{1,4}\s*)?\d{1,5}$/;

export default function Page({ searchParams }: { searchParams: SP }) {
  return (
    <Suspense fallback={<WakingOracle lines={6} />}>
      <Prognose searchParams={searchParams} />
    </Suspense>
  );
}

async function Prognose({ searchParams }: { searchParams: SP }) {
  const sp = await searchParams;
  const zug = first(sp.zug)?.trim() ?? "";
  const von = first(sp.von)?.trim() ?? "";
  const nach = first(sp.nach)?.trim() ?? "";
  if (!TRAIN.test(zug) || von.length < 2 || nach.length < 2) redirect("/");

  const { today, range } = await travelWindow();
  const { date, adjusted } = pickDate(first(sp.datum), today, range);
  const zurueck = { pathname: "/verbindungen", query: { von, nach, datum: date } };

  const [pred, hist] = await Promise.all([getPrediction(zug, von, nach, date), getHistory(zug, nach)]);

  if (!pred.ok) {
    return (
      <div className="space-y-6">
        <BackLink href="/">Neue Suche</BackLink>
        <h1 className="text-2xl font-bold">Dazu schweigt das Orakel</h1>
        <Notice tone="warn">
          <p>{pred.detail}</p>
          {pred.status === 404 && (
            <p>
              Es kennt nur Züge, die im letzten Monat regelmäßig direkt zwischen beiden Bahnhöfen gefahren sind.{" "}
              <Link href={zurueck} className="font-semibold underline underline-offset-2">
                Verbindungen ansehen
              </Link>
            </p>
          )}
        </Notice>
      </div>
    );
  }

  const { train, prediction: p, reasons, comment, basis } = pred.data;
  const history = hist.ok ? hist.data : null;

  return (
    <div className="space-y-10">
      <div className="space-y-4">
        <BackLink href={`/verbindungen?${new URLSearchParams({ von, nach, datum: date })}`}>
          Alle Züge {train.from} → {train.to}
        </BackLink>
        {adjusted && (
          <Notice tone="warn">
            <p>Für das gewünschte Datum gibt es keine Prognose. Gezeigt wird der {formatDateLong(date)}.</p>
          </Notice>
        )}
        <Kopf train={train} />
      </div>

      <section aria-labelledby="ankunft" className="grid gap-4 md:grid-cols-[3fr_2fr]">
        <Ankunft train={train} p={p} />
        <Kommentar comment={comment} />
      </section>

      <section aria-labelledby="verteilung" className="grid gap-6 rounded-2xl border border-linie bg-karte p-5 md:grid-cols-[2fr_3fr]">
        <div className="space-y-2">
          <h2 id="verteilung" className="text-lg font-bold">
            Wie spät genau?
          </h2>
          <p className="text-sm text-grau">
            Wahrscheinlichkeit für jede Verspätungsklasse bei Ankunft in {train.to}. Zusammen sind es 100 %.
          </p>
          <dl className="grid grid-cols-3 gap-3 pt-2">
            <Kennzahl label="pünktlich" value={pct(p.p_on_time)} />
            <Kennzahl label="über 15 Min." value={pct(p.p_over_15)} />
            <Kennzahl label="fällt aus" value={pct(p.p_cancelled)} />
          </dl>
        </div>
        <Distribution classes={p.classes} />
      </section>

      <section aria-labelledby="warum" className="space-y-3">
        <div>
          <h2 id="warum" className="text-lg font-bold">
            Warum?
          </h2>
          <p className="text-sm text-grau">
            Was die Prognose am stärksten verschiebt, gemessen mit SHAP-Werten des Modells.
          </p>
        </div>
        <Reasons reasons={reasons} />
      </section>

      {history && <Historie history={history} train={train.name} station={train.to} />}

      <p className="border-t border-linie pt-4 text-xs text-grau">
        {basis.note} Datenstand: {formatDateLong(basis.history_until)}, Modell vom {formatDateLong(basis.model_created)}.{" "}
        <Link href="/orakel" className="underline underline-offset-2">
          Wie gut ist das Orakel?
        </Link>
      </p>
    </div>
  );
}

function Kopf({ train }: { train: Prediction["train"] }) {
  return (
    <header className="space-y-2">
      <div className="flex flex-wrap items-center gap-2 text-sm text-grau">
        <TrainBadge name={train.name} />
        <span>{formatDateLong(train.date)}</span>
      </div>
      <h1 className="text-2xl font-bold sm:text-3xl">
        {train.from} <span className="text-grau">→</span> {train.to}
      </h1>
      <p className="zahl font-mono text-grau">
        ab {train.planned_departure} · an {train.planned_arrival}
        {train.arrives_next_day ? " (+1 Tag)" : ""}
      </p>
      {!train.runs_on_this_weekday && (
        <Notice tone="warn">
          <p>Achtung: An diesem Wochentag ist {train.name} im letzten Monat gar nicht gefahren.</p>
        </Notice>
      )}
    </header>
  );
}

function Ankunft({ train, p }: { train: Prediction["train"]; p: Prediction["prediction"] }) {
  const median = p.median_delay_min;
  const offset = (base: number | null) =>
    base === null ? 0 : (train.arrives_next_day ? 1 : 0) + Math.floor((clockMinutes(train.planned_arrival) + base) / 1440);
  const plusTag = (n: number) => (n > 0 ? <sup className="ml-1 text-base font-semibold text-grau">+{n}</sup> : null);
  const fallback = median === null;

  return (
    <div className="rounded-2xl border border-linie bg-karte p-5">
      <h2 id="ankunft" className="text-sm font-semibold uppercase tracking-wide text-grau">
        Ankunft in {train.to}
      </h2>
      <div className="mt-3 flex flex-wrap items-end gap-x-8 gap-y-3">
        <div>
          <p className="text-sm text-grau">laut Fahrplan</p>
          <p className="font-mono text-2xl font-semibold text-grau">
            {train.planned_arrival}
            {plusTag(offset(0))}
          </p>
        </div>
        <div>
          <p className="text-sm font-semibold text-rot-text">realistisch</p>
          <p className="text-5xl font-bold tracking-tight text-anthrazit sm:text-6xl">
            {fallback ? "—" : p.realistic_arrival}
            {!fallback && plusTag(offset(median))}
          </p>
        </div>
      </div>
      <p className="mt-4 text-sm">
        {fallback ? (
          <>Ein Ausfall ist wahrscheinlicher als eine Ankunft. Eine realistische Uhrzeit gibt es deshalb nicht.</>
        ) : median! < 1 ? (
          <>Der wahrscheinlichste Fall: pünktlich. Ja, wirklich.</>
        ) : (
          <>
            Mit 50 % Wahrscheinlichkeit bist du höchstens <strong>{median} Min.</strong> nach Plan da.
          </>
        )}{" "}
        {p.arrival_90 ? (
          <>
            Mit 90 % Wahrscheinlichkeit bis <strong className="font-mono">{p.arrival_90}</strong>. Die übrigen 10 %: noch
            später oder Ausfall.
          </>
        ) : (
          <>Eine 90-%-Grenze gibt es nicht: Dafür ist das Ausfallrisiko zu hoch.</>
        )}
      </p>
    </div>
  );
}

function Kommentar({ comment }: { comment: Prediction["comment"] }) {
  if (!comment) return null;
  return (
    <figure className="relative flex flex-col justify-center rounded-2xl bg-anthrazit p-5 text-white">
      <p className="text-xs font-semibold uppercase tracking-wide text-gelb">Das Orakel sagt</p>
      <blockquote className="mt-2 text-lg font-medium leading-snug">{comment.text}</blockquote>
      <figcaption className="mt-3 text-xs text-white/70">Stimmung: {comment.title}</figcaption>
    </figure>
  );
}

function Kennzahl({ label, value }: { label: string; value: string }) {
  return (
    <div>
      <dt className="text-xs text-grau">{label}</dt>
      <dd className="text-2xl font-semibold">{value}</dd>
    </div>
  );
}

function Historie({ history, train, station }: { history: History; train: string; station: string }) {
  const s = history.summary;
  return (
    <section aria-labelledby="historie" className="space-y-4 rounded-2xl border border-linie bg-karte p-5">
      <div>
        <h2 id="historie" className="text-lg font-bold">
          Die letzten {s.runs} Fahrten
        </h2>
        <p className="text-sm text-grau">
          So spät kam {train} zuletzt tatsächlich in {station} an. Datum = Abfahrtstag.
        </p>
      </div>
      <dl className="grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Kennzahl label="pünktlich" value={`${s.on_time_pct} %`} />
        <Kennzahl label="Ø Verspätung" value={s.mean_delay_min === null ? "—" : `${deNumber(s.mean_delay_min, 0)} Min.`} />
        <Kennzahl label="schlimmste" value={s.worst_delay_min === null ? "—" : `${s.worst_delay_min} Min.`} />
        <Kennzahl label="Ausfälle" value={String(s.cancelled)} />
      </dl>
      <HistoryChart runs={history.runs} />
      <details className="text-sm">
        <summary className="cursor-pointer font-medium text-grau hover:text-anthrazit">Als Tabelle anzeigen</summary>
        <table className="mt-3 w-full max-w-md text-left">
          <thead className="text-xs text-grau">
            <tr>
              <th className="py-1 font-medium">Fahrt vom</th>
              <th className="py-1 font-medium">Plan</th>
              <th className="py-1 text-right font-medium">Verspätung</th>
            </tr>
          </thead>
          <tbody className="zahl">
            {history.runs.map((r) => (
              <tr key={r.date} className="border-t border-linie">
                <td className="py-1">
                  {weekdayShort(r.date)}, {formatDateShort(r.date)}
                </td>
                <td className="py-1 font-mono">{r.planned_arrival}</td>
                <td className="py-1 text-right">
                  {r.cancelled ? "fiel aus" : `${r.delay_min} Min.`}{" "}
                  <span className="sr-only">({classOfRun(r.delay_min, r.cancelled).short})</span>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </section>
  );
}
