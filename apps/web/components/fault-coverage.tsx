'use client';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';

type CoverageCountry = {
  code: string;
  name: string;
  mapped_segments: number | null;
  status: string;
  source_catalogs: Record<string, number>;
  efsm20_source_models: number | null;
};
type Coverage = {
  available: boolean;
  countries_checked: number;
  countries_with_records: number | null;
  countries_without_records: number | null;
  acquired_at: string | null;
  limitations: string;
  countries: CoverageCountry[];
};

export function FaultCoverage() {
  const [open, setOpen] = useState(false);
  const [code, setCode] = useState('ISL');
  const q = useQuery({
    queryKey: ['fault-country-coverage'],
    enabled: open,
    queryFn: async () => {
      const r = await fetch('/api/global/faults/coverage');
      if (!r.ok) throw Error('Country fault coverage could not be loaded.');
      return r.json() as Promise<Coverage>;
    },
    staleTime: 3600000,
  });
  const selected = q.data?.countries.find((c) => c.code === code);
  return (
    <details className="fault-coverage" onToggle={(e) => setOpen(e.currentTarget.open)}>
      <summary>Fault coverage by country</summary>
      {q.isLoading && <p>Checking acquired source intersections…</p>}
      {q.isError && <p role="alert">{q.error.message}</p>}
      {q.data && (
        <>
          <p>
            GEM inventory: {q.data.countries_with_records ?? 'Unknown'} country geometries have records;{' '}
            {q.data.countries_without_records ?? 'unknown'} have no intersecting acquired records.
            Completeness is not established for any country.
          </p>
          <label>
            Inspect country
            <select
              aria-label="Fault coverage country"
              value={code}
              onChange={(e) => setCode(e.target.value)}
            >
              {[...q.data.countries]
                .sort((a, b) => a.name.localeCompare(b.name))
                .map((c) => (
                  <option key={c.code} value={c.code}>
                    {c.name}
                  </option>
                ))}
            </select>
          </label>
          {selected && (
            <section aria-label="Selected country fault coverage">
              <strong>{selected.name}</strong>
              <p>
                {selected.mapped_segments === null
                  ? 'Inventory unavailable.'
                  : selected.mapped_segments === 0
                    ? 'No mapped records in this inventory. This does not mean no faults exist.'
                    : `${selected.mapped_segments.toLocaleString()} intersecting mapped segments. The inventory is partial; alternative interpretations can overlap.`}
              </p>
              {Object.entries(selected.source_catalogs).map(([name, count]) => (
                <p key={name}>
                  {name}: {count.toLocaleString()}
                </p>
              ))}
              {selected.efsm20_source_models !== null && selected.efsm20_source_models > 0 && (
                <p>
                  Also available: {selected.efsm20_source_models} EFSM20 modeled source top edges, a separate
                  context layer rather than surface traces.
                </p>
              )}
              <a href={`/countries?country=${selected.code}`}>Open Country Intelligence</a>
            </section>
          )}
          <p className="inspector-note">{q.data.limitations}</p>
        </>
      )}
    </details>
  );
}
