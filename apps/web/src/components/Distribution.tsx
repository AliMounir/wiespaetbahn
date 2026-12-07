import type { Prediction } from "@/lib/api";
import { CLASSES } from "@/lib/classes";
import { pct } from "@/lib/format";

/**
 * Verteilung über die sechs Klassen als Balkenliste: ein Balken je Klasse, Länge = Wahrscheinlichkeit
 * (Skala 0–100 %), Wert direkt daneben. Reihenfolge bleibt die natürliche (pünktlich → Ausfall).
 */
export function Distribution({ classes }: { classes: Prediction["prediction"]["classes"] }) {
  const byKey = new Map(classes.map((c) => [c.key, c.probability]));
  const top = classes.reduce((a, b) => (b.probability > a.probability ? b : a)).key;
  return (
    <figure className="space-y-3">
      <figcaption className="sr-only">Wahrscheinlichkeit je Verspätungsklasse bei Ankunft</figcaption>
      <ul className="space-y-2">
        {CLASSES.map((c) => {
          const p = byKey.get(c.key) ?? 0;
          return (
            <li
              key={c.key}
              className="grid grid-cols-[8.5rem_1fr_3.5rem] items-center gap-3 rounded-md text-sm sm:grid-cols-[11rem_1fr_3.5rem]"
              aria-label={`${c.label}: ${pct(p)}`}
            >
              <span className={c.key === top ? "font-semibold" : "text-grau"}>{c.short}</span>
              <span className="relative h-3 rounded-r-[4px] bg-papier" aria-hidden="true">
                <span
                  className="absolute inset-y-0 left-0 rounded-r-[4px]"
                  style={{ width: `${Math.max(p * 100, p > 0 ? 0.8 : 0)}%`, background: c.color }}
                />
              </span>
              <span className={`zahl text-right ${c.key === top ? "font-semibold" : ""}`}>{pct(p)}</span>
            </li>
          );
        })}
      </ul>
    </figure>
  );
}
