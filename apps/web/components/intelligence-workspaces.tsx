'use client';
import { useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import type { FeatureCollection } from 'geojson';
import { Chart, axis } from './chart';
import type { Event, Metric, EventPage } from './types';
const Map = dynamic(() => import('./earthquake-map').then((m) => m.EarthquakeMap), { ssr: false });
const label = (s: string) => s.replaceAll('_', ' ');
async function get<T>(path: string): Promise<T> {
  const r = await fetch('/api/' + path);
  if (!r.ok) {
    const v = await r.json();
    throw Error(v.error?.message || 'Request failed');
  }
  return r.json();
}
type Location = { name: string; latitude: number; longitude: number };
type Nearby = Event & { distance_km: number };
type Intelligence = {
  catalog_count: number;
  coverage: (string | null)[];
  recent_counts: Record<string, number>;
  largest: Nearby | null;
  events: Nearby[];
  stations: { network: string; station: string; distance_km: number }[];
  monthly: { date: string; count: number }[];
  magnitude_distribution: { minimum_magnitude: number; count: number }[];
  historical_expected_30d: number | null;
  recent_rate_ratio: number | null;
  limitations: string[];
  forecast: { reason: string };
};
const defaults: Location = { name: 'Davao (Natural Earth)', latitude: 7.111963, longitude: 125.62805 };
const phBounds = [116, 4, 128, 22];
function exportJSON(name: string, value: unknown) {
  const url = URL.createObjectURL(new Blob([JSON.stringify(value, null, 2)], { type: 'application/json' }));
  const a = document.createElement('a');
  a.href = url;
  a.download = name;
  a.click();
  URL.revokeObjectURL(url);
}
export function LocationWorkspace() {
  const [location, setLocation] = useState<Location>(defaults),
    [radius, setRadius] = useState('100'),
    [saved, setSaved] = useState<Location[]>([]),
    [selected, setSelected] = useState<Event | null>(null);
  useEffect(() => {
    try {
      const v = JSON.parse(localStorage.getItem('seismoai-locations') || '[]');
      if (Array.isArray(v))
        queueMicrotask(() =>
          setSaved(
            v
              .filter(
                (p) =>
                  typeof p.name === 'string' &&
                  Number.isFinite(p.latitude) &&
                  Math.abs(p.latitude) <= 90 &&
                  Number.isFinite(p.longitude) &&
                  Math.abs(p.longitude) <= 180
              )
              .slice(0, 30)
          )
        );
    } catch {}
  }, []);
  const query = useQuery({
    queryKey: ['location', location.latitude, location.longitude, radius],
    queryFn: () =>
      get<Intelligence>(
        'location/intelligence?' +
          new URLSearchParams({
            latitude: String(location.latitude),
            longitude: String(location.longitude),
            radius_km: radius,
          })
      ),
    staleTime: 60000,
  });
  const data = query.data;
  const locationBounds = useMemo(() => {
    const delta = (Number(radius) / 110) * 1.35;
    const longitudeDelta = Math.min(
      180,
      delta / Math.max(0.02, Math.cos((location.latitude * Math.PI) / 180))
    );
    return [
      location.longitude - longitudeDelta,
      Math.max(-89, location.latitude - delta),
      location.longitude + longitudeDelta,
      Math.min(89, location.latitude + delta),
    ];
  }, [location, radius]);
  const geometry = useMemo<FeatureCollection>(() => {
    const ring: number[][] = [];
    const lat = (location.latitude * Math.PI) / 180,
      lon = (location.longitude * Math.PI) / 180,
      d = Number(radius) / 6371.0088;
    for (let i = 0; i <= 128; i++) {
      const b = (i / 128) * 2 * Math.PI;
      const y = Math.asin(Math.sin(lat) * Math.cos(d) + Math.cos(lat) * Math.sin(d) * Math.cos(b));
      const x =
        lon +
        Math.atan2(Math.sin(b) * Math.sin(d) * Math.cos(lat), Math.cos(d) - Math.sin(lat) * Math.sin(y));
      ring.push([(x * 180) / Math.PI, (y * 180) / Math.PI]);
    }
    return {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          properties: {
            name: location.name,
            radius_km: Number(radius),
            definition: 'Approximate spherical radius display; WGS84 event selection. Not a hazard boundary',
          },
          geometry: { type: 'Polygon', coordinates: [ring] },
        },
      ],
    };
  }, [location, radius]);
  function persist(next: Location[]) {
    setSaved(next);
    try {
      localStorage.setItem('seismoai-locations', JSON.stringify(next));
    } catch {}
  }
  return (
    <>
      <div className="intelligence-toolbar">
        <strong>{location.name}</strong>
        <span className="mono">
          {location.latitude.toFixed(4)}°, {location.longitude.toFixed(4)}°
        </span>
        <label>
          Analysis radius{' '}
          <select aria-label="Analysis radius" value={radius} onChange={(e) => setRadius(e.target.value)}>
            {['25', '50', '100', '200', '500'].map((r) => (
              <option key={r} value={r}>
                {r} km
              </option>
            ))}
          </select>
        </label>
        <label>
          Custom radius (km){' '}
          <input
            aria-label="Custom analysis radius"
            type="number"
            min="1"
            max="500"
            defaultValue="100"
            onBlur={(e) => {
              const v = Number(e.target.value);
              if (Number.isFinite(v) && v >= 1 && v <= 500) setRadius(String(v));
            }}
          />
        </label>
        <button
          onClick={() => persist([...saved.filter((p) => p.name !== location.name), location].slice(-30))}
        >
          Save location
        </button>
        <button
          onClick={() =>
            exportJSON('seismoai-location-report.json', { location, radius_km: Number(radius), ...data })
          }
          disabled={!data}
        >
          Export report
        </button>
        <button onClick={() => exportJSON('seismoai-analysis-region.geojson', geometry)}>
          Export region
        </button>
      </div>
      <div className="saved-locations" aria-label="Saved locations">
        {saved.map((p, i) => (
          <span key={i}>
            <button
              onClick={() => {
                setLocation(p);
                setSelected(null);
              }}
            >
              {p.name}
            </button>
            <button aria-label={'Remove ' + p.name} onClick={() => persist(saved.filter((_, j) => i !== j))}>
              ×
            </button>
          </span>
        ))}
      </div>
      <p className="muted">
        Search the map for a real place or enter latitude, longitude. The outlined radius is an analysis area,
        not a shaking or safety boundary. The radius outline is a spherical display approximation; event
        selection uses WGS84 distance.
      </p>
      {query.error && (
        <p role="alert" className="error-banner">
          {query.error.message}
        </p>
      )}
      <div className="intelligence-grid">
        <div className="intelligence-map">
          <Map
            events={data?.events || []}
            bounds={locationBounds}
            analysisGeometry={geometry}
            onLocationSelect={(p) => {
              setLocation(p);
              setSelected(null);
            }}
            selectedId={selected?.id}
            onSelect={setSelected}
          />
        </div>
        <section className="panel location-summary">
          <div className="panel-header">
            <h2>Recorded seismicity</h2>
            {query.isFetching && <span role="status">Updating…</span>}
          </div>
          {data ? (
            <div className="panel-prose">
              <dl className="intelligence-statistics">
                <dt>Available catalog records</dt>
                <dd>{data.catalog_count.toLocaleString()}</dd>
                <dt>Past 7 / 30 days</dt>
                <dd>
                  {data.recent_counts['7']} / {data.recent_counts['30']}
                </dd>
                <dt>Historical 30-day mean</dt>
                <dd>{data.historical_expected_30d?.toFixed(1) || 'Insufficient history'}</dd>
                <dt>Recent / historical rate</dt>
                <dd>{data.recent_rate_ratio?.toFixed(2) || 'Unavailable'}</dd>
                <dt>Catalog coverage</dt>
                <dd>{data.coverage.map((t) => t?.slice(0, 10) || 'Unavailable').join(' → ')}</dd>
                <dt>Nearby station epochs</dt>
                <dd>{data.stations.length}</dd>
              </dl>
              {data.largest && (
                <p>
                  Largest available nearby: <strong>M{data.largest.magnitude.toFixed(1)}</strong>,{' '}
                  {data.largest.time.slice(0, 10)}, {data.largest.distance_km.toFixed(1)} km away.
                </p>
              )}
              {selected && (
                <p>
                  Selected: M{selected.magnitude.toFixed(1)} · {selected.place}
                  <br />
                  <a target="_blank" rel="noreferrer" href={selected.url}>
                    Original event record ↗
                  </a>
                </p>
              )}
              <p>
                <strong>Radius occurrence forecast unavailable.</strong> {data.forecast.reason}
              </p>
              <p>Active faults: no authoritative geometry ingested.</p>
            </div>
          ) : (
            <p className="panel-prose">Loading the real catalog…</p>
          )}
        </section>
      </div>
      {data && (
        <>
          <div className="two-columns">
            <section className="panel">
              <div className="panel-header">
                <h2>Monthly nearby observations</h2>
              </div>
              <Chart
                label="Recorded scientific analysis"
                option={{
                  xAxis: {
                    ...axis,
                    type: 'category',
                    data: data.monthly.map((x) => x.date),
                    name: 'UTC month',
                  },
                  yAxis: { ...axis, type: 'value', name: 'Catalog events' },
                  series: [{ type: 'bar', data: data.monthly.map((x) => x.count) }],
                }}
              />
            </section>
            <section className="panel">
              <div className="panel-header">
                <h2>Magnitude distribution</h2>
              </div>
              <Chart
                label="Recorded scientific analysis"
                option={{
                  xAxis: {
                    ...axis,
                    type: 'category',
                    data: data.magnitude_distribution.map((x) => x.minimum_magnitude.toFixed(1)),
                    name: 'Magnitude (0.5 bins)',
                  },
                  yAxis: { ...axis, type: 'value', name: 'Catalog events' },
                  series: [{ type: 'bar', data: data.magnitude_distribution.map((x) => x.count) }],
                }}
              />
            </section>
          </div>
          <section className="panel">
            <div className="panel-header">
              <h2>Recent nearby earthquakes</h2>
              <span>Latest 100 matching records</span>
            </div>
            <div className="table-scroll location-events">
              <table>
                <thead>
                  <tr>
                    <th>Origin (UTC)</th>
                    <th>Magnitude</th>
                    <th>Depth (km)</th>
                    <th>Distance (km)</th>
                    <th>Location</th>
                  </tr>
                </thead>
                <tbody>
                  {data.events.map((e) => (
                    <tr key={e.id} onClick={() => setSelected(e)}>
                      <td>{e.time.slice(0, 16).replace('T', ' ')}</td>
                      <td>{e.magnitude.toFixed(1)}</td>
                      <td>{e.depth?.toFixed(1) || 'Unknown'}</td>
                      <td>{e.distance_km.toFixed(1)}</td>
                      <td>
                        <button onClick={() => setSelected(e)}>{e.place}</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </section>
          <section className="panel">
            <div className="panel-header">
              <h2>Coverage and interpretation</h2>
            </div>
            <ul className="panel-prose">
              {data.limitations.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </section>
        </>
      )}
    </>
  );
}

type V2 = {
  available?: boolean;
  reason?: string;
  version: string;
  status: string;
  catalog_events: number;
  best_validation_candidate: string;
  total_seconds: number;
  resident_memory_mb_end: number;
  active_version_retained: string;
  test_results: Record<
    string,
    Metric & { versus_reference_rf: { ci95: number[] }; versus_etas: { ci95: number[] } }
  >;
  limitations: string[];
  etas: { fit: { converged: boolean; events: number; seconds: number }; parameters: Record<string, number> };
  point_process: {
    training: {
      epochs: number;
      parameters: number;
      seconds: number;
      curves: { epoch: number; training_nll_per_event: number; validation_nll_per_event: number }[];
    };
  };
  benchmark?: { status: string; npp_metrics: Metric; etas_metrics: Metric };
};
export function UpgradeWorkspace() {
  const query = useQuery({ queryKey: ['research-v2'], queryFn: () => get<V2>('research/v2') });
  const report = query.data;
  if (!report?.available)
    return (
      <p role="status" className="empty">
        {query.error?.message || report?.reason || 'Loading recorded experiments…'}
      </p>
    );
  return (
    <>
      <p className="scientific-note">
        Exploratory retrospective comparison. The original test interval was already examined; these results
        cannot establish fresh predictive skill. Active model retained:{' '}
        <span className="mono">{report.active_version_retained}</span>.
      </p>
      {Object.entries(report.test_results).sort((a, b) => a[1].brier - b[1].brier)[0]?.[0] ===
        'random_forest_reference' && (
        <p className="panel-prose">
          No upgraded candidate beat the corrected Random Forest reference on test Brier score in this run.
          More complex models have not demonstrated an improvement over it.
        </p>
      )}
      <section className="panel">
        <div className="panel-header">
          <h2>Corrected forecasting benchmark</h2>
          <span>{report.catalog_events.toLocaleString()} actual catalog records</span>
        </div>
        <p className="panel-prose">
          Independent calibration, reporting-delay purges and a frozen catalog. Validation selected{' '}
          {label(report.best_validation_candidate)}. Run {report.version} took{' '}
          {report.total_seconds.toFixed(1)} s; final resident memory{' '}
          {report.resident_memory_mb_end.toFixed(0)} MiB (not peak).
        </p>
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Candidate</th>
                <th>Test Brier ↓</th>
                <th>Skill vs Poisson</th>
                <th>Log loss ↓</th>
                <th>Average precision</th>
                <th>Count MAE ↓</th>
                <th>ΔBrier vs RF, 95% interval</th>
              </tr>
            </thead>
            <tbody>
              {Object.entries(report.test_results).map(([name, m]) => (
                <tr key={name}>
                  <td>{label(name)}</td>
                  <td>{m.brier.toFixed(5)}</td>
                  <td>{(100 * (m.brier_skill || 0)).toFixed(1)}%</td>
                  <td>{m.log_loss.toFixed(4)}</td>
                  <td>{m.pr_auc?.toFixed(4) ?? 'Unavailable'}</td>
                  <td>{m.count_mae?.toFixed(3)}</td>
                  <td>
                    {m.versus_reference_rf.ci95
                      .map((n) => n?.toFixed(5) ?? 'Insufficient evidence')
                      .join(' to ')}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>
      <div className="two-columns">
        <section className="panel">
          <div className="panel-header">
            <h2>Regional ETAS benchmark</h2>
          </div>
          <p className="panel-prose">
            Maximum likelihood fit: {report.etas.fit.events} events, {report.etas.fit.seconds.toFixed(1)} s.
            Optimizer {report.etas.fit.converged ? 'converged' : 'did not converge; provisional fit'}. Fixed
            cell background, normalized Omori decay, Gaussian spatial triggering and recursive secondary
            offspring.
          </p>
          <dl className="panel-prose intelligence-statistics">
            {Object.entries(report.etas.parameters).map(([name, value]) => (
              <span className="parameter-pair" key={name}>
                <dt>{name}</dt>
                <dd>{value.toPrecision(4)}</dd>
              </span>
            ))}
          </dl>
        </section>
        <section className="panel">
          <div className="panel-header">
            <h2>Neural event-process training</h2>
          </div>
          <p className="panel-prose">
            GRU conditional intensity and spatial-cell distribution;{' '}
            {report.point_process.training.parameters} parameters, {report.point_process.training.epochs}{' '}
            epochs. An original lightweight research baseline, not a reproduction of published benchmark
            architectures.
          </p>
          <Chart
            label="Recorded scientific analysis"
            option={{
              xAxis: {
                ...axis,
                type: 'category',
                name: 'Epoch',
                data: report.point_process.training.curves.map((x) => x.epoch),
              },
              yAxis: { ...axis, type: 'value', name: 'NLL / event' },
              legend: { data: ['Training', 'Internal validation'] },
              series: [
                {
                  name: 'Training',
                  type: 'line',
                  data: report.point_process.training.curves.map((x) => x.training_nll_per_event),
                },
                {
                  name: 'Internal validation',
                  type: 'line',
                  data: report.point_process.training.curves.map((x) => x.validation_nll_per_event),
                },
              ],
            }}
          />
        </section>
      </div>
      {report.benchmark && (
        <section className="panel">
          <div className="panel-header">
            <h2>EarthquakeNPP ComCat protocol probe</h2>
          </div>
          <p className="panel-prose">
            {label(report.benchmark.status)}. California data remain separate from Philippine observations.
            Brier: neural {report.benchmark.npp_metrics.brier.toFixed(4)}, ETAS{' '}
            {report.benchmark.etas_metrics.brier.toFixed(4)}. Shortened fit and nine weekly windows cannot
            reproduce the paper’s scores.
          </p>
        </section>
      )}
      <section className="panel">
        <div className="panel-header">
          <h2>Scientific limits</h2>
        </div>
        <ul className="panel-prose">
          {report.limitations.map((l) => (
            <li key={l}>{l}</li>
          ))}
        </ul>
      </section>
    </>
  );
}

export function ReplayWorkspace() {
  const [start, setStart] = useState('2023-11-01'),
    [end, setEnd] = useState('2023-12-31'),
    [minimum, setMinimum] = useState('4.5'),
    [speed, setSpeed] = useState('7'),
    [fraction, setFraction] = useState(0),
    [playing, setPlaying] = useState(false),
    [selected, setSelected] = useState<Event | null>(null);
  const query = useQuery({
    queryKey: ['replay', start, end, minimum],
    queryFn: () =>
      get<EventPage>(
        'earthquakes?' +
          new URLSearchParams({
            start: start + 'T00:00:00Z',
            end: new Date(new Date(end + 'T00:00:00Z').getTime() + 86400000).toISOString(),
            min_magnitude: minimum,
            limit: '1500',
            west: '116',
            east: '128',
            south: '4',
            north: '22',
          })
      ),
    enabled: !!start && !!end && start <= end,
  });
  const lo = new Date(start + 'T00:00:00Z').getTime(),
    hi = new Date(end + 'T23:59:59Z').getTime(),
    cutoff = lo + (hi - lo) * fraction;
  useEffect(() => {
    if (!playing) return;
    const timer = setInterval(
      () =>
        setFraction((f) => {
          const next = Math.min(1, f + (Number(speed) * 86400000) / (hi - lo) / 4);
          if (next === 1) setPlaying(false);
          return next;
        }),
      250
    );
    return () => clearInterval(timer);
  }, [playing, speed, lo, hi]);
  const events = useMemo(
    () => query.data?.items.filter((e) => new Date(e.time).getTime() <= cutoff) || [],
    [query.data, cutoff]
  );
  const visibleSelected = selected && events.some((e) => e.id === selected.id) ? selected : null;
  return (
    <>
      <div className="intelligence-toolbar">
        <label>
          Start{' '}
          <input
            aria-label="Replay start date"
            type="date"
            value={start}
            onChange={(e) => {
              setStart(e.target.value);
              setFraction(0);
              setPlaying(false);
            }}
          />
        </label>
        <label>
          End{' '}
          <input
            aria-label="Replay end date"
            type="date"
            value={end}
            onChange={(e) => {
              setEnd(e.target.value);
              setFraction(0);
              setPlaying(false);
            }}
          />
        </label>
        <label>
          Minimum magnitude{' '}
          <select
            aria-label="Replay minimum magnitude"
            value={minimum}
            onChange={(e) => setMinimum(e.target.value)}
          >
            {['4', '4.5', '5', '6'].map((m) => (
              <option key={m}>{m}</option>
            ))}
          </select>
        </label>
        <label>
          Speed{' '}
          <select aria-label="Replay speed" value={speed} onChange={(e) => setSpeed(e.target.value)}>
            <option value="1">1 day / second</option>
            <option value="7">7 days / second</option>
            <option value="30">30 days / second</option>
          </select>
        </label>
        <button onClick={() => setPlaying(!playing)} disabled={!query.data}>
          {playing ? 'Pause replay' : 'Play replay'}
        </button>
        <button
          onClick={() => {
            setFraction(0);
            setPlaying(false);
          }}
        >
          Restart
        </button>
      </div>
      {query.error && <p role="alert">{query.error.message}</p>}
      <div className="replay-scrubber">
        <input
          type="range"
          min="0"
          max="1"
          step="0.001"
          value={fraction}
          onChange={(e) => {
            setFraction(Number(e.target.value));
            setPlaying(false);
          }}
          aria-label="Historical replay timeline"
        />
        <time className="mono">
          {Number.isFinite(cutoff) ? new Date(cutoff).toISOString().slice(0, 16) : 'Select valid dates'} UTC
        </time>
        <span>
          {events.length} revealed / {query.data?.items.length || 0} loaded events
        </span>
      </div>
      <div className="replay-map">
        <Map events={events} bounds={phBounds} onSelect={setSelected} selectedId={visibleSelected?.id} />
      </div>
      {visibleSelected && (
        <p>
          M{visibleSelected.magnitude.toFixed(1)} · {visibleSelected.place} · {visibleSelected.time} ·{' '}
          <a href={visibleSelected.url}>Original source ↗</a>
        </p>
      )}
      <p className="scientific-note">
        Recorded observations replayed by origin time.{' '}
        {query.data && query.data.total > 1500
          ? 'This interval exceeds 1,500 events; reduce its length. The latest 1,500 are loaded. '
          : ''}
        Retrospective revised catalog; historical publication times are unavailable. Forecast replay is
        unavailable until a model trained exclusively before each selected cutoff is registered.
      </p>
    </>
  );
}

type Journal = {
  status: string;
  completed_verification_versions: number;
  items: {
    id: string;
    issued_at: string;
    valid_from: string | null;
    expires_at: string;
    input_cutoff: string;
    model_id: string;
    model_version: string;
    magnitude_threshold: number;
    horizon_days: number;
    state: string;
    verification_versions: number;
    legacy_timing: boolean;
    sha256: string;
    verification: { observed_events: number } | null;
  }[];
  performance: {
    configuration: string;
    disjoint_windows: number;
    status: string;
    metrics: Metric;
    overlapping_windows_excluded: number;
  }[];
  limitations: string[];
};
export function JournalWorkspace({ performance = false }: { performance?: boolean }) {
  const query = useQuery({
    queryKey: ['forecast-journal'],
    queryFn: () => get<Journal>('forecasts/journal'),
  });
  const data = query.data;
  return (
    <>
      {query.error && <p role="alert">{query.error.message}</p>}
      {data ? (
        <>
          <p className="scientific-note">
            {label(data.status)}. {data.completed_verification_versions} completed verification versions.
            Forecasts are archived before their validity begins; legacy archive timing is identified and
            excluded from prospective aggregate scores.
          </p>
          {performance ? (
            <section className="panel">
              <div className="panel-header">
                <h2>Disjoint prospective windows</h2>
              </div>
              {data.performance.length ? (
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Configuration</th>
                        <th>Disjoint windows</th>
                        <th>Positive cell windows</th>
                        <th>Brier</th>
                        <th>Log loss</th>
                        <th>Status</th>
                      </tr>
                    </thead>
                    <tbody>
                      {data.performance.map((p) => (
                        <tr key={p.configuration}>
                          <td>{p.configuration.slice(0, 12)}</td>
                          <td>{p.disjoint_windows}</td>
                          <td>{p.metrics.positives}</td>
                          <td>{p.metrics.brier.toFixed(4)}</td>
                          <td>{p.metrics.log_loss.toFixed(4)}</td>
                          <td>{label(p.status)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="panel-prose">
                  No eligible forecast has completed its validity and two-day reporting wait. Prospective
                  skill cannot be assessed yet.
                </p>
              )}
            </section>
          ) : (
            <section className="panel">
              <div className="panel-header">
                <h2>Immutable forecast journal</h2>
                <button onClick={() => exportJSON('seismoai-forecast-journal.json', data)}>
                  Export JSON
                </button>
              </div>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Issued (UTC)</th>
                      <th>Validity begins (UTC)</th>
                      <th>Expires (UTC)</th>
                      <th>Model</th>
                      <th>Threshold / horizon</th>
                      <th>State</th>
                      <th>Observed events</th>
                      <th>Verification versions</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.items.map((f) => (
                      <tr key={f.id}>
                        <td>
                          <a
                            href={'/api/forecasts/' + f.id}
                            target="_blank"
                            rel="noreferrer"
                            title={'SHA-256 ' + f.sha256}
                          >
                            {f.issued_at.slice(0, 16)}
                          </a>
                        </td>
                        <td>{f.valid_from?.slice(0, 16) || 'Legacy timing'}</td>
                        <td>{f.expires_at.slice(0, 16)}</td>
                        <td title={f.model_version}>{label(f.model_id)}</td>
                        <td>
                          M{f.magnitude_threshold}+ / {f.horizon_days} d
                        </td>
                        <td>{label(f.state)}</td>
                        <td>{f.verification?.observed_events ?? 'Pending'}</td>
                        <td>{f.verification_versions}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </section>
          )}
          <section className="panel">
            <div className="panel-header">
              <h2>Verification methodology</h2>
            </div>
            <ul className="panel-prose">
              {data.limitations.map((l) => (
                <li key={l}>{l}</li>
              ))}
            </ul>
          </section>
        </>
      ) : (
        <p role="status">Loading the forecast journal…</p>
      )}
    </>
  );
}
