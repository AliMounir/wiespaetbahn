/** Eigene Wortmarke: Uhr mit nachgehendem Zeiger. Kein Bezug zu Logos der Deutschen Bahn. */
export function Logo({ className = "" }: { className?: string }) {
  return (
    <span className={`inline-flex items-center gap-2 ${className}`}>
      <svg viewBox="0 0 32 32" aria-hidden="true" className="h-8 w-8 shrink-0">
        <rect x="1" y="1" width="30" height="30" rx="8" fill="var(--color-rot)" />
        <circle cx="16" cy="16" r="9.5" fill="none" stroke="#fff" strokeWidth="2.5" />
        <path d="M16 10.5V16l4.5 3" fill="none" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" />
        <circle cx="24.5" cy="7.5" r="3" fill="var(--color-gelb)" stroke="var(--color-rot)" strokeWidth="1.5" />
      </svg>
      <span className="text-lg font-bold tracking-tight text-anthrazit">
        WieSpät<span className="text-rot-text">Bahn</span>
      </span>
    </span>
  );
}
