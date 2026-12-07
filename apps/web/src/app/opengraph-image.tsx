import { ImageResponse } from "next/og";

export const alt = "WieSpätBahn: Wie spät kommt dein Zug wirklich?";
export const size = { width: 1200, height: 630 };
export const contentType = "image/png";

/** Vorschaubild für geteilte Links (LinkedIn, Messenger). Wird beim Build einmal erzeugt. */
export default function OpengraphImage() {
  return new ImageResponse(
    (
      <div
        style={{
          width: "100%",
          height: "100%",
          display: "flex",
          flexDirection: "column",
          justifyContent: "space-between",
          background: "#f6f4f1",
          padding: "64px 72px",
          borderTop: "16px solid #d63a2f",
          color: "#1f2430",
          fontFamily: "sans-serif",
        }}
      >
        <div style={{ display: "flex", alignItems: "center", gap: 24 }}>
          <svg width="88" height="88" viewBox="0 0 32 32">
            <rect x="1" y="1" width="30" height="30" rx="8" fill="#d63a2f" />
            <circle cx="16" cy="16" r="9.5" fill="none" stroke="#fff" strokeWidth="2.5" />
            <path d="M16 10.5V16l4.5 3" fill="none" stroke="#fff" strokeWidth="2.5" strokeLinecap="round" />
            <circle cx="24.5" cy="7.5" r="3" fill="#f2a900" stroke="#d63a2f" strokeWidth="1.5" />
          </svg>
          <div style={{ display: "flex", fontSize: 64, fontWeight: 700, letterSpacing: -1 }}>
            <span>WieSpät</span>
            <span style={{ color: "#b92e24" }}>Bahn</span>
          </div>
        </div>
        <div style={{ display: "flex", flexDirection: "column", gap: 20 }}>
          <div style={{ fontSize: 76, fontWeight: 700, lineHeight: 1.05, letterSpacing: -2 }}>
            Wie spät kommt dein Zug wirklich?
          </div>
          <div style={{ fontSize: 34, color: "#5b6170" }}>
            Machine-Learning-Prognose für ICE, IC und EC. Ehrlich bewertet, leicht sarkastisch.
          </div>
        </div>
        <div style={{ display: "flex", justifyContent: "space-between", fontSize: 24, color: "#5b6170" }}>
          <span>Trainiert auf 6 Mio. echten Ankünften</span>
          <span>Kein Angebot der Deutschen Bahn</span>
        </div>
      </div>
    ),
    size,
  );
}
