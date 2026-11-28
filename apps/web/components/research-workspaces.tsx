'use client';
import { useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import { Chart, axis } from './chart';
import type { Analysis, DataStatus, Report } from './types';
const label = (s: string) =>
  ({ gru: 'GRU', lstm: 'LSTM', tcn: 'TCN' })[s] ||
  s.replaceAll('_', ' ').replace(/\b\w/g, (c) => c.toUpperCase());
const num = (v: number | undefined | null, n = 0) =>
  v == null ? '—' : new Intl.NumberFormat('en', { maximumFractionDigits: n }).format(v);
async function get<T>(path: string): Promise<T> {
  const r = await fetch('/api/' + path);
  if (!r.ok) throw Error('Request failed (' + r.status + ')');
  return r.json();
}
const family = (name: string) =>
  ['gru', 'lstm', 'tcn', 'transformer'].includes(name)
    ? 'deep'
    : ['historical_frequency', 'stationary_poisson', 'smoothed_poisson', 'recent_rate_mixture'].includes(name)
      ? 'statistical'
      : name.includes('ensemble')
        ? 'hybrid'
        : 'ml';
const architectures: Record<string, string> = {
  gru: 'Gated recurrent unit · 8 historical steps · 16 hidden units',
  lstm: 'Long short-term memory · 8 historical steps · 16 hidden units',
  tcn: 'Causal temporal convolution · 8 historical steps',
  random_forest: 'Random forest classifier · calibrated on chronological validation data',
  logistic_regression: 'Scaled logistic regression · Platt calibration',
  hist_gradient_boosting: 'Histogram gradient boosting classifier',
  poisson_boosting: 'Histogram gradient boosting · Poisson count objective',
  stationary_poisson: 'Stationary per-cell Poisson rate fitted on training observations',
  historical_frequency: 'Empirical occurrence frequency per cell',
  smoothed_poisson: 'Neighbor-smoothed historical seismicity rate',
  recent_rate_mixture: 'Recent/background rate mixture · simplified reference, not full ETAS',
  validation_ensemble: 'Convex combination learned from selection data',
};
function Section({
  title,
  children,
  action,
}: {
  title: string;
  children: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <section className="panel">
      <div className="panel-header">
        <h2>{title}</h2>
        {action}
      </div>
      {children}
    </section>
  );
}
export function ResearchLab({
  report,
  experiments,
  adminControls,
  date,
}: {
  report?: Report;
  experiments?: { version: string; created_at: string; selected_model: string; total_seconds: number }[];
  adminControls: React.ReactNode;
  date: (s?: string) => string;
}) {
  const [tab, setTab] = useState('statistical'),
    [model, setModel] = useState('stationary_poisson'),
    [sort, setSort] = useState<'name' | 'brier' | 'log_loss'>('name'),
    [version, setVersion] = useState('');
  const detail = useQuery({
    queryKey: ['experiment', version],
    queryFn: () => get<Report>('experiments/' + encodeURIComponent(version)),
    enabled: !!version,
  });
  const run = version ? detail.data : report;
  const models = useMemo(
    () =>
      Object.entries(run?.test_results || {})
        .filter(([name]) => ['runs', 'experiments', 'evaluation'].includes(tab) || family(name) === tab)
        .sort(([a, x], [b, y]) => (sort === 'name' ? a.localeCompare(b) : x[sort] - y[sort])),
    [run, tab, sort]
  );
  const selected = models.find(([name]) => name === model) || models[0];
  const training = selected && run?.training?.[selected[0]];
  const metric = selected?.[1];
  return (
    <div className="research-lab">
      <div className="run-context">
        <label>
          Experiment
          <select
            aria-label="Inspect experiment"
            value={version}
            onChange={(e) => setVersion(e.target.value)}
          >
            <option value="">Active · {report?.version || 'Unavailable'}</option>
            {experiments?.map((e) => (
              <option key={e.version} value={e.version}>
                {e.version} · {date(e.created_at)}
              </option>
            ))}
          </select>
        </label>
        <span>
          <span className="status-dot connected" />
          {run?.version ? 'Completed artifact' : 'No completed run'}
        </span>
        <span className="mono">{num(run?.feature_metadata?.samples)} samples</span>
        <span className="mono">
          {num(run?.total_seconds, 2)} s / {num(run?.resident_memory_mb_end)} MB ending RSS
        </span>
      </div>
      <div className="workspace-tabs" role="tablist" aria-label="Research sections">
        {[
          ['statistical', 'Statistical models'],
          ['ml', 'Machine learning'],
          ['deep', 'Deep learning'],
          ['hybrid', 'Hybrid models'],
          ['runs', 'Training runs'],
          ['experiments', 'Experiments'],
          ['evaluation', 'Evaluation'],
        ].map(([id, title]) => (
          <button
            key={id}
            role="tab"
            aria-selected={tab === id}
            onClick={() => {
              setTab(id);
              setModel('');
            }}
          >
            {title}
          </button>
        ))}
      </div>
      {detail.isError && (
        <p role="alert" className="error-banner">
          Experiment report unavailable. {detail.error.message}
        </p>
      )}
      {run?.test_results ? (
        <>
          <Section
            title={
              tab === 'runs'
                ? 'Recorded training runs'
                : tab === 'experiments'
                  ? 'Experiment registry'
                  : 'Chronological holdout results'
            }
            action={<span className="muted">Brier / log loss: lower is better</span>}
          >
            <div className="table-scroll">
              <table className="experiment-table">
                <thead>
                  <tr>
                    <th>
                      <button onClick={() => setSort('name')}>Model ↕</button>
                    </th>
                    <th>Family</th>
                    <th>
                      <button onClick={() => setSort('brier')}>Brier ↕</button>
                    </th>
                    <th>
                      <button onClick={() => setSort('log_loss')}>Log loss ↕</button>
                    </th>
                    <th>Precision</th>
                    <th>Recall</th>
                    <th>False positive rate</th>
                    <th>Epochs</th>
                    <th>Fit time</th>
                  </tr>
                </thead>
                <tbody>
                  {models.map(([name, m]) => (
                    <tr key={name} className={selected?.[0] === name ? 'selected' : ''}>
                      <td>
                        <button className="table-select" onClick={() => setModel(name)}>
                          {label(name)}
                          {run.selected_model === name && <small>Selected on validation</small>}
                        </button>
                      </td>
                      <td>{label(family(name) === 'ml' ? 'machine_learning' : family(name))}</td>
                      <td className="mono">{m.brier.toFixed(4)}</td>
                      <td className="mono">{m.log_loss.toFixed(4)}</td>
                      <td className="mono">{num(m.precision, 3)}</td>
                      <td className="mono">{num(m.recall, 3)}</td>
                      <td className="mono">{num(m.false_positive_rate, 3)}</td>
                      <td className="mono">{run.training?.[name]?.epochs_completed ?? '—'}</td>
                      <td className="mono">
                        {run.training?.[name] ? num(run.training[name].seconds, 2) + ' s' : 'Analytical fit'}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
          {selected && (
            <div className="research-detail">
              <Section title={label(selected[0]) + ' · model inspection'}>
                <p className="panel-prose">
                  {architectures[selected[0]] || 'Architecture details unavailable in this report.'}
                </p>
                <dl className="details">
                  <dt>Model version</dt>
                  <dd className="mono">{run.version}</dd>
                  <dt>Status</dt>
                  <dd>Fitted artifact / retrospective evaluation</dd>
                  <dt>Parameters</dt>
                  <dd>{training?.parameters ? num(training.parameters) : 'See training configuration'}</dd>
                  <dt>Device</dt>
                  <dd>{training?.device || 'CPU'}</dd>
                  <dt>Held-out samples / positive</dt>
                  <dd>
                    {num(metric?.n)} / {num(metric?.positives)}
                  </dd>
                  <dt>Brier skill vs Poisson</dt>
                  <dd>{metric?.brier_skill == null ? '—' : num(metric.brier_skill * 100, 2) + '%'}</dd>
                  <dt>95% blocked interval · improvement</dt>
                  <dd className="mono">
                    {metric?.paired_baseline_comparison?.ci95
                      .map((v) => (v == null ? 'Unavailable' : v.toFixed(5)))
                      .join(' to ') || 'Unavailable'}
                  </dd>
                </dl>
                <p className="panel-prose">
                  A positive retrospective score does not establish prospective skill. Neural models have not
                  demonstrated a reliable advantage over simpler references in this experiment.
                </p>
              </Section>
              <Section
                title={training?.curves ? label(selected[0]) + ' training loss' : 'Probability calibration'}
              >
                {training?.curves ? (
                  <Chart
                    label={selected[0] + ' training and validation loss'}
                    height={270}
                    option={{
                      legend: { data: ['Training', 'Validation'] },
                      xAxis: {
                        type: 'category',
                        name: 'Epoch',
                        data: training.curves.map((c) => c.epoch),
                        ...axis,
                      },
                      yAxis: { type: 'value', name: 'Log loss', ...axis },
                      series: [
                        {
                          name: 'Training',
                          type: 'line',
                          showSymbol: false,
                          data: training.curves.map((c) => c.training_loss),
                          itemStyle: { color: '#4b9eaa' },
                        },
                        {
                          name: 'Validation',
                          type: 'line',
                          showSymbol: false,
                          data: training.curves.map((c) => c.validation_loss),
                          itemStyle: { color: '#c9a56c' },
                        },
                      ],
                    }}
                  />
                ) : (
                  <Chart
                    label="Selected model reliability diagram"
                    height={270}
                    option={{
                      xAxis: { type: 'value', min: 0, max: 1, name: 'Forecast P', ...axis },
                      yAxis: { type: 'value', min: 0, max: 1, name: 'Observed fraction', ...axis },
                      series: [
                        {
                          name: 'Perfect calibration',
                          type: 'line',
                          showSymbol: false,
                          data: [
                            [0, 0],
                            [1, 1],
                          ],
                          lineStyle: { type: 'dashed', color: '#6e7884' },
                        },
                        {
                          name: label(selected[0]),
                          type: 'line',
                          data: metric?.reliability.map((d) => [d.forecast, d.observed]),
                          itemStyle: { color: '#4b9eaa' },
                        },
                      ],
                    }}
                  />
                )}
              </Section>
            </div>
          )}
          {tab === 'ml' && run.feature_importance?.random_forest && (
            <Section title="Random Forest feature importance · descriptive, not causal">
              <Chart
                label="Random Forest feature importance"
                height={330}
                option={{
                  grid: { left: 170, right: 30, top: 15, bottom: 35 },
                  xAxis: { type: 'value', name: 'Impurity reduction', ...axis },
                  yAxis: {
                    type: 'category',
                    data: run.feature_importance.random_forest.map((v) => v.feature),
                    ...axis,
                  },
                  series: [
                    {
                      type: 'bar',
                      data: run.feature_importance.random_forest.map((v) => v.value),
                      barMaxWidth: 10,
                      itemStyle: { color: '#4b9eaa' },
                    },
                  ],
                }}
              />
            </Section>
          )}
          <Section title="Chronological periods & configuration">
            <div className="table-scroll">
              <table>
                <thead>
                  <tr>
                    <th>Partition</th>
                    <th>First issuance</th>
                    <th>Last issuance</th>
                    <th>Label end</th>
                    <th>Samples</th>
                    <th>Positive</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(run.splits || {}).map(([name, split]) => (
                    <tr key={name}>
                      <td>{label(name)}</td>
                      <td className="mono">{split.start.slice(0, 10)}</td>
                      <td className="mono">{split.last_issue.slice(0, 10)}</td>
                      <td className="mono">{split.last_label_end.slice(0, 10)}</td>
                      <td>{num(split.samples)}</td>
                      <td>{num(split.positive_samples)}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <details className="configuration-details">
              <summary>Recorded configuration and limitations</summary>
              <pre>{JSON.stringify(run.configuration, null, 2)}</pre>
              {run.limitations?.map((v, i) => (
                <p key={i}>{v}</p>
              ))}
            </details>
          </Section>
        </>
      ) : (
        <p className="empty">
          {detail.isFetching
            ? 'Loading saved experiment…'
            : 'No completed model report. Run make bootstrap using real catalog data.'}
        </p>
      )}
      <Section title="Launch controlled training">{adminControls}</Section>
    </div>
  );
}
export function HistoricalWorkspace({ region, bounds }: { region: string; bounds: number[] }) {
  const [start, setStart] = useState('2015-01-01'),
    [end, setEnd] = useState('');
  const params = new URLSearchParams({
    west: String(bounds[0]),
    south: String(bounds[1]),
    east: String(bounds[2]),
    north: String(bounds[3]),
    ...(start ? { start: start + 'T00:00:00Z' } : {}),
    ...(end ? { end: new Date(new Date(end + 'T00:00:00Z').getTime() + 86400000).toISOString() } : {}),
  });
  const query = useQuery({
    queryKey: ['historical-filtered', region, start, end],
    queryFn: () => get<Analysis>('analysis?' + params),
    staleTime: 300000,
  });
  const a = query.data;
  return (
    <>
      <div className="analysis-controls">
        <label>
          From (UTC)
          <input
            aria-label="Historical start date"
            type="date"
            value={start}
            onChange={(e) => setStart(e.target.value)}
          />
        </label>
        <label>
          Through (UTC)
          <input
            aria-label="Historical end date"
            type="date"
            min={start}
            value={end}
            onChange={(e) => setEnd(e.target.value)}
          />
        </label>
        <button
          onClick={() => {
            setStart('1900-01-01');
            setEnd('');
          }}
        >
          Entire acquired catalog
        </button>
        <span className="mono">{query.isFetching ? 'Calculating…' : num(a?.records) + ' events'}</span>
        <span className="muted">USGS ComCat · mixed magnitude scales</span>
      </div>
      {query.isError ? (
        <p className="error-banner" role="alert">
          Historical analysis unavailable. {query.error.message}
        </p>
      ) : !a ? (
        <p className="empty">Analyzing the acquired catalog…</p>
      ) : (
        <>
          {a.truncated && (
            <p className="scientific-definition">
              Latest 50,000 matching records shown. Earlier years may be partially represented; narrow the
              geographic extent or date range for complete within-budget summaries.
            </p>
          )}
          <div className="historical-charts">
            <Section title="Earthquake frequency · monthly">
              <Chart
                label="Historical monthly earthquake counts"
                height={240}
                option={{
                  xAxis: { type: 'category', name: 'UTC month', data: a.monthly.map((d) => d.date), ...axis },
                  yAxis: { type: 'value', name: 'Events', ...axis },
                  series: [
                    { type: 'bar', data: a.monthly.map((d) => d.count), itemStyle: { color: '#4b9eaa' } },
                  ],
                }}
              />
            </Section>
            <Section title="Magnitude-frequency distribution">
              <Chart
                label="Magnitude-frequency distribution"
                height={240}
                option={{
                  xAxis: {
                    type: 'category',
                    name: 'Magnitude',
                    data: a.magnitude_frequency.map((d) => d.magnitude),
                    ...axis,
                  },
                  yAxis: { type: 'log', name: 'Events (log)', ...axis },
                  series: [
                    {
                      type: 'bar',
                      data: a.magnitude_frequency.map((d) => d.count || null),
                      itemStyle: { color: '#819eb2' },
                    },
                  ],
                }}
              />
            </Section>
            <Section title="Magnitude versus depth · latest 1,200 complete pairs">
              <Chart
                label="Magnitude versus depth scatter plot"
                height={240}
                option={{
                  tooltip: {
                    trigger: 'item',
                    formatter: (p: unknown) => {
                      const value = (p as { value: number[] }).value;
                      return 'M ' + value[0] + ' · ' + value[1] + ' km';
                    },
                  },
                  xAxis: { type: 'value', name: 'Magnitude', ...axis },
                  yAxis: { type: 'value', inverse: true, name: 'Depth (km)', ...axis },
                  series: [
                    {
                      type: 'scatter',
                      symbolSize: 3,
                      data: a.scatter.map((d) => [d.magnitude, d.depth]),
                      itemStyle: { color: '#c9a56c', opacity: 0.65 },
                    },
                  ],
                }}
              />
            </Section>
            <Section title="Inter-event time distribution">
              <Chart
                label="Inter-event intervals in hours"
                height={240}
                option={{
                  xAxis: {
                    type: 'category',
                    name: 'Hours',
                    data: a.interevent?.map((d) => d.hours),
                    ...axis,
                  },
                  yAxis: { type: 'value', name: 'Intervals', ...axis },
                  series: [
                    {
                      type: 'bar',
                      data: a.interevent?.map((d) => d.count),
                      barMaxWidth: 28,
                      itemStyle: { color: '#4b9eaa' },
                    },
                  ],
                }}
              />
            </Section>
            <Section title="Gutenberg–Richter & catalog completeness">
              <dl className="details">
                <dt>b-value · MLE above M4.5</dt>
                <dd className="mono">{num(a.b_value.b, 3)}</dd>
                <dt>Standard error</dt>
                <dd className="mono">{num(a.b_value.standard_error, 3)}</dd>
                <dt>Magnitude sample</dt>
                <dd>{num(a.b_value.n)} events</dd>
                <dt>MAXC · descriptive</dt>
                <dd className="mono">{num(a.mc_maxc, 1)}</dd>
              </dl>
              <p className="panel-prose">{a.limitations}</p>
            </Section>
            <Section title="Regional seismicity · latitude bands">
              <Chart
                label="Regional catalog counts by latitude band"
                height={240}
                option={{
                  grid: { left: 125, right: 25, top: 20, bottom: 40 },
                  xAxis: { type: 'value', name: 'Events', ...axis },
                  yAxis: { type: 'category', data: a.regional?.map((d) => d.region), ...axis },
                  series: [
                    {
                      type: 'bar',
                      data: a.regional?.map((d) => d.count),
                      barMaxWidth: 20,
                      itemStyle: { color: '#819eb2' },
                    },
                  ],
                }}
              />
            </Section>
          </div>
          <Section title="Annual completeness diagnostics">
            <div className="table-scroll annual-table">
              <table>
                <thead>
                  <tr>
                    <th>Year</th>
                    <th>Catalog events</th>
                    <th>MAXC magnitude</th>
                    <th>b-value</th>
                  </tr>
                </thead>
                <tbody>
                  {a.yearly_completeness.map((d) => (
                    <tr key={d.year}>
                      <td className="mono">{d.year}</td>
                      <td>{num(d.count)}</td>
                      <td>{d.mc_maxc ?? 'Insufficient data'}</td>
                      <td>{d.b?.toFixed(3) ?? 'Insufficient data'}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </Section>
          <p className="analysis-source">
            Source: USGS ComCat · UTC time bins · Filtered to selected research bounds.{' '}
            <Link href="/anomalies">Inspect recent DBSCAN concentrations ↗</Link>
          </p>
        </>
      )}
    </>
  );
}
export function DataManagement({
  data,
  sources,
  date,
  controls,
}: {
  data?: DataStatus;
  sources?: { id: string; name: string; url: string; status: string; license?: string; reason?: string }[];
  date: (s?: string) => string;
  controls: React.ReactNode;
}) {
  const datasets = useQuery({
    queryKey: ['datasets'],
    queryFn: () =>
      get<{
        items: {
          name: string;
          provider: string;
          records: number;
          downloaded_at: string;
          sha256: string;
          format: string;
        }[];
      }>('data/datasets'),
  });
  return (
    <>
      <div className="catalog-summary">
        <div>
          <span>Normalized events</span>
          <strong className="mono">{num(data?.records)}</strong>
        </div>
        <div>
          <span>Source revisions</span>
          <strong className="mono">{num(data?.source_records)}</strong>
        </div>
        <div>
          <span>Provenance manifests</span>
          <strong className="mono">{num(data?.manifest_count)}</strong>
        </div>
        <div>
          <span>Last ingestion</span>
          <strong>{data?.last_job?.status || 'Unavailable'}</strong>
          <small>{date(data?.last_job?.finished_at || undefined)}</small>
        </div>
      </div>
      <Section title="Connected sources">
        <div className="table-scroll">
          <table>
            <thead>
              <tr>
                <th>Provider</th>
                <th>Integration status</th>
                <th>Usage / limitations</th>
                <th>Reference</th>
              </tr>
            </thead>
            <tbody>
              {sources?.map((s) => (
                <tr key={s.id}>
                  <td>{s.name}</td>
                  <td>
                    <span className={'status-dot ' + (s.status === 'configured' ? 'connected' : '')} />
                    {label(s.status)}
                  </td>
                  <td>{s.reason || s.license || 'Optional public station metadata'}</td>
                  <td>
                    <a href={s.url} target="_blank" rel="noreferrer">
                      Source ↗
                    </a>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </Section>
      <div className="two-columns data-quality-grid">
        <Section title="Acquired catalog coverage">
          <dl className="details">
            <dt>Earliest origin · UTC</dt>
            <dd className="mono">{data?.quality?.coverage[0] || 'Unavailable'}</dd>
            <dt>Latest origin · UTC</dt>
            <dd className="mono">{data?.quality?.coverage[1] || 'Unavailable'}</dd>
            <dt>Magnitude range</dt>
            <dd>{data?.quality?.magnitude_range.join(' – ') || 'Unavailable'}</dd>
            <dt>Known depth range</dt>
            <dd>{data?.quality?.depth_range_km.join(' – ') || 'Unavailable'} km</dd>
            <dt>Processing timestamp</dt>
            <dd>{date(data?.quality?.generated_at)}</dd>
            <dt>Additional revisions</dt>
            <dd>{num(data?.additional_revisions)}</dd>
          </dl>
          <p className="panel-prose">
            Coverage and missing-value tables describe the regional M4+ training export. Worldwide historical
            acquisition selects M4.5+ and the recent feed M2.5+; these floors are not completeness estimates.
            See Catalog Quality for global diagnostics. Database event IDs are unique and source revisions are
            retained.
          </p>
        </Section>
        <Section title="Missing values & scale coverage">
          <div className="table-scroll quality-tables">
            <div>
              <table>
                <thead>
                  <tr>
                    <th>Quality field</th>
                    <th>Missing records</th>
                  </tr>
                </thead>
                <tbody>
                  {Object.entries(data?.quality?.missing || {})
                    .filter(([, v]) => v > 0)
                    .map(([k, v]) => (
                      <tr key={k}>
                        <td>{label(k)}</td>
                        <td className="mono">{num(v)}</td>
                      </tr>
                    ))}
                </tbody>
              </table>
              <p className="panel-prose">
                {Object.values(data?.quality?.missing || {}).filter((v) => v === 0).length} checked fields
                have no missing values.
              </p>
              <details className="configuration-details">
                <summary>All quality fields</summary>
                <dl className="details">
                  {Object.entries(data?.quality?.missing || {}).map(([k, v]) => (
                    <div key={k}>
                      <dt>{label(k)}</dt>
                      <dd>{num(v)} missing</dd>
                    </div>
                  ))}
                </dl>
              </details>
            </div>
            <table>
              <thead>
                <tr>
                  <th>Magnitude type</th>
                  <th>Records</th>
                </tr>
              </thead>
              <tbody>
                {Object.entries(data?.quality?.magnitude_types || {}).map(([k, v]) => (
                  <tr key={k}>
                    <td>{k}</td>
                    <td className="mono">{num(v)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </Section>
      </div>
      <Section title="Downloaded datasets · recent manifests">
        <div className="table-scroll dataset-inventory">
          <table>
            <thead>
              <tr>
                <th>Dataset / file</th>
                <th>Provider</th>
                <th>Records</th>
                <th>Downloaded</th>
                <th>Checksum</th>
              </tr>
            </thead>
            <tbody>
              {datasets.data?.items.map((d) => (
                <tr key={d.name}>
                  <td>{d.name}</td>
                  <td>{d.provider}</td>
                  <td>{num(d.records)}</td>
                  <td>{date(d.downloaded_at)}</td>
                  <td className="mono" title={d.sha256}>
                    {d.sha256?.slice(0, 16) || 'See manifest'}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          {datasets.isError && (
            <p className="empty">Manifest inventory unavailable. Check API connectivity.</p>
          )}
        </div>
      </Section>
      <Section title="Synchronize official catalog">
        {controls}
        <p className="panel-prose">
          Incremental updates use checkpoints and revision-aware deduplication. Automatic synchronization
          requires the local worker. Filtered CSV and GeoJSON exports are available in the Earthquake
          explorer.
        </p>
        {data?.last_job?.details && (
          <details className="configuration-details">
            <summary>Latest ingestion details / errors</summary>
            <pre>{JSON.stringify(data.last_job.details, null, 2)}</pre>
          </details>
        )}
      </Section>
    </>
  );
}
