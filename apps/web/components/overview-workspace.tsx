'use client';
import { useEffect, useState } from 'react';
import Link from 'next/link';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import { Chart, axis } from './chart';
import { Term } from './knowledge';
import type { Event, Forecast, Report, DataStatus } from './types';
const Map = dynamic(() => import('./earthquake-map').then((m) => m.EarthquakeMap), { ssr: false });
async function get<T>(path: string): Promise<T> {
  const r = await fetch('/api/' + path);
  if (!r.ok) throw Error('Could not load activity. Check the API and data-source status.');
  return r.json();
}
type Summary = {
  bounds?: number[];
  minimum_magnitude?: number;
  map_limit?: number;
  count: number;
  historical_expected: number;
  reference_count: number;
  strongest: Event | null;
  latest_significant: Event | null;
  recent: Event[];
  map_events: Event[];
  timeline: { date: string; count: number }[];
  summaries: string[];
  limitations: string;
};
type Place = { name: string; latitude: number; longitude: number };
function SavedSummary({ place }: { place: Place }) {
  const { data, isError } = useQuery({
    queryKey: ['overview-location', place.latitude, place.longitude],
    queryFn: () =>
      get<{ recent_counts: Record<string, number>; largest: Event | null }>(
        `location/intelligence?latitude=${place.latitude}&longitude=${place.longitude}&radius_km=100`
      ),
    staleTime: 60000,
  });
  return (
    <div className="saved-summary">
      <strong>{place.name}</strong>
      <span>
        {data
          ? `${data.recent_counts['7']} recorded M4.5+ events · past 7 days · 100 km radius`
          : isError
            ? 'Location data unavailable'
            : 'Loading nearby activity…'}
      </span>
      <small>Joint-radius forecast unavailable. Occurrence does not describe shaking.</small>
      <Link href="/location">Inspect nearby activity →</Link>
    </div>
  );
}
export function OverviewWorkspace({
  bounds,
  forecast,
  report,
  data,
  timezone,
}: {
  bounds: number[];
  forecast?: Forecast;
  report?: Report;
  data?: DataStatus;
  timezone: string;
}) {
  const [days, setDays] = useState('7');
  const [saved, setSaved] = useState<Place[]>([]);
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
              .slice(0, 6)
          )
        );
    } catch {}
  }, []);
  const query = useQuery({
    queryKey: ['overview-intelligence', ...bounds, days],
    queryFn: () =>
      get<Summary>(
        'intelligence/overview?' +
          new URLSearchParams({
            west: String(bounds[0]),
            south: String(bounds[1]),
            east: String(bounds[2]),
            north: String(bounds[3]),
            days,
          })
      ),
    refetchInterval: 60000,
  });
  const after = useQuery({
    queryKey: ['overview-aftershocks'],
    queryFn: () =>
      get<{ available: boolean; candidate_events?: number; parent?: { place: string }; reason?: string }>(
        'aftershocks'
      ),
    staleTime: 60000,
  });
  const value = query.data;
  const appliedBounds =
    Array.isArray(value?.bounds) &&
    value.bounds.length === 4 &&
    value.bounds.every(Number.isFinite) &&
    value.bounds[0] >= -180 &&
    value.bounds[2] <= 180 &&
    value.bounds[0] < value.bounds[2] &&
    value.bounds[1] >= -90 &&
    value.bounds[3] <= 90 &&
    value.bounds[1] < value.bounds[3]
      ? value.bounds
      : null;
  const worldwide = appliedBounds?.every((v, i) => v === [-180, -90, 180, 90][i]) === true;
  const minimum =
    typeof value?.minimum_magnitude === 'number' && Number.isFinite(value.minimum_magnitude)
      ? value.minimum_magnitude
      : null;
  const mapLimit =
    typeof value?.map_limit === 'number' && Number.isInteger(value.map_limit) && value.map_limit > 0
      ? value.map_limit
      : null;
  const metadataState = query.isLoading ? 'loading' : 'unavailable';
  const scope = appliedBounds
    ? worldwide
      ? 'WORLDWIDE'
      : 'SELECTED EXTENT'
    : `EXTENT ${metadataState.toUpperCase()}`;
  const date = (s?: string) =>
    s
      ? new Date(/Z$|[+-]\d{2}:\d{2}$/.test(s) ? s : s + 'Z').toLocaleString('en-GB', { timeZone: timezone })
      : 'Unavailable';
  return (
    <div className="overview-workspace">
      {worldwide && (
        <p className="scientific-definition">
          Worldwide monitoring uses acquired USGS records with unequal coverage. Recent global feed
          acquisition:{' '}
          {data?.global_monitoring?.finished_at?.replace('T', ' ').slice(0, 19) || 'not initialized'} UTC.
          Historical floor M4.5+; recent feed selection M2.5+. Forecast evaluation remains limited to the
          Philippine research configuration. <Link href="/quality">Inspect catalog support →</Link>
        </p>
      )}
      <div className="overview-intro">
        <div>
          <span className="overline">{scope} · OBSERVATIONAL INTELLIGENCE</span>
          <h1>What Is Happening Now?</h1>
          <p>
            {appliedBounds
              ? `Acquired catalog extent: longitude ${appliedBounds[0]}° to ${appliedBounds[2]}°, latitude ${appliedBounds[1]}° to ${appliedBounds[3]}°.`
              : `Observation extent ${metadataState}.`}{' '}
            Open Explorer to investigate individual events.
          </p>
        </div>
        <label>
          Summary period{' '}
          <select aria-label="Summary period" value={days} onChange={(e) => setDays(e.target.value)}>
            <option value="1">Past 24 hours</option>
            <option value="7">Past 7 days</option>
            <option value="30">Past 30 days</option>
          </select>
        </label>
      </div>
      {query.isError && (
        <p role="alert">
          {query.error.message} <button onClick={() => void query.refetch()}>Retry</button>
        </p>
      )}
      {query.isLoading && <p role="status">Reading recorded earthquake activity…</p>}
      <div className="overview-briefing">
        <section>
          <div className="briefing-measures">
            <div>
              <span>
                {minimum === null
                  ? `Recorded events · magnitude filter ${metadataState}`
                  : `Recorded M${minimum.toFixed(1)}+ events`}
              </span>
              <strong className="mono">{value?.count ?? '—'}</strong>
              <small>Selected {days}-day period</small>
            </div>
            <div>
              <span>Historical comparison</span>
              <strong className="mono">{value?.historical_expected.toFixed(1) ?? '—'}</strong>
              <small>Expected from preceding 364-day rate</small>
            </div>
            <div>
              <span>Strongest in period</span>
              <strong className="mono">
                {value?.strongest ? 'M ' + value.strongest.magnitude.toFixed(1) : '—'}
              </strong>
              <small>{value?.strongest?.place || 'No matching observation'}</small>
            </div>
          </div>
          <div className="observation-summary">
            {value?.summaries.map((text, i) => (
              <p key={i}>{text}</p>
            ))}
          </div>
          <Link href="/historical">Compare long-term activity →</Link>
          <Chart
            height={190}
            label="Overview recorded activity by UTC day"
            option={{
              grid: { left: 45, right: 15, top: 26, bottom: 42 },
              xAxis: {
                type: 'category',
                name: 'UTC date',
                data: value?.timeline.map((v) => v.date.slice(5)) || [],
                ...axis,
              },
              yAxis: { type: 'value', name: 'Events', minInterval: 1, ...axis },
              series: [
                {
                  type: 'bar',
                  data: value?.timeline.map((v) => v.count) || [],
                  itemStyle: { color: '#4b9eaa' },
                },
              ],
            }}
          />
        </section>
        <section className="overview-map">
          <Map events={value?.map_events || []} bounds={bounds} compact />
          <div className="overview-map-caption">
            {mapLimit === null ? `Map record limit ${metadataState}` : `Up to ${mapLimit} latest events`}
            {' · '}
            {minimum === null ? `Magnitude filter ${metadataState}` : `M${minimum.toFixed(1)}+`}
            {' · selected period · USGS ComCat '}
            <Link href="/map">Open Earthquake Explorer →</Link>
          </div>
        </section>
      </div>
      <div className="briefing-columns">
        <section>
          <h2>Latest M5.0+ observation</h2>
          {value?.latest_significant ? (
            <>
              <h3>
                M {value.latest_significant.magnitude.toFixed(1)} · {value.latest_significant.place}
              </h3>
              <p>
                {date(value.latest_significant.time)} · {value.latest_significant.depth ?? 'Unknown'} km depth
              </p>
              <a href={value.latest_significant.url} target="_blank" rel="noreferrer">
                Original event record ↗
              </a>
            </>
          ) : (
            <p>
              No M5.0+ event is recorded in the selected period. This descriptive cutoff is not a warning
              threshold.
            </p>
          )}
          <h3>Candidate aftershock activity</h3>
          <p>
            {after.data?.available
              ? `${after.data.candidate_events} candidate events near ${after.data.parent?.place}. Sequence membership and the research fit remain uncertain.`
              : after.data?.reason || 'No supportable candidate sequence available.'}
          </p>
          <Link href="/aftershocks">Inspect sequence analysis →</Link>
        </section>
        <section>
          <h2>Latest experimental forecast</h2>
          {forecast?.cells?.length ? (
            <>
              <p>
                M{forecast.magnitude_threshold}+ · {forecast.horizon_days} days · {forecast.cells.length}{' '}
                geographic cells. Regional probability is not obtained by adding cell probabilities.
              </p>
              <dl className="inspector-details">
                <dt>Valid from</dt>
                <dd>{date(forecast.valid_from || forecast.issued_at)}</dd>
                <dt>Expires</dt>
                <dd>{date(forecast.expires_at)}</dd>
                <dt>Active model</dt>
                <dd>{report?.selected_model?.replaceAll('_', ' ') || 'Unavailable'}</dd>
                <dt>Evidence</dt>
                <dd>Retrospective research only; prospective skill is unestablished.</dd>
              </dl>
            </>
          ) : (
            <p>No archived model forecast is available.</p>
          )}
          <p>
            <Term name="Earthquake probability" /> concerns occurrence, not damage or safety.
          </p>
          <Link href="/forecasting">Read cell probabilities and limitations →</Link>
        </section>
        <section>
          <h2>Data & official information</h2>
          <p>
            {data?.synchronization_fresh
              ? 'Catalog synchronization is current.'
              : 'Catalog synchronization is stale or unavailable; do not treat observations as live.'}
          </p>
          <p>Last synchronization: {date(data?.last_job?.finished_at || undefined)}</p>
          <p>{data?.records.toLocaleString() ?? '—'} acquired earthquake records.</p>
          <Link href="/data">Inspect data-source health →</Link>
          <p>
            <a href="https://www.phivolcs.dost.gov.ph/" target="_blank" rel="noreferrer">
              PHIVOLCS official bulletins ↗
            </a>
          </p>
          <a href="https://earthquake.usgs.gov/earthquakes/" target="_blank" rel="noreferrer">
            USGS official observations ↗
          </a>
        </section>
      </div>
      <section className="your-locations">
        <h2>Your Locations</h2>
        {saved.length ? (
          <div className="saved-summary-list">
            {saved.map((p, i) => (
              <SavedSummary key={i} place={p} />
            ))}
          </div>
        ) : (
          <p>
            No saved locations yet. <Link href="/location">Choose and save a location →</Link>
          </p>
        )}
      </section>
      <p className="inspector-note">
        {value?.limitations} Experimental forecasts are not guaranteed predictions, certified early warnings
        or official disaster advisories. Follow official authorities.
      </p>
    </div>
  );
}
