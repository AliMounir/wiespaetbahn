import Link from "next/link";
import { Logo } from "./Logo";

export function SiteHeader() {
  return (
    <header className="border-b border-linie bg-karte">
      <div className="h-1 bg-rot" />
      <div className="mx-auto flex max-w-5xl items-center justify-between gap-4 px-4 py-3">
        <Link href="/" aria-label="WieSpätBahn, zur Startseite" className="rounded-md">
          <Logo />
        </Link>
        <nav aria-label="Hauptnavigation" className="flex items-center gap-1 text-sm font-medium">
          <Link href="/" className="hidden rounded-md px-3 py-2 hover:bg-papier sm:inline-block">
            Suche
          </Link>
          <Link href="/orakel" className="rounded-md px-3 py-2 hover:bg-papier">
            <span className="sm:hidden">Bewertung</span>
            <span className="hidden sm:inline">Wie gut ist das Orakel?</span>
          </Link>
        </nav>
      </div>
    </header>
  );
}
