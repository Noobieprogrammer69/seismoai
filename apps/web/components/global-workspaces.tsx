'use client';
import { useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import type { Feature, FeatureCollection } from 'geojson';
import type { Event, Cell } from './types';
import { Chart, axis } from './chart';
import { AftershockBenchmark } from './aftershock-benchmark';
const Map = dynamic(() => import('./earthquake-map').then((m) => m.EarthquakeMap), {
  ssr: false,
  loading: () => <div className="map-loading">Loading geographic globe…</div>,
});
const researchDisclaimer =
  'SeismoAI is an experimental earthquake forecasting and seismic research platform. Its outputs are probabilistic research estimates and are not guaranteed predictions, certified early warnings, or official disaster advisories. Always follow guidance from official authorities.';
const world = [-180, -90, 180, 90];
async function get<T>(path: string): Promise<T> {
  const r = await fetch('/api/' + path);
  const body = await r.json();
  if (!r.ok) throw Error(body?.error?.message || 'Scientific data unavailable');
  return body;
}
function download(value: unknown, name: string) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
}
function ErrorState({ message }: { message?: string }) {
  return message ? (
    <p role="alert" className="error-banner">
      {message}
    </p>
  ) : null;
}
type CountryResult = {
  country: Feature;
  camera_bounds: number[];
  recorded_count: number;
  recent_count: number;
  days: number;
  events: Event[];
  largest: Event | null;
  coverage: string[];
  mapped_fault_segments: number | null;
  fault_inventory_support?: { status: string; completeness: string } | null;
  regional_fault_models?: { count: number | null; meaning: string; source_url: string };
  plates: { code: string; name: string }[];
  forecast_status: string;
  forecast_note: string;
  candidate_limit_reached: boolean;
  magnitude_distribution: { minimum: number; count: number }[];
  depth_distribution: Record<string, number>;
  limitations: string[];
};
export function CountryWorkspace() {
  const [code, setCode] = useState('PHL'),
    [days, setDays] = useState('30'),
    [selected, setSelected] = useState<Event | null>(null);
  useEffect(() => {
    const requested = new URLSearchParams(window.location.search).get('country');
    if (requested && /^[A-Z]{3}$/.test(requested)) queueMicrotask(() => setCode(requested));
  }, []);
  const options = useQuery({
    queryKey: ['country-geometries'],
    queryFn: () => get<FeatureCollection>('geography/countries'),
    staleTime: 3600000,
  });
  const q = useQuery({
    queryKey: ['country-intelligence', code, days],
    queryFn: () => get<CountryResult>(`countries/${code}/intelligence?days=${days}`),
    staleTime: 60000,
  });
  const d = q.data;
  const extent = useMemo(() => d?.camera_bounds || d?.country.bbox || world, [d]);
  const chart = useMemo(
    () => ({
      tooltip: { trigger: 'axis' },
      xAxis: {
        type: 'category',
        name: 'Magnitude bin (M)',
        nameLocation: 'middle',
        nameGap: 32,
        data: d?.magnitude_distribution.map((v) => `${v.minimum}–${v.minimum + 1}`),
        ...axis,
      },
      yAxis: { type: 'value', name: 'Recorded events', ...axis },
      series: [{ type: 'bar', data: d?.magnitude_distribution.map((v) => v.count) }],
    }),
    [d]
  );
  return (
    <div className="global-analysis">
      <div className="query-toolbar">
        <label>
          Country
          <select
            aria-label="Country intelligence selection"
            value={code}
            onChange={(e) => {
              setCode(e.target.value);
              setSelected(null);
            }}
          >
            {[...(options.data?.features || [])]
              .sort((a, b) => String(a.properties?.name).localeCompare(String(b.properties?.name)))
              .map((f) => (
                <option key={String(f.id)} value={String(f.id)}>
                  {String(f.properties?.name)}
                </option>
              ))}
          </select>
        </label>
        <label>
          Recent period
          <select value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="7">7 days</option>
            <option value="30">30 days</option>
            <option value="365">365 days</option>
          </select>
        </label>
        <button disabled={!d} onClick={() => download(d, `seismoai-${code}-report.json`)}>
          Export report JSON
        </button>
      </div>
      <ErrorState message={q.error?.message || options.error?.message} />
      {q.isLoading && <p>Querying acquired observations and mapped context…</p>}
      {d && (
        <>
          <div className="analysis-map-layout">
            <section className="analysis-inspector">
              <h2>{String(d.country.properties?.name)}</h2>
              <dl className="inspector-details">
                <dt>Recent recorded events · land polygon</dt>
                <dd>
                  {d.recent_count.toLocaleString()} / {d.days} days
                </dd>
                <dt>Acquired historical records</dt>
                <dd>
                  {d.recorded_count.toLocaleString()}
                  {d.candidate_limit_reached ? ' · bounded sample' : ''}
                </dd>
                <dt>Catalog origin coverage</dt>
                <dd>{d.coverage.map((v) => v.slice(0, 10)).join(' to ') || 'No acquired records'}</dd>
                <dt>Largest acquired land event</dt>
                <dd>
                  {d.largest
                    ? `M${d.largest.magnitude.toFixed(1)} · ${d.largest.time.slice(0, 10)}`
                    : 'Unavailable'}
                </dd>
                <dt>Intersecting mapped fault segments</dt>
                <dd>
                  {d.mapped_fault_segments?.toLocaleString() ?? 'Inventory unavailable'} · alternative
                  interpretations may overlap
                </dd>
                <dt>PB2002 plate context</dt>
                <dd>{d.plates.map((v) => v.name).join(', ') || 'No intersecting acquired plate polygon'}</dd>
                {d.regional_fault_models?.count !== null && d.regional_fault_models?.count !== undefined && (
                  <>
                    <dt>EFSM20 regional source models</dt>
                    <dd>{d.regional_fault_models.count} · modeled top edges, separate from surface traces</dd>
                  </>
                )}
                <dt>Forecast availability</dt>
                <dd>{d.forecast_status.replaceAll('_', ' ')}</dd>
              </dl>
              <p className="inspector-note" role="note">
                {d.mapped_fault_segments === null
                  ? 'Fault inventory unavailable; fault presence cannot be assessed from this view.'
                  : d.mapped_fault_segments === 0
                    ? 'No mapped fault records in the acquired inventory for this country. This is a data gap, not evidence that the country has no faults.'
                    : 'Mapped fault coverage is partial. These source records do not establish that all faults in this country have been mapped.'}
              </p>
              <p>{d.forecast_note}</p>
              {selected && (
                <p>
                  <a href={selected.url} target="_blank" rel="noreferrer">
                    M{selected.magnitude.toFixed(1)} · {selected.place} · {selected.time.slice(0, 16)} UTC ↗
                  </a>
                </p>
              )}
              <details>
                <summary>Coverage and interpretation</summary>
                {d.limitations.map((v) => (
                  <p key={v}>{v}</p>
                ))}
                <p>
                  Station inventory remains regional. Earthquake occurrence is distinct from shaking hazard,
                  exposure and vulnerability.
                </p>
              </details>
            </section>
            <div className="global-map-frame">
              <Map
                events={d.events}
                faultInventory="global"
                geologyDefault="faults"
                showRegionalModels={(d.regional_fault_models?.count ?? 0) > 0}
                bounds={extent}
                selectedId={selected?.id}
                onSelect={setSelected}
                analysisGeometry={{ type: 'FeatureCollection', features: [d.country] }}
              />
            </div>
          </div>
          <Chart label="Country recorded magnitude distribution" option={chart} />
          <p className="inspector-note">
            Natural Earth 1:110m generalized land geometry, public domain. Offshore events and small islands
            may be excluded. Unequal acquisition floors and periods prevent raw-count safety rankings.
          </p>
        </>
      )}
    </div>
  );
}
type QualityResult = {
  records: number;
  truncated: boolean;
  mc_maxc: number | null;
  days: number;
  magnitude_types: Record<string, number>;
  missing: Record<string, number>;
  b_value: { b: number | null; standard_error: number | null; n: number } | null;
  cells: FeatureCollection;
  periods: { year: string; records: number; mc_maxc: number | null }[];
  first_seen_delay_hours: { n: number; median: number | null; p95: number | null; meaning: string };
  forecast_support: { status: string; reason: string };
  limitations: string[];
};
export function CatalogQualityWorkspace() {
  const [days, setDays] = useState('365'),
    [cell, setCell] = useState<Record<string, unknown> | null>(null);
  const q = useQuery({
    queryKey: ['catalog-quality', days],
    queryFn: () => get<QualityResult>('catalog/quality?days=' + days),
    staleTime: 300000,
  });
  const d = q.data;
  return (
    <div className="global-analysis">
      <div className="query-toolbar">
        <label>
          Diagnostic period
          <select aria-label="Catalog quality period" value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="30">30 days</option>
            <option value="365">1 year</option>
            <option value="3650">10 years · bounded sample</option>
          </select>
        </label>
        <button disabled={!d} onClick={() => download(d, 'seismoai-catalog-quality.json')}>
          Export diagnostics
        </button>
      </div>
      <ErrorState message={q.error?.message} />
      {q.isLoading && <p>Inspecting acquired records…</p>}
      {d && (
        <>
          <div className="analysis-map-layout">
            <section className="analysis-inspector">
              <h2>Catalog support</h2>
              <dl className="inspector-details">
                <dt>Checked records</dt>
                <dd>
                  {d.records.toLocaleString()}
                  {d.truncated ? ' · 30,000 latest-record cap reached' : ''}
                </dd>
                <dt>MAXC magnitude estimate</dt>
                <dd>{d.mc_maxc?.toFixed(1) ?? 'Insufficient sample'}</dd>
                <dt>b-value above estimated MAXC</dt>
                <dd>
                  {d.b_value?.b?.toFixed(2) ?? 'Insufficient sample'}
                  {d.b_value?.standard_error != null ? ` ± ${d.b_value.standard_error.toFixed(2)} SE` : ''}
                </dd>
                {Object.entries(d.missing).map(([k, v]) => (
                  <div className="detail-pair" key={k}>
                    <dt>Missing {k.replaceAll('_', ' ')}</dt>
                    <dd>{v.toLocaleString()}</dd>
                  </div>
                ))}
              </dl>
              <h3>Selected 10° cell</h3>
              {cell ? (
                <p>
                  {String(cell.count)} records · MAXC{' '}
                  {cell.mc_maxc == null ? 'insufficient sample' : String(cell.mc_maxc)} ·{' '}
                  {String(cell.support).replaceAll('_', ' ')}
                </p>
              ) : (
                <p>Select a colored cell to inspect its sample.</p>
              )}
              <p>
                Color shows descriptive MAXC: pale teal ≤M3, medium teal M4.5, dark teal ≥M6; gray means fewer
                than 50 observations. Blank cells have no sampled records.
              </p>
              <h3>Forecast evidence</h3>
              <p>{d.forecast_support.reason}</p>
              <details>
                <summary>Magnitude scales and acquisition latency</summary>
                <p>
                  {Object.entries(d.magnitude_types)
                    .map(([k, v]) => `${k}: ${v}`)
                    .join(' · ')}
                </p>
                <p>{d.first_seen_delay_hours.meaning}</p>
                <p>
                  {d.first_seen_delay_hours.n} recent origins checked · median{' '}
                  {d.first_seen_delay_hours.median?.toFixed(1) ?? 'unavailable'} hours to local acquisition.
                  This is not the agency reporting delay.
                </p>
              </details>
            </section>
            <div className="global-map-frame">
              <Map events={[]} bounds={world} analysisGeometry={d.cells} onAnalysisSelect={setCell} />
            </div>
          </div>
          <table>
            <thead>
              <tr>
                <th>Origin year</th>
                <th>Acquired records checked</th>
                <th>MAXC · descriptive</th>
              </tr>
            </thead>
            <tbody>
              {d.periods.map((v) => (
                <tr key={v.year}>
                  <td>{v.year}</td>
                  <td>{v.records}</td>
                  <td>{v.mc_maxc ?? 'Insufficient sample'}</td>
                </tr>
              ))}
            </tbody>
          </table>
          {d.limitations.map((v) => (
            <p className="inspector-note" key={v}>
              {v}
            </p>
          ))}
        </>
      )}
    </div>
  );
}
type SectionResult = {
  events: (Event & { along_km: number; cross_track_km: number })[];
  start: number[];
  end: number[];
  length_km: number;
  corridor_half_width_km: number;
  geometry: FeatureCollection;
  candidate_limit_reached: boolean;
  limitations: string;
  depth_scale: string;
};
export function UndergroundWorkspace() {
  const [values, setValues] = useState({
    start_latitude: '10',
    start_longitude: '120',
    end_latitude: '10',
    end_longitude: '128',
    width_km: '100',
    minimum: '4.5',
    days: '3650',
  });
  const [applied, setApplied] = useState(values),
    [selected, setSelected] = useState<Event | null>(null),
    [endpoint, setEndpoint] = useState('none');
  const params = new URLSearchParams(applied).toString();
  const q = useQuery({
    queryKey: ['depth-section', params],
    queryFn: () => get<SectionResult>('analysis/cross-section?' + params),
    staleTime: 300000,
  });
  const d = q.data;
  const bounds = useMemo(() => {
    if (!d) return [116, 4, 128, 22];
    if (Math.abs(d.start[0] - d.end[0]) > 180) return world;
    return [
      Math.max(-180, Math.min(d.start[0], d.end[0]) - 2),
      Math.max(-89, Math.min(d.start[1], d.end[1]) - 2),
      Math.min(180, Math.max(d.start[0], d.end[0]) + 2),
      Math.min(89, Math.max(d.start[1], d.end[1]) + 2),
    ];
  }, [d]);
  const chart = useMemo(
    () => ({
      grid: { left: 85, right: 30, top: 30, bottom: 65 },
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const i = (p as { dataIndex: number }).dataIndex,
            e = d?.events[i];
          return e
            ? `M${e.magnitude.toFixed(1)} · depth ${e.depth} km<br/>${e.along_km.toFixed(1)} km along section<br/>${e.time.slice(0, 16)} UTC`
            : '';
        },
      },
      xAxis: {
        type: 'value',
        name: 'Distance along geodesic section (km)',
        nameLocation: 'middle',
        nameGap: 36,
        min: 0,
        max: d?.length_km,
        ...axis,
      },
      yAxis: {
        type: 'value',
        inverse: true,
        name: 'Depth (km)',
        nameLocation: 'middle',
        nameGap: 50,
        nameRotate: 90,
        min: Math.min(0, ...(d?.events.map((e) => e.depth ?? 0) || [0])),
        ...axis,
      },
      series: [
        {
          type: 'scatter',
          data: d?.events.map((e) => [e.along_km, e.depth]),
          symbolSize: (_: unknown, p: { dataIndex: number }) =>
            Math.max(4, Math.min(20, (d?.events[p.dataIndex]?.magnitude ?? 4) * 2)),
          itemStyle: { color: '#4b9eaa', opacity: 0.75 },
        },
      ],
    }),
    [d]
  );
  return (
    <div className="global-analysis">
      <form
        className="query-toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setApplied({ ...values });
        }}
      >
        {Object.entries(values).map(([key, v]) => (
          <label key={key}>
            {key.replaceAll('_', ' ')}
            <input
              aria-label={'Section ' + key.replaceAll('_', ' ')}
              type="number"
              step="any"
              required
              value={v}
              onChange={(e) => setValues({ ...values, [key]: e.target.value })}
            />
          </label>
        ))}
        <button type="submit" disabled={q.isFetching}>
          {q.isFetching ? 'Calculating…' : 'Calculate section'}
        </button>
        <label>
          Pick endpoints on globe
          <select value={endpoint} onChange={(e) => setEndpoint(e.target.value)}>
            <option value="none">Off</option>
            <option value="start">Start point</option>
            <option value="end">End point</option>
          </select>
        </label>
        <button type="button" disabled={!d} onClick={() => download(d, 'seismoai-hypocenter-section.json')}>
          Export section
        </button>
      </form>
      <ErrorState message={q.error?.message} />
      {d && (
        <>
          <p>
            {d.events.length} recorded hypocenters within {d.corridor_half_width_km} km of a{' '}
            {d.length_km.toFixed(1)} km WGS84 section.
            {d.candidate_limit_reached ? ' Latest bounding-candidate limit reached.' : ''} Depth is measured
            downward from the source reference surface; axis aspect ratio is not 1:1.
          </p>
          <div className="depth-view-layout">
            <div className="global-map-frame">
              <Map
                events={d.events}
                bounds={bounds}
                selectedId={selected?.id}
                onSelect={setSelected}
                analysisGeometry={d.geometry}
                pickingLocation={endpoint !== 'none'}
                onLocationSelect={(p) => {
                  if (endpoint !== 'none') {
                    setValues((v) => ({
                      ...v,
                      [endpoint + '_latitude']: String(p.latitude),
                      [endpoint + '_longitude']: String(p.longitude),
                    }));
                    setEndpoint(endpoint === 'start' ? 'end' : 'none');
                  }
                }}
              />
            </div>
            <div>
              <h2>Observed depth section</h2>
              <Chart label="Observed hypocenters: distance versus depth" height={420} option={chart} />
              {selected && (
                <p>
                  <a href={selected.url} target="_blank" rel="noreferrer">
                    Selected: M{selected.magnitude} · {selected.place} · {selected.depth} km deep ↗
                  </a>
                </p>
              )}
              <p className="inspector-note">
                {d.limitations} No slab or fault plane is drawn. Shallow: &lt;70 km; intermediate: 70–300 km;
                deep: ≥300 km. Classification is descriptive.
              </p>
            </div>
          </div>
        </>
      )}
    </div>
  );
}

type Answer = {
  generated_at: string;
  paragraphs: string[];
  sources: { title: string; url: string }[];
  method: string;
  query_hash: string;
  evidence?: unknown;
  limitations: string[];
};
export function AssistantWorkspace() {
  const [question, setQuestion] = useState('Which forecast model performed best?'),
    [applied, setApplied] = useState('');
  const q = useQuery({
    queryKey: ['grounded-answer', applied],
    enabled: !!applied,
    queryFn: () => get<Answer>('assistant?question=' + encodeURIComponent(applied)),
    staleTime: 300000,
  });
  return (
    <div className="global-analysis">
      <p>
        Ask bounded questions about acquired records, mapped faults and saved scientific evidence. This
        assistant uses local queries and structured explanations; it does not require a language-model
        service.
      </p>
      <form
        className="query-toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setApplied(question);
        }}
      >
        <label className="assistant-question">
          Research question
          <input
            aria-label="Research question"
            required
            minLength={3}
            maxLength={500}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
          />
        </label>
        <button type="submit" disabled={q.isFetching}>
          {q.isFetching ? 'Checking evidence…' : 'Ask SeismoAI'}
        </button>
      </form>
      <div className="query-toolbar">
        {[
          'What is the difference between magnitude and intensity?',
          'Which forecast model performed best?',
          'What does earthquake probability mean?',
          'What are the nearest faults to Davao?',
          'What earthquake activity is recorded in Japan?',
        ].map((v) => (
          <button
            key={v}
            onClick={() => {
              setQuestion(v);
              setApplied(v);
            }}
          >
            {v}
          </button>
        ))}
      </div>
      <ErrorState message={q.error?.message} />
      {q.data && (
        <section className="grounded-answer" aria-label="Grounded research answer">
          <h2>Evidence-based response</h2>
          {q.data.paragraphs.map((p) => (
            <p key={p}>{p}</p>
          ))}
          <p className="muted">
            Generated {q.data.generated_at.slice(0, 19).replace('T', ' ')} UTC · {q.data.method}
          </p>
          {q.data.sources.map((s) => (
            <p key={s.url}>
              <a href={s.url} target={s.url.startsWith('http') ? '_blank' : undefined} rel="noreferrer">
                {s.title} ↗
              </a>
            </p>
          ))}
          <details>
            <summary>Reproducible evidence and limitations</summary>
            <pre className="json-view">{JSON.stringify(q.data.evidence ?? {}, null, 2)}</pre>
            <p>Response identity: {q.data.query_hash}</p>
            {q.data.limitations.map((v) => (
              <p key={v}>{v}</p>
            ))}
          </details>
        </section>
      )}
    </div>
  );
}
type CompetitionStatus = {
  protocols: {
    id: string;
    registered_at: string;
    models: string[];
    data_support: string;
    promotion: { minimum_completed_windows: number; minimum_positive_cell_windows: number };
    configuration: Record<string, unknown>;
  }[];
  completed_windows: number;
  windows: {
    forecast: {
      id: string;
      issued_at: string;
      valid_from: string;
      expires_at: string;
      input_cutoff: string;
      models: Record<
        string,
        {
          cells: Cell[];
          regional_probability: number | null;
          joint_simulation: { catalogs: number; meaning: string } | null;
        }
      >;
    };
    verification: unknown;
  }[];
  scores: Record<string, { brier: number; log_loss: number; n: number }>;
  status: string;
  promotion: string;
};
export function CompetitionWorkspace() {
  const [model, setModel] = useState('random_forest_reference');
  const [windowId, setWindowId] = useState('');
  const [cell, setCell] = useState<Cell | null>(null);
  const q = useQuery({
    queryKey: ['prospective-competition'],
    queryFn: () => get<CompetitionStatus>('competition'),
    staleTime: 300000,
  });
  const d = q.data,
    p = d?.protocols[0];
  const window = d?.windows.find((v) => v.forecast.id === windowId) || d?.windows[0];
  const member = window?.forecast.models[model];
  const forecastCells = useMemo(
    () => member?.cells.map((c) => ({ ...c, probability_interval95: null })) || [],
    [member]
  );
  const baseline = window?.forecast.models.stationary_poisson.cells.find((c) => c.id === cell?.id);
  const forecastBounds = useMemo(() => [116, 4, 128, 22], []);
  return (
    <div className="global-analysis">
      <p className="scientific-definition">{researchDisclaimer}</p>
      <p>
        Fixed models compete on identical future Philippine research cell-windows. Worldwide monitoring does
        not extend their validation. Original forecasts and catalog-versioned verifications are append-only.
      </p>
      <ErrorState message={q.error?.message} />
      {q.isLoading && <p>Reading preregistered protocol…</p>}
      {d && (
        <>
          <dl className="inspector-details">
            <dt>Completed forecast windows</dt>
            <dd>{d.completed_windows}</dd>
            <dt>Evidence status</dt>
            <dd>{d.status.replaceAll('_', ' ')}</dd>
            <dt>Promotion</dt>
            <dd>{d.promotion}</dd>
          </dl>
          {p ? (
            <>
              <details open>
                <summary>Preregistered protocol</summary>
                <p>
                  Registered {p.registered_at} · {p.models.length} frozen models.
                </p>
                <p>{p.data_support}</p>
                <p>
                  Review requires at least {p.promotion.minimum_completed_windows} completed weekly windows
                  and {p.promotion.minimum_positive_cell_windows} positive cell-windows; minimum samples alone
                  do not establish skill.
                </p>
                <code>{p.id}</code>
                <pre className="json-view">{JSON.stringify(p.configuration, null, 2)}</pre>
              </details>
              <table>
                <thead>
                  <tr>
                    <th>Frozen model</th>
                    <th>Brier score</th>
                    <th>Log loss</th>
                    <th>Evaluated cell-windows</th>
                  </tr>
                </thead>
                <tbody>
                  {p.models.map((name) => (
                    <tr key={name}>
                      <td>{name.replaceAll('_', ' ')}</td>
                      <td>{d.scores[name]?.brier.toFixed(5) ?? 'Awaiting future outcomes'}</td>
                      <td>{d.scores[name]?.log_loss.toFixed(5) ?? '—'}</td>
                      <td>{d.scores[name]?.n ?? '—'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </>
          ) : (
            <p>
              No preregistered competition yet. Run the documented competition-register command, then
              competition-issue; no historical scores are substituted.
            </p>
          )}
          {window && member && (
            <>
              <h2>Inspect a frozen forecast</h2>
              <div className="query-toolbar">
                <label>
                  Archived window
                  <select
                    aria-label="Competition window"
                    value={window.forecast.id}
                    onChange={(e) => {
                      setWindowId(e.target.value);
                      setCell(null);
                    }}
                  >
                    {d.windows.map((w) => (
                      <option key={w.forecast.id} value={w.forecast.id}>
                        {w.forecast.valid_from} → {w.forecast.expires_at}
                      </option>
                    ))}
                  </select>
                </label>
                <label>
                  Frozen candidate
                  <select
                    aria-label="Competition model"
                    value={model}
                    onChange={(e) => {
                      setModel(e.target.value);
                      setCell(null);
                    }}
                  >
                    {Object.keys(window.forecast.models).map((n) => (
                      <option key={n} value={n}>
                        {n.replaceAll('_', ' ')}
                      </option>
                    ))}
                  </select>
                </label>
                <button onClick={() => download(window.forecast, 'seismoai-competition-window.json')}>
                  Export immutable issue JSON
                </button>
              </div>
              <div className="analysis-map-layout">
                <section className="analysis-inspector">
                  <h3>Defined occurrence probability</h3>
                  <p>
                    At least one cataloged M4.5+ event per 3° cell within the Philippine research rectangle,
                    from {window.forecast.valid_from} to {window.forecast.expires_at}.
                  </p>
                  <p>
                    Archived {window.forecast.issued_at}. Origin-time cutoff {window.forecast.input_cutoff}.
                    Experimental research; no proven prospective skill.
                  </p>
                  {cell ? (
                    <dl className="inspector-details">
                      <dt>Cell {cell.id} probability</dt>
                      <dd>{(cell.probability * 100).toFixed(1)}%</dd>
                      <dt>Expected count</dt>
                      <dd>{cell.expected_count.toFixed(2)}</dd>
                      <dt>Same-cell Poisson baseline</dt>
                      <dd>{baseline ? (baseline.probability * 100).toFixed(1) + '%' : 'Unavailable'}</dd>
                    </dl>
                  ) : (
                    <p>Select a geographic cell to inspect its probability and baseline.</p>
                  )}
                  <h3>Joint regional probability</h3>
                  <p>
                    {member.regional_probability == null
                      ? 'Unavailable for this member; cell probabilities are not added.'
                      : `${(member.regional_probability * 100).toFixed(1)}% from ${member.joint_simulation?.catalogs} conditional simulated catalogs, including secondary triggering. Monte Carlo uncertainty and model limitations apply.`}
                  </p>
                  <p>
                    {member.joint_simulation?.meaning ||
                      'No calibrated classifier uncertainty interval is established. Count means rely on the documented distribution assumption.'}
                  </p>
                  <p>This is earthquake occurrence, not damaging shaking or a safety assessment.</p>
                </section>
                <div className="global-map-frame">
                  <Map
                    events={[]}
                    bounds={forecastBounds}
                    cells={forecastCells}
                    showForecast
                    onCellSelect={setCell}
                  />
                </div>
              </div>
            </>
          )}
          <h2>Archived competition windows</h2>
          <div className="table-scroll">
            <table>
              <thead>
                <tr>
                  <th>Archived (UTC)</th>
                  <th>Valid from (UTC)</th>
                  <th>Expires (UTC)</th>
                  <th>Models</th>
                  <th>Verification</th>
                </tr>
              </thead>
              <tbody>
                {d.windows.map((w) => (
                  <tr key={w.forecast.id}>
                    <td>{w.forecast.issued_at}</td>
                    <td>{w.forecast.valid_from}</td>
                    <td>{w.forecast.expires_at}</td>
                    <td>{Object.keys(w.forecast.models).length}</td>
                    <td>
                      {w.verification
                        ? 'Catalog-versioned result'
                        : 'Pending expiration + reporting allowance'}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </>
      )}
    </div>
  );
}
type SequenceResult = {
  available: boolean;
  reason?: string;
  parent?: Event;
  events: (Event & { days_after_parent: number })[];
  candidate_events?: number;
  definition?: string;
  expected_count?: number;
  probability?: number;
  expected_count_interval95_conditional_fixed_decay?: number[];
  uncertainty_note?: string;
  forecast_valid_from?: string;
  forecast_expires_at?: string;
  forecast_is_historical?: boolean;
  limitations?: string;
  association?: string;
  p?: number;
  c_days?: number;
};
export function AftershockWorkspace() {
  const [eventId, setEventId] = useState(''),
    [applied, setApplied] = useState(''),
    [horizon, setHorizon] = useState('7'),
    [threshold, setThreshold] = useState('4.5'),
    [selected, setSelected] = useState<Event | null>(null);
  const parents = useQuery({
    queryKey: ['global-significant-parents'],
    queryFn: () =>
      get<{ items: Event[] }>('earthquakes?west=-180&east=180&south=-90&north=90&min_magnitude=6&limit=100'),
    staleTime: 300000,
  });
  const q = useQuery({
    queryKey: ['global-aftershock-sequence', applied, horizon, threshold],
    queryFn: () =>
      get<SequenceResult>(
        'aftershocks?' +
          new URLSearchParams({ ...(applied ? { event_id: applied } : {}), horizon, threshold })
      ),
    staleTime: 300000,
  });
  const d = q.data,
    events = useMemo(() => [...(d?.parent ? [d.parent] : []), ...(d?.events || [])], [d]);
  const bounds = useMemo(
    () =>
      d?.parent
        ? [
            Math.max(-180, d.parent.longitude - 3),
            Math.max(-89, d.parent.latitude - 3),
            Math.min(180, d.parent.longitude + 3),
            Math.min(89, d.parent.latitude + 3),
          ]
        : world,
    [d]
  );
  const option = useMemo(
    () => ({
      tooltip: { trigger: 'item' },
      xAxis: { type: 'value', name: 'Days after parent', nameLocation: 'middle', nameGap: 35, ...axis },
      yAxis: { type: 'value', name: 'Magnitude (M)', ...axis },
      series: [
        { type: 'scatter', data: d?.events.map((e) => [e.days_after_parent, e.magnitude]), symbolSize: 5 },
      ],
    }),
    [d]
  );
  return (
    <div className="global-analysis">
      <p className="scientific-definition">{researchDisclaimer}</p>
      <form
        className="query-toolbar"
        onSubmit={(e) => {
          e.preventDefault();
          setApplied(eventId);
        }}
      >
        <label>
          Significant acquired event
          <select
            aria-label="Aftershock parent"
            value={eventId}
            onChange={(e) => {
              setEventId(e.target.value);
              setApplied(e.target.value);
            }}
          >
            <option value="">Latest acquired M6+ event</option>
            {parents.data?.items.map((e) => (
              <option key={e.id} value={e.id}>
                M{e.magnitude} · {e.time.slice(0, 10)} · {e.place}
              </option>
            ))}
          </select>
        </label>
        <label>
          Or event identifier
          <input
            aria-label="Aftershock event identifier"
            value={eventId}
            onChange={(e) => setEventId(e.target.value)}
          />
        </label>
        <button>Inspect sequence</button>
        <label>
          Following window
          <select value={horizon} onChange={(e) => setHorizon(e.target.value)}>
            {['1', '3', '7', '14', '30'].map((v) => (
              <option value={v} key={v}>
                {v} days · conditional research fit
              </option>
            ))}
          </select>
        </label>
        <label>
          Minimum magnitude
          <select value={threshold} onChange={(e) => setThreshold(e.target.value)}>
            {['4.5', '5', '6'].map((v) => (
              <option key={v} value={v}>
                M{v}+
              </option>
            ))}
          </select>
        </label>
      </form>
      <ErrorState message={q.error?.message} />
      {q.isFetching && <p>Reading candidate observations…</p>}
      {d && (
        <>
          <div className="analysis-map-layout">
            <section className="analysis-inspector">
              <h2>{d.parent ? `M${d.parent.magnitude} · ${d.parent.place}` : 'Sequence unavailable'}</h2>
              <p>{d.association}</p>
              <dl className="inspector-details">
                <dt>Candidate subsequent events</dt>
                <dd>{d.candidate_events ?? 0}</dd>
                <dt>Fit / validation</dt>
                <dd>
                  {d.available
                    ? 'Conditional Omori maximum-likelihood fit · not independently validated'
                    : d.reason}
                </dd>
                {d.available && (
                  <>
                    <dt>Expected count · specified following window</dt>
                    <dd>{d.expected_count?.toFixed(2)}</dd>
                    <dt>Probability of ≥1 cataloged event</dt>
                    <dd>{((d.probability ?? 0) * 100).toFixed(1)}%</dd>
                    <dt>Valid from / expiry</dt>
                    <dd>
                      {d.forecast_valid_from} → {d.forecast_expires_at}
                    </dd>
                    <dt>Time interpretation</dt>
                    <dd>
                      {d.forecast_is_historical
                        ? 'Historical extrapolation after first 90 observation days · not current'
                        : 'Experimental future estimate'}
                    </dd>
                    <dt>Expected-count rate interval · fixed c/p</dt>
                    <dd>
                      {d.expected_count_interval95_conditional_fixed_decay
                        ?.map((v) => v.toFixed(2))
                        .join('–') ?? 'Unavailable'}
                    </dd>
                    <dt>Decay parameters</dt>
                    <dd>
                      p {d.p?.toFixed(2)} · c {d.c_days?.toFixed(3)} days
                    </dd>
                  </>
                )}
              </dl>
              <p>{d.definition}</p>
              <p>{d.uncertainty_note}</p>
              <p className="inspector-note">{d.limitations}</p>
              {selected && (
                <a href={selected.url} target="_blank" rel="noreferrer">
                  Selected event · original USGS record ↗
                </a>
              )}
            </section>
            <div className="global-map-frame">
              <Map events={events} bounds={bounds} selectedId={selected?.id} onSelect={setSelected} />
            </div>
          </div>
          <Chart label="Candidate sequence magnitudes over time" option={option} />
        </>
      )}
      <AftershockBenchmark />
    </div>
  );
}
