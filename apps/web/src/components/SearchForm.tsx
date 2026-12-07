"use client";

import Form from "next/form";
import { useState } from "react";
import { StationInput } from "./StationInput";

type Props = {
  from?: string;
  to?: string;
  date: string;
  after?: string;
  minDate?: string;
  maxDate?: string;
};

export function SearchForm({ from = "", to = "", date, after = "", minDate, maxDate }: Props) {
  const [von, setVon] = useState(from);
  const [nach, setNach] = useState(to);

  return (
    <Form action="/verbindungen" className="rounded-2xl border border-linie bg-karte p-4 shadow-sm sm:p-6">
      <div className="grid gap-3 sm:grid-cols-[1fr_auto_1fr] sm:items-end">
        <StationInput name="von" label="Von" value={von} onChange={setVon} placeholder="z. B. Stuttgart Hbf" />
        <button
          type="button"
          onClick={() => {
            setVon(nach);
            setNach(von);
          }}
          aria-label="Start und Ziel tauschen"
          title="Start und Ziel tauschen"
          className="mx-auto flex h-11 w-11 items-center justify-center rounded-full border border-linie text-grau hover:border-anthrazit hover:text-anthrazit sm:mb-1"
        >
          <svg viewBox="0 0 24 24" aria-hidden="true" className="h-5 w-5 rotate-90 sm:rotate-0">
            <path
              d="M7 7h11l-3-3M17 17H6l3 3"
              fill="none"
              stroke="currentColor"
              strokeWidth="2"
              strokeLinecap="round"
              strokeLinejoin="round"
            />
          </svg>
        </button>
        <StationInput name="nach" label="Nach" value={nach} onChange={setNach} placeholder="z. B. München Hbf" />
      </div>

      <div className="mt-4 grid gap-3 sm:grid-cols-[1fr_1fr_auto] sm:items-end">
        <div>
          <label htmlFor="datum" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-grau">
            Reisetag
          </label>
          <input
            id="datum"
            name="datum"
            type="date"
            required
            defaultValue={date}
            min={minDate}
            max={maxDate}
            className="zahl w-full rounded-lg border border-linie bg-karte px-3 py-3 text-base font-medium outline-none focus:border-anthrazit"
          />
        </div>
        <div>
          <label htmlFor="ab" className="mb-1 block text-xs font-semibold uppercase tracking-wide text-grau">
            Abfahrt ab <span className="font-normal normal-case tracking-normal">(optional)</span>
          </label>
          <input
            id="ab"
            name="ab"
            type="time"
            defaultValue={after}
            className="zahl w-full rounded-lg border border-linie bg-karte px-3 py-3 text-base font-medium outline-none focus:border-anthrazit"
          />
        </div>
        <button
          type="submit"
          className="h-[50px] rounded-lg bg-rot px-6 text-base font-semibold text-white hover:bg-rot-text focus-visible:outline-anthrazit"
        >
          Züge finden
        </button>
      </div>
    </Form>
  );
}
