"use client";

import Link from "next/link";

/** Fängt Fehler beim Rendern ab, vor allem eine nicht erreichbare API. */
export default function Error({ retry }: { error: unknown; retry: () => void }) {
  return (
    <div className="max-w-xl space-y-4 py-10">
      <p className="font-mono text-sm font-semibold text-rot-text">Störung im Betriebsablauf</p>
      <h1 className="text-3xl font-bold">Das Orakel ist gerade nicht erreichbar</h1>
      <p className="text-grau">
        Vermutlich ist es nach einer Pause noch nicht ganz wach, oder es gibt eine echte Störung. Wir bitten um
        Verständnis. Ein zweiter Versuch hilft meistens.
      </p>
      <div className="flex gap-3">
        <button
          type="button"
          onClick={() => retry()}
          className="rounded-lg bg-rot px-5 py-3 font-semibold text-white hover:bg-rot-text"
        >
          Nochmal versuchen
        </button>
        <Link href="/" className="rounded-lg border border-linie bg-karte px-5 py-3 font-semibold hover:border-anthrazit">
          Zur Startseite
        </Link>
      </div>
    </div>
  );
}
