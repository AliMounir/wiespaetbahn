"use client";

import { useId, useRef, useState } from "react";

type Station = { name: string; arrivals_91_days: number };

type Props = {
  name: string;
  label: string;
  value: string;
  onChange: (value: string) => void;
  placeholder?: string;
};

/** Bahnhofsfeld mit Vorschlägen (ARIA-Combobox). Funktioniert ohne JavaScript als normales Textfeld. */
export function StationInput({ name, label, value, onChange, placeholder }: Props) {
  const id = useId();
  const listId = `${id}-liste`;
  const [options, setOptions] = useState<Station[]>([]);
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(-1);
  const timer = useRef<ReturnType<typeof setTimeout> | undefined>(undefined);
  const pending = useRef<AbortController | undefined>(undefined);

  function lookup(q: string) {
    clearTimeout(timer.current);
    const query = q.trim();
    if (query.length < 2) {
      setOptions([]);
      setOpen(false);
      return;
    }
    timer.current = setTimeout(async () => {
      pending.current?.abort();
      const controller = new AbortController();
      pending.current = controller;
      try {
        const res = await fetch(`/api/stations?q=${encodeURIComponent(query)}`, { signal: controller.signal });
        const data: Station[] = res.ok ? await res.json() : [];
        setOptions(data);
        setActive(-1);
        setOpen(data.length > 0 && !(data.length === 1 && data[0].name === query));
      } catch {
        /* abgebrochen oder offline: Feld bleibt ein normales Textfeld */
      }
    }, 150);
  }

  function choose(station: Station) {
    onChange(station.name);
    setOpen(false);
    setActive(-1);
  }

  function onKeyDown(e: React.KeyboardEvent<HTMLInputElement>) {
    if (!open || options.length === 0) {
      if (e.key === "ArrowDown" && options.length > 0) {
        setOpen(true);
        e.preventDefault();
      }
      return;
    }
    if (e.key === "ArrowDown") {
      setActive((i) => (i + 1) % options.length);
      e.preventDefault();
    } else if (e.key === "ArrowUp") {
      setActive((i) => (i <= 0 ? options.length - 1 : i - 1));
      e.preventDefault();
    } else if (e.key === "Enter" && active >= 0) {
      choose(options[active]);
      e.preventDefault();
    } else if (e.key === "Escape") {
      setOpen(false);
      e.preventDefault();
    }
  }

  return (
    <div className="relative">
      <label htmlFor={id} className="mb-1 block text-xs font-semibold uppercase tracking-wide text-grau">
        {label}
      </label>
      <input
        id={id}
        name={name}
        type="text"
        required
        minLength={2}
        maxLength={80}
        autoComplete="off"
        spellCheck={false}
        placeholder={placeholder}
        value={value}
        role="combobox"
        aria-expanded={open}
        aria-controls={listId}
        aria-autocomplete="list"
        aria-activedescendant={open && active >= 0 ? `${listId}-${active}` : undefined}
        onChange={(e) => {
          onChange(e.target.value);
          lookup(e.target.value);
        }}
        onKeyDown={onKeyDown}
        onBlur={() => setTimeout(() => setOpen(false), 120)}
        onFocus={() => options.length > 0 && value.length >= 2 && setOpen(true)}
        className="w-full rounded-lg border border-linie bg-karte px-3 py-3 text-base font-medium outline-none placeholder:font-normal placeholder:text-grau/70 focus:border-anthrazit"
      />
      <ul
        id={listId}
        role="listbox"
        aria-label={`Vorschläge für ${label}`}
        hidden={!open}
        className="absolute left-0 right-0 top-full z-20 mt-1 overflow-hidden rounded-lg border border-linie bg-karte py-1 shadow-lg"
      >
        {options.map((s, i) => (
          <li
            key={s.name}
            id={`${listId}-${i}`}
            role="option"
            aria-selected={i === active}
            onMouseDown={(e) => {
              e.preventDefault();
              choose(s);
            }}
            onMouseEnter={() => setActive(i)}
            className={`flex cursor-pointer items-center justify-between gap-3 px-3 py-2 ${
              i === active ? "bg-papier" : ""
            }`}
          >
            <span className="font-medium">{s.name}</span>
            <span className="zahl shrink-0 text-xs text-grau">
              {s.arrivals_91_days.toLocaleString("de-DE")} Ankünfte
            </span>
          </li>
        ))}
      </ul>
    </div>
  );
}
