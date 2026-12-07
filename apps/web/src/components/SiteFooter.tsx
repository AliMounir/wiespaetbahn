import Link from "next/link";
import { REPO_URL } from "@/lib/site";

export function SiteFooter() {
  return (
    <footer className="mt-16 border-t border-linie bg-karte text-sm text-grau">
      <div className="mx-auto grid max-w-5xl gap-6 px-4 py-8 sm:grid-cols-[2fr_1fr]">
        <div className="space-y-2">
          <p className="font-semibold text-anthrazit">
            Kein Angebot der Deutschen Bahn. Nur zur Unterhaltung, nicht für die Reiseplanung.
          </p>
          <p>
            Die Prognosen sind Wahrscheinlichkeiten aus der Vergangenheit, keine Echtzeitdaten. Für deine Reise
            zählt die offizielle Auskunft.
          </p>
          <p>
            Daten:{" "}
            <a
              className="underline underline-offset-2 hover:text-anthrazit"
              href="https://huggingface.co/datasets/piebro/deutsche-bahn-data"
            >
              piebro/deutsche-bahn-data
            </a>{" "}
            (
            <a className="underline underline-offset-2 hover:text-anthrazit" href="https://creativecommons.org/licenses/by/4.0/deed.de">
              CC BY 4.0
            </a>
            ), ursprünglich aus der Timetables-API der Deutschen Bahn. Aufbereitet und ausgewertet für diese Seite.
          </p>
        </div>
        <nav aria-label="Rechtliches" className="flex flex-col gap-2 sm:items-end">
          <Link href="/orakel" className="hover:text-anthrazit">
            Wie gut ist das Orakel?
          </Link>
          <Link href="/impressum" className="hover:text-anthrazit">
            Impressum
          </Link>
          <Link href="/datenschutz" className="hover:text-anthrazit">
            Datenschutz
          </Link>
          <a href={REPO_URL} className="hover:text-anthrazit">
            Quellcode auf GitHub
          </a>
        </nav>
      </div>
    </footer>
  );
}
