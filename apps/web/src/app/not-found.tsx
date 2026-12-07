import Link from "next/link";

export default function NotFound() {
  return (
    <div className="max-w-xl space-y-4 py-10">
      <p className="font-mono text-sm font-semibold text-rot-text">Fehler 404</p>
      <h1 className="text-3xl font-bold">Dieses Gleis gibt es nicht</h1>
      <p className="text-grau">
        Die Seite ist weg, umgeleitet oder fährt heute in umgekehrter Wagenreihung. Auf der Startseite geht es weiter.
      </p>
      <Link href="/" className="inline-block rounded-lg bg-rot px-5 py-3 font-semibold text-white hover:bg-rot-text">
        Zur Suche
      </Link>
    </div>
  );
}
