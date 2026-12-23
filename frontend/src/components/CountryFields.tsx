// Country search (type to see matching countries) and a mobile number with its country code.
import { useEffect, useId, useMemo, useRef, useState } from "react";
import { Input, Select } from "@/components/ui/primitives";
import { phoneCountry, type Country } from "@/lib/passportRules";

/** Matches for what was typed: names that start with it first, then names that contain it. Every match is listed
 *  (the list scrolls); with nothing typed, every country in alphabetical order. */
function matches(countries: Country[], text: string): Country[] {
  const q = text.trim().toLowerCase();
  if (!q) return countries;
  const starts = countries.filter((c) => c.name.toLowerCase().startsWith(q));
  const contains = countries.filter((c) => !c.name.toLowerCase().startsWith(q) && c.name.toLowerCase().includes(q));
  return [...starts, ...contains];
}

/** A text box that suggests countries while you type; a suggestion is chosen with a click or the arrow keys and Enter. */
export function CountrySearch({ id, value, countries, onChange, required }: {
  id: string; value: string; countries: Country[]; onChange: (v: string) => void; required?: boolean;
}) {
  const listId = useId();
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);
  // alphabetical as people read it (Åland Islands with the A countries, not after Zimbabwe)
  const sorted = useMemo(() => [...countries].sort((x, y) => x.name.localeCompare(y.name, "en", { sensitivity: "base" })), [countries]);
  const found = useMemo(() => matches(sorted, value), [sorted, value]);
  const pick = (c: Country) => { onChange(c.name); setOpen(false); };
  // keep the country chosen with the arrow keys in view while the list scrolls
  const list = useRef<HTMLUListElement>(null);
  useEffect(() => {
    list.current?.querySelector<HTMLElement>('[aria-selected="true"]')?.scrollIntoView({ block: "nearest" });
  }, [active, open]);
  return (
    <div className="relative">
      <Input id={id} value={value} required={required} autoComplete="off" role="combobox" aria-expanded={open && found.length > 0}
             aria-controls={listId} aria-autocomplete="list" placeholder="Start typing, e.g. Ind" data-testid="country-search"
             onChange={(e) => { onChange(e.target.value.replace(/[^\p{L}\p{M} .,'()&-]/gu, "")); setOpen(true); setActive(0); }}
             onFocus={() => setOpen(true)} onBlur={() => setTimeout(() => setOpen(false), 120)}
             onKeyDown={(e) => {
               if (!open || !found.length) return;
               if (e.key === "ArrowDown") { e.preventDefault(); setActive((a) => (a + 1) % found.length); }
               else if (e.key === "ArrowUp") { e.preventDefault(); setActive((a) => (a - 1 + found.length) % found.length); }
               else if (e.key === "Enter") { e.preventDefault(); pick(found[active]); }
               else if (e.key === "Escape") setOpen(false);
             }} />
      {open && found.length > 0 && (
        <ul ref={list} id={listId} role="listbox" className="tp-pop absolute z-20 mt-1 max-h-64 w-full overflow-auto rounded-lg border border-slate-200 bg-surface py-1 text-sm text-slate-900 shadow-lg">
          {found.map((c, i) => (
            <li key={c.code} role="option" aria-selected={i === active} data-testid="country-option"
                className={`cursor-pointer px-3 py-1.5 ${i === active ? "bg-brand-50 text-brand-800" : ""}`}
                onMouseDown={(e) => { e.preventDefault(); pick(c); }} onMouseMove={() => { if (i !== active) setActive(i); }}>
              {c.name}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}

/** A mobile number: choose the country code, then type the digits. Stored as +<code><digits>. */
export function PhoneInput({ id, value, countries, countryName, onChange, required }: {
  id: string; value: string; countries: Country[]; countryName?: string; onChange: (v: string) => void; required?: boolean;
}) {
  const fromValue = value ? phoneCountry(value, countries, countryName) : undefined;
  const fromCountry = countries.find((c) => c.name === countryName);
  const [chosen, setChosen] = useState<string | undefined>(undefined);
  const country = countries.find((c) => c.code === chosen) ?? fromValue ?? fromCountry ?? countries.find((c) => c.code === "IN");
  const digits = country && value.startsWith(country.dial) ? value.slice(country.dial.length) : value.replace(/\D/g, "");
  const set = (c: Country | undefined, d: string) => onChange(d ? (c?.dial ?? "+") + d : "");
  return (
    <div className="flex gap-2">
      <Select aria-label="Country code" className="w-40 shrink-0" value={country?.code ?? ""} data-testid="phone-country"
              onChange={(e) => { const c = countries.find((x) => x.code === e.target.value); setChosen(c?.code); set(c, digits); }}>
        {countries.map((c) => <option key={c.code} value={c.code}>{c.name} ({c.dial})</option>)}
      </Select>
      <Input id={id} type="tel" inputMode="numeric" autoComplete="tel-national" required={required} data-testid="phone-digits"
             value={digits}
             placeholder={country ? `${country.lengths.join(" or ")} digits` : "Digits"}
             onChange={(e) => set(country, e.target.value.replace(/\D/g, "").slice(0, country ? Math.max(...country.lengths, 6) : 15))} />
    </div>
  );
}
