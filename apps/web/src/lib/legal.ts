import "server-only";
import { connection } from "next/server";

/**
 * Angaben für Impressum und Datenschutz kommen aus Umgebungsvariablen (z. B. in Vercel gesetzt),
 * damit Name und Anschrift nicht im öffentlichen Repository stehen.
 *   IMPRESSUM_NAME       Vor- und Nachname
 *   IMPRESSUM_ANSCHRIFT  Straße, PLZ Ort; Zeilen mit „|“ trennen
 *   IMPRESSUM_EMAIL      Kontakt-Adresse
 */
export type Kontakt = { name: string; anschrift: string[]; email: string } | null;

export async function kontakt(): Promise<Kontakt> {
  await connection(); // zur Laufzeit lesen, nicht beim Build einbacken
  const name = process.env.IMPRESSUM_NAME?.trim();
  const anschrift = process.env.IMPRESSUM_ANSCHRIFT?.split("|").map((z) => z.trim()).filter(Boolean) ?? [];
  const email = process.env.IMPRESSUM_EMAIL?.trim();
  if (!name || anschrift.length === 0 || !email) return null;
  return { name, anschrift, email };
}
