import { searchStations } from "@/lib/api";

/** Autovervollständigung für die Bahnhofsfelder. Leitet an die API weiter, Ergebnisse werden zwischengespeichert. */
export async function GET(request: Request) {
  const q = (new URL(request.url).searchParams.get("q") ?? "").trim().slice(0, 60);
  if (q.length < 2) return Response.json([]);
  try {
    const result = await searchStations(q.toLowerCase());
    return Response.json(result.ok ? result.data : [], {
      headers: { "cache-control": "public, max-age=3600" },
    });
  } catch {
    return Response.json([], { status: 503 });
  }
}
