import type { Metadata } from "next";
import Link from "next/link";
import { connection } from "next/server";
import { Suspense } from "react";
import { CalibrationChart } from "@/components/CalibrationChart";
import { Notice, WakingOracle } from "@/components/ui";
import { getModelInfo, type MetricSet, type ModelInfo } from "@/lib/api";
import { deNumber, formatDateLong } from "@/lib/format";
import { REPO_URL } from "@/lib/site";

export const metadata: Metadata = {
  title: "Wie gut ist das Orakel?",
  description: "Ehrliche Bewertung des Verspätungsmodells auf zwei Testmonaten, gegen starke Vergleichsmethoden.",
};

export default function Page() {
  return (
    <div className="space-y-10">
      <header className="max-w-2xl space-y-3">
        <p className="text-sm font-semibold uppercase tracking-wide text-rot-text">Selbstkritik</p>
        <h1 className="text-3xl font-bold tracking-tight sm:text-4xl">Wie gut ist das Orakel?</h1>
        <p className="text-lg text-grau">
          Ein Orakel, das nur „wird schon spät“ sagt, hat meistens recht und hilft trotzdem niemandem. Deshalb muss es
          sich hier mit ehrlichen Gegnern messen, auf Daten, die es vorher nie gesehen hat.
        </p>
      </header>
      <Suspense fallback={<WakingOracle lines={5} />}>
        <Bewertung />
      </Suspense>
    </div>
  );
}

const METHODEN: { prefix: string; name: string; text: string }[] = [
  { prefix: "A:", name: "„Der Fahrplan stimmt“", text: "sagt immer: pünktlich, mit voller Überzeugung" },
  { prefix: "Netz", name: "Netz-Durchschnitt", text: "Verteilung aller Fernzüge der letzten 4 Wochen" },
  { prefix: "B:", name: "Historie dieses Zugs", text: "eigene Bilanz des Zugs an diesem Bahnhof, 91 Tage, geglättet" },
  { prefix: "LightGBM", name: "Das Orakel (LightGBM)", text: "83 Merkmale, kalibriert" },
];

const MERKMALE: Record<string, string> = {
  eva: "Zielbahnhof",
  hour: "Uhrzeit der Ankunft",
  run_minutes: "Fahrzeit seit dem Start des Zugs",
  stop_num: "Nummer des Halts auf der Strecke",
  n_stops: "Anzahl Halte des Zugs",
  is_weekend: "Wochenende",
  dow: "Wochentag",
  month: "Monat",
  train_type: "Zugart",
};
const GRUPPEN: Record<string, string> = {
  zug_halt: "Zug am Bahnhof",
  fenster: "andere Züge zur selben Stunde",
  zug: "Zug auf der ganzen Strecke",
  halt: "Bahnhof",
  netz: "ganzes Netz",
};
const STATS: Record<string, string> = {
  mean_delay: "Ø Verspätung",
  n: "Anzahl Ankünfte",
  p1: "Anteil 6–15 Min.",
  p2: "Anteil 16–30 Min.",
  p3: "Anteil 31–60 Min.",
  p4: "Anteil über 60 Min.",
  p5: "Ausfallquote",
};

function merkmal(name: string): string {
  if (MERKMALE[name]) return MERKMALE[name];
  const m = name.match(/^(zug_halt|fenster|zug|halt|netz)_(\d+)_(.+)$/);
  if (!m) return name;
  return `${STATS[m[3]] ?? m[3]}, ${GRUPPEN[m[1]]} (${m[2]} Tage)`;
}

const num = (s: string) => Number(s.replace(/,/g, "").replace("%", "").trim());

async function Bewertung() {
  await connection();
  const res = await getModelInfo();
  if (!res.ok) {
    return (
      <Notice tone="warn">
        <p>Die Bewertung ist gerade nicht abrufbar ({res.detail}).</p>
      </Notice>
    );
  }
  const m = res.data;
  const rows = METHODEN.map((meth) => {
    const key = Object.keys(m.test).find((k) => k.startsWith(meth.prefix));
    return key ? { ...meth, metrics: m.test[key] } : null;
  }).filter((r): r is (typeof METHODEN)[number] & { metrics: MetricSet } => r !== null);
  const modell = rows.find((r) => r.prefix === "LightGBM")?.metrics;
  const historie = rows.find((r) => r.prefix === "B:")?.metrics;
  const besser = modell && historie ? (1 - modell.rps / historie.rps) * 100 : null;
  const ohneHistorie = m.segments.find((s) => s.Segment.startsWith("ohne eigene"));

  return (
    <div className="space-y-10">
      <section aria-label="Kurzfassung" className="grid gap-4 md:grid-cols-[2fr_3fr]">
        <div className="rounded-2xl border border-linie bg-karte p-5">
          <p className="text-sm text-grau">besser als die Historie des Zugs selbst</p>
          <p className="text-6xl font-bold tracking-tight">{besser === null ? "—" : `${deNumber(besser, 1)} %`}</p>
          <p className="mt-2 text-sm text-grau">
            weniger Prognosefehler (RPS) auf {deNumber(m.test_rows)} Ankünften aus {monat(m.test_months[0])} und{" "}
            {monat(m.test_months[1])}.
          </p>
        </div>
        <div className="space-y-3 rounded-2xl border border-linie bg-karte p-5 text-sm leading-relaxed">
          <h2 className="text-lg font-bold">Die ehrliche Kurzfassung</h2>
          <p>
            Die beste einfache Methode ist schon stark: Wie oft war <em>dieser</em> Zug an <em>diesem</em> Bahnhof in den
            letzten drei Monaten spät? Das Orakel schlägt sie, aber nur moderat. Spürbar besser ist es bei Zügen ohne
            eigene Historie, also neuen oder umbenannten
            {ohneHistorie ? ` (${deNumber(num(ohneHistorie.Verbesserung), 1)} % besser)` : ""}. Genau dann wird es am
            meisten gebraucht.
          </p>
          <p>
            <strong>Bekannte Schwäche:</strong> Das Orakel ist zu pessimistisch, wenn die Pünktlichkeit gerade steigt.
            Es lernt nur monatlich dazu und hinkt der Lage hinterher. Im Diagramm unten liegen die Punkte deshalb über
            der Diagonale.
          </p>
        </div>
      </section>

      <section aria-labelledby="vergleich" className="space-y-3">
        <h2 id="vergleich" className="text-xl font-bold">
          Vergleich auf den Testmonaten
        </h2>
        <p className="text-sm text-grau">Bei allen Werten gilt: kleiner ist besser.</p>
        <div className="overflow-x-auto rounded-2xl border border-linie bg-karte">
          <table className="w-full min-w-[40rem] text-left text-sm">
            <thead className="border-b border-linie text-xs text-grau">
              <tr>
                <th className="p-3 font-medium">Methode</th>
                <th className="p-3 text-right font-medium" title="Ranked Probability Score">
                  RPS
                </th>
                <th className="p-3 text-right font-medium">Log-Loss</th>
                <th className="p-3 text-right font-medium">Brier „über 15 Min.“</th>
                <th className="p-3 text-right font-medium">Kalibrierungsfehler</th>
              </tr>
            </thead>
            <tbody className="zahl">
              {rows.map((r) => {
                const best = r.prefix === "LightGBM";
                return (
                  <tr key={r.prefix} className={`border-t border-linie ${best ? "bg-rot-hell/50 font-semibold" : ""}`}>
                    <td className="p-3">
                      <span className="block">{r.name}</span>
                      <span className="block text-xs font-normal text-grau">{r.text}</span>
                    </td>
                    <td className="p-3 text-right">{deNumber(r.metrics.rps, 4)}</td>
                    <td className="p-3 text-right">{deNumber(r.metrics.log_loss, 3)}</td>
                    <td className="p-3 text-right">{deNumber(r.metrics.brier_ueber_15, 4)}</td>
                    <td className="p-3 text-right">{deNumber(r.metrics.ece_puenktlich * 100, 1)} %</td>
                  </tr>
                );
              })}
            </tbody>
          </table>
        </div>
        <dl className="grid gap-3 text-xs text-grau sm:grid-cols-2">
          <div>
            <dt className="inline font-semibold text-anthrazit">RPS: </dt>
            <dd className="inline">
              bestraft eine Prognose umso stärker, je weiter ihre Wahrscheinlichkeit von der tatsächlichen Klasse entfernt
              lag. „16–30 Min.“ vorhersagen ist bei 6–15 Min. weniger falsch als bei pünktlich.
            </dd>
          </div>
          <div>
            <dt className="inline font-semibold text-anthrazit">Log-Loss: </dt>
            <dd className="inline">
              wie überrascht die Methode vom tatsächlichen Ergebnis war. „Der Fahrplan stimmt“ ist von jeder Verspätung
              maximal überrascht, daher der riesige Wert.
            </dd>
          </div>
          <div>
            <dt className="inline font-semibold text-anthrazit">Brier „über 15 Min.“: </dt>
            <dd className="inline">mittleres Fehlerquadrat für die Ja-Nein-Frage „mehr als 15 Minuten zu spät?“</dd>
          </div>
          <div>
            <dt className="inline font-semibold text-anthrazit">Kalibrierungsfehler: </dt>
            <dd className="inline">
              wie weit „60 % pünktlich“ im Schnitt von der tatsächlichen Pünktlichkeit abweicht (ECE).
            </dd>
          </div>
        </dl>
      </section>

      <section aria-labelledby="kalibrierung" className="grid gap-6 rounded-2xl border border-linie bg-karte p-5 md:grid-cols-2">
        <div className="space-y-3">
          <h2 id="kalibrierung" className="text-xl font-bold">
            Meint es, was es sagt?
          </h2>
          <p className="text-sm leading-relaxed text-grau">
            Wenn das Orakel „40 % pünktlich“ sagt, sollten von allen solchen Zügen auch etwa 40 % pünktlich ankommen.
            Jeder Punkt ist ein Bereich von Prognosen. Liegt er über der Diagonale, waren die Züge pünktlicher als
            vorhergesagt.
          </p>
          <p className="text-sm leading-relaxed text-grau">
            Ergebnis: im Großen und Ganzen verlässlich, in der Mitte aber einige Prozentpunkte zu pessimistisch. Beim
            Kalibrierungsfehler liegt das Orakel damit sogar knapp hinter den einfachen Methoden. Für ein sarkastisches
            Orakel ist das charakterlich passend, statistisch aber ein Fehler, und der steht hier.
          </p>
          <details className="text-sm">
            <summary className="cursor-pointer font-medium text-grau hover:text-anthrazit">Als Tabelle anzeigen</summary>
            <KalibrierungTabelle bins={m.calibration_on_time} />
          </details>
        </div>
        <CalibrationChart bins={m.calibration_on_time} />
      </section>

      <section aria-labelledby="segmente" className="space-y-3">
        <h2 id="segmente" className="text-xl font-bold">
          Wo es besser ist und wo kaum
        </h2>
        <p className="text-sm text-grau">Verbesserung gegenüber der Historie des Zugs (RPS), je Gruppe von Ankünften.</p>
        <Segmente segments={m.segments} />
      </section>

      <section aria-labelledby="merkmale" className="space-y-3">
        <h2 id="merkmale" className="text-xl font-bold">
          Worauf das Orakel am meisten hört
        </h2>
        <p className="text-sm text-grau">
          Anteil am Gesamtgewinn aller Entscheidungsbäume (Gain). Die eigene Bilanz des Zugs am Bahnhof dominiert, der
          Bahnhof selbst folgt.
        </p>
        <Merkmale top={m.top_features} />
      </section>

      <section aria-labelledby="methode" className="space-y-3 rounded-2xl border border-linie bg-karte p-5 text-sm leading-relaxed">
        <h2 id="methode" className="text-xl font-bold">
          Wie es gebaut ist
        </h2>
        <ul className="list-disc space-y-1 pl-5 text-grau">
          <li>
            Daten: Ankünfte aller Fernzüge von {monat(m.trained_on_months[0])} bis {monat(m.trained_on_months[1])}, aus
            öffentlichen Daten der Bahn. Fahrten ohne Echtzeitdaten, Ausfälle des Datensammlers und Dubletten sind
            herausgefiltert.
          </li>
          <li>
            Kein Blick in die Zukunft: Jedes Merkmal stammt nur aus Monaten, die vor dem Reisetag abgeschlossen waren.
            Training, Abstimmung und Test sind zeitlich getrennt.
          </li>
          <li>
            Modell: LightGBM mit sechs Klassen, danach per Temperatur kalibriert. Die Gründe auf der Ergebnisseite sind
            exakte SHAP-Werte, zu verständlichen Gruppen zusammengefasst.
          </li>
          <li>
            Training und Betrieb rechnen die Merkmale mit demselben SQL. Ein Test prüft, dass beide Wege für echte Fahrten
            identische Werte liefern.
          </li>
          <li>
            Modell vom {formatDateLong(m.model_created)}, Datenstand {formatDateLong(m.history_until)}. Monatlich neu
            trainiert.
          </li>
        </ul>
        <p>
          Code, Modellkarte und Datenqualitäts-Bericht:{" "}
          <a href={REPO_URL} className="font-medium text-rot-text underline underline-offset-2">
            GitHub
          </a>
          . Zurück zur{" "}
          <Link href="/" className="font-medium text-rot-text underline underline-offset-2">
            Suche
          </Link>
          .
        </p>
      </section>
    </div>
  );
}

const MONATE = ["Jan.", "Feb.", "März", "Apr.", "Mai", "Juni", "Juli", "Aug.", "Sept.", "Okt.", "Nov.", "Dez."];
function monat(ym: string): string {
  const [y, mo] = ym.split("-").map(Number);
  return `${MONATE[mo - 1]} ${y}`;
}

function KalibrierungTabelle({ bins }: { bins: ModelInfo["calibration_on_time"] }) {
  return (
    <table className="zahl mt-3 w-full text-left">
      <thead className="text-xs text-grau">
        <tr>
          <th className="py-1 font-medium">Bereich</th>
          <th className="py-1 text-right font-medium">vorhergesagt</th>
          <th className="py-1 text-right font-medium">eingetreten</th>
          <th className="py-1 text-right font-medium">Ankünfte</th>
        </tr>
      </thead>
      <tbody>
        {bins.map((b) => (
          <tr key={b.bereich} className="border-t border-linie">
            <td className="py-1">{b.bereich.replace(/\./g, ",")}</td>
            <td className="py-1 text-right">{deNumber(b.vorhergesagt * 100, 1)} %</td>
            <td className="py-1 text-right">{deNumber(b.eingetreten * 100, 1)} %</td>
            <td className="py-1 text-right">{deNumber(b.n)}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function Segmente({ segments }: { segments: Record<string, string>[] }) {
  const max = Math.max(...segments.map((s) => num(s.Verbesserung)));
  return (
    <ul className="space-y-2 rounded-2xl border border-linie bg-karte p-5">
      {segments.map((s) => {
        const v = num(s.Verbesserung);
        return (
          <li key={s.Segment} className="grid grid-cols-[1fr_3.5rem] items-center gap-x-3 text-sm sm:grid-cols-[18rem_1fr_3.5rem]">
            <span>
              {s.Segment}{" "}
              <span className="zahl text-xs text-grau">· {deNumber(num(s["Ankünfte"]))} Ankünfte</span>
            </span>
            <span className="relative order-last col-span-2 h-2 rounded-r-[4px] bg-papier sm:order-none sm:col-span-1" aria-hidden="true">
              <span className="absolute inset-y-0 left-0 rounded-r-[4px] bg-rot" style={{ width: `${(v / max) * 100}%` }} />
            </span>
            <span className="zahl text-right font-semibold">{deNumber(v, 1)} %</span>
          </li>
        );
      })}
    </ul>
  );
}

function Merkmale({ top }: { top: Record<string, number> }) {
  const entries = Object.entries(top).slice(0, 10);
  const max = Math.max(...entries.map(([, v]) => v));
  return (
    <ol className="space-y-2 rounded-2xl border border-linie bg-karte p-5">
      {entries.map(([name, v]) => (
        <li key={name} className="grid grid-cols-[1fr_3.5rem] items-center gap-x-3 text-sm sm:grid-cols-[24rem_1fr_3.5rem]">
          <span>{merkmal(name)}</span>
          <span className="relative order-last col-span-2 h-2 rounded-r-[4px] bg-papier sm:order-none sm:col-span-1" aria-hidden="true">
            <span className="absolute inset-y-0 left-0 rounded-r-[4px] bg-anthrazit" style={{ width: `${(v / max) * 100}%` }} />
          </span>
          <span className="zahl text-right font-semibold">{deNumber(v, 1)} %</span>
        </li>
      ))}
    </ol>
  );
}
