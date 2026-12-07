import Link from "next/link";

export function Notice({ tone = "info", children }: { tone?: "info" | "warn"; children: React.ReactNode }) {
  const style = tone === "warn" ? "border-gelb bg-gelb-hell" : "border-linie bg-karte";
  return (
    <div role="note" className={`flex gap-3 rounded-xl border-l-4 p-4 text-sm ${style}`}>
      <span aria-hidden="true" className="font-bold">
        {tone === "warn" ? "!" : "i"}
      </span>
      <div className="space-y-1">{children}</div>
    </div>
  );
}

export function TrainBadge({ name }: { name: string }) {
  return (
    <span className="inline-flex items-center rounded-md bg-anthrazit px-2 py-0.5 font-mono text-sm font-semibold text-white">
      {name}
    </span>
  );
}

export function BackLink({ href, children }: { href: string; children: React.ReactNode }) {
  return (
    <Link href={href} className="inline-flex items-center gap-1 text-sm font-medium text-grau hover:text-anthrazit">
      <span aria-hidden="true">←</span> {children}
    </Link>
  );
}

export function Skeleton({ lines = 4 }: { lines?: number }) {
  return (
    <div className="space-y-3" aria-hidden="true">
      {Array.from({ length: lines }, (_, i) => (
        <div key={i} className="h-16 animate-pulse rounded-xl bg-linie/60" />
      ))}
    </div>
  );
}

/** Ladeanzeige: Die API skaliert bei Leerlauf auf null, der erste Aufruf dauert dann einige Sekunden. */
export function WakingOracle({ lines = 4 }: { lines?: number }) {
  return (
    <div className="space-y-4">
      <p role="status" className="text-sm text-grau">
        Das Orakel wird befragt. Falls es gerade geschlafen hat, dauert das ein paar Sekunden.
      </p>
      <Skeleton lines={lines} />
    </div>
  );
}
