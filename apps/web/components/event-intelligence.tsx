'use client';
import { useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import type { Event } from './types';
type Product = {
  type: string;
  name: string;
  available: boolean;
  source_versions: number;
  withdrawn_versions: number;
  truncated: boolean;
  versions: {
    source: string;
    code: string;
    id: string;
    updated_at: string | null;
    status: string;
    provider_weight: number | null;
    properties: Record<string, unknown>;
    links: { name: string; url: string; content_type: string; bytes: number | null }[];
  }[];
};
type Intelligence = {
  available: boolean;
  stale?: boolean;
  reason?: string;
  products: Product[];
  metadata?: {
    downloaded_at: string;
    provider_updated_at: string;
    provider: string;
    sha256: string;
    source_url: string;
    license: string;
  };
  revisions: {
    items: {
      id: string;
      received_at: string;
      provider_updated_at: string | null;
      origin_time: string | null;
      magnitude: number | null;
      magnitude_type: string | null;
      depth_km: number | null;
      status: string;
      latitude: number | null;
      longitude: number | null;
      provider: string;
    }[];
    meaning: string;
    limit_reached: boolean;
  };
  limitations: string;
};
const date = (value?: string | null) =>
  value ? value.slice(0, 19).replace('T', ' ') + ' UTC' : 'Not supplied';
export function EventIntelligence({ event }: { event: Event }) {
  const [open, setOpen] = useState(false);
  const q = useQuery({
    queryKey: ['event-products', event.id],
    enabled: open,
    queryFn: async () => {
      const r = await fetch('/api/earthquakes/' + encodeURIComponent(event.id) + '/products');
      if (!r.ok) throw Error('Event intelligence unavailable. Check catalog connectivity.');
      return r.json() as Promise<Intelligence>;
    },
    staleTime: 300000,
    retry: false,
  });
  return (
    <section className="event-intelligence" aria-label="Event intelligence">
      <h3>Event story</h3>
      <p>
        The catalog records a magnitude {event.magnitude.toFixed(1)} {event.magnitude_type || ''} earthquake
        near {event.place} at {date(event.time)}.{' '}
        {event.depth == null
          ? 'Its depth is not reported in this local record.'
          : `Its reported origin is ${event.depth.toFixed(1)} km beneath the surface.`}{' '}
        Magnitude describes the source size; shaking at a particular place also depends on distance, depth and
        local ground conditions.
      </p>
      <p className="inspector-note">
        Local review status: {event.status || 'not supplied'}. Proximity to a mapped fault does not identify
        the causative fault.
      </p>
      <details onToggle={(e) => setOpen(e.currentTarget.open)}>
        <summary>Official scientific products & revision history</summary>
        {q.isFetching && <p role="status">Reading available USGS product metadata…</p>}
        {q.isError && (
          <p role="alert">
            {q.error.message} <button onClick={() => void q.refetch()}>Retry</button>
          </p>
        )}
        {q.data && (
          <>
            {(q.data.stale || !q.data.available) && (
              <p role="status">
                {q.data.stale
                  ? 'Cached scientific snapshot; current provider refresh failed.'
                  : 'Official products unavailable.'}{' '}
                {q.data.reason}
              </p>
            )}
            {q.data.metadata && (
              <p className="inspector-note">
                Metadata acquired {date(q.data.metadata.downloaded_at)}. Provider event updated{' '}
                {date(q.data.metadata.provider_updated_at)}. Contributors are named per product. These
                products may use newer or alternate source solutions than the local catalog record above.
              </p>
            )}
            {q.data.products
              .filter((p) => p.available)
              .map((p) => (
                <details key={p.type} className="scientific-product">
                  <summary>
                    {p.name} · {p.versions.length} available version{p.versions.length === 1 ? '' : 's'}
                  </summary>
                  {p.type === 'losspager' && (
                    <p>
                      Official automated PAGER impact estimates are models, not measured losses or a SeismoAI
                      damage assessment.
                    </p>
                  )}
                  {p.type === 'shakemap' && (
                    <p>
                      Official shaking estimates and source observations. Shaking is distinct from magnitude
                      and future earthquake occurrence probability.
                    </p>
                  )}
                  {p.type === 'oaf' && (
                    <p>
                      Provider-issued aftershock forecast. Its geography, thresholds and time windows must
                      match before comparison with SeismoAI experiments.
                    </p>
                  )}
                  {p.versions.map((v, i) => (
                    <div className="product-version" key={v.id || `${v.source}:${v.code}:${i}`}>
                      <dl className="inspector-details">
                        <dt>Publishing network / source code</dt>
                        <dd>
                          {v.source || 'Not supplied'} / {v.code}
                        </dd>
                        <dt>Product updated</dt>
                        <dd>{date(v.updated_at)}</dd>
                        <dt>Provider status</dt>
                        <dd>{v.status || 'Not supplied'}</dd>
                      </dl>
                      {v.links.length ? (
                        <details>
                          <summary>Official product files</summary>
                          {v.links.map((link) => (
                            <p key={link.url}>
                              <a href={link.url} target="_blank" rel="noreferrer">
                                {link.name || link.content_type} ↗
                              </a>
                              {link.bytes != null && <small> · {(link.bytes / 1024).toFixed(0)} KiB</small>}
                            </p>
                          ))}
                        </details>
                      ) : (
                        <p>No downloadable official file link supplied for this version.</p>
                      )}
                      <details>
                        <summary>Published scientific attributes</summary>
                        <dl className="inspector-details">
                          {Object.entries(v.properties).map(([key, value]) => (
                            <div className="detail-pair" key={key}>
                              <dt>{key}</dt>
                              <dd>{value == null ? 'Not supplied' : String(value)}</dd>
                            </div>
                          ))}
                        </dl>
                      </details>
                    </div>
                  ))}
                  {p.truncated && (
                    <p>
                      Version list bounded; {p.source_versions} source versions are recorded in the preserved
                      metadata snapshot.
                    </p>
                  )}
                  {!!p.withdrawn_versions && (
                    <p>{p.withdrawn_versions} withdrawn version(s) excluded from current product details.</p>
                  )}
                </details>
              ))}
            {!q.data.products.some((p) => p.type === 'oaf' && p.available) && (
              <p>No official aftershock forecast is present in this acquired product snapshot.</p>
            )}
            {!q.data.products.some((p) => p.available) && (
              <p>No current products were supplied in this snapshot.</p>
            )}
            <details>
              <summary>Locally observed origin revision timeline</summary>
              <p>{q.data.revisions.meaning}</p>
              {q.data.revisions.items.map((r) => (
                <div className="product-version" key={r.id}>
                  <strong>Acquired {date(r.received_at)}</strong>
                  <p>
                    M{r.magnitude ?? 'unknown'} {r.magnitude_type || ''} · depth {r.depth_km ?? 'unknown'} km
                    · {r.status || 'unreported status'} · {r.provider}
                  </p>
                  <p className="mono">
                    {r.latitude ?? 'unknown'}°, {r.longitude ?? 'unknown'}°
                  </p>
                  <p>
                    Origin {date(r.origin_time)}. Provider update {date(r.provider_updated_at)}.
                  </p>
                </div>
              ))}
              {q.data.revisions.limit_reached && (
                <p>Latest 100 locally observed versions; older source records remain preserved.</p>
              )}
            </details>
            <p className="inspector-note">{q.data.limitations}</p>
            <a href="https://earthquake.usgs.gov/data/products/" target="_blank" rel="noreferrer">
              USGS product definitions and interpretation ↗
            </a>
          </>
        )}
      </details>
    </section>
  );
}
