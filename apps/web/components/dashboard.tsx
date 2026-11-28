'use client';
import { useEffect, useMemo, useState, useSyncExternalStore } from 'react';
import Link from 'next/link';
import { useRouter } from 'next/navigation';
import dynamic from 'next/dynamic';
import { useQuery, useQueryClient } from '@tanstack/react-query';
import {
  Activity,
  Crosshair,
  BookOpen,
  Boxes,
  ChartColumn,
  Database,
  Earth,
  FlaskConical,
  Layers,
  Map as MapIcon,
  Menu,
  Network,
  Radio,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  Terminal,
  TriangleAlert,
  Workflow,
  X,
  Zap,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react';
import { Button } from './ui/button';
import { usePreference, useTheme, useDensity } from './preferences';
import { Chart, axis } from './chart';
import { OverviewWorkspace } from './overview-workspace';
import { GeologyWorkspace } from './geology-workspace';
import { KnowledgeWorkspace } from './knowledge';
import { MonitoringWorkspace } from './monitoring-workspace';
import { CommandPalette } from './command-palette';
import { ResearchLab, HistoricalWorkspace, DataManagement } from './research-workspaces';
import {
  LocationWorkspace,
  UpgradeWorkspace,
  ReplayWorkspace,
  JournalWorkspace,
} from './intelligence-workspaces';
import type { DataStatus, Event, EventPage, Forecast, Metric, Report, System } from './types';
import type { FeatureCollection } from 'geojson';
const EarthquakeMap = dynamic(() => import('./earthquake-map').then((m) => m.EarthquakeMap), {
  ssr: false,
  loading: () => <div className="map-loading">Loading geographic view…</div>,
});
const CountryWorkspace = dynamic(() => import('./global-workspaces').then((m) => m.CountryWorkspace));
const CatalogQualityWorkspace = dynamic(() =>
  import('./global-workspaces').then((m) => m.CatalogQualityWorkspace)
);
const UndergroundWorkspace = dynamic(() => import('./global-workspaces').then((m) => m.UndergroundWorkspace));
const AssistantWorkspace = dynamic(() => import('./global-workspaces').then((m) => m.AssistantWorkspace));
const CompetitionWorkspace = dynamic(() => import('./global-workspaces').then((m) => m.CompetitionWorkspace));
const AftershockWorkspace = dynamic(() => import('./global-workspaces').then((m) => m.AftershockWorkspace));
const disclaimer =
  'SeismoAI is an experimental earthquake forecasting and seismic research platform. Its outputs are probabilistic research estimates and are not guaranteed predictions, certified early warnings, or official disaster advisories. Always follow guidance from official authorities.';
const nav = [
  {
    group: 'HOME',
    items: [
      ['overview', 'Global overview', Activity],
      ['countries', 'Country intelligence', Earth],
    ],
  },
  {
    group: 'EARTH EXPLORER',
    items: [
      ['map', 'Earthquake explorer', MapIcon],
      ['faults', 'Global fault explorer', Network],
      ['tectonics', 'Tectonic plates', Earth],
      ['underground', 'Underground explorer', Layers],
      ['stations', 'Seismic stations', Radio],
    ],
  },
  {
    group: 'FORECAST',
    items: [
      ['forecasting', 'Forecasting', Layers],
      ['aftershocks', 'Aftershock analysis', Workflow],
      ['performance', 'Prospective performance', ShieldCheck],
      ['journal', 'Forecast journal', BookOpen],
    ],
  },
  {
    group: 'LABORATORY',
    items: [
      ['historical', 'Historical analysis', ChartColumn],
      ['replay', 'Historical replay', ChartColumn],
      ['anomalies', 'Seismic anomalies', Zap],
    ],
  },
  {
    group: 'RESEARCH',
    items: [
      ['research', 'AI research lab', FlaskConical],
      ['competition', 'Forecast competition', ShieldCheck],
      ['quality', 'Catalog quality', Database],
      ['comparison', 'Model evaluation', Boxes],
      ['backtesting', 'Backtesting', ShieldCheck],
      ['upgrade', 'Forecast engine audit', FlaskConical],
      ['methodology', 'Scientific methodology', BookOpen],
    ],
  },
  { group: 'MY LOCATIONS', items: [['location', 'Saved locations & intelligence', Crosshair]] },
  {
    group: 'LEARN',
    items: [
      ['learn', 'Earthquake Knowledge Center', BookOpen],
      ['assistant', 'Research assistant', Search],
      ['glossary', 'Scientific glossary', BookOpen],
    ],
  },
  {
    group: 'SETTINGS',
    items: [
      ['settings', 'Settings', Settings],
      ['data', 'Data sources', Database],
      ['system', 'System status', Terminal],
    ],
  },
] as const;
const names = Object.fromEntries(nav.flatMap((g) => g.items.map(([id, title]) => [id, title])));
const regionBounds: Record<string, number[]> = {
  philippines: [116, 4, 128, 22],
  global: [-180, -90, 180, 90],
  mindanao: [121, 4, 128, 10],
  davao: [124, 5, 128, 9],
};
const number = (v: number | undefined, digits = 0) =>
  v === undefined ? '—' : new Intl.NumberFormat('en', { maximumFractionDigits: digits }).format(v);
const percent = (v: number | undefined) => (v === undefined ? '—' : `${(v * 100).toFixed(1)}%`);
const label = (v: string | undefined) =>
  v ? v.replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase()) : 'Unavailable';
async function get<T>(path: string): Promise<T> {
  const r = await fetch(`/api/${path}`);
  if (!r.ok) {
    const body = await r.json().catch(() => null);
    throw Error(body?.error?.message || `API ${r.status}`);
  }
  return r.json();
}
function Empty({ children }: { children: React.ReactNode }) {
  return (
    <div className="empty">
      <TriangleAlert size={22} />
      <p>{children}</p>
    </div>
  );
}
function Badge({ children, tone = 'teal' }: { children: React.ReactNode; tone?: string }) {
  return <span className={`badge ${tone}`}>{children}</span>;
}
function Panel({
  title,
  kicker,
  children,
  action,
  className = '',
}: {
  title: string;
  kicker?: string;
  children: React.ReactNode;
  action?: React.ReactNode;
  className?: string;
}) {
  return (
    <section className={`panel ${className}`}>
      <div className="panel-header">
        <div>
          {kicker && <div className="eyebrow">{kicker}</div>}
          <h2>{title}</h2>
        </div>
        {action}
      </div>
      {children}
    </section>
  );
}
function ModelTable({ report }: { report?: Report }) {
  const results = report?.test_results;
  return results ? (
    <div className="table-scroll">
      <table>
        <thead>
          <tr>
            <th>Model</th>
            <th>Brier ↓</th>
            <th>Skill vs Poisson</th>
            <th>Log loss ↓</th>
            <th>Average precision ↑</th>
            <th>n / positive</th>
          </tr>
        </thead>
        <tbody>
          {Object.entries(results).map(([name, m]) => (
            <tr key={name}>
              <td>
                <span className="model-name">{label(name)}</span>
                {report.selected_model === name && <Badge>Selected</Badge>}
              </td>
              <td className="mono">{m.brier.toFixed(4)}</td>
              <td className={`mono ${Number(m.brier_skill) > 0 ? 'text-teal' : 'muted'}`}>
                {percent(m.brier_skill)}
              </td>
              <td className="mono">{m.log_loss.toFixed(4)}</td>
              <td className="mono">{m.pr_auc?.toFixed(4) ?? '—'}</td>
              <td>
                {number(m.n)} / {number(m.positives)}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  ) : (
    <Empty>No completed training results. Run make bootstrap to train on real data.</Empty>
  );
}
export function Dashboard({ section }: { section: string }) {
  return <Workspace section={section} />;
}
const subscribeClientReady = () => () => {};
const clientReadySnapshot = () => true;
const serverReadySnapshot = () => false;
function WorkspaceClock({ timezone }: { timezone: string }) {
  const [clock, setClock] = useState('');
  useEffect(() => {
    const tick = () =>
      setClock(
        new Intl.DateTimeFormat('en-GB', {
          timeZone: timezone,
          hour: '2-digit',
          minute: '2-digit',
          second: '2-digit',
          hour12: false,
        }).format(new Date())
      );
    tick();
    const timer = setInterval(tick, 1000);
    return () => clearInterval(timer);
  }, [timezone]);
  return (
    <time className="toolbar-clock mono">
      {clock || '--:--:--'} <small>{timezone === 'UTC' ? 'UTC' : 'PHT'}</small>
    </time>
  );
}
function Workspace({ section }: { section: string }) {
  const clientReady = useSyncExternalStore(subscribeClientReady, clientReadySnapshot, serverReadySnapshot);
  const router = useRouter();
  const client = useQueryClient();
  const [region, setRegion] = usePreference('seismoai-region-global-v1', 'global', [
      'philippines',
      'mindanao',
      'davao',
      'global',
    ]),
    [days] = useState('30'),
    [minimum] = useState('4'),
    [depth] = useState('800'),
    [search] = useState(''),
    [menu, setMenu] = useState(false),
    [timezone, setTimezone] = usePreference('seismoai-timezone', 'Asia/Manila', ['Asia/Manila', 'UTC']),
    [theme, setTheme] = useTheme(),
    [density, setDensity] = useDensity(),
    [experience, setExperience] = usePreference('seismoai-experience', 'simple', ['simple', 'advanced']),
    [token, setToken] = useState(''),
    [jobMessage, setJobMessage] = useState(''),
    [collapsed, setCollapsed] = usePreference('seismoai-sidebar', 'open', ['open', 'closed']);
  const bounds = regionBounds[region];
  const eventsQuery = useQuery({
    enabled: ['stations'].includes(section),
    queryKey: ['events', region, days, minimum, depth],
    queryFn: () =>
      get<EventPage>(
        `earthquakes?limit=3000&start=${encodeURIComponent(new Date(Date.now() - Number(days) * 86400000).toISOString())}&min_magnitude=${minimum}&max_depth=${depth}&west=${bounds[0]}&south=${bounds[1]}&east=${bounds[2]}&north=${bounds[3]}`
      ),
  });
  const statQuery = useQuery({
    enabled: region !== 'global',
    queryKey: ['statistics', region],
    queryFn: () =>
      get<{ counts: Record<string, number>; largest_30d: Event | null }>(`regions/${region}/statistics`),
  });
  const dataQuery = useQuery({
    queryKey: ['data'],
    queryFn: () => get<DataStatus>('data/status'),
    refetchInterval: 60000,
  });
  const reportQuery = useQuery({ queryKey: ['report'], queryFn: () => get<Report>('models/comparison') });
  const forecastQuery = useQuery({
    queryKey: ['forecast'],
    queryFn: () => get<Forecast>('forecasts/latest'),
  });
  const systemQuery = useQuery({
    queryKey: ['system'],
    queryFn: () => get<System>('system/status'),
    enabled: section === 'system' || section === 'research',
    refetchInterval: 15000,
  });
  const sourceQuery = useQuery({
    queryKey: ['sources'],
    queryFn: () =>
      get<{
        items: { id: string; name: string; url: string; status: string; license?: string; reason?: string }[];
      }>('data/sources'),
    enabled: section === 'data',
  });
  const clusterQuery = useQuery({
    queryKey: ['clusters'],
    queryFn: () =>
      get<{
        items: { id: number; count: number; latitude: number; longitude: number; max_magnitude: number }[];
        method: string;
        limitations: string;
      }>('clusters'),
    enabled: section === 'anomalies',
  });
  const anomalyQuery = useQuery({
    queryKey: ['anomalies'],
    queryFn: () =>
      get<{
        items: { cell_id: string; score: number; unusual: boolean; count_7d: number }[];
        method: string;
        limitations: string;
      }>('anomalies'),
    enabled: section === 'anomalies',
  });
  const stationQuery = useQuery({
    queryKey: ['stations'],
    queryFn: () => get<FeatureCollection & { reason?: string }>('stations'),
    enabled: section === 'stations',
  });
  const experimentQuery = useQuery({
    queryKey: ['experiments'],
    queryFn: () =>
      get<{
        items: { version: string; created_at: string; selected_model: string; total_seconds: number }[];
        walk_forward?: {
          origin: string;
          end: string;
          training_samples: number;
          poisson: Metric;
          logistic_regression_uncalibrated: Metric;
        }[];
      }>('experiments'),
    enabled: ['research', 'backtesting'].includes(section),
  });
  const jobQuery = useQuery({
    queryKey: ['jobs'],
    queryFn: () =>
      get<{ jobs: { id: string; action: string; status: string; error?: string }[] }>('training/status'),
    enabled: ['research', 'data', 'backtesting'].includes(section),
    refetchInterval: 5000,
  });
  const archiveQuery = useQuery({
    queryKey: ['archive'],
    queryFn: () => get<{ items: Forecast[] }>('forecasts/history'),
    enabled: ['backtesting', 'forecasting'].includes(section),
  });
  const prospectiveQuery = useQuery({
    queryKey: ['prospective'],
    queryFn: () => get<{ status: string; reason: string; items: unknown[] }>('prospective'),
    enabled: section === 'backtesting',
  });
  const events = useMemo(
    () => eventsQuery.data?.items.filter((e) => e.place.toLowerCase().includes(search.toLowerCase())) || [],
    [eventsQuery.data, search]
  );
  const report = reportQuery.data,
    forecast = forecastQuery.data,
    data = dataQuery.data;
  const syncFresh = data?.synchronization_fresh === true;
  const date = (s?: string) =>
    s
      ? new Intl.DateTimeFormat('en-PH', {
          timeZone: timezone,
          month: 'short',
          day: '2-digit',
          year: 'numeric',
          hour: '2-digit',
          minute: '2-digit',
          hour12: false,
        }).format(new Date(/(?:Z|[+-]\d{2}:\d{2})$/i.test(s) ? s : s.replace(' ', 'T') + 'Z'))
      : 'Unavailable';
  const selectedMetric = report?.test_results?.[report.selected_model || ''];
  const refresh = () => {
    void client.invalidateQueries({ queryKey: ['workspace-events'] });
    void client.invalidateQueries({ queryKey: ['report'] });
    void client.invalidateQueries({ queryKey: ['historical-filtered'] });
    void eventsQuery.refetch();
    void dataQuery.refetch();
    void statQuery.refetch();
    void forecastQuery.refetch();
  };
  useEffect(() => {
    const key = (e: KeyboardEvent) => {
      if (e.key === '/' && !(e.target as HTMLElement).matches('input,select,textarea')) {
        e.preventDefault();
        document.querySelector<HTMLInputElement>('[aria-label="Geographic search"]')?.focus();
      }
    };
    window.addEventListener('keydown', key);
    return () => window.removeEventListener('keydown', key);
  }, []);

  async function launch(action: string) {
    setJobMessage('Submitting…');
    try {
      const r = await fetch(`/api/admin/${action}`, {
        method: 'POST',
        headers: { Authorization: `Bearer ${token}` },
      });
      const body = await r.json();
      if (!r.ok) throw Error(body.error?.message || `HTTP ${r.status}`);
      setJobMessage(`Job ${body.id.slice(0, 8)} queued. Progress appears below.`);
      void jobQuery.refetch();
    } catch (e) {
      setJobMessage(e instanceof Error ? e.message : 'Operation failed');
    }
  }
  const adminControls = (action: string, title: string) => (
    <div className="admin-controls">
      <label>
        Admin token
        <input
          type="password"
          value={token}
          onChange={(e) => setToken(e.target.value)}
          placeholder="Session only · at least 24 characters"
          autoComplete="off"
        />
      </label>
      <Button disabled={token.length < 24} onClick={() => void launch(action)}>
        {title}
      </Button>
      <p className="muted" role="status">
        {jobMessage || 'Administrative jobs are disabled until a token is configured on the server.'}
      </p>
      {jobQuery.data?.jobs.map((j) => (
        <div className="job-row" key={j.id}>
          <span>
            {label(j.action)} · {j.id.slice(0, 8)}
          </span>
          <Badge tone={j.status === 'failed' ? 'amber' : 'teal'}>{j.status}</Badge>
          {j.error && <p>{j.error}</p>}
        </div>
      ))}
    </div>
  );
  const map = (
    <EarthquakeMap
      events={events}
      cells={forecast?.cells || []}
      bounds={bounds}
      showForecast={section === 'forecasting'}
      stations={stationQuery.data}
    />
  );
  const isMap = ['map', 'forecasting', 'faults', 'tectonics'].includes(section);
  return (
    <div className={`app-shell ${collapsed === 'closed' ? 'nav-collapsed' : ''}`}>
      {menu && <button className="nav-scrim" aria-label="Close navigation" onClick={() => setMenu(false)} />}
      <aside className={`sidebar ${menu ? 'open' : ''}`}>
        <Link href="/" className="brand" aria-label="SeismoAI overview">
          <Activity size={24} />
          <span>
            Seismo<strong>AI</strong>
            <small>SEISMIC OBSERVATORY</small>
          </span>
        </Link>
        <button className="mobile-close" aria-label="Close menu" onClick={() => setMenu(false)}>
          <X size={18} />
        </button>
        <div className="observatory-label">
          <span className="status-dot connected" />
          <span>Global / regional research</span>
        </div>
        <nav aria-label="Main navigation">
          {nav.map((group) => {
            const [primary, ...tools] = group.items;
            const pinned = tools.filter(([id]) => id === 'data');
            const folded = tools.filter(([id]) => id !== 'data');
            const item = ([id, title, Icon]: (typeof nav)[number]['items'][number]) => (
              <Link
                title={title}
                aria-label={title}
                aria-current={section === id ? 'page' : undefined}
                onClick={() => setMenu(false)}
                className={`nav-item ${section === id ? 'active' : ''}`}
                key={id}
                href={id === 'overview' ? '/' : `/${id}`}
              >
                <Icon size={17} />
                <span>{title}</span>
              </Link>
            );
            return (
              <div className="nav-group" key={group.group}>
                <div className="nav-heading">{group.group}</div>
                {item(primary)}
                {pinned.map(item)}
                {folded.length > 0 && (
                  <details className="nav-secondary" open={folded.some(([id]) => section === id)}>
                    <summary>{group.group.toLowerCase()} tools</summary>
                    {folded.map(item)}
                  </details>
                )}
              </div>
            );
          })}
        </nav>
        <div className="sidebar-footer">
          <Link href="/methodology">
            <span className="status-dot" />
            <span>Experimental research</span>
          </Link>
          <button
            aria-label={collapsed === 'open' ? 'Collapse navigation' : 'Expand navigation'}
            title="Toggle navigation"
            onClick={() => setCollapsed(collapsed === 'open' ? 'closed' : 'open')}
          >
            {collapsed === 'open' ? <PanelLeftClose size={17} /> : <PanelLeftOpen size={17} />}
          </button>
        </div>
      </aside>
      <main className={`main ${isMap ? 'map-main' : ''}`}>
        <header className="topbar">
          <CommandPalette
            commands={nav.flatMap((group) =>
              group.items.map(([id, label]) => ({ id, label, group: group.group }))
            )}
          />
          <button className="mobile-menu" aria-label="Open menu" onClick={() => setMenu(true)}>
            <Menu size={20} />
          </button>
          <div className="breadcrumb">
            <span>Workspace</span>
            <span>/</span>
            <strong>{names[section]}</strong>
          </div>
          <label className="toolbar-region">
            <Earth size={14} />
            <select
              aria-label="Region"
              disabled={
                !clientReady ||
                ![
                  'overview',
                  'map',
                  'forecasting',
                  'historical',
                  'aftershocks',
                  'stations',
                  'faults',
                ].includes(section)
              }
              value={region}
              onChange={(e) => setRegion(e.target.value)}
            >
              <option value="philippines">Philippines & offshore</option>
              <option value="mindanao">Mindanao</option>
              <option value="davao">Davao Region</option>
              <option value="global">Worldwide</option>
            </select>
          </label>
          <button
            className="toolbar-search"
            aria-label="Find geographic place"
            onClick={() => {
              if (isMap)
                document.querySelector<HTMLInputElement>('[aria-label="Geographic search"]')?.focus();
              else router.push('/map');
            }}
          >
            <Search size={14} />
            <span>Find place</span>
            <kbd>/</kbd>
          </button>
          <button
            className="command-trigger"
            aria-label="Open command palette"
            title="Find a workspace (Ctrl/Cmd K)"
            onClick={() => window.dispatchEvent(new Event('seismoai:commands'))}
          >
            ⌘ K
          </button>
          <div className="topbar-right">
            <span
              className="sync-state"
              title={
                data?.last_job?.finished_at
                  ? `Last catalog sync: ${date(data.last_job.finished_at)}`
                  : 'No completed synchronization'
              }
            >
              <span className={`status-dot ${syncFresh ? 'connected' : ''}`} />
              {data?.last_job?.status === 'completed'
                ? syncFresh
                  ? 'Catalog current'
                  : 'Catalog stale'
                : data?.last_job?.status || 'Awaiting catalog'}
            </span>
            <WorkspaceClock timezone={timezone} />
            <button aria-label="Refresh data" title="Refresh data" onClick={refresh}>
              <RefreshCw size={15} />
            </button>
            <select
              aria-label="Experience mode"
              className="experience-switch"
              value={experience}
              onChange={(e) => setExperience(e.target.value)}
            >
              <option value="simple">Simple mode</option>
              <option value="advanced">Advanced mode</option>
            </select>
            <select
              className="theme-switch"
              aria-label="Application theme"
              title="Application theme"
              value={theme}
              onChange={(e) => setTheme(e.target.value)}
            >
              <option value="system">System theme</option>
              <option value="dark">Dark theme</option>
              <option value="light">Light theme</option>
            </select>
          </div>
        </header>
        {isMap ? (
          ['faults', 'tectonics'].includes(section) ? (
            <GeologyWorkspace tectonics={section === 'tectonics'} />
          ) : (
            <MonitoringWorkspace
              section={section}
              region={region}
              bounds={bounds}
              forecast={forecast}
              report={report}
              data={data}
              timezone={timezone}
              forecastRegions={regionBounds}
              onForecastRegion={setRegion}
            />
          )
        ) : (
          <div className="content">
            <div className={'page-heading ' + (section === 'overview' ? 'sr-only' : '')}>
              <div>
                <span className="overline">
                  {['research', 'comparison', 'backtesting'].includes(section)
                    ? 'RESEARCH WORKSPACE'
                    : 'GLOBAL EARTH OBSERVATORY'}
                </span>
                <h1>{names[section]}</h1>
              </div>
              <div className="heading-actions">
                <span className="muted">USGS catalog / reproducible research</span>
                <Button variant="outline" onClick={refresh}>
                  <RefreshCw size={14} />
                  Refresh
                </Button>
              </div>
            </div>
            {(eventsQuery.isError || dataQuery.isError) && (
              <div className="error-banner" role="alert">
                {eventsQuery.error?.message || dataQuery.error?.message}. Start the API and initialize the
                catalog with make bootstrap.
              </div>
            )}
            {section === 'overview' && (
              <OverviewWorkspace
                bounds={bounds}
                forecast={forecast}
                report={report}
                data={data}
                timezone={timezone}
              />
            )}
            {['learn', 'glossary'].includes(section) && (
              <KnowledgeWorkspace glossaryOnly={section === 'glossary'} />
            )}
            {section === 'countries' && <CountryWorkspace />}
            {section === 'quality' && <CatalogQualityWorkspace />}
            {section === 'underground' && <UndergroundWorkspace />}
            {section === 'historical' && <HistoricalWorkspace region={region} bounds={bounds} />}
            {section === 'location' && <LocationWorkspace />}
            {section === 'upgrade' && <UpgradeWorkspace />}
            {section === 'replay' && <ReplayWorkspace />}
            {['journal', 'performance'].includes(section) && (
              <JournalWorkspace performance={section === 'performance'} />
            )}
            {section === 'aftershocks' && <AftershockWorkspace />}
            {section === 'assistant' && <AssistantWorkspace />}
            {section === 'competition' && <CompetitionWorkspace />}
            {section === 'anomalies' && (
              <>
                <div className="scientific-definition">
                  Anomalies are statistical observations. They are not evidence that an earthquake is
                  imminent.
                </div>
                <Panel title="Spatial concentrations" action={<Badge tone="neutral">30-day catalog</Badge>}>
                  <p className="panel-prose">{clusterQuery.data?.method}</p>
                  {clusterQuery.data?.items.length ? (
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>Cluster</th>
                            <th>Events</th>
                            <th>Center</th>
                            <th>Maximum M</th>
                          </tr>
                        </thead>
                        <tbody>
                          {clusterQuery.data.items.map((c) => (
                            <tr key={c.id}>
                              <td>{c.id}</td>
                              <td>{c.count}</td>
                              <td>
                                {c.latitude.toFixed(2)}°N, {c.longitude.toFixed(2)}°E
                              </td>
                              <td>{c.max_magnitude}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <Empty>No DBSCAN concentration meets the configured criteria.</Empty>
                  )}
                  <p className="panel-prose">{clusterQuery.data?.limitations}</p>
                </Panel>
                <Panel title="Unusual cell activity">
                  <p className="panel-prose">{anomalyQuery.data?.method}</p>
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Cell</th>
                          <th>Anomaly score</th>
                          <th>Prior 7-day count</th>
                          <th>Reference classification</th>
                        </tr>
                      </thead>
                      <tbody>
                        {anomalyQuery.data?.items.map((c) => (
                          <tr key={c.cell_id}>
                            <td className="mono">{c.cell_id}</td>
                            <td className="mono">{c.score.toFixed(3)}</td>
                            <td>{c.count_7d}</td>
                            <td>{c.unusual ? 'Unusual pattern' : 'Within reference'}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="panel-prose">{anomalyQuery.data?.limitations}</p>
                </Panel>
              </>
            )}
            {section === 'stations' && (
              <>
                <Panel
                  title="Official seismic station metadata"
                  action={<Badge tone="neutral">EarthScope FDSN</Badge>}
                >
                  {map}
                </Panel>
                <Panel title="Station inventory">
                  {stationQuery.data?.features.length ? (
                    <div className="table-scroll">
                      <table>
                        <thead>
                          <tr>
                            <th>Network</th>
                            <th>Station</th>
                            <th>Name</th>
                            <th>Coordinates</th>
                          </tr>
                        </thead>
                        <tbody>
                          {stationQuery.data.features.map((f, i) => (
                            <tr key={i}>
                              <td>{String(f.properties?.network || '')}</td>
                              <td>{String(f.properties?.station || '')}</td>
                              <td>{String(f.properties?.name || '')}</td>
                              <td>
                                {f.geometry.type === 'Point'
                                  ? f.geometry.coordinates
                                      .slice(0, 2)
                                      .map((v) => v.toFixed(3))
                                      .join(', ')
                                  : ''}
                              </td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                    </div>
                  ) : (
                    <Empty>
                      {stationQuery.data?.reason ||
                        'No station metadata has been downloaded. Run make stations.'}
                    </Empty>
                  )}
                  <p className="panel-prose">
                    Station availability does not imply waveform access. Arrival picking detects signals after
                    rupture begins and is separate from future-event forecasting.
                  </p>
                </Panel>
              </>
            )}
            {section === 'research' && (
              <ResearchLab
                report={report}
                experiments={experimentQuery.data?.items}
                adminControls={adminControls('training/start', 'Train & evaluate candidates')}
                date={date}
              />
            )}
            {section === 'comparison' && (
              <>
                <Panel
                  title="Final chronological holdout"
                  action={<Badge tone="neutral">Lower Brier & log loss are better</Badge>}
                >
                  <ModelTable report={report} />
                </Panel>
                <div className="two-columns">
                  <Panel title="Probability reliability">
                    <Chart
                      label="Reliability diagram on final test set"
                      height={320}
                      option={{
                        legend: { show: false },
                        xAxis: { type: 'value', min: 0, max: 1, name: 'Forecast probability', ...axis },
                        yAxis: { type: 'value', min: 0, max: 1, name: 'Observed fraction', ...axis },
                        series: [
                          {
                            name: 'Perfect calibration',
                            type: 'line',
                            data: [
                              [0, 0],
                              [1, 1],
                            ],
                            showSymbol: false,
                            lineStyle: { type: 'dashed', color: '#657c90' },
                          },
                          ...Object.entries(report?.test_results || {})
                            .filter(([n]) =>
                              [
                                'stationary_poisson',
                                'logistic_regression',
                                'gru',
                                'validation_ensemble',
                              ].includes(n)
                            )
                            .map(([n, m]) => ({
                              name: label(n),
                              type: 'line',
                              data: m.reliability.map((d) => [d.forecast, d.observed]),
                              symbolSize: 5,
                            })),
                        ],
                      }}
                    />
                  </Panel>
                  <Panel title="How to read these results">
                    <p className="panel-prose">
                      Brier score measures squared probability error. Skill is relative to the stationary
                      Poisson baseline; negative values mean worse performance. Average precision should be
                      assessed against prevalence.
                    </p>
                    <p className="panel-prose">
                      The final test period is excluded from training, calibration, and model selection.
                      Single-region results and multiple exploratory comparisons do not establish general
                      forecasting skill.
                    </p>
                    <dl className="details">
                      <dt>Selected</dt>
                      <dd>{label(report?.selected_model)}</dd>
                      <dt>Test samples</dt>
                      <dd>{number(selectedMetric?.n)}</dd>
                      <dt>Positive cell-windows</dt>
                      <dd>{number(selectedMetric?.positives)}</dd>
                    </dl>
                  </Panel>
                </div>
                <Panel title="Uncertainty in Brier improvement">
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Candidate</th>
                          <th>Mean improvement</th>
                          <th>95% moving-block interval</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(report?.test_results || {}).map(([n, m]) => (
                          <tr key={n}>
                            <td>{label(n)}</td>
                            <td>{m.paired_baseline_comparison?.mean_brier_improvement.toFixed(5)}</td>
                            <td>
                              {m.paired_baseline_comparison?.ci95
                                .map((v) => v?.toFixed(5) ?? 'Insufficient data')
                                .join(' to ')}
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Panel>
              </>
            )}
            {section === 'backtesting' && (
              <>
                <Panel title="Chronological experiment design">
                  <div className="split-timeline">
                    {Object.entries(report?.splits || {}).map(([name, s]) => (
                      <div key={name}>
                        <span>{label(name)}</span>
                        <strong>
                          {s.start.slice(0, 10)} — {s.last_issue.slice(0, 10)}
                        </strong>
                        <small>
                          {number(s.samples)} samples · {s.windows} issue windows
                        </small>
                      </div>
                    ))}
                  </div>
                  <p className="panel-prose">
                    Targets use [issuance, expiry). Input features stop one day before issuance. Overlapping
                    labels are purged at every split boundary. Scaling is fitted only on training data;
                    calibration uses a separate validation segment.
                  </p>
                </Panel>
                <Panel title="Expanding-origin checks">
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Origin</th>
                          <th>Train samples</th>
                          <th>Poisson Brier</th>
                          <th>Logistic Brier</th>
                          <th>Logistic skill</th>
                        </tr>
                      </thead>
                      <tbody>
                        {experimentQuery.data?.walk_forward?.map((w) => (
                          <tr key={w.origin}>
                            <td>{w.origin.slice(0, 10)}</td>
                            <td>{number(w.training_samples)}</td>
                            <td>{w.poisson.brier.toFixed(4)}</td>
                            <td>{w.logistic_regression_uncalibrated.brier.toFixed(4)}</td>
                            <td>{percent(w.logistic_regression_uncalibrated.brier_skill)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  {!experimentQuery.data?.walk_forward && (
                    <Empty>No walk-forward run yet. Run make backtest.</Empty>
                  )}
                </Panel>
                <Panel
                  title="Immutable prospective archive"
                  action={<Badge tone="amber">Insufficient prospective evidence</Badge>}
                >
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Forecast</th>
                          <th>Issued</th>
                          <th>Expires</th>
                          <th>Model</th>
                        </tr>
                      </thead>
                      <tbody>
                        {archiveQuery.data?.items.map((f) => (
                          <tr key={f.id}>
                            <td className="mono">{f.id?.slice(0, 12)}</td>
                            <td>{date(f.issued_at)}</td>
                            <td>{date(f.expires_at)}</td>
                            <td>{label(f.model_id)}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                  <p className="panel-prose">
                    {prospectiveQuery.data?.reason} Completed evaluations:{' '}
                    {prospectiveQuery.data?.items.length ?? 0}.
                  </p>
                </Panel>
                <Panel title="Run chronological backtesting">
                  {adminControls('backtesting/start', 'Run walk-forward backtest')}
                </Panel>
              </>
            )}
            {section === 'data' && (
              <DataManagement
                data={data}
                sources={sourceQuery.data?.items}
                date={date}
                controls={adminControls('data/sync', 'Synchronize USGS catalog')}
              />
            )}
            {section === 'system' && (
              <>
                <div className="three-columns">
                  <Panel title="Compute">
                    <dl className="details">
                      <dt>CPU threads</dt>
                      <dd>{systemQuery.data?.cpu_threads ?? '—'}</dd>
                      <dt>Training device</dt>
                      <dd>{systemQuery.data?.training_device || '—'}</dd>
                      <dt>API memory</dt>
                      <dd>{number(systemQuery.data?.process_memory_mb)} MB</dd>
                    </dl>
                  </Panel>
                  <Panel title="Memory & storage">
                    <dl className="details">
                      <dt>Total RAM</dt>
                      <dd>{number(systemQuery.data?.memory_total_gb, 1)} GB</dd>
                      <dt>Available RAM</dt>
                      <dd>{number(systemQuery.data?.memory_available_gb, 1)} GB</dd>
                      <dt>Free disk</dt>
                      <dd>{number(systemQuery.data?.disk_free_gb)} GB</dd>
                    </dl>
                  </Panel>
                  <Panel title="Services">
                    <dl className="details">
                      <dt>Database</dt>
                      <dd>{systemQuery.data?.database || 'Unavailable'}</dd>
                      <dt>Scheduler</dt>
                      <dd>{label(systemQuery.data?.scheduler.status)}</dd>
                      <dt>Public notifications</dt>
                      <dd>Disabled</dd>
                    </dl>
                  </Panel>
                </div>
                <Panel title="Dataset & artifact storage">
                  <div className="table-scroll">
                    <table>
                      <thead>
                        <tr>
                          <th>Directory</th>
                          <th>Stored size</th>
                        </tr>
                      </thead>
                      <tbody>
                        {Object.entries(systemQuery.data?.storage_bytes || {}).map(([name, bytes]) => (
                          <tr key={name}>
                            <td>{label(name)}</td>
                            <td className="mono">{number(bytes / 1024 ** 2, 2)} MiB</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </Panel>
                <Panel title="Local process requirements">
                  <p className="panel-prose">
                    The dashboard, API, and scheduler run as local services. Synchronization pauses when the
                    worker stops. Administrative operations require a configured token and one expensive task
                    runs at a time.
                  </p>
                  <pre>
                    make dev{`\n`}make worker{`\n`}make status
                  </pre>
                </Panel>
              </>
            )}
            {section === 'settings' && (
              <Panel title="Workspace preferences">
                <div className="settings-form">
                  <label>
                    Experience mode
                    <select
                      aria-label="Settings experience mode"
                      value={experience}
                      onChange={(e) => setExperience(e.target.value)}
                    >
                      <option value="simple">Simple · clear summaries</option>
                      <option value="advanced">Advanced · scientific attributes and metrics</option>
                    </select>
                  </label>
                  <label>
                    Display timezone
                    <select
                      aria-label="Display timezone"
                      value={timezone}
                      onChange={(e) => setTimezone(e.target.value)}
                    >
                      <option value="Asia/Manila">Asia/Manila (UTC+08:00)</option>
                      <option value="UTC">UTC</option>
                    </select>
                  </label>
                  <label>
                    Appearance
                    <select aria-label="Appearance" value={theme} onChange={(e) => setTheme(e.target.value)}>
                      <option value="system">System preference</option>
                      <option value="dark">Dark observatory</option>
                      <option value="light">Light workspace</option>
                    </select>
                  </label>
                  <label>
                    Display density
                    <select
                      aria-label="Display density"
                      value={density}
                      onChange={(e) => setDensity(e.target.value)}
                    >
                      <option value="compact">Compact</option>
                      <option value="comfortable">Comfortable</option>
                      <option value="large">Large text</option>
                    </select>
                  </label>
                  <p>Preferences are saved in this browser. Catalog times remain stored in UTC.</p>
                  <div className="disabled-setting">
                    <ShieldCheck size={20} />
                    <div>
                      <strong>Public notifications are disabled</strong>
                      <p>Forecasts and anomalies never trigger emergency alerts.</p>
                    </div>
                    <Badge tone="neutral">OFF</Badge>
                  </div>
                </div>
              </Panel>
            )}
            {section === 'methodology' && (
              <>
                <Panel title="Science before certainty" kicker="METHODS & LIMITATIONS">
                  <div className="methodology">
                    <h3>What is being estimated?</h3>
                    <p>
                      The probability of at least one cataloged M4.5+ earthquake per 3° research cell over a
                      seven-day interval. This is different from damage, ground shaking, tsunami hazard, or
                      the exact time of an event.
                    </p>
                    <h3>Begin with the baseline</h3>
                    <p>
                      Stationary Poisson, historical frequency, and spatially smoothed rates provide
                      transparent comparisons. The recent-rate mixture is a simplified triggered-activity
                      reference, not a complete ETAS model.
                    </p>
                    <h3>Keep time moving in one direction</h3>
                    <p>
                      All features use events earlier than the issuance cutoff. Training, calibration, model
                      selection and final testing use distinct chronological periods, with labels purged at
                      boundaries. Retrospective catalog revisions remain an explicit limitation.
                    </p>
                    <h3>Test the AI</h3>
                    <p>
                      Actual logistic regression, random forest, gradient boosting, and small PyTorch sequence
                      models are trained locally. Calibrated probabilities are compared using Brier score, log
                      loss, Average precision and time-block uncertainty. Simpler models remain eligible for
                      selection.
                    </p>
                    <h3>Understand the catalog</h3>
                    <p>
                      USGS reports are acquired at M4.0+ within a buffered research rectangle. MAXC and
                      b-value diagnostics do not prove completeness. Mixed magnitude types, uneven network
                      coverage, historical revisions and fixed reporting delays limit interpretation.
                    </p>
                    <h3>Research still to do</h3>
                    <p>
                      A restricted regional ETAS benchmark now includes simulated secondary triggering.
                      Authoritative detailed PHIVOLCS geometry, waveform picking, full PostGIS deployment
                      validation, XGBoost/LightGBM, autoencoders and independent prospective skill remain
                      incomplete.
                    </p>
                    <div className="reference-links">
                      <a href="https://arxiv.org/abs/2410.08226" target="_blank" rel="noreferrer">
                        EarthquakeNPP: peer-reviewed benchmark and neural limitations
                      </a>
                      <a href="https://doi.org/10.1023/A:1003403601725" target="_blank" rel="noreferrer">
                        Ogata (1998): space-time earthquake point processes
                      </a>
                      <a href="https://earthquake.usgs.gov/fdsnws/event/1/" target="_blank" rel="noreferrer">
                        USGS catalog documentation
                      </a>
                      <a href="https://earthquake.phivolcs.dost.gov.ph/" target="_blank" rel="noreferrer">
                        Official PHIVOLCS bulletins
                      </a>
                      <a href="https://docs.cseptesting.org/" target="_blank" rel="noreferrer">
                        CSEP forecast evaluation
                      </a>
                    </div>
                  </div>
                </Panel>
              </>
            )}
            <footer className="scientific-footer">
              <p>{disclaimer}</p>
              <span>Source: USGS ComCat · No agency endorsement · Display timezone: {timezone}</span>
            </footer>
          </div>
        )}
        <div className="bottom-status">
          <span>
            <span className={`status-dot ${data?.records ? 'connected' : ''}`} />
            {number(data?.records)} catalog records <span className="status-separator">/</span> Experimental
            research
          </span>
          <span className="status-help">F fit region · I inspector · A analysis · / search</span>
          <span>Display timezone: {timezone}</span>
        </div>
      </main>
    </div>
  );
}
