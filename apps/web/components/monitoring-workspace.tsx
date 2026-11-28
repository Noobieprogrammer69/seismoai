'use client';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import {
  ArrowDown,
  ChevronDown,
  ChevronUp,
  Download,
  Filter,
  PanelRightClose,
  PanelRightOpen,
  Search,
  X,
} from 'lucide-react';
import { FaultInformation } from './fault-information';
import { Term } from './knowledge';
import { EventContext } from './event-context';
import { EventIntelligence } from './event-intelligence';
import { ForecastExplanation } from './forecast-explanation';
import { EarthSection, EarthTimeline, type SectionPick, type SectionPreset } from './earth-tools';
import { modes, preset, type EarthMode, type LayerSettings } from './layer-presets';
import { Chart, axis } from './chart';
import { usePreference } from './preferences';
import type { Cell, DataStatus, Event, EventPage, Forecast, Report } from './types';
import type { FeatureCollection } from 'geojson';
import type { Viewport } from './earthquake-map';
const Map = dynamic(() => import('./earthquake-map').then((m) => m.EarthquakeMap), {
  ssr: false,
  loading: () => <div className="map-loading">Loading geographic workspace…</div>,
});
const fmt = (v: number | undefined | null, n = 1) => (v == null ? 'Unavailable' : v.toFixed(n));
const pct = (v: number | undefined | null) => (v == null ? 'Unavailable' : (100 * v).toFixed(1) + '%');
const label = (s?: string) =>
  s
    ?.replace(/([a-z])([A-Z])/g, '$1 $2')
    .replaceAll('_', ' ')
    .replace(/\b\w/g, (c) => c.toUpperCase()) || 'Unavailable';
async function get<T>(path: string): Promise<T> {
  const r = await fetch('/api/' + path);
  if (!r.ok) throw Error('Catalog request failed (' + r.status + '). Check API connectivity.');
  return r.json();
}
function archivedConfiguration(forecast: Forecast | undefined, regions: Record<string, number[]>) {
  if (!forecast || forecast.available === false) return null;
  // Region/bounds are part of the issued payload; never infer support from nearby cells.
  const metadata = forecast as Forecast & { region?: unknown; bounds?: unknown };
  const region = metadata.region;
  const bounds = metadata.bounds;
  if (
    typeof region !== 'string' ||
    region !== 'philippines' ||
    !Array.isArray(bounds) ||
    bounds.length !== 4 ||
    !bounds.every((v, i) => typeof v === 'number' && Number.isFinite(v) && v === regions[region]?.[i]) ||
    typeof forecast.id !== 'string' ||
    !forecast.id ||
    typeof forecast.model_version !== 'string' ||
    !forecast.model_version ||
    !/^[a-f0-9]{64}$/i.test(forecast.sha256 || '') ||
    // Only this original evaluated contract is established; other dropdown options do not establish support.
    forecast.model_id !== 'validation_ensemble' ||
    forecast.horizon_days !== 7 ||
    forecast.magnitude_threshold !== 4.5 ||
    forecast.cell_degrees !== 3
  )
    return null;
  const times = [forecast.issued_at, forecast.valid_from, forecast.expires_at, forecast.input_cutoff];
  if (
    !times.every(
      (v) => typeof v === 'string' && /(?:Z|[+-]\d{2}:\d{2})$/i.test(v) && Number.isFinite(Date.parse(v))
    )
  )
    return null;
  const [issued, from, until, cutoff] = times.map((v) => Date.parse(v!));
  if (
    issued > from ||
    cutoff > issued ||
    until - from !== forecast.horizon_days! * 86400000 ||
    !Array.isArray(forecast.cells)
  )
    return null;
  const [west, south, east, north] = bounds as number[];
  const size = forecast.cell_degrees!;
  const columns = Math.ceil((east - west) / size);
  const rows = Math.ceil((north - south) / size);
  if (forecast.cells.length !== columns * rows) return null;
  const positions = new Set<string>();
  const ids = new Set<string>();
  for (const cell of forecast.cells) {
    if (
      !cell ||
      !Array.isArray(cell.bounds) ||
      cell.bounds.length !== 4 ||
      !cell.bounds.every((v) => typeof v === 'number' && Number.isFinite(v))
    )
      return null;
    const [w, s, e, n] = cell.bounds;
    const column = (w - west) / size;
    const row = (s - south) / size;
    const position = `${row}:${column}`;
    if (
      !Number.isInteger(column) ||
      !Number.isInteger(row) ||
      column < 0 ||
      column >= columns ||
      row < 0 ||
      row >= rows ||
      e !== Math.min(w + size, east) ||
      n !== Math.min(s + size, north) ||
      cell.longitude !== (w + e) / 2 ||
      cell.latitude !== (s + n) / 2 ||
      typeof cell.id !== 'string' ||
      !cell.id ||
      ids.has(cell.id) ||
      positions.has(position) ||
      !Number.isFinite(cell.probability) ||
      cell.probability < 0 ||
      cell.probability > 1 ||
      !Number.isFinite(cell.expected_count) ||
      cell.expected_count < 0 ||
      (cell.probability_interval95 != null &&
        (!Array.isArray(cell.probability_interval95) ||
          cell.probability_interval95.length !== 2 ||
          !cell.probability_interval95.every((v) => Number.isFinite(v) && v >= 0 && v <= 1) ||
          cell.probability_interval95[0] > cell.probability_interval95[1]))
    )
      return null;
    positions.add(position);
    ids.add(cell.id);
  }
  return {
    region,
    bounds: bounds as number[],
    horizon: String(forecast.horizon_days),
    threshold: String(forecast.magnitude_threshold),
    resolution: String(forecast.cell_degrees),
    model: forecast.model_id!,
  };
}
function archiveDate(value?: string) {
  if (!value || !Number.isFinite(Date.parse(value))) return 'Unavailable';
  return (
    new Intl.DateTimeFormat('en-GB', {
      timeZone: 'UTC',
      year: 'numeric',
      month: 'short',
      day: '2-digit',
      hour: '2-digit',
      minute: '2-digit',
      second: '2-digit',
      hour12: false,
    }).format(new Date(value)) + ' UTC'
  );
}
export function MonitoringWorkspace({
  section,
  region,
  bounds,
  forecast,
  report,
  data,
  timezone,
  forecastRegions,
  onForecastRegion,
}: {
  section: string;
  region: string;
  bounds: number[];
  forecast?: Forecast;
  report?: Report;
  data?: DataStatus;
  timezone: string;
  forecastRegions: Record<string, number[]>;
  onForecastRegion: (region: string) => void;
}) {
  const [earthMode, setEarthMode] = useState<EarthMode>(section === 'forecasting' ? 'forecast' : 'surface');
  const [layerPreset, setLayerPreset] = useState<{ serial: number; settings: LayerSettings }>();
  const [historyCutoff, setHistoryCutoff] = useState<string | null | undefined>();
  const [sectionPreset, setSectionPreset] = useState<SectionPreset>();
  const [sectionTarget, setSectionTarget] = useState<'start' | 'end' | null>(null);
  const [sectionPick, setSectionPick] = useState<SectionPick | null>(null);
  const [sectionGeometry, setSectionGeometry] = useState<FeatureCollection>();
  const forecastMode = earthMode === 'forecast';
  const [days, setDays] = usePreference('seismoai-event-window', '30', ['1', '7', '30', '365']);
  const [minimum, setMinimum] = usePreference('seismoai-event-magnitude', '4', [
    '2.5',
    '3',
    '4',
    '4.5',
    '5',
    '6',
  ]);
  const [referenceLocation, setReferenceLocation] = useState<{
    name: string;
    latitude: number;
    longitude: number;
  } | null>(null);
  const [faultId, setFaultId] = useState<string | undefined>();
  const [experience] = usePreference('seismoai-experience', 'simple', ['simple', 'advanced']);
  const [maxMagnitude, setMaxMagnitude] = useState('10'),
    [minDepth, setMinDepth] = useState('0');
  const [maxDepth, setMaxDepth] = useState('1000'),
    [provider, setProvider] = useState(''),
    [reviewStatus, setReviewStatus] = useState(''),
    [search, setSearch] = useState(''),
    [sort, setSort] = useState('time');
  const [advanced, setAdvanced] = useState(false),
    [start, setStart] = useState(''),
    [end, setEnd] = useState('');
  const [tab, setTab] = useState(section === 'forecasting' ? 'forecast' : 'events'),
    [selected, setSelected] = useState<Event | null>(null),
    [cell, setCell] = useState<Cell | null>(null);
  const [panel, setPanel] = usePreference('seismoai-inspector', 'open', ['open', 'closed']),
    [analysis, setAnalysis] = usePreference('seismoai-analysis', 'open', ['open', 'closed']);
  const [width, setWidth] = usePreference(
    'seismoai-inspector-v2-width',
    '460',
    Array.from({ length: 241 }, (_, i) => String(i + 360))
  );
  const [viewport, setViewport] = useState<Viewport | null>(null),
    [inView, setInView] = useState(false);
  const [horizon, setHorizon] = useState('7'),
    [threshold, setThreshold] = useState('4.5'),
    [resolution, setResolution] = useState('3'),
    [model, setModel] = useState('validation_ensemble');
  const [exportMessage, setExportMessage] = useState('');
  const [archiveView, setArchiveView] = useState<{ region: string; bounds: number[] }>();
  const [deepLinkError, setDeepLinkError] = useState('');
  const timer = useRef<ReturnType<typeof setTimeout> | null>(null);
  const selectedBounds =
    inView && viewport ? [viewport.west, viewport.south, viewport.east, viewport.north] : bounds;
  const [w, s, e, n] = selectedBounds;
  const query = useQuery({
    queryKey: [
      'workspace-events',
      provider,
      reviewStatus,
      region,
      days,
      minimum,
      maxMagnitude,
      minDepth,
      maxDepth,
      start,
      end,
      w,
      s,
      e,
      n,
    ],
    queryFn: () =>
      get<EventPage>(
        'earthquakes?' +
          new URLSearchParams({
            limit: '1500',
            ...(provider ? { provider } : {}),
            ...(reviewStatus ? { review_status: reviewStatus } : {}),
            min_magnitude: minimum,
            max_depth: maxDepth,
            min_depth: minDepth,
            max_magnitude: maxMagnitude,
            west: String(w),
            south: String(s),
            east: String(e),
            north: String(n),
            start: start
              ? new Date(start + 'T00:00:00Z').toISOString()
              : new Date(Date.now() - Number(days) * 86400000).toISOString(),
            ...(end
              ? { end: new Date(new Date(end + 'T00:00:00Z').getTime() + 86400000).toISOString() }
              : {}),
          })
      ),
    staleTime: 60000,
    refetchInterval: 60000,
  });
  const stationQuery = useQuery({
    queryKey: ['map-stations'],
    queryFn: () => get<FeatureCollection>('stations'),
    staleTime: 3600000,
  });
  const events = useMemo(
    () =>
      [...(query.data?.items || [])]
        .filter((e) => (e.place + ' ' + e.id).toLowerCase().includes(search.toLowerCase()))
        .sort((a, b) =>
          sort === 'magnitude'
            ? b.magnitude - a.magnitude
            : sort === 'depth'
              ? (a.depth ?? Infinity) - (b.depth ?? Infinity)
              : b.time.localeCompare(a.time)
        ),
    [query.data, search, sort]
  );
  const displayedEvents = useMemo(
    () =>
      earthMode === 'history' && historyCutoff !== undefined
        ? events.filter((e) => historyCutoff !== null && e.time <= historyCutoff)
        : events,
    [earthMode, historyCutoff, events]
  );
  const selectedAfterCutoff = Boolean(
    selected &&
    earthMode === 'history' &&
    historyCutoff !== undefined &&
    (historyCutoff === null || selected.time > historyCutoff)
  );
  const date = (value?: string) =>
    value
      ? new Intl.DateTimeFormat('en-GB', {
          timeZone: timezone,
          day: '2-digit',
          month: 'short',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
        }).format(new Date(/(?:Z|[+-]\d{2}:\d{2})$/i.test(value) ? value : value + 'Z'))
      : 'Unavailable';
  const archive = useMemo(
    () => archivedConfiguration(forecast, forecastRegions),
    [forecast, forecastRegions]
  );
  const valid =
    !!archive &&
    archive.horizon === horizon &&
    archive.threshold === threshold &&
    archive.resolution === resolution &&
    archive.model === model &&
    ['philippines', 'mindanao', 'davao'].includes(region);
  const cells = useMemo(
    () =>
      valid
        ? forecast?.cells?.filter(
            (c) =>
              c.bounds[0] < bounds[2] &&
              c.bounds[2] > bounds[0] &&
              c.bounds[1] < bounds[3] &&
              c.bounds[3] > bounds[1]
          ) || []
        : [],
    [valid, forecast, bounds]
  );
  const chosenCell = cell && cells.some((c) => c.id === cell.id) ? cell : null;
  function restoreArchive() {
    if (!archive) return;
    setHorizon(archive.horizon);
    setThreshold(archive.threshold);
    setResolution(archive.resolution);
    setModel(archive.model);
    setCell(null);
    setInView(false);
    setTab('forecast');
    setPanel('open');
    onForecastRegion(archive.region);
    // A fresh bounds array navigates the retained renderer, even within the same region.
    setArchiveView({ region: archive.region, bounds: [...archive.bounds] });
  }
  const daily = useMemo(() => {
    const counts: Record<string, number> = {};
    for (const event of events) {
      const key = event.time.slice(0, 10);
      counts[key] = (counts[key] || 0) + 1;
    }
    return Object.entries(counts).sort(([a], [b]) => a.localeCompare(b));
  }, [events]);
  const dailyOption = useMemo(
    () => ({
      grid: { left: 38, right: 16, top: 16, bottom: 28 },
      xAxis: { type: 'category', data: daily.map((d) => d[0].slice(5)), ...axis },
      yAxis: { type: 'value', minInterval: 1, name: 'Events', ...axis },
      series: [
        {
          type: 'bar',
          data: daily.map((d) => d[1]),
          barMaxWidth: 13,
          itemStyle: { color: '#4b9eaa' },
        },
      ],
    }),
    [daily]
  );
  const largest = events.length ? events.reduce((a, b) => (a.magnitude > b.magnitude ? a : b)) : null;
  useEffect(() => {
    function key(e: KeyboardEvent) {
      if ((e.target as HTMLElement).matches('input,select,textarea') || e.ctrlKey || e.metaKey || e.altKey)
        return;
      if (e.key === 'f')
        document.querySelector<HTMLButtonElement>('[aria-label="Fit selected region"]')?.click();
      if (e.key === 'Escape') {
        setSelected(null);
        setTab('events');
      }
      if (e.key === 'a') setAnalysis(analysis === 'open' ? 'closed' : 'open');
      if (e.key === 'i') setPanel(panel === 'open' ? 'closed' : 'open');
    }
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, [analysis, panel, setAnalysis, setPanel]);
  useEffect(
    () => () => {
      if (timer.current) clearTimeout(timer.current);
    },
    []
  );
  function viewportChanged(b: Viewport) {
    if (timer.current) clearTimeout(timer.current);
    timer.current = setTimeout(() => setViewport(b), 250);
  }
  const select = useCallback(
    (event: Event) => {
      setSelected(event);
      setTab('details');
      setPanel('open');
      const url = new URL(window.location.href);
      url.searchParams.set('event', event.id);
      window.history.replaceState(window.history.state, '', url);
    },
    [setPanel]
  );
  const changeMode = useCallback(
    (value: EarthMode) => {
      setEarthMode(value);
      setSectionTarget(null);
      setLayerPreset((prior) => ({ serial: (prior?.serial ?? 0) + 1, settings: preset(value) }));
      if (value === 'forecast') {
        setTab('forecast');
        setPanel('open');
      }
      const url = new URL(window.location.href);
      url.searchParams.set('mode', value);
      window.history.replaceState(window.history.state, '', url);
    },
    [setPanel]
  );
  useEffect(() => {
    const value = new URLSearchParams(window.location.search).get('mode');
    const found = modes.find((m) => m.id === value);
    if (found) queueMicrotask(() => changeMode(found.id));
  }, [changeMode]);
  useEffect(() => {
    const id = new URLSearchParams(window.location.search).get('event');
    if (!id || !/^[A-Za-z0-9][A-Za-z0-9_-]{0,99}$/.test(id)) return;
    const controller = new AbortController();
    fetch('/api/earthquakes/' + encodeURIComponent(id), { signal: controller.signal })
      .then(async (r) => {
        if (!r.ok) throw Error('Linked earthquake is not in the acquired catalog.');
        return r.json() as Promise<Event>;
      })
      .then(select)
      .catch((e: Error) => {
        if (!controller.signal.aborted) setDeepLinkError(e.message);
      });
    return () => controller.abort();
  }, [select]);
  function resize(e: React.PointerEvent<HTMLDivElement>) {
    e.preventDefault();
    e.currentTarget.setPointerCapture(e.pointerId);
    const origin = e.clientX,
      initial = Number(width);
    const handle = e.currentTarget;
    const move = (p: PointerEvent) =>
      setWidth(String(Math.round(Math.min(600, Math.max(360, initial + origin - p.clientX)))));
    const stop = () => {
      handle.removeEventListener('pointermove', move);
      handle.removeEventListener('pointerup', stop);
    };
    handle.addEventListener('pointermove', move);
    handle.addEventListener('pointerup', stop, { once: true });
  }
  function download(format: 'csv' | 'geojson') {
    const fields = [
      'id',
      'time',
      'latitude',
      'longitude',
      'depth',
      'magnitude',
      'magnitude_type',
      'place',
      'source',
      'url',
    ] as const;
    const quote = (value: unknown) => {
      let text = String(value ?? '');
      if (typeof value === 'string' && /^[=+@-]/.test(text)) text = "'" + text;
      return '"' + text.replaceAll('"', '""') + '"';
    };
    const body =
      format === 'csv'
        ? [fields.join(','), ...displayedEvents.map((v) => fields.map((f) => quote(v[f])).join(','))].join(
            '\r\n'
          )
        : JSON.stringify(
            {
              type: 'FeatureCollection',
              metadata: {
                source: 'USGS ComCat via SeismoAI',
                exported_at: new Date().toISOString(),
                loaded_records: events.length,
                exported_records: displayedEvents.length,
                historical_cutoff: earthMode === 'history' ? historyCutoff : undefined,
                matching_catalog_records: query.data?.total,
                limit: 1500,
              },
              features: displayedEvents.map((v) => ({
                type: 'Feature',
                id: v.id,
                geometry: { type: 'Point', coordinates: [v.longitude, v.latitude] },
                properties: v,
              })),
            },
            null,
            2
          );
    const url = URL.createObjectURL(
      new Blob([body], { type: format === 'csv' ? 'text/csv' : 'application/geo+json' })
    );
    const a = document.createElement('a');
    a.href = url;
    a.download = 'seismoai-filtered-events.' + format;
    a.click();
    URL.revokeObjectURL(url);
    setExportMessage(displayedEvents.length + ' displayed observations exported.');
  }
  return (
    <div
      className="monitoring-workspace"
      style={{ '--inspector-width': width + 'px' } as React.CSSProperties}
      data-earth-mode={earthMode}
    >
      <div className="earth-mode-toolbar" role="tablist" aria-label="Earth exploration mode">
        {modes.map((m) => (
          <button
            key={m.id}
            role="tab"
            title={m.description}
            aria-selected={earthMode === m.id}
            onClick={() => changeMode(m.id)}
          >
            {m.title}
          </button>
        ))}
        <span>{modes.find((m) => m.id === earthMode)?.description}</span>
      </div>
      {deepLinkError && <p role="alert">{deepLinkError}</p>}
      <div className="workspace-filters">
        <div className="scope-title">
          <span className="status-dot connected" />
          <h1>
            {section === 'forecasting'
              ? 'Experimental forecast'
              : section === 'map'
                ? 'Earthquake explorer'
                : 'Seismic monitoring'}
          </h1>
        </div>
        <label>
          <span className="sr-only">Time period</span>
          <select
            aria-label="Time period"
            value={days}
            onChange={(e) => {
              setDays(e.target.value);
              setStart('');
              setEnd('');
            }}
          >
            <option value="1">Past 24 hours</option>
            <option value="7">Past 7 days</option>
            <option value="30">Past 30 days</option>
            <option value="365">Past year</option>
          </select>
        </label>
        <select aria-label="Minimum magnitude" value={minimum} onChange={(e) => setMinimum(e.target.value)}>
          {['2.5', '3', '4', '4.5', '5', '6'].map((m) => (
            <option key={m} value={m}>
              M {m}+
            </option>
          ))}
        </select>
        <button
          className={advanced ? 'active' : ''}
          onClick={() => setAdvanced(!advanced)}
          aria-expanded={advanced}
        >
          <Filter size={14} />
          Filters
        </button>
        <span className="filter-spacer" />
        <span className="query-count mono">
          {query.isFetching ? 'Updating…' : (query.data?.total ?? '—') + ' matches'}
        </span>
        <button
          aria-label={panel === 'open' ? 'Collapse information panel' : 'Open information panel'}
          title="Information panel (I)"
          onClick={() => setPanel(panel === 'open' ? 'closed' : 'open')}
        >
          {panel === 'open' ? <PanelRightClose size={17} /> : <PanelRightOpen size={17} />}
        </button>
      </div>
      {advanced && (
        <div className="advanced-filters">
          <label>
            From (UTC)
            <input
              aria-label="Start date"
              type="date"
              value={start}
              onChange={(e) => setStart(e.target.value)}
            />
          </label>
          <label>
            Through (UTC)
            <input
              aria-label="End date"
              type="date"
              min={start}
              value={end}
              onChange={(e) => setEnd(e.target.value)}
            />
          </label>
          <label>
            Reporting provider
            <select
              aria-label="Event provider"
              value={provider}
              onChange={(e) => setProvider(e.target.value)}
            >
              <option value="">All acquired providers</option>
              <option value="USGS">USGS ComCat</option>
            </select>
          </label>
          <label>
            Review status
            <select
              aria-label="Event review status"
              value={reviewStatus}
              onChange={(e) => setReviewStatus(e.target.value)}
            >
              <option value="">All statuses</option>
              <option value="reviewed">Reviewed</option>
              <option value="automatic">Automatic</option>
            </select>
          </label>
          <label>
            Maximum magnitude
            <input
              aria-label="Maximum magnitude"
              type="number"
              min={minimum}
              max="10"
              step="0.1"
              value={maxMagnitude}
              onChange={(e) => setMaxMagnitude(e.target.value)}
            />
          </label>
          <label>
            Minimum depth (km)
            <input
              aria-label="Minimum depth"
              type="number"
              min="0"
              max={maxDepth}
              value={minDepth}
              onChange={(e) => setMinDepth(e.target.value)}
            />
          </label>
          <label>
            Maximum depth
            <select aria-label="Maximum depth" value={maxDepth} onChange={(e) => setMaxDepth(e.target.value)}>
              <option value="1000">All known depths</option>
              <option value="70">70 km</option>
              <option value="300">300 km</option>
            </select>
          </label>
          <label className="check-label">
            <input type="checkbox" checked={inView} onChange={(e) => setInView(e.target.checked)} />
            Limit catalog to map extent
          </label>
          <button
            onClick={() => {
              setStart('');
              setEnd('');
              setMaxDepth('1000');
              setInView(false);
            }}
          >
            Reset filters
          </button>
          <small>Missing-depth events are excluded by the depth query.</small>
        </div>
      )}
      {forecastMode && (
        <div
          className="forecast-config"
          data-archive-state={forecast ? (archive ? 'supported' : 'unavailable') : 'loading'}
        >
          <label>
            Horizon
            <select
              aria-label="Forecast horizon"
              value={horizon}
              onChange={(e) => {
                setHorizon(e.target.value);
                setCell(null);
              }}
            >
              <option value="1">1 day</option>
              <option value="3">3 days · unavailable</option>
              <option value="7">7 days</option>
              <option value="14">14 days · unavailable</option>
              <option value="30">30 days</option>
              <option value="90">90 days · insufficient evidence</option>
            </select>
          </label>
          <label>
            Threshold
            <select
              aria-label="Forecast magnitude threshold"
              value={threshold}
              onChange={(e) => setThreshold(e.target.value)}
            >
              {['3', '4', '4.5', '5', '6', '7'].map((m) => (
                <option key={m} value={m}>
                  M {m}+
                </option>
              ))}
            </select>
          </label>
          <label>
            Model
            <select aria-label="Forecast model" value={model} onChange={(e) => setModel(e.target.value)}>
              <option value="validation_ensemble">Validation ensemble</option>
              <option value="stationary_poisson">Stationary Poisson</option>
              <option value="random_forest">Random Forest</option>
            </select>
          </label>
          <label>
            Resolution
            <select
              aria-label="Spatial resolution"
              value={resolution}
              onChange={(e) => setResolution(e.target.value)}
            >
              <option value="3">3° geographic grid</option>
              <option value="1">1° geographic grid</option>
            </select>
          </label>
          {!valid && archive && (
            <button type="button" onClick={restoreArchive}>
              Show archived forecast
            </button>
          )}
        </div>
      )}
      <div className={'map-and-inspector ' + (panel === 'closed' ? 'inspector-closed' : '')}>
        <div className="geographic-workspace">
          <Map
            onStreetSection={(section) => {
              setSectionPreset({ ...section, serial: Date.now() });
              changeMode('underground');
            }}
            events={displayedEvents}
            observationTime={earthMode === 'history' ? historyCutoff : undefined}
            layerPreset={layerPreset}
            pickingLocation={sectionTarget !== null}
            onLocationSelect={(point) => {
              if (sectionTarget) {
                setSectionPick({ ...point, target: sectionTarget });
                setSectionTarget(null);
              } else setReferenceLocation(point);
            }}
            analysisGeometry={earthMode === 'underground' ? sectionGeometry : undefined}
            externalFaultPanel
            selectedFaultId={faultId}
            onFaultSelect={(id) => {
              setFaultId(id);
              if (id !== undefined) {
                setTab('fault');
                setPanel('open');
              }
            }}
            geologyDefault={section === 'map' ? 'faults' : undefined}
            faultInventory={region === 'global' ? 'global' : 'philippines'}
            cells={cells}
            bounds={archiveView?.region === region ? archiveView.bounds : bounds}
            showForecast={forecastMode && valid}
            stations={stationQuery.data}
            selectedId={selectedAfterCutoff ? undefined : selected?.id}
            focusedEvent={selectedAfterCutoff ? undefined : selected || undefined}
            onSelect={select}
            onCellSelect={(c) => {
              setCell(c);
              setTab('forecast');
              setPanel('open');
            }}
            onViewport={viewportChanged}
          />
          {query.isError && (
            <div className="workspace-error" role="alert">
              {query.error.message}
              <button onClick={() => void query.refetch()}>Retry</button>
            </div>
          )}
          {forecastMode && !valid && (
            <div className="forecast-unavailable" role="status">
              No evaluated, archived forecast exists for this configuration and research extent. Global
              monitoring does not establish global forecast skill. No probabilities are extrapolated.
            </div>
          )}
          <div className="map-context">
            <span>USGS ComCat</span>
            <span>
              {displayedEvents.length} displayed / {query.data?.total ?? '—'} matching
            </span>
            <span>
              {region === 'global'
                ? 'Worldwide acquired records · unequal catalog coverage'
                : 'Research extent · not a territorial boundary'}
            </span>
          </div>
        </div>
        {panel === 'open' && (
          <>
            <div
              className="resize-handle"
              role="separator"
              aria-label="Resize information panel"
              aria-orientation="vertical"
              tabIndex={0}
              onPointerDown={resize}
              onKeyDown={(e) => {
                if (e.key === 'ArrowLeft') setWidth(String(Math.min(600, Number(width) + 10)));
                if (e.key === 'ArrowRight') setWidth(String(Math.max(360, Number(width) - 10)));
              }}
            />
            <aside className="inspector" aria-label="Information panel">
              <div className="inspector-tabs" role="tablist" aria-label="Map information">
                {[
                  ['events', 'Events'],
                  ['details', 'Details'],
                  ['fault', 'Fault'],
                  ['forecast', 'Forecast'],
                ].map(([id, name]) => (
                  <button key={id} role="tab" aria-selected={tab === id} onClick={() => setTab(id)}>
                    {name}
                  </button>
                ))}
                <button
                  className="mobile-inspector-close"
                  aria-label="Close information panel"
                  onClick={() => setPanel('closed')}
                >
                  <X size={17} />
                </button>
              </div>
              {selectedAfterCutoff && (
                <p className="earth-pick-notice" role="status">
                  The selected event is later than the replay cutoff and is not drawn. Its selection is
                  retained for later inspection.
                </p>
              )}
              {tab === 'events' && (
                <>
                  <div className="event-search">
                    <Search size={14} />
                    <input
                      aria-label="Search earthquake list"
                      value={search}
                      onChange={(e) => setSearch(e.target.value)}
                      placeholder="Search loaded events…"
                    />
                  </div>
                  <div className="list-toolbar">
                    <span>{displayedEvents.length} displayed observations</span>
                    <select
                      aria-label="Sort earthquakes"
                      value={sort}
                      onChange={(e) => setSort(e.target.value)}
                    >
                      <option value="time">Latest first</option>
                      <option value="magnitude">Largest first</option>
                      <option value="depth">Shallowest first</option>
                    </select>
                  </div>
                  <div className="event-list" aria-label="Earthquake events">
                    {query.isLoading ? (
                      <p className="empty">Loading actual catalog records…</p>
                    ) : displayedEvents.length ? (
                      displayedEvents.map((event) => (
                        <button
                          key={event.id}
                          className={'event-row ' + (selected?.id === event.id ? 'selected' : '')}
                          aria-pressed={selected?.id === event.id}
                          onClick={() => select(event)}
                          data-event-id={event.id}
                        >
                          <span
                            className={
                              'event-magnitude mono ' + (event.magnitude >= 6 ? 'magnitude-strong' : '')
                            }
                          >
                            {event.magnitude.toFixed(1)}
                          </span>
                          <span className="event-summary">
                            <strong>{event.place}</strong>
                            <small className="mono">{date(event.time)}</small>
                            <span>
                              {event.depth == null ? 'Unknown depth' : fmt(event.depth) + ' km deep'} ·{' '}
                              {event.magnitude_type || 'Unknown scale'}
                            </span>
                          </span>
                          <ArrowDown size={12} />
                        </button>
                      ))
                    ) : (
                      <p className="empty">
                        No loaded observations match these filters and replay cutoff. Acquisition thresholds
                        and monitoring coverage vary by region and period; absent records do not establish
                        that no earthquakes occurred.
                      </p>
                    )}
                  </div>
                  <div className="export-toolbar">
                    <button onClick={() => download('csv')} disabled={!displayedEvents.length}>
                      <Download size={13} />
                      CSV
                    </button>
                    <button onClick={() => download('geojson')} disabled={!displayedEvents.length}>
                      GeoJSON
                    </button>
                    <small>Loaded, filtered records · max 1,500</small>
                  </div>
                  {exportMessage && (
                    <p role="status" className="inspector-note">
                      {exportMessage}
                    </p>
                  )}
                </>
              )}
              {tab === 'fault' &&
                (faultId !== undefined ? (
                  <div className="inspector-scroll">
                    <FaultInformation
                      id={faultId}
                      onClose={() => {
                        setFaultId(undefined);
                        setTab('events');
                      }}
                    />
                  </div>
                ) : (
                  <p className="empty">Select a mapped fault on the map or open Fault Line Explorer.</p>
                ))}
              {tab === 'details' && (
                <div className="inspector-scroll">
                  {selected ? (
                    <>
                      <div className="selected-heading">
                        <div>
                          <span className="overline">OBSERVED EARTHQUAKE</span>
                          <h2>
                            M {selected.magnitude.toFixed(1)} <small>{selected.magnitude_type}</small>
                          </h2>
                        </div>
                        <button
                          aria-label="Clear selected earthquake"
                          onClick={() => {
                            setSelected(null);
                            setTab('events');
                            const url = new URL(window.location.href);
                            url.searchParams.delete('event');
                            window.history.replaceState(window.history.state, '', url);
                          }}
                        >
                          <X size={16} />
                        </button>
                      </div>
                      <h3 className="event-place">{selected.place}</h3>
                      {!events.some((e) => e.id === selected.id) && (
                        <p className="inspector-note">
                          Selected linked event lies outside the loaded filter subset. Its actual epicenter is
                          shown separately.
                        </p>
                      )}
                      <EventIntelligence key={selected.id} event={selected} />
                      <dl className="inspector-details">
                        <dt>Origin · {timezone}</dt>
                        <dd>{date(selected.time)}</dd>
                        <dt>Origin · UTC</dt>
                        <dd className="mono">{selected.time.replace('T', ' ').replace('Z', ' UTC')}</dd>
                        <dt>Coordinates</dt>
                        <dd className="mono">
                          {selected.latitude.toFixed(4)}°, {selected.longitude.toFixed(4)}°
                        </dd>
                        <dt>
                          <Term name="Depth" />
                        </dt>
                        <dd>{fmt(selected.depth)} km</dd>
                        <dt>Reporting source</dt>
                        <dd>{selected.source?.toUpperCase()} / USGS ComCat</dd>
                        <dt>Review status</dt>
                        <dd>{label(selected.status)}</dd>
                        <dt>Event identifier</dt>
                        <dd className="mono">{selected.id}</dd>
                        <dt>Catalog updated</dt>
                        <dd>{date(selected.updated)}</dd>
                      </dl>
                      <p className="inspector-note">
                        This M{selected.magnitude.toFixed(1)} earthquake began{' '}
                        {selected.depth == null
                          ? 'at an unreported depth'
                          : selected.depth.toFixed(1) + ' km below the surface'}
                        . <Term name="Magnitude" /> describes event size; <Term name="Intensity" /> describes
                        shaking at a particular place. No shaking or damage estimate follows from these values
                        alone.
                      </p>
                      <EventContext event={selected} reference={referenceLocation} />
                      <details open={experience === 'advanced'}>
                        <summary>Reported uncertainty & quality</summary>
                        <dl className="inspector-details">
                          {Object.entries(selected.quality || {}).map(([k, v]) => (
                            <div className="detail-pair" key={k}>
                              <dt>
                                {(
                                  {
                                    horizontalError: 'Horizontal uncertainty (km)',
                                    depthError: 'Depth uncertainty (km)',
                                    magError: 'Magnitude uncertainty',
                                    nst: 'Station count',
                                    gap: 'Azimuthal gap (°)',
                                    rms: 'RMS residual (s)',
                                    dmin: 'Nearest station (°)',
                                    sig: 'USGS significance',
                                    felt: 'Felt reports',
                                    tsunami: 'Tsunami flag · source',
                                  } as Record<string, string>
                                )[k] || label(k)}
                              </dt>
                              <dd>{v == null ? 'Not reported' : String(v)}</dd>
                            </div>
                          ))}
                        </dl>
                        {!Object.keys(selected.quality || {}).length && (
                          <p className="inspector-note">
                            No uncertainty fields reported in this source record.
                          </p>
                        )}
                      </details>
                      <a className="source-link" href={selected.url} target="_blank" rel="noreferrer">
                        Original USGS event record ↗
                      </a>
                      <p className="inspector-note">
                        Catalog observations can be revised. This record is not an official safety advisory.
                      </p>
                    </>
                  ) : (
                    <p className="empty">
                      Select an earthquake on the map or in the event list to inspect its source measurements.
                    </p>
                  )}
                </div>
              )}
              {tab === 'forecast' && (
                <div className="inspector-scroll">
                  <span className="overline">EXPERIMENTAL · OCCURRENCE</span>
                  <h2 className="compact-heading">{label(forecast?.model_id)}</h2>
                  {valid && cells.length ? (
                    <>
                      <p className="inspector-note">
                        Archived probability of at least one cataloged M{forecast?.magnitude_threshold}+ event
                        in each original {forecast?.cell_degrees}° cell, valid from{' '}
                        <time dateTime={forecast?.valid_from}>{archiveDate(forecast?.valid_from)}</time> to{' '}
                        <time dateTime={forecast?.expires_at}>{archiveDate(forecast?.expires_at)}</time>.
                        Select a cell to inspect it.
                      </p>
                      {chosenCell && (
                        <div className="cell-inspection">
                          <strong>Cell {chosenCell.id}</strong>
                          <div className="cell-probability mono">{pct(chosenCell.probability)}</div>
                          <dl className="inspector-details">
                            <dt>Expected count</dt>
                            <dd>{fmt(chosenCell.expected_count, 2)}</dd>
                            <dt>Historical Poisson probability</dt>
                            <dd>{pct(chosenCell.baseline_probability)}</dd>
                            <dt>Change from baseline</dt>
                            <dd>
                              {chosenCell.probability_change_percentage_points == null
                                ? 'Unavailable'
                                : chosenCell.probability_change_percentage_points.toFixed(1) +
                                  ' percentage points'}
                            </dd>
                            <dt>Center</dt>
                            <dd>
                              {chosenCell.latitude}°, {chosenCell.longitude}°
                            </dd>
                            <dt>95% interval</dt>
                            <dd>
                              {chosenCell.probability_interval95?.map((v) => pct(v)).join(' – ') ||
                                'Not estimated'}
                            </dd>
                          </dl>
                        </div>
                      )}
                      <ForecastExplanation forecast={forecast!} cell={chosenCell} />
                      <dl className="inspector-details">
                        <dt>Issued</dt>
                        <dd>{archiveDate(forecast?.issued_at)}</dd>
                        <dt>Valid from</dt>
                        <dd>{archiveDate(forecast?.valid_from)}</dd>
                        <dt>Expires</dt>
                        <dd>{archiveDate(forecast?.expires_at)}</dd>
                        <dt>Input cutoff</dt>
                        <dd>{archiveDate(forecast?.input_cutoff)}</dd>
                        <dt>Version</dt>
                        <dd className="mono">{forecast?.model_version}</dd>
                        <dt>Validation</dt>
                        <dd>
                          Retrospective only; legacy reporting-delay boundary limitation. See Forecast engine
                          audit.
                        </dd>
                        <dt>Holdout Brier</dt>
                        <dd>
                          {report?.test_results?.[forecast?.model_id || '']?.brier.toFixed(4) ||
                            'Unavailable'}
                        </dd>
                        <dt>Poisson Brier</dt>
                        <dd>{report?.test_results?.stationary_poisson?.brier.toFixed(4) || 'Unavailable'}</dd>
                      </dl>
                      <details className="forecast-cell-list">
                        <summary>Per-cell forecasts · {cells.length} cells</summary>
                        {cells.map((c) => (
                          <button
                            key={c.id}
                            className={chosenCell?.id === c.id ? 'selected' : ''}
                            onClick={() => setCell(c)}
                          >
                            <span className="mono">{c.id}</span>
                            <span>{pct(c.probability)}</span>
                            <small>λ {fmt(c.expected_count, 2)}</small>
                          </button>
                        ))}
                      </details>
                      <p className="inspector-note">{forecast?.uncertainty}</p>
                      <p className="inspector-note">
                        Cell probabilities cannot be added to obtain a regional probability. Catalog
                        completeness is unverified; these are not ground-shaking or damage probabilities.
                      </p>
                    </>
                  ) : (
                    <p className="empty">
                      No supportable forecast is available for the selected configuration. Existing trained
                      artifacts are preserved.
                      {archive ? ' Use Show archived forecast to restore its saved region and controls.' : ''}
                    </p>
                  )}
                  <div className="forecast-disclaimer">
                    SeismoAI is an experimental earthquake forecasting and seismic research platform. Its
                    outputs are probabilistic research estimates and are not guaranteed predictions, certified
                    early warnings, or official disaster advisories. Always follow guidance from official
                    authorities.
                  </div>
                </div>
              )}
            </aside>
          </>
        )}
      </div>
      <EarthTimeline events={events} active={earthMode === 'history'} onCutoff={setHistoryCutoff} />
      {sectionTarget && (
        <p role="status" className="earth-pick-notice">
          Select the section {sectionTarget} on the globe.{' '}
          <button onClick={() => setSectionTarget(null)}>Cancel selection</button>
        </p>
      )}
      <EarthSection
        preset={sectionPreset}
        active={earthMode === 'underground'}
        picked={sectionPick}
        onPick={setSectionTarget}
        onGeometry={setSectionGeometry}
        onSelect={select}
      />
      <section
        className={'bottom-analysis ' + (analysis === 'closed' ? 'collapsed' : '')}
        aria-label="Activity analysis"
      >
        <button
          className="analysis-toggle"
          onClick={() => setAnalysis(analysis === 'open' ? 'closed' : 'open')}
          aria-expanded={analysis === 'open'}
        >
          <span>
            {analysis === 'open' ? <ChevronDown size={14} /> : <ChevronUp size={14} />}Activity timeline
          </span>
          <small>UTC daily bins · loaded observations</small>
          <span className="mono">{events.length} events</span>
        </button>
        {analysis === 'open' && (
          <div className="analysis-content">
            <Chart height={135} label="Daily observed earthquake counts" option={dailyOption} />
            <dl className="timeline-statistics">
              <dt>Largest in loaded set</dt>
              <dd className="mono">{largest ? 'M ' + largest.magnitude.toFixed(1) : '—'}</dd>
              <dt>Catalog records</dt>
              <dd className="mono">{data?.records.toLocaleString() || '—'}</dd>
              <dt>Acquisition floors</dt>
              <dd className="mono">
                {region === 'global' ? 'History M4.5+ / recent M2.5+' : 'Regional M4+'}
              </dd>
            </dl>
          </div>
        )}
      </section>
    </div>
  );
}
