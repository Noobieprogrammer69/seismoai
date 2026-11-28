'use client';
import { useQuery } from '@tanstack/react-query';
import { Term } from './knowledge';
import { usePreference } from './preferences';
import type { Event } from './types';
import type { Feature, FeatureCollection, Geometry } from 'geojson';
export type GeologyLayer = FeatureCollection & {
  total?: number;
  truncated?: boolean;
  available?: boolean;
  reason?: string;
  metadata?: {
    provider: string;
    source_url: string;
    publication: string;
    downloaded_at: string;
    license: string;
    license_url: string;
    limitations: string;
  };
  limitations?: string;
};
export type FaultFeature = Feature<
  Geometry,
  {
    name: string;
    source_name?: string | null;
    fault_system_name?: string | null;
    name_status?: 'named' | 'group_only' | 'not_supplied';
    name_source_field?: string | null;
    map_label?: string;
    segment_id: string;
    movement_class?: string;
    slip_type?: string;
    mapped_length_km?: number;
    [key: string]: unknown;
  }
> & { bbox?: number[] };
export function FaultInformation({
  id,
  onClose,
  reference,
}: {
  id: string;
  onClose: () => void;
  reference?: { latitude: number; longitude: number };
}) {
  const [mode] = usePreference('seismoai-experience', 'simple', ['simple', 'advanced']);
  const q = useQuery({
    queryKey: ['fault-detail', id],
    queryFn: async () => {
      const r = await fetch('/api/faults/' + encodeURIComponent(id));
      if (!r.ok) throw Error('Fault details unavailable.');
      return r.json() as Promise<{
        feature: FaultFeature;
        events: (Event & { trace_distance_km: number })[];
        matched_count: number;
        nearby_places: { name: string; trace_distance_km: number }[];
        definition: string;
        metadata: NonNullable<GeologyLayer['metadata']>;
        limitations: string;
      }>;
    },
    staleTime: 300000,
  });
  const distance = useQuery({
    queryKey: ['selected-fault-distance', id, reference?.latitude, reference?.longitude],
    enabled: !!reference,
    queryFn: async () => {
      const r = await fetch(
        `/api/faults/${id}/distance?latitude=${reference!.latitude}&longitude=${reference!.longitude}`
      );
      if (!r.ok) throw Error('Selected fault distance unavailable');
      return r.json() as Promise<{ distance_km: number }>;
    },
    staleTime: 300000,
  });
  const d = q.data,
    p = d?.feature.properties;
  return (
    <section className="fault-information" aria-label="Fault information">
      <header>
        <span className="overline">MAPPED FAULT · REFERENCE GEOMETRY</span>
        <button aria-label="Close fault information" onClick={onClose}>
          ×
        </button>
      </header>
      {q.isLoading ? (
        <p>Reading mapped segment…</p>
      ) : q.isError ? (
        <p role="alert">
          {q.error.message}
          <button onClick={() => void q.refetch()}>Retry</button>
        </p>
      ) : p && d ? (
        <>
          <h2>{p.name}</h2>
          {p.name_status === 'group_only' && (
            <p className="inspector-note fault-name-explanation">
              The source provides a group/system name, but no individual segment name. The segment identifier
              distinguishes this mapped trace from other traces in the group.
            </p>
          )}
          {p.name_status === 'not_supplied' && (
            <p className="inspector-note fault-name-explanation">
              No fault or group name is supplied in this source record. This label uses the mapped segment
              identifier; it is not an official fault name. Its geometry remains available.
            </p>
          )}
          <p>
            <Term name="Active fault" />
          </p>
          <dl className="inspector-details">
            {reference && (
              <>
                <dt>Distance from analysis location</dt>
                <dd>
                  {distance.data
                    ? distance.data.distance_km.toFixed(2) + ' km'
                    : distance.isError
                      ? 'Unavailable'
                      : 'Measuring…'}
                </dd>
              </>
            )}
            <dt>Mapped extent (W, S, E, N)</dt>
            <dd>{d.feature.bbox?.map((v) => v.toFixed(3)).join(', ')}°</dd>
            <dt>Source constituent</dt>
            <dd>{String(p.source_catalog || p.catalog_name || 'Philippines')}</dd>
            <dt>Catalog identifier</dt>
            <dd>{String(p.catalog_id || id)}</dd>
            <dt>Published fault name</dt>
            <dd>{p.source_name || 'Not supplied in source'}</dd>
            <dt>Mapped segment length</dt>
            <dd>{p.mapped_length_km?.toFixed(1)} km</dd>
            <dt>Reported movement</dt>
            <dd>{p.slip_type || 'Not supplied'}</dd>
            <dt>Source group / system</dt>
            <dd>{p.fault_system_name || 'Not supplied for this segment'}</dd>
            <dt>Activity</dt>
            <dd>Included in active-fault compilation; activity age not supplied</dd>
            <dt>Mapping scale / accuracy</dt>
            <dd>
              {p.accuracy
                ? '1:' + String(p.accuracy) + ' mapping scale'
                : 'Not supplied; no parcel-level precision established'}
            </dd>
          </dl>
          <p className="inspector-note">
            Sinistral: left-lateral; dextral: right-lateral. Reverse: shortening; normal: extension. Combined
            names describe oblique movement. Labels describe compiled kinematics, not current movement
            measurements.
          </p>
          {mode === 'advanced' && (
            <details>
              <summary>Published attributes · unmodified values</summary>
              <dl className="inspector-details">
                {Object.entries(p)
                  .filter(
                    ([k]) =>
                      ![
                        'name',
                        'source_name',
                        'fault_system_name',
                        'name_status',
                        'name_source_field',
                        'map_label',
                        'segment_id',
                        'movement_class',
                        'mapped_length_km',
                      ].includes(k)
                  )
                  .map(([k, v]) => (
                    <div className="detail-pair" key={k}>
                      <dt>{k.replaceAll('_', ' ')}</dt>
                      <dd>{v == null || String(v) === 'None' ? 'Not supplied' : String(v)}</dd>
                    </div>
                  ))}
              </dl>
              <p>
                GEM tuples use (most likely, minimum, maximum). Rate fields use mm/year; missing bounds are
                unknown. An individual rate is not a rupture date.
              </p>
            </details>
          )}
          <details>
            <summary>Nearby reference places</summary>
            <p>
              Settlements within 25 km of the mapped trace · Natural Earth public-domain reference
              coordinates. This is not a complete municipality inventory.
            </p>
            {d.nearby_places?.length ? (
              d.nearby_places.map((place, i) => (
                <p key={i}>
                  {place.name} · {place.trace_distance_km.toFixed(1)} km
                </p>
              ))
            ) : (
              <p>No nearby place is represented in this reference gazetteer.</p>
            )}
          </details>
          <details>
            <summary>Nearby recorded earthquakes</summary>
            <p>{d.definition}</p>
            <p>{d.matched_count} matching observations in the checked sample.</p>
            {d.events.slice(0, 10).map((e) => (
              <a className="fault-event" href={e.url} key={e.id} target="_blank" rel="noreferrer">
                M{e.magnitude.toFixed(1)} · {e.time.slice(0, 10)} · {e.trace_distance_km.toFixed(1)} km from
                trace
              </a>
            ))}
          </details>
          <details>
            <summary>Studies, source & limitations</summary>
            <p>
              GEM: Styron & Pagani (2020), doi:10.1177/8755293020944182. Constituent publications and mapping
              dates vary; original identifiers and attributes are retained. Philippine constituent
              compilation: Peñarubia et al. (2019).
            </p>
            <p>
              Source publication: {d.metadata.publication}. Acquired: {d.metadata.downloaded_at.slice(0, 10)}.{' '}
              {d.metadata.license}.
            </p>
            <a
              href="https://github.com/GEMScienceTools/gem-global-active-faults"
              target="_blank"
              rel="noreferrer"
            >
              Dataset and full scientific references ↗
            </a>
            <p>{d.limitations}</p>
            <p>
              Historical rupture, paleoseismic observations, recurrence intervals and slip rates are
              unavailable unless explicitly recorded above. No next-rupture date is estimated.
            </p>
            <a href="https://hazardhunter.georisk.gov.ph/" target="_blank" rel="noreferrer">
              Official PHIVOLCS / GeoRiskPH resource ↗
            </a>
          </details>
        </>
      ) : null}
    </section>
  );
}
