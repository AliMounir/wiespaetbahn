import type { Metadata } from "next";
import Link from "next/link";
import { redirect } from "next/navigation";
import { Suspense } from "react";
import { SearchForm } from "@/components/SearchForm";
import { BackLink, Notice, TrainBadge, WakingOracle } from "@/components/ui";
import { getTrains } from "@/lib/api";
import { duration, first, formatDateLong, isClock, minutesBetween } from "@/lib/format";
import { neighbourDays, pickDate, resolveStation, timetableChange, travelWindow } from "@/lib/travel";

export const metadata: Metadata = { title: "Verbindungen" };

type SP = Promise<Record<string, string | string[] | undefined>>;

export default function Page({ searchParams }: { searchParams: SP }) {
  return (
    <div className="space-y-6">
      <BackLink href="/">Neue Suche</BackLink>
      <Suspense fallback={<WakingOracle lines={5} />}>
        <Verbindungen searchParams={searchParams} />
      </Suspense>
    </div>
  );
}

async function Verbindungen({ searchParams }: { searchParams: SP }) {
  const sp = await searchParams;
  const vonInput = first(sp.von)?.trim() ?? "";
  const nachInput = first(sp.nach)?.trim() ?? "";
  if (!vonInput || !nachInput) redirect("/");
  const abInput = first(sp.ab);
  const ab = isClock(abInput) ? abInput : undefined;

  const { today, range } = await travelWindow();
  const { date, adjusted } = pickDate(first(sp.datum), today, range);

  const [von, nach] = await Promise.all([resolveStation(vonInput), resolveStation(nachInput)]);
  const formular = (
    <details className="group rounded-2xl border border-linie bg-karte">
      <summary className="cursor-pointer list-none rounded-2xl px-4 py-3 text-sm font-semibold hover:bg-papier">
        Suche ändern <span className="text-grau group-open:hidden">▾</span>
      </summary>
      <div className="px-2 pb-2">
        <SearchForm
          from={von?.name ?? vonInput}
          to={nach?.name ?? nachInput}
          date={date}
          after={ab}
          minDate={range?.min}
          maxDate={range?.max}
        />
      </div>
    </details>
  );

  if (!von || !nach) {
    return (
      <div className="space-y-6">
        <h1 className="text-2xl font-bold">Bahnhof nicht gefunden</h1>
        <Notice tone="warn">
          <p>
            Für „{!von ? vonInput : nachInput}“ kennt das Orakel keinen Bahnhof mit Fernverkehr. Vielleicht ein Tippfehler?
            Oder dort hält schlicht kein ICE, IC oder EC.
          </p>
        </Notice>
        <SearchForm from={vonInput} to={nachInput} date={date} minDate={range?.min} maxDate={range?.max} />
      </div>
    );
  }

  const result = await getTrains(von.name, nach.name, date, ab);
  const trains = result.ok ? result.data.trains : [];
  const days = neighbourDays(date, range);
  const wechsel = range ? timetableChange(Number(range.min.slice(0, 4))) : undefined;
  const nachWechsel = !!(range && wechsel && range.min < wechsel && date >= wechsel);
  const tagLink = (d: string) => ({
    pathname: "/verbindungen",
    query: { von: von.name, nach: nach.name, datum: d, ...(ab ? { ab } : {}) },
  });

  return (
    <div className="space-y-6">
      <header className="space-y-1">
        <h1 className="text-2xl font-bold sm:text-3xl">
          {von.name} <span className="text-grau">→</span> {nach.name}
        </h1>
        <p className="text-grau">
          {formatDateLong(date)}
          {ab ? `, Abfahrt ab ${ab} Uhr` : ""} · nur Direktverbindungen im Fernverkehr
        </p>
      </header>

      {(von.guessed || nach.guessed) && (
        <Notice>
          <p>
            Gemeint war wohl {von.guessed && <strong>{von.name}</strong>}
            {von.guessed && nach.guessed && " und "}
            {nach.guessed && <strong>{nach.name}</strong>}. Falls nicht: Suche ändern.
          </p>
        </Notice>
      )}
      {adjusted && (
        <Notice tone="warn">
          <p>
            Das Orakel schaut nur bis {range && formatDateLong(range.max)} in die Zukunft, in die Vergangenheit gar nicht.
            Deshalb zeigen wir den {formatDateLong(date)}.
          </p>
        </Notice>
      )}
      {nachWechsel && (
        <Notice tone="warn">
          <p>
            Am {formatDateLong(wechsel!)} ist Fahrplanwechsel. Das Orakel kennt nur den Fahrplan des letzten Monats:
            Manche Züge fahren danach anders, unter anderer Nummer oder gar nicht.
          </p>
        </Notice>
      )}

      {formular}

      <nav aria-label="Reisetag wechseln" className="flex items-center justify-between text-sm font-medium">
        {days.prev ? (
          <Link href={tagLink(days.prev)} className="rounded-md px-2 py-1 hover:bg-karte">
            ← Vortag
          </Link>
        ) : (
          <span />
        )}
        {days.next && (
          <Link href={tagLink(days.next)} className="rounded-md px-2 py-1 hover:bg-karte">
            Folgetag →
          </Link>
        )}
      </nav>

      {trains.length === 0 ? (
        <Notice>
          <p className="font-semibold">Keine direkte Fernverbindung gefunden.</p>
          <p>
            Das Orakel kennt nur Züge, die im letzten Monat regelmäßig ohne Umstieg von {von.name} nach {nach.name}{" "}
            gefahren sind{ab ? `, und nur ab ${ab} Uhr` : ""}. Umsteigen kann es noch nicht, es hat ja selbst schon genug
            Stress.
          </p>
        </Notice>
      ) : (
        <ol className="space-y-2" aria-label={`${trains.length} Züge`}>
          {trains.map((t) => {
            const nextDay = t.planned_arrival < t.planned_departure;
            const href = {
              pathname: "/prognose",
              query: { zug: t.train, von: von.name, nach: nach.name, datum: date },
            };
            return (
              <li key={t.train}>
                <Link
                  href={href}
                  className="group grid grid-cols-[1fr_auto] items-center gap-3 rounded-xl border border-linie bg-karte p-4 hover:border-anthrazit sm:grid-cols-[10rem_7rem_1fr_auto]"
                >
                  <span className="zahl font-mono text-lg font-semibold">
                    {t.planned_departure} <span className="text-grau">→</span> {t.planned_arrival}
                    {nextDay && (
                      <sup className="ml-0.5 text-xs text-grau" title="Ankunft am Folgetag">
                        +1
                      </sup>
                    )}
                  </span>
                  <span className="zahl hidden text-sm text-grau sm:block">
                    {duration(minutesBetween(t.planned_departure, t.planned_arrival))}
                  </span>
                  <span className="col-span-2 flex items-center gap-2 sm:col-span-1">
                    <TrainBadge name={t.train} />
                    <span className="text-xs text-grau">
                      {t.runs_last_28_days}× gefahren in 4 Wochen
                    </span>
                  </span>
                  <span className="col-start-2 row-start-1 text-sm font-semibold text-rot-text group-hover:underline sm:col-start-auto sm:row-start-auto">
                    Prognose →
                  </span>
                </Link>
              </li>
            );
          })}
        </ol>
      )}
      <p className="text-xs text-grau">
        Fahrplan aus der Historie des letzten Monats, nicht aus der offiziellen Auskunft. Abweichungen sind möglich.
      </p>
    </div>
  );
}
