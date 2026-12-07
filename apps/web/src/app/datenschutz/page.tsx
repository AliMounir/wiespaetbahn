import type { Metadata } from "next";
import { Suspense } from "react";
import { KontaktBlock } from "@/components/KontaktBlock";
import { Skeleton } from "@/components/ui";

export const metadata: Metadata = { title: "Datenschutz", robots: { index: false } };

export default function Page() {
  return (
    <article className="max-w-2xl space-y-6 leading-relaxed">
      <h1 className="text-3xl font-bold">Datenschutz</h1>
      <p className="text-lg text-grau">
        Kurz: keine Cookies, kein Tracking, keine Konten. Gespeichert wird so wenig wie möglich.
      </p>

      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Verantwortlich</h2>
        <Suspense fallback={<Skeleton lines={1} />}>
          <KontaktBlock />
        </Suspense>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Was beim Besuch passiert</h2>
        <ul className="list-disc space-y-2 pl-5">
          <li>
            <strong>Website (Hosting bei Vercel):</strong> Beim Aufruf verarbeitet der Hoster technisch nötige Daten wie
            IP-Adresse, Zeitpunkt und aufgerufene Seite, um die Seite auszuliefern und gegen Missbrauch zu schützen
            (Art. 6 Abs. 1 lit. f DSGVO). Diese Server-Protokolle verwaltet der Hoster.
          </li>
          <li>
            <strong>Prognose-API (ebenfalls bei Vercel):</strong> Deine Suche (Bahnhöfe, Zug, Datum) wird vom Server
            der Website an die API geschickt, damit sie die Prognose berechnen kann. Das Zugriffsprotokoll der API
            enthält Pfad, Suchbegriffe, Status und Dauer, aber <strong>keine IP-Adressen</strong>. Die IP dient nur
            kurzzeitig im Arbeitsspeicher dazu, zu viele Anfragen pro Minute zu begrenzen. Protokolle werden nicht
            dauerhaft gespeichert.
          </li>
          <li>
            <strong>Schriften</strong> werden von dieser Seite selbst ausgeliefert. Es gibt keine Verbindung zu Google
            Fonts oder anderen Drittanbietern im Browser.
          </li>
          <li>
            <strong>Keine Cookies, keine Analyse-Tools, keine Werbung.</strong> Es gibt nichts, wozu du zustimmen musst.
          </li>
        </ul>
      </section>

      <section className="space-y-2">
        <h2 className="text-lg font-semibold">Deine Rechte</h2>
        <p>
          Du hast das Recht auf Auskunft, Berichtigung, Löschung, Einschränkung der Verarbeitung und Widerspruch (Art.
          15–21 DSGVO) sowie auf Beschwerde bei einer Datenschutz-Aufsichtsbehörde. Melde dich dafür einfach über die
          Kontaktadresse oben.
        </p>
      </section>
    </article>
  );
}
