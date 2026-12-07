import type { Metadata, Viewport } from "next";
import { Inter, JetBrains_Mono } from "next/font/google";
import { SiteFooter } from "@/components/SiteFooter";
import { SiteHeader } from "@/components/SiteHeader";
import "./globals.css";

const inter = Inter({ variable: "--font-inter", subsets: ["latin"] });
const jetbrains = JetBrains_Mono({ variable: "--font-jetbrains", subsets: ["latin"] });

// Basis für absolute Links in Vorschaubildern. Auf Vercel kommt die Produktions-Domain automatisch.
const SITE_URL =
  process.env.SITE_URL ??
  (process.env.VERCEL_PROJECT_PRODUCTION_URL
    ? `https://${process.env.VERCEL_PROJECT_PRODUCTION_URL}`
    : "http://localhost:3000");

export const metadata: Metadata = {
  metadataBase: new URL(SITE_URL),
  openGraph: { siteName: "WieSpätBahn", locale: "de_DE", type: "website" },
  title: {
    default: "WieSpätBahn – Wie spät kommt mein Zug?",
    template: "%s · WieSpätBahn",
  },
  description:
    "Ein bewusst sarkastisches Orakel für Fernzüge: Wie wahrscheinlich ist dein ICE pünktlich? " +
    "Machine-Learning-Prognose aus öffentlichen Fahrplandaten. Kein Angebot der Deutschen Bahn.",
};

export const viewport: Viewport = {
  themeColor: "#d63a2f",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="de" className={`${inter.variable} ${jetbrains.variable} h-full antialiased`}>
      <body className="flex min-h-full flex-col font-sans">
        <a
          href="#inhalt"
          className="sr-only focus:not-sr-only focus:fixed focus:left-2 focus:top-2 focus:z-50 focus:rounded-md focus:bg-karte focus:px-3 focus:py-2"
        >
          Zum Inhalt springen
        </a>
        <SiteHeader />
        <main id="inhalt" className="mx-auto w-full max-w-5xl flex-1 px-4 pt-6 sm:pt-10">
          {children}
        </main>
        <SiteFooter />
      </body>
    </html>
  );
}
