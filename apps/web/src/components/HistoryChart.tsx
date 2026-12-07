"use client";

import { useState } from "react";
import type { HistoryRun } from "@/lib/api";
import { CLASSES, classOfRun } from "@/lib/classes";
import { formatDateShort, weekdayShort } from "@/lib/format";

const CAP = 60; // Minuten; längere Verspätungen stoßen oben an und bekommen eine Markierung
const TICKS = [0, 15, 30, 45, 60];

function describe(run: HistoryRun): string {
  const tag = `${weekdayShort(run.date)}, ${formatDateShort(run.date)}`;
  if (run.cancelled) return `${tag}: fiel aus`;
  if ((run.delay_min ?? 0) < 6) return `${tag}: pünktlich (${run.delay_min} Min.)`;
  return `${tag}: ${run.delay_min} Min. zu spät`;
}

/** Säulen je Fahrt (älteste links). Höhe = Verspätung bei Ankunft, Farbe = Klasse, Ausfall = volle Säule. */
export function HistoryChart({ runs }: { runs: HistoryRun[] }) {
  const ordered = [...runs].reverse();
  const [active, setActive] = useState<number | null>(null);
  const current = active === null ? null : ordered[active];

  return (
    <figure className="space-y-3">
      <figcaption className="sr-only">
        Verspätung bei Ankunft für die letzten {runs.length} Fahrten, älteste zuerst. Werte auch in der Tabelle darunter.
      </figcaption>
      <div className="relative pl-8">
        {/* Raster und Achse */}
        <div className="pointer-events-none absolute inset-y-0 left-0 right-0" aria-hidden="true">
          {TICKS.map((t) => (
            <div
              key={t}
              className="absolute left-0 right-0 flex items-center"
              style={{ bottom: `${(t / CAP) * 100}%`, transform: "translateY(50%)" }}
            >
              <span className="zahl w-7 pr-1 text-right text-[11px] text-grau">{t === CAP ? "60+" : t}</span>
              <span className={`h-px flex-1 ${t === 0 ? "bg-[#c2c2c2]" : "bg-linie"}`} />
            </div>
          ))}
        </div>
        <ol className="relative flex h-40 items-end gap-[2px]" onMouseLeave={() => setActive(null)}>
          {ordered.map((run, i) => {
            const cls = classOfRun(run.delay_min, run.cancelled);
            const value = run.cancelled ? CAP : Math.min(run.delay_min ?? 0, CAP);
            const capped = !run.cancelled && (run.delay_min ?? 0) > CAP;
            return (
              <li key={run.date} className="flex h-full flex-1 justify-center">
                <button
                  type="button"
                  aria-label={describe(run)}
                  onMouseEnter={() => setActive(i)}
                  onFocus={() => setActive(i)}
                  onBlur={() => setActive(null)}
                  className="group relative flex h-full w-full max-w-6 items-end justify-center rounded-sm focus-visible:outline-2"
                >
                  <span
                    className={`block w-full max-w-4 rounded-t-[4px] transition-opacity ${
                      active !== null && active !== i ? "opacity-50" : ""
                    }`}
                    style={{ height: `max(3px, ${(value / CAP) * 100}%)`, background: cls.color }}
                  />
                  {capped && (
                    <span className="absolute -top-3 text-[10px] font-bold text-anthrazit" aria-hidden="true">
                      ▲
                    </span>
                  )}
                  {run.cancelled && (
                    <span className="absolute top-1 text-[10px] font-bold text-white" aria-hidden="true">
                      ✕
                    </span>
                  )}
                </button>
              </li>
            );
          })}
        </ol>
        {current && (
          <div
            role="status"
            className="pointer-events-none absolute -top-2 z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md border border-linie bg-karte px-2 py-1 text-xs shadow-md"
            style={{ left: `calc(2rem + (100% - 2rem) * ${(active! + 0.5) / ordered.length})` }}
          >
            <span className="font-semibold">
              {current.cancelled ? "Ausfall" : `${current.delay_min} Min.`}
            </span>{" "}
            <span className="text-grau">
              {weekdayShort(current.date)}, {formatDateShort(current.date)}
            </span>
          </div>
        )}
      </div>
      <div className="flex justify-between pl-8 text-[11px] text-grau" aria-hidden="true">
        <span>{formatDateShort(ordered[0].date)}</span>
        <span>{formatDateShort(ordered[ordered.length - 1].date)}</span>
      </div>
      <ul className="flex flex-wrap gap-x-4 gap-y-1 text-xs text-grau" aria-label="Legende">
        {CLASSES.map((c) => (
          <li key={c.key} className="flex items-center gap-1.5">
            <span className="h-2.5 w-2.5 rounded-sm" style={{ background: c.color }} aria-hidden="true" />
            {c.short}
          </li>
        ))}
        <li className="flex items-center gap-1.5">
          <span aria-hidden="true" className="font-bold text-anthrazit">
            ▲
          </span>
          mehr als 60 Min.
        </li>
      </ul>
    </figure>
  );
}
