"use client";

import { useState } from "react";
import type { ModelInfo } from "@/lib/api";

type Bin = ModelInfo["calibration_on_time"][number];

const SIZE = 300;
const PAD = { l: 54, r: 12, t: 12, b: 36 };
const W = SIZE - PAD.l - PAD.r;
const H = SIZE - PAD.t - PAD.b;
const TICKS = [0, 0.25, 0.5, 0.75, 1];
const x = (v: number) => PAD.l + v * W;
const y = (v: number) => PAD.t + (1 - v) * H;
const pct = (v: number) => `${Math.round(v * 100)} %`;

/**
 * Zuverlässigkeitsdiagramm für „pünktlich“: vorhergesagte gegen eingetretene Häufigkeit je Bereich.
 * Punkte auf der Diagonale = perfekt kalibriert, darüber = das Modell war zu pessimistisch.
 */
export function CalibrationChart({ bins }: { bins: Bin[] }) {
  const [active, setActive] = useState<number | null>(null);
  const cur = active === null ? null : bins[active];

  return (
    <figure className="relative mx-auto w-full max-w-sm">
      <svg viewBox={`0 0 ${SIZE} ${SIZE}`} className="w-full" role="img" aria-labelledby="kal-titel">
        <title id="kal-titel">
          Kalibrierung: vorhergesagte gegen tatsächliche Pünktlichkeit, je Wahrscheinlichkeitsbereich
        </title>
        {TICKS.map((t) => (
          <g key={t}>
            <line x1={x(0)} x2={x(1)} y1={y(t)} y2={y(t)} stroke={t === 0 ? "#c2c2c2" : "#e7e7e7"} strokeWidth="1" />
            <line x1={x(t)} x2={x(t)} y1={y(0)} y2={y(1)} stroke={t === 0 ? "#c2c2c2" : "#e7e7e7"} strokeWidth="1" />
            <text x={PAD.l - 6} y={y(t)} dy="0.32em" textAnchor="end" fontSize="10" fill="var(--color-grau)">
              {pct(t)}
            </text>
            <text x={x(t)} y={y(0) + 14} textAnchor="middle" fontSize="10" fill="var(--color-grau)">
              {pct(t)}
            </text>
          </g>
        ))}
        <line x1={x(0)} y1={y(0)} x2={x(1)} y2={y(1)} stroke="var(--color-grau)" strokeWidth="1" />
        <text
          x={x(0.8)}
          y={y(0.8)}
          dy="1.5em"
          fontSize="10"
          fill="var(--color-grau)"
          transform={`rotate(-45 ${x(0.8)} ${y(0.8)})`}
          textAnchor="middle"
        >
          perfekt kalibriert
        </text>
        <polyline
          points={bins.map((b) => `${x(b.vorhergesagt)},${y(b.eingetreten)}`).join(" ")}
          fill="none"
          stroke="var(--color-rot)"
          strokeWidth="2"
          strokeLinejoin="round"
          strokeLinecap="round"
        />
        {bins.map((b, i) => (
          <g
            key={b.bereich}
            tabIndex={0}
            role="button"
            aria-label={`Vorhergesagt ${pct(b.vorhergesagt)}, eingetreten ${pct(b.eingetreten)}, ${b.n.toLocaleString("de-DE")} Ankünfte`}
            onMouseEnter={() => setActive(i)}
            onMouseLeave={() => setActive(null)}
            onFocus={() => setActive(i)}
            onBlur={() => setActive(null)}
            className="cursor-default outline-none"
          >
            <circle cx={x(b.vorhergesagt)} cy={y(b.eingetreten)} r="12" fill="transparent" />
            <circle
              cx={x(b.vorhergesagt)}
              cy={y(b.eingetreten)}
              r={active === i ? 6 : 4.5}
              fill="var(--color-rot)"
              stroke="#fff"
              strokeWidth="2"
            />
          </g>
        ))}
        <text x={x(0.5)} y={SIZE - 4} textAnchor="middle" fontSize="11" fill="var(--color-grau)">
          vorhergesagt pünktlich
        </text>
        <text
          x={10}
          y={y(0.5)}
          textAnchor="middle"
          fontSize="11"
          fill="var(--color-grau)"
          transform={`rotate(-90 10 ${y(0.5)})`}
        >
          tatsächlich pünktlich
        </text>
      </svg>
      {cur && (
        <div
          role="status"
          className="pointer-events-none absolute z-10 -translate-x-1/2 -translate-y-full whitespace-nowrap rounded-md border border-linie bg-karte px-2 py-1 text-xs shadow-md"
          style={{
            left: `${(x(cur.vorhergesagt) / SIZE) * 100}%`,
            top: `calc(${(y(cur.eingetreten) / SIZE) * 100}% - 10px)`,
          }}
        >
          <span className="font-semibold">{pct(cur.eingetreten)} eingetreten</span>{" "}
          <span className="text-grau">
            bei {pct(cur.vorhergesagt)} vorhergesagt · {cur.n.toLocaleString("de-DE")} Ankünfte
          </span>
        </div>
      )}
    </figure>
  );
}
