import type { Reason } from "@/lib/api";

/** Die drei stärksten Gründe (SHAP-Gruppen) mit Richtung, immer als Symbol + Wort, nie nur als Farbe. */
export function Reasons({ reasons }: { reasons: Reason[] }) {
  return (
    <ol className="grid gap-3 md:grid-cols-3">
      {reasons.map((r, i) => {
        const dafuer = r.effect === "für Pünktlichkeit";
        return (
          <li key={r.group} className="flex flex-col gap-2 rounded-2xl border border-linie bg-karte p-4">
            <div className="flex items-center justify-between gap-2">
              <span className="text-xs font-semibold text-grau">Grund {i + 1}</span>
              <span
                className={`inline-flex items-center gap-1 rounded-full px-2 py-0.5 text-xs font-semibold ${
                  dafuer ? "bg-gruen-hell text-gruen" : "bg-rot-hell text-rot-text"
                }`}
              >
                <span aria-hidden="true">{dafuer ? "▲" : "▼"}</span>
                {dafuer ? "spricht für Pünktlichkeit" : "spricht dagegen"}
              </span>
            </div>
            <h3 className="font-semibold leading-snug">{r.title}</h3>
            <p className="text-sm leading-relaxed text-grau">{r.text}</p>
          </li>
        );
      })}
    </ol>
  );
}
