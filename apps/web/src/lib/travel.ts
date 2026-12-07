import "server-only";
import { connection } from "next/server";
import { getHealth, searchStations } from "./api";
import { addDays, isIsoDate, nowInBerlin } from "./format";

/** Fahrplanwechsel: zweiter Sonntag im Dezember */
export function timetableChange(year: number): string {
  const dec1 = new Date(Date.UTC(year, 11, 1));
  const firstSunday = 1 + ((7 - dec1.getUTCDay()) % 7);
  return `${year}-12-${String(firstSunday + 7).padStart(2, "0")}`;
}

export type DateRange = { min: string; max: string; historyUntil: string };

export type TravelWindow = { today: string; now: string; range?: DateRange };

/**
 * Heute (Berlin) und der erlaubte Reisezeitraum: frühestens heute bzw. der Stichtag des Modells,
 * spätestens das Ende des Prognosezeitraums der API. Liest die Uhr, deshalb nur zur Anfragezeit.
 * Ohne Verbindung zur API gibt es keine Grenzen, das Formular funktioniert trotzdem.
 */
export async function travelWindow(): Promise<TravelWindow> {
  await connection();
  const { date: today, time: now } = nowInBerlin(new Date());
  try {
    const h = await getHealth();
    if (h.ok) {
      const max = h.data.max_date;
      const min = [h.data.cutoff, today].sort()[1];
      return { today, now, range: { min: min > max ? max : min, max, historyUntil: h.data.history_until } };
    }
  } catch {
    /* API schläft oder ist weg: ohne Grenzen weiter */
  }
  return { today, now };
}

export function clampDate(date: string, range?: DateRange): string {
  if (!range) return date;
  if (date < range.min) return range.min;
  if (date > range.max) return range.max;
  return date;
}

export function pickDate(requested: string | undefined, fallback: string, range?: DateRange) {
  const wanted = isIsoDate(requested) ? requested : fallback;
  const date = clampDate(wanted, range);
  return { date, adjusted: isIsoDate(requested) && date !== requested };
}

export type ResolvedStation = { name: string; guessed: boolean } | null;

/** Eingabe → Bahnhofsname der API. Exakte Treffer zuerst, sonst der beste Vorschlag. */
export async function resolveStation(input: string): Promise<ResolvedStation> {
  const q = input.trim();
  if (q.length < 2) return null;
  const result = await searchStations(q.toLowerCase());
  if (!result.ok || result.data.length === 0) return null;
  const exact = result.data.find((s) => s.name.toLowerCase() === q.toLowerCase());
  if (exact) return { name: exact.name, guessed: false };
  return { name: result.data[0].name, guessed: true };
}

export function neighbourDays(date: string, range?: DateRange) {
  const prev = addDays(date, -1);
  const next = addDays(date, 1);
  return {
    prev: !range || prev >= range.min ? prev : undefined,
    next: !range || next <= range.max ? next : undefined,
  };
}
