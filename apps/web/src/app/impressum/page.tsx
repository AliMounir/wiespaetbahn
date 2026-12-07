import type { Metadata } from "next";
import { Suspense } from "react";
import { KontaktBlock } from "@/components/KontaktBlock";
import { Skeleton } from "@/components/ui";

export const metadata: Metadata = { title: "Impressum", robots: { index: false } };

export default function Page() {
  return (
    <article className="max-w-2xl space-y-6 leading-relaxed">
      <h1 className="text-3xl font-bold">Impressum</h1>
      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Angaben gemäß § 5 DDG</h2>
        <Suspense fallback={<Skeleton lines={1} />}>
          <KontaktBlock />
        </Suspense>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Worum es hier geht</h2>
        <p>
          WieSpätBahn ist ein privates, nicht kommerzielles Projekt zur Demonstration von Machine Learning. Es ist kein
          Angebot der Deutschen Bahn AG und steht in keiner Verbindung zu ihr. Die Prognosen dienen der Unterhaltung und
          sind keine Grundlage für Reiseentscheidungen.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Datenquelle</h2>
        <p>
          Verwendet wird der Datensatz{" "}
          <a href="https://huggingface.co/datasets/piebro/deutsche-bahn-data" className="underline underline-offset-2">
            piebro/deutsche-bahn-data
          </a>{" "}
          unter der Lizenz{" "}
          <a href="https://creativecommons.org/licenses/by/4.0/deed.de" className="underline underline-offset-2">
            CC BY 4.0
          </a>
          . Er beruht auf der Timetables-API der Deutschen Bahn. Die Daten wurden gefiltert, bereinigt und zu
          Kennzahlen und Prognosen weiterverarbeitet.
        </p>
      </section>
      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Haftung</h2>
        <p>
          Alle Angaben ohne Gewähr. Für die Inhalte verlinkter externer Seiten sind ausschließlich deren Betreiber
          verantwortlich.
        </p>
      </section>
    </article>
  );
}
