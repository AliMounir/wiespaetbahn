import Link from "next/link";
import { Suspense } from "react";
import { SearchForm } from "@/components/SearchForm";
import { clampDate, travelWindow } from "@/lib/travel";

const BEISPIELE = [
  { von: "Stuttgart Hbf", nach: "München Hbf", text: "Stuttgart → München" },
  { von: "Hamburg Hbf", nach: "Berlin Hauptbahnhof", text: "Hamburg → Berlin" },
  { von: "Köln Hbf", nach: "Frankfurt (Main) Hbf", text: "Köln → Frankfurt" },
];

export default function Home() {
  return (
    <div className="space-y-12">
      <section className="space-y-6">
        <div className="max-w-2xl space-y-3">
          <p className="text-sm font-semibold uppercase tracking-wide text-rot-text">Das Verspätungsorakel</p>
          <h1 className="text-3xl font-bold tracking-tight sm:text-5xl">Wie spät kommt dein Zug wirklich?</h1>
          <p className="text-lg text-grau">
            Der Fahrplan sagt, wann dein ICE ankommen soll. Das Orakel sagt, wann er wahrscheinlich ankommt. Gerechnet
            aus fast sechs Millionen echten Ankünften im Fernverkehr.
          </p>
        </div>

        <Suspense fallback={<SearchForm date="" />}>
          <SearchWithDefaults />
        </Suspense>

        <p className="text-sm text-grau">
          Ausprobieren:{" "}
          {BEISPIELE.map((b, i) => (
            <span key={b.von}>
              {i > 0 && " · "}
              <Link
                href={{ pathname: "/verbindungen", query: { von: b.von, nach: b.nach } }}
                className="font-medium text-anthrazit underline decoration-linie underline-offset-4 hover:decoration-rot"
              >
                {b.text}
              </Link>
            </span>
          ))}
        </p>
      </section>

      <section aria-labelledby="so-gehts" className="space-y-4">
        <h2 id="so-gehts" className="text-xl font-bold">
          So funktioniert das Orakel
        </h2>
        <div className="grid gap-4 sm:grid-cols-3">
          <Erklaerung titel="Echte Historie">
            Ankünfte aller Fernzüge aus 29 Monaten, aus öffentlichen Daten der Bahn. Messlücken und doppelte Einträge
            sind herausgefiltert.
          </Erklaerung>
          <Erklaerung titel="Wahrscheinlichkeiten statt Ausreden">
            Ein Machine-Learning-Modell schätzt für deinen Zug die Chancen auf pünktlich, 6–15, 16–30, 31–60, über 60
            Minuten Verspätung oder Ausfall. Und es sagt, warum.
          </Erklaerung>
          <Erklaerung titel="Ehrlich bewertet">
            Geprüft an zwei Monaten, die das Modell nie gesehen hat, gegen eine starke Vergleichsmethode.{" "}
            <Link href="/orakel" className="font-medium text-rot-text underline underline-offset-2">
              Zur Bewertung
            </Link>
          </Erklaerung>
        </div>
      </section>
    </div>
  );
}

async function SearchWithDefaults() {
  const { today, range } = await travelWindow();
  return <SearchForm date={clampDate(today, range)} minDate={range?.min} maxDate={range?.max} />;
}

function Erklaerung({ titel, children }: { titel: string; children: React.ReactNode }) {
  return (
    <div className="rounded-2xl border border-linie bg-karte p-5">
      <h3 className="mb-2 font-semibold">{titel}</h3>
      <p className="text-sm leading-relaxed text-grau">{children}</p>
    </div>
  );
}
