/** Verspätungsklassen: Reihenfolge, Beschriftung und Farbe (ordinale Rot-Rampe, Ausfall in Anthrazit). */
export const CLASSES = [
  { key: "on_time", label: "pünktlich (unter 6 Min.)", short: "pünktlich", color: "var(--color-k0)" },
  { key: "6_15", label: "6–15 Min. zu spät", short: "6–15 Min.", color: "var(--color-k1)" },
  { key: "16_30", label: "16–30 Min. zu spät", short: "16–30 Min.", color: "var(--color-k2)" },
  { key: "31_60", label: "31–60 Min. zu spät", short: "31–60 Min.", color: "var(--color-k3)" },
  { key: "over_60", label: "über 60 Min. zu spät", short: "über 60 Min.", color: "var(--color-k4)" },
  { key: "cancelled", label: "fällt aus", short: "fällt aus", color: "var(--color-k5)" },
] as const;

export type ClassInfo = (typeof CLASSES)[number];

/** Klasse einer tatsächlichen Fahrt (Grenzen wie im Modell: <6, 6–15, 16–30, 31–60, >60) */
export function classOfRun(delay: number | null, cancelled: boolean): ClassInfo {
  if (cancelled || delay === null) return CLASSES[5];
  if (delay < 6) return CLASSES[0];
  if (delay <= 15) return CLASSES[1];
  if (delay <= 30) return CLASSES[2];
  if (delay <= 60) return CLASSES[3];
  return CLASSES[4];
}
