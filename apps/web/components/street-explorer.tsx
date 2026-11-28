'use client';
import { useCallback, useEffect, useMemo, useRef, useState } from 'react';
import dynamic from 'next/dynamic';
import Link from 'next/link';
import { useQuery } from '@tanstack/react-query';
import type { FeatureCollection } from 'geojson';
import type { Event } from './types';
import { FaultInformation } from './fault-information';
import {
  discoverNearby,
  mapillaryToken,
  providers,
  type StreetImage,
  type StreetPoint,
  type ImageryResult,
} from './street-providers';
const MapillaryViewer = dynamic(
  () => import('./street-mapillary-viewer').then((m) => m.StreetMapillaryViewer),
  { ssr: false, loading: () => <p>Starting the interactive imagery viewer…</p> }
);
const Panorama = dynamic(() => import('./street-panorama').then((m) => m.StreetPanorama), { ssr: false });
type LocalEvent = Event & { epicentral_distance_km: number; direction: string };
type Profile = {
  query: StreetPoint & {
    radius_km: number;
    minimum_magnitude: number;
    start: string;
    end: string;
    days: number;
    fault_inventory: string;
  };
  generated_at: string;
  data_hash: string;
  count: number;
  candidate_limit_reached: boolean;
  events: LocalEvent[];
  largest: LocalEvent | null;
  latest: LocalEvent | null;
  recent_30d_count: number;
  historical_expected_30d: number | null;
  recorded_rate_ratio: number | null;
  magnitude_distribution: { minimum: number; count: number }[];
  depth_distribution: Record<string, number>;
  faults: {
    items: {
      id: string;
      name: string;
      distance_km: number;
      direction: string;
      bearing: number;
      movement?: string;
      nearest_point: number[];
    }[];
    method: string;
    limitations: string;
  };
  plates: { name: string; code: string }[];
  plate_boundary: { distance_km: number; meaning: string } | null;
  forecast: {
    available: boolean;
    reason?: string;
    scope?: string;
    model_version?: string;
    issued_at?: string;
    expires_at?: string;
    input_cutoff?: string;
    horizon_days?: number;
    magnitude_threshold?: number;
    validation?: string;
    limitations?: string;
    cell?: {
      bounds: number[];
      probability: number;
      expected_count: number;
      baseline_probability?: number;
      probability_interval95: number[] | null;
    };
  };
  hazard: { available: boolean; reason: string };
  geometry: FeatureCollection;
  sources: { name: string; url: string }[];
  limitations: string[];
};
type Section = {
  start_latitude: number;
  start_longitude: number;
  end_latitude: number;
  end_longitude: number;
  width_km: number;
};
type Props = {
  target: StreetPoint;
  contextEvent?: Event;
  clickedImage?: string;
  selectedFault?: string;
  inventory: string;
  onExit: (point: StreetPoint) => void;
  onLocation: (point: StreetPoint, fromImage?: boolean) => void;
  onGeometry: (data: FeatureCollection) => void;
  onCoverage: (images: StreetImage[]) => void;
  onFit: () => void;
  onHeading: (point: StreetPoint, heading: number | null) => void;
  onFault: (id: string | undefined) => void;
  onSection?: (section: Section) => void;
};
const coordinate = (p: StreetPoint) => `${p.latitude.toFixed(5)}°, ${p.longitude.toFixed(5)}°`;
async function get<T>(path: string, signal?: AbortSignal): Promise<T> {
  const r = await fetch(path, { signal });
  if (!r.ok)
    throw Error('The request could not be completed. Check the API, limits or input values and retry.');
  return r.json();
}

function Perspective({ image }: { image: StreetImage }) {
  const [zoom, setZoom] = useState(1);
  const [failed, setFailed] = useState(false);
  const dragging = useRef<{ x: number; y: number; left: number; top: number } | null>(null);
  return (
    <div className="street-perspective" aria-label="Street perspective photograph">
      <div
        className="street-photo-scroll"
        tabIndex={0}
        aria-label="Pan and zoom the perspective photograph"
        onPointerDown={(e) => {
          dragging.current = {
            x: e.clientX,
            y: e.clientY,
            left: e.currentTarget.scrollLeft,
            top: e.currentTarget.scrollTop,
          };
          e.currentTarget.setPointerCapture(e.pointerId);
        }}
        onPointerMove={(e) => {
          const d = dragging.current;
          if (d) {
            e.currentTarget.scrollLeft = d.left + d.x - e.clientX;
            e.currentTarget.scrollTop = d.top + d.y - e.clientY;
          }
        }}
        onPointerUp={() => {
          dragging.current = null;
        }}
        onPointerCancel={() => {
          dragging.current = null;
        }}
      >
        {/* Provider-blurred image loads directly on request; no Next image proxy or server redistribution. */}
        {/* eslint-disable-next-line @next/next/no-img-element */}
        <img
          src={image.image_url}
          alt={`Dated street photograph from ${image.provider}, ${image.creator}`}
          style={{ width: `${zoom * 100}%`, maxWidth: 'none' }}
          referrerPolicy="no-referrer"
          draggable={false}
          onError={() => setFailed(true)}
        />
        {failed && (
          <p className="street-viewer-error" role="alert">
            The provider photograph could not load. Choose another frame; the map and scientific context
            remain available.
          </p>
        )}
      </div>
      <label className="street-photo-zoom">
        Photograph zoom{' '}
        <input
          type="range"
          min="1"
          max="3"
          step="0.25"
          value={zoom}
          onChange={(e) => setZoom(Number(e.target.value))}
        />
      </label>
      <p className="street-photo-kind">
        {image.panorama
          ? 'Panoramic source · static preview in this provider adapter'
          : 'Perspective photograph · limited field of view; not a 360° panorama'}
      </p>
    </div>
  );
}

export function StreetExplorer({
  target,
  contextEvent,
  clickedImage,
  selectedFault,
  inventory,
  onExit,
  onLocation,
  onGeometry,
  onCoverage,
  onFit,
  onHeading,
  onFault,
  onSection,
}: Props) {
  const [provider, setProvider] = useState('auto');
  const [image, setImage] = useState<StreetImage | null>(null);
  const [candidate, setCandidate] = useState<StreetImage | null>(null);
  const [sequence, setSequence] = useState<StreetImage[]>([]);
  const [sequenceMessage, setSequenceMessage] = useState('');
  const [bearing, setBearing] = useState<number | null>(null);
  const [tab, setTab] = useState('location');
  const [radius, setRadius] = useState('50');
  const [days, setDays] = useState('3650');
  const [minimum, setMinimum] = useState('4.5');
  const [collapsed, setCollapsed] = useState(false);
  const [width, setWidth] = useState(370);
  const [question, setQuestion] = useState('What is the nearest mapped fault?');
  const [answer, setAnswer] = useState<{ paragraphs: string[]; query: unknown; data_hash: string } | null>(
    null
  );
  const [actionError, setActionError] = useState('');
  const [pending, setPending] = useState(false);
  const [address, setAddress] = useState('');
  const [places, setPlaces] = useState<(StreetPoint & { name: string })[]>([]);
  const [savedPlaces, setSavedPlaces] = useState<(StreetPoint & { name: string })[]>([]);
  const addressAbort = useRef<AbortController | null>(null);
  useEffect(() => {
    try {
      const rows = JSON.parse(localStorage.getItem('seismoai-locations') || '[]');
      if (Array.isArray(rows))
        queueMicrotask(() =>
          setSavedPlaces(
            rows
              .filter(
                (p) =>
                  typeof p.name === 'string' &&
                  Number.isFinite(p.latitude) &&
                  Number.isFinite(p.longitude) &&
                  Math.abs(p.latitude) <= 90 &&
                  Math.abs(p.longitude) <= 180
              )
              .slice(0, 50)
          )
        );
    } catch {
      /* Local preferences unavailable. */
    }
    return () => addressAbort.current?.abort();
  }, []);
  const [sectionBearing, setSectionBearing] = useState('90');
  const [sectionLength, setSectionLength] = useState('300');
  const [sectionWidth, setSectionWidth] = useState('50');
  const root = useRef<HTMLDivElement>(null);
  const openedImage = useRef(false);
  useEffect(() => {
    root.current?.querySelector('.street-panel-content')?.scrollTo(0, 0);
  }, [tab]);
  useEffect(() => {
    const element = root.current?.querySelector('.street-toolbar');
    const parent = root.current?.parentElement;
    if (!element || !parent) return;
    const resize = new ResizeObserver(() =>
      parent.style.setProperty('--street-toolbar-height', element.getBoundingClientRect().height + 'px')
    );
    resize.observe(element);
    return () => {
      resize.disconnect();
      parent.style.removeProperty('--street-toolbar-height');
    };
  }, []);
  const sequenceAbort = useRef<AbortController | null>(null);
  useEffect(() => () => sequenceAbort.current?.abort(), []);
  const search = useQuery({
    queryKey: ['street-images', target.latitude, target.longitude, provider, clickedImage],
    queryFn: async ({ signal }) => {
      if (clickedImage) {
        const [providerId, id] = clickedImage.split(':');
        const source = providers[providerId as keyof typeof providers];
        if (source) {
          const value = await source.getImageMetadata(id, signal);
          return {
            images: [value],
            results: [{ provider: providerId, status: 'available', images: [value] }] as ImageryResult[],
          };
        }
      }
      return discoverNearby(target, provider, signal);
    },
    staleTime: 300000,
    gcTime: 300000,
    retry: false,
    refetchOnWindowFocus: false,
  });
  useEffect(() => {
    onCoverage(search.data?.images || []);
  }, [search.data, onCoverage]);
  // Opening a result is explicit: no unseen image location is used for geological queries.
  useEffect(() => {
    queueMicrotask(() => {
      openedImage.current = false;
      setImage(null);
      setCandidate(null);
      setSequence([]);
      setAnswer(null);
      setBearing(null);
    });
  }, [target.latitude, target.longitude, provider, clickedImage]);
  const position = image || target;
  const params = useMemo(
    () =>
      new URLSearchParams({
        latitude: String(position.latitude),
        longitude: String(position.longitude),
        radius_km: radius,
        days,
        minimum,
        inventory,
      }),
    [position.latitude, position.longitude, radius, days, minimum, inventory]
  );
  const profileIdentity = params.toString();
  const [lookupParams, setLookupParams] = useState(profileIdentity);
  const answerAbort = useRef<AbortController | null>(null);
  useEffect(() => {
    answerAbort.current?.abort();
    queueMicrotask(() => setAnswer(null));
    const timer = setTimeout(() => setLookupParams(profileIdentity), 500);
    return () => {
      clearTimeout(timer);
      answerAbort.current?.abort();
    };
  }, [profileIdentity]);
  const profile = useQuery({
    enabled: lookupParams === profileIdentity,
    queryKey: ['street-profile', lookupParams],
    queryFn: ({ signal }) => get<Profile>('/api/street/profile?' + lookupParams, signal),
    staleTime: 300000,
    gcTime: 300000,
    retry: false,
    refetchOnWindowFocus: false,
  });
  const d = lookupParams === profileIdentity ? profile.data : undefined;
  useEffect(() => {
    onGeometry(d?.geometry || { type: 'FeatureCollection', features: [] });
  }, [d, onGeometry]);
  useEffect(() => {
    onHeading(
      position,
      image?.provider === 'panoramax' && image.panorama ? null : (bearing ?? image?.heading ?? null)
    );
  }, [
    position.latitude,
    position.longitude,
    bearing,
    image?.heading,
    image?.provider,
    image?.panorama,
    onHeading,
    position,
  ]);
  const showImage = useCallback(
    (v: StreetImage) => {
      if (!openedImage.current && window.matchMedia('(max-width:760px)').matches) setCollapsed(true);
      openedImage.current = true;
      setImage(v);
      setBearing(v.provider === 'panoramax' && v.panorama ? null : v.heading);
      onLocation(v, true);
    },
    [onLocation]
  );
  const nativeImage = useCallback(
    (v: StreetImage) => {
      setImage(v);
      onLocation(v, true);
    },
    [onLocation]
  );
  useEffect(() => {
    if (clickedImage && search.data?.images[0]) queueMicrotask(() => showImage(search.data.images[0]));
  }, [clickedImage, search.data, showImage]);
  useEffect(() => {
    if (selectedFault) queueMicrotask(() => setTab('faults'));
  }, [selectedFault]);
  const nav = image
    ? providers[image.provider].getNavigationOptions(
        image,
        sequence.length ? sequence : search.data?.images || []
      )
    : {};
  async function loadSequence() {
    if (!image) return;
    sequenceAbort.current?.abort();
    const controller = new AbortController();
    sequenceAbort.current = controller;
    setSequenceMessage('Loading bounded sequence metadata…');
    try {
      const result = await providers[image.provider].getImageSequence(image, controller.signal);
      setSequence(result.images);
      setSequenceMessage(
        `${result.images.length} frames in this bounded page${result.has_more ? '; additional provider pages exist' : ''}. Missing frame continuity is not inferred.`
      );
    } catch {
      if (!controller.signal.aborted)
        setSequenceMessage('Sequence unavailable. Nearby images and the map remain usable.');
    }
  }
  async function ask() {
    answerAbort.current?.abort();
    const controller = new AbortController();
    answerAbort.current = controller;
    setPending(true);
    setActionError('');
    try {
      const result = await get<NonNullable<typeof answer>>(
        '/api/street/assistant?' +
          params +
          '&question=' +
          encodeURIComponent(question) +
          (bearing !== null ? '&bearing=' + bearing : ''),
        controller.signal
      );
      if (!controller.signal.aborted) setAnswer(result);
    } catch {
      if (!controller.signal.aborted)
        setActionError('The scientific answer is unavailable. Retry after the location profile loads.');
    } finally {
      setPending(false);
    }
  }
  async function openSection() {
    setPending(true);
    try {
      const section = await get<Section>(
        '/api/street/section?' +
          new URLSearchParams({
            latitude: String(position.latitude),
            longitude: String(position.longitude),
            bearing: sectionBearing,
            length_km: sectionLength,
            width_km: sectionWidth,
          })
      );
      onSection?.(section);
    } catch {
      setActionError('Section coordinates could not be generated. Check the direction, length and width.');
    } finally {
      setPending(false);
    }
  }
  const offset = useQuery({
    queryKey: ['street-target-offset', target.latitude, target.longitude, image?.latitude, image?.longitude],
    enabled: !!image,
    queryFn: ({ signal }) =>
      get<{ distance_km: number }>(
        '/api/analysis/distance?' +
          new URLSearchParams({
            a_lat: String(target.latitude),
            a_lon: String(target.longitude),
            b_lat: String(image!.latitude),
            b_lon: String(image!.longitude),
          }),
        signal
      ),
    staleTime: 300000,
  });
  const eventOffset = useQuery({
    queryKey: ['street-event-offset', contextEvent?.id, position.latitude, position.longitude],
    enabled: !!contextEvent,
    queryFn: ({ signal }) =>
      get<{ distance_km: number }>(
        '/api/analysis/distance?' +
          new URLSearchParams({
            a_lat: String(position.latitude),
            a_lon: String(position.longitude),
            b_lat: String(contextEvent!.latitude),
            b_lon: String(contextEvent!.longitude),
          }),
        signal
      ),
    staleTime: 300000,
  });
  const comparisonOffset = useQuery({
    queryKey: ['street-comparison-offset', image?.id, candidate?.id],
    enabled: !!image && !!candidate,
    queryFn: ({ signal }) =>
      get<{ distance_km: number }>(
        '/api/analysis/distance?' +
          new URLSearchParams({
            a_lat: String(image!.latitude),
            a_lon: String(image!.longitude),
            b_lat: String(candidate!.latitude),
            b_lon: String(candidate!.longitude),
          }),
        signal
      ),
    staleTime: 300000,
  });
  return (
    <div
      ref={root}
      className={
        'street-explorer ' +
        (image ? 'has-imagery' : 'discovery') +
        (collapsed ? ' street-panel-collapsed' : '')
      }
      style={{ '--street-panel-width': width + 'px' } as React.CSSProperties}
      aria-label="SeismoAI Street Explorer"
      data-image-id={image?.id || ''}
      data-image-provider={image?.provider || ''}
      onKeyDown={(e) => {
        if ((e.target as HTMLElement).matches('input,select,textarea')) return;
        if (e.key === 'Escape') onExit(position);
        if (image && image.provider !== 'mapillary' && e.key === 'ArrowLeft' && nav.previous)
          showImage(nav.previous);
        if (image && image.provider !== 'mapillary' && e.key === 'ArrowRight' && nav.next)
          showImage(nav.next);
      }}
    >
      <div className="street-toolbar">
        <button onClick={() => onExit(position)}>← Exit Street Explorer</button>
        <strong>Street Explorer</strong>
        <select
          aria-label="Street imagery provider"
          value={provider}
          onChange={(e) => setProvider(e.target.value)}
        >
          <option value="auto">Auto · free providers</option>
          <option value="mapillary">Mapillary</option>
          <option value="kartaview">KartaView</option>
          <option value="panoramax">Panoramax</option>
        </select>
        <span className="mono">{coordinate(position)}</span>
        <button onClick={() => setCollapsed(!collapsed)} aria-expanded={!collapsed}>
          Scientific information
        </button>
        <button
          onClick={() => {
            if (document.fullscreenElement) void document.exitFullscreen();
            else void root.current?.parentElement?.requestFullscreen();
          }}
        >
          Full screen
        </button>
      </div>
      <details className="street-minimap-legend">
        <summary>Overhead map · legend</summary>
        Cyan points: photographs / current position. Amber dots: local filtered epicenters. Amber line:
        shortest fault distance; hollow endpoint: nearest mapped trace. Dashed cyan: analysis radius, not a
        hazard boundary. Fault colors retain the selected inventory.
        <button onClick={onFit}>Fit scientific context</button>
      </details>
      <div className="street-viewing-area">
        {image ? (
          <>
            <div className="street-image-stage">
              {image.provider === 'mapillary' ? (
                <MapillaryViewer image={image} onImage={nativeImage} onBearing={setBearing} />
              ) : image.panorama && image.projection === 'equirectangular' ? (
                <Panorama key={image.id} image={image} />
              ) : (
                <Perspective key={image.id} image={image} />
              )}
              {candidate && candidate.id !== image.id && (
                <div className="street-compare-photo">
                  {/* eslint-disable-next-line @next/next/no-img-element */}
                  <img
                    src={candidate.image_url}
                    alt={`Comparison photograph captured ${candidate.captured_at || 'date unavailable'}`}
                    referrerPolicy="no-referrer"
                  />
                  <p>
                    {candidate.captured_at || 'Capture date unavailable'} · {coordinate(candidate)} · heading{' '}
                    {candidate.heading ?? 'unknown'}°. Exact offset from this image:{' '}
                    {comparisonOffset.data
                      ? (comparisonOffset.data.distance_km * 1000).toFixed(1) + ' m'
                      : 'calculating…'}
                  </p>
                  <p>
                    Different positions, dates and camera views are not proof of earthquake damage or
                    structural safety.
                  </p>
                  <a href={candidate.source_url} target="_blank" rel="noreferrer">
                    {candidate.attribution}
                  </a>{' '}
                  ·{' '}
                  <a href={candidate.license_url} target="_blank" rel="noreferrer">
                    License
                  </a>
                  <button onClick={() => setCandidate(null)}>Close comparison</button>
                </div>
              )}
            </div>
            <div className="street-image-caption">
              <strong>Captured {image.captured_at || 'date unavailable'}</strong>
              <span>{image.capture_timezone}</span>
              <a href={image.source_url} target="_blank" rel="noreferrer">
                {image.attribution} ↗
              </a>
              <a href={image.license_url} target="_blank" rel="noreferrer">
                License
              </a>
              <span>
                {bearing == null
                  ? 'Absolute viewing direction unavailable'
                  : `Viewing bearing ${bearing.toFixed(0)}°`}
              </span>
            </div>
            <div className="street-sequence-controls">
              <button disabled={!nav.previous} onClick={() => nav.previous && showImage(nav.previous)}>
                ← Previous frame
              </button>
              <button disabled={!nav.next} onClick={() => nav.next && showImage(nav.next)}>
                Next frame →
              </button>
              <button onClick={() => void loadSequence()}>Load sequence frames</button>
              <button
                onClick={() => {
                  setProvider(provider === 'panoramax' ? 'kartaview' : 'panoramax');
                  setImage(null);
                }}
              >
                Try another free provider
              </button>
              <button
                onClick={() => {
                  setImage(null);
                  setCandidate(null);
                }}
              >
                Choose another photograph
              </button>
              <span>{sequenceMessage}</span>
            </div>
          </>
        ) : (
          <div className="street-discovery-message">
            <p>
              Select a map point, enter coordinates or open a search result. Only available, validated imagery
              is listed; scientific analysis works independently of photographs.
            </p>
            <p>
              Street images are historical photographs, never live footage. Searches send only coordinates to
              the selected public imagery services.
            </p>
          </div>
        )}
      </div>
      {!collapsed && (
        <aside className="street-information" aria-label="Street scientific information">
          <div
            className="street-panel-resizer"
            role="separator"
            aria-orientation="vertical"
            aria-label="Resize Street information"
            tabIndex={0}
            onKeyDown={(e) => {
              if (e.key === 'ArrowLeft') setWidth(Math.min(560, width + 20));
              if (e.key === 'ArrowRight') setWidth(Math.max(320, width - 20));
            }}
            onPointerDown={(e) => {
              const start = e.clientX,
                original = width;
              const move = (event: PointerEvent) =>
                setWidth(Math.max(320, Math.min(560, original + start - event.clientX)));
              const finish = () => {
                window.removeEventListener('pointermove', move);
                window.removeEventListener('pointerup', finish);
              };
              window.addEventListener('pointermove', move);
              window.addEventListener('pointerup', finish, { once: true });
            }}
          />
          <div role="tablist" aria-label="Street information tabs" className="street-information-tabs">
            {['location', 'earthquakes', 'faults', 'hazard', 'forecast', 'learn'].map((v) => (
              <button role="tab" aria-selected={tab === v} key={v} onClick={() => setTab(v)}>
                {v[0].toUpperCase() + v.slice(1)}
              </button>
            ))}
          </div>
          <div className="street-panel-content">
            {tab === 'location' && (
              <>
                <form
                  className="street-address-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    addressAbort.current?.abort();
                    const c = new AbortController();
                    addressAbort.current = c;
                    setActionError('');
                    get<{ items: (StreetPoint & { name: string })[] }>(
                      '/api/geocode?q=' + encodeURIComponent(address),
                      c.signal
                    )
                      .then((r) => setPlaces(r.items))
                      .catch(() => {
                        if (!c.signal.aborted)
                          setActionError(
                            'Address provider unavailable or throttled. Use coordinates or saved locations.'
                          );
                      });
                  }}
                >
                  <label>
                    Street, city or address
                    <input
                      aria-label="Street address search"
                      minLength={3}
                      maxLength={160}
                      required
                      value={address}
                      onChange={(e) => setAddress(e.target.value)}
                    />
                  </label>
                  <button>Search public addresses</button>
                  <small>
                    Submitted query sent to Nominatim; no external autocomplete. © OpenStreetMap contributors.
                  </small>
                </form>
                {places.map((p, i) => (
                  <button
                    className="street-address-result"
                    key={i}
                    onClick={() => {
                      setPlaces([]);
                      onLocation({ latitude: p.latitude, longitude: p.longitude });
                    }}
                  >
                    {p.name}
                  </button>
                ))}
                {savedPlaces.length > 0 && (
                  <label>
                    Saved local locations
                    <select
                      aria-label="Street saved location"
                      defaultValue=""
                      onChange={(e) => {
                        const p = savedPlaces[Number(e.target.value)];
                        if (p) onLocation({ latitude: p.latitude, longitude: p.longitude });
                      }}
                    >
                      <option value="" disabled>
                        Select a saved coordinate
                      </option>
                      {savedPlaces.map((p, i) => (
                        <option key={i} value={i}>
                          {p.name}
                        </option>
                      ))}
                    </select>
                    <small>Labels stay local. Only selected coordinates are sent for imagery.</small>
                  </label>
                )}
                <form
                  className="street-coordinate-form"
                  onSubmit={(e) => {
                    e.preventDefault();
                    const form = new FormData(e.currentTarget);
                    const latitude = Number(form.get('latitude')),
                      longitude = Number(form.get('longitude'));
                    onLocation({ latitude, longitude });
                  }}
                >
                  <label>
                    Latitude
                    <input
                      key={'lat' + target.latitude}
                      name="latitude"
                      aria-label="Street latitude"
                      type="number"
                      min="-90"
                      max="90"
                      step="any"
                      required
                      defaultValue={target.latitude}
                    />
                  </label>
                  <label>
                    Longitude
                    <input
                      key={'lon' + target.longitude}
                      name="longitude"
                      aria-label="Street longitude"
                      type="number"
                      min="-180"
                      max="180"
                      step="any"
                      required
                      defaultValue={target.longitude}
                    />
                  </label>
                  <button>Find imagery here</button>
                </form>
                <p className="inspector-note">
                  Submitted location {coordinate(target)}.{' '}
                  {image
                    ? `Analysis uses displayed image ${coordinate(image)}; its recorded position may differ. Geographic accuracy: ${image.accuracy_m == null ? 'not quantified by this metadata' : image.accuracy_m + ' m (provider reported)'}.`
                    : 'Analysis currently uses the submitted coordinate.'}
                </p>
                {image && offset.data && (
                  <p className="inspector-note">
                    Image location is {(offset.data.distance_km * 1000).toFixed(0)} m from the submitted point
                    (WGS84 surface distance). Positioning uncertainty is separate.
                  </p>
                )}
              </>
            )}
            <div className="street-analysis-filters">
              <label>
                Radius (km)
                <input
                  aria-label="Street analysis radius"
                  list="street-radii"
                  type="number"
                  min="1"
                  max="200"
                  value={radius}
                  onChange={(e) => {
                    const n = Number(e.target.value);
                    if (n >= 1 && n <= 200) setRadius(e.target.value);
                  }}
                />
              </label>
              <datalist id="street-radii">
                {[1, 5, 10, 25, 50, 100].map((v) => (
                  <option key={v} value={v} />
                ))}
              </datalist>
              <label>
                Catalog period
                <select
                  aria-label="Street catalog period"
                  value={days}
                  onChange={(e) => setDays(e.target.value)}
                >
                  <option value="30">30 days</option>
                  <option value="365">1 year</option>
                  <option value="3650">10 years</option>
                  <option value="36525">100 years</option>
                </select>
              </label>
              <label>
                Minimum magnitude
                <select
                  aria-label="Street minimum magnitude"
                  value={minimum}
                  onChange={(e) => setMinimum(e.target.value)}
                >
                  {[2.5, 3, 4, 4.5, 5, 6, 7].map((v) => (
                    <option key={v} value={v}>
                      M{v}+
                    </option>
                  ))}
                </select>
              </label>
            </div>
            {(!d || profile.isFetching) && !profile.isError && (
              <p role="status">Calculating bounded WGS84 location context…</p>
            )}
            {profile.isError && (
              <p role="alert">
                {profile.error.message}
                <button onClick={() => void profile.refetch()}>Retry analysis</button>
              </p>
            )}
            {d && (
              <p className="inspector-note mono">
                {d.query.start.slice(0, 10)} – {d.query.end.slice(0, 10)} UTC · M{d.query.minimum_magnitude}+
                · {d.query.radius_km} km.{' '}
                {d.candidate_limit_reached
                  ? 'Candidate budget reached; statistics describe a bounded sample.'
                  : 'Acquired catalog records, not a complete census.'}
              </p>
            )}
            {tab === 'location' && (
              <>
                <h3>Available street imagery</h3>
                {!mapillaryToken && (
                  <details className="street-token-setup">
                    <summary>Mapillary: free client token setup</summary>
                    <p>
                      Create your own free Mapillary account and register an application at{' '}
                      <a
                        href="https://www.mapillary.com/dashboard/developers"
                        target="_blank"
                        rel="noreferrer"
                      >
                        Mapillary developers
                      </a>
                      . Use the browser client token, never an app secret or personal user token.
                    </p>
                    <code>NEXT_PUBLIC_MAPILLARY_ACCESS_TOKEN=</code>
                    <p>
                      Set it in the root .env for Docker, then rebuild web. Native Next.js uses
                      apps/web/.env.local. Full instructions: FREE_SERVICES.md. KartaView needs no account.
                    </p>
                  </details>
                )}
                {search.isFetching && <p role="status">Checking a bounded imagery sample…</p>}
                {search.isError && (
                  <p role="alert">Imagery lookup failed; the scientific map remains available.</p>
                )}
                {search.data?.results.map((r) => (
                  <p className="inspector-note" key={r.provider}>
                    {r.provider}: {r.status.replace('_', ' ')} ·{' '}
                    {r.reason || `${r.images.length} validated image positions`}
                  </p>
                ))}
                {search.data && !search.data.images.length && (
                  <p role="status">
                    No usable photographs returned by this bounded search. Continue with the detailed
                    geographic map and local scientific information; this is not evidence of worldwide
                    provider coverage.
                  </p>
                )}
                <div className="street-image-results">
                  {search.data?.images.map((v) => (
                    <div key={v.provider + v.id}>
                      <button onClick={() => showImage(v)} aria-pressed={image?.id === v.id}>
                        <strong>
                          {v.provider} · {v.panorama ? '360° source' : 'Perspective photograph'}
                        </strong>
                        <span>
                          Captured {v.captured_at || 'date unavailable'} · {v.distance_m?.toFixed(0) ?? '—'} m
                          from search point
                        </span>
                        <small>
                          {v.creator} · {v.location_name || coordinate(v)}
                        </small>
                      </button>
                      {v.image_url && image && image.id !== v.id && (
                        <button onClick={() => setCandidate(v)}>Compare this capture</button>
                      )}
                    </div>
                  ))}
                </div>
                {image && (
                  <p>
                    {image.location_name || 'Street/city name not supplied'} · {image.projection}. Capture
                    time is not upload time. A photograph is not a structural survey.
                  </p>
                )}
              </>
            )}
            {tab === 'earthquakes' && d && (
              <>
                {contextEvent && (
                  <section aria-label="Selected earthquake street context">
                    <h3>Selected earthquake context</h3>
                    <p>
                      M{contextEvent.magnitude} · {contextEvent.place} · {contextEvent.time}.
                    </p>
                    <p>
                      {eventOffset.data
                        ? eventOffset.data.distance_km.toFixed(2) +
                          ' km surface distance from the analysis location to its epicenter.'
                        : 'Calculating WGS84 epicentral distance…'}{' '}
                      Depth {contextEvent.depth ?? 'unavailable'} km. This distance is not a ground-shaking
                      estimate.
                    </p>
                    <Link href={'/map?event=' + encodeURIComponent(contextEvent.id)}>
                      Open recorded event and official scientific products
                    </Link>
                    <p>
                      No photo is evidence of damage or structural safety. Official ShakeMap availability must
                      be checked for this event.
                    </p>
                  </section>
                )}
                <h3>{d.count} qualifying recorded earthquakes</h3>
                <p>
                  Distances below are surface epicentral distances, not hypocentral distances or shaking
                  estimates.
                </p>
                {d.largest && (
                  <p>
                    Largest in this query: M{d.largest.magnitude} · {d.largest.place} ·{' '}
                    {d.largest.time.slice(0, 10)}.
                  </p>
                )}
                <p>
                  Recent 30-day records within the selected period: {d.recent_30d_count}.{' '}
                  {d.historical_expected_30d == null
                    ? 'Insufficient reference span for a historical rate comparison.'
                    : `Historical 30-day count expectation: ${d.historical_expected_30d.toFixed(2)}. Reporting coverage may affect this comparison; it is not a precursor assessment.`}
                </p>
                <div className="table-scroll">
                  <table>
                    <thead>
                      <tr>
                        <th>Recorded UTC</th>
                        <th>M</th>
                        <th>Depth km</th>
                        <th>Epicentral km</th>
                      </tr>
                    </thead>
                    <tbody>
                      {d.events.map((v) => (
                        <tr key={v.id}>
                          <td>
                            <a href={`/map?event=${encodeURIComponent(v.id)}`}>{v.time.slice(0, 10)}</a>
                          </td>
                          <td>{v.magnitude}</td>
                          <td>{v.depth ?? '—'}</td>
                          <td>
                            {v.epicentral_distance_km.toFixed(1)} {v.direction}
                          </td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
                <details>
                  <summary>Magnitude and depth distributions</summary>
                  {d.magnitude_distribution
                    .filter((v) => v.count)
                    .map((v) => (
                      <p key={v.minimum}>
                        M{v.minimum}–{(v.minimum + 0.5).toFixed(1)}: {v.count}
                      </p>
                    ))}
                  {Object.entries(d.depth_distribution).map(([k, v]) => (
                    <p key={k}>
                      {k.replaceAll('_', ' ')}: {v}
                    </p>
                  ))}
                </details>
              </>
            )}
            {tab === 'faults' && d && (
              <>
                <h3>Mapped fault proximity</h3>
                <p>
                  {inventory === 'philippines'
                    ? 'Dedicated Philippine constituent'
                    : 'Global GEM compilation'}{' '}
                  · incomplete mapped surface-trace inventory.
                </p>
                {d.faults.items.map((v) => (
                  <div className="street-fault-result" key={v.id}>
                    <button onClick={() => onFault(v.id)}>
                      <strong>{v.name}</strong>
                    </button>
                    <p>
                      {v.distance_km.toFixed(2)} km {v.direction} · bearing {v.bearing.toFixed(0)}° · shortest
                      distance to the actual trace.
                    </p>
                    <p>{v.movement || 'Movement classification not supplied'}</p>
                  </div>
                ))}
                {!d.faults.items.length && (
                  <p>No verified mapped trace available. Absence of faults is not inferred.</p>
                )}
                <p>{d.faults.method}</p>
                <p>{d.faults.limitations}</p>
                <h3>Tectonic context</h3>
                <p>
                  PB2002 plates:{' '}
                  {d.plates.map((p) => p.name).join(', ') || 'Unresolved in the acquired polygons'}.
                </p>
                {d.plate_boundary && (
                  <p>
                    Nearest modeled plate boundary: {d.plate_boundary.distance_km.toFixed(1)} km.{' '}
                    {d.plate_boundary.meaning}.
                  </p>
                )}
              </>
            )}
            {tab === 'hazard' && d && (
              <>
                <h3>Published hazard and ground shaking</h3>
                <p>{d.hazard.reason}</p>
                <p>
                  Occurrence probability, long-term hazard, observed shaking and hypothetical ground motion
                  have different definitions. No safe/unsafe score is assigned.
                </p>
                <a href="https://hazardhunter.georisk.gov.ph/" target="_blank" rel="noreferrer">
                  Official HazardHunterPH resources ↗
                </a>
                <p>
                  <a href="https://earthquake.usgs.gov/earthquakes/map/" target="_blank" rel="noreferrer">
                    Official USGS event and ShakeMap products ↗
                  </a>
                </p>
                <p>
                  These external resources may require their own access or terms. No site hazard or shaking
                  sample has been acquired here.
                </p>
              </>
            )}
            {tab === 'forecast' && d && (
              <>
                <h3>Regional research forecast</h3>
                <p>{d.forecast.reason || d.forecast.scope}</p>
                {d.forecast.available && d.forecast.cell && (
                  <>
                    <p>
                      {(100 * d.forecast.cell.probability).toFixed(1)}% estimated chance of ≥1 cataloged M
                      {d.forecast.magnitude_threshold}+ event in the entire archived cell over{' '}
                      {d.forecast.horizon_days} days. This does not predict an earthquake at this street.
                    </p>
                    <p>
                      Cell bounds W/S/E/N: {d.forecast.cell.bounds.join(', ')}°. Expected count{' '}
                      {d.forecast.cell.expected_count.toFixed(2)}. Baseline{' '}
                      {d.forecast.cell.baseline_probability == null
                        ? 'not supplied'
                        : (100 * d.forecast.cell.baseline_probability).toFixed(1) + '%'}
                      .
                    </p>
                    <p>
                      Issued {d.forecast.issued_at}; expires {d.forecast.expires_at}; input cutoff{' '}
                      {d.forecast.input_cutoff}. Model {d.forecast.model_version}.
                    </p>
                    <p>
                      Probability interval:{' '}
                      {d.forecast.cell.probability_interval95
                        ?.map((v) => (100 * v).toFixed(1) + '%')
                        .join(' – ') || 'not estimated'}
                      .
                    </p>
                    <p>{d.forecast.validation}</p>
                  </>
                )}
                <p>
                  {d.forecast.limitations ||
                    'No evaluated forecast is extrapolated into this region or radius.'}
                </p>
                <Link href="/forecasting">Open the existing forecast workspace</Link>
                <p>
                  Experimental research estimates, not official warnings or a statement of building safety.
                </p>
              </>
            )}
            {tab === 'learn' && (
              <>
                <h3>Ask about this coordinate</h3>
                <form
                  onSubmit={(e) => {
                    e.preventDefault();
                    void ask();
                  }}
                >
                  <label>
                    Scientific question
                    <input
                      aria-label="Street research question"
                      value={question}
                      maxLength={500}
                      onChange={(e) => setQuestion(e.target.value)}
                    />
                  </label>
                  <button disabled={pending || !d}>Explain using recorded evidence</button>
                </form>
                {answer && (
                  <div aria-label="Street research answer">
                    {answer.paragraphs.map((v) => (
                      <p key={v}>{v}</p>
                    ))}
                    <p className="mono">Evidence hash {answer.data_hash}</p>
                  </div>
                )}
                <h3>Recorded underground cross-section</h3>
                <p>
                  A separate distance-versus-depth view of observations, not an image of Earth&apos;s
                  interior.
                </p>
                <div className="street-section-config">
                  <label>
                    Bearing °
                    <input
                      aria-label="Street section bearing"
                      type="number"
                      min="0"
                      max="360"
                      value={sectionBearing}
                      onChange={(e) => setSectionBearing(e.target.value)}
                    />
                  </label>
                  <label>
                    Length km
                    <input
                      aria-label="Street section length"
                      type="number"
                      min="10"
                      max="1000"
                      value={sectionLength}
                      onChange={(e) => setSectionLength(e.target.value)}
                    />
                  </label>
                  <label>
                    Corridor km
                    <input
                      aria-label="Street section corridor"
                      type="number"
                      min="1"
                      max="250"
                      value={sectionWidth}
                      onChange={(e) => setSectionWidth(e.target.value)}
                    />
                  </label>
                </div>
                <button disabled={pending || !onSection} onClick={() => void openSection()}>
                  Open underground section here
                </button>
                <p>
                  Slab geometry and ground-motion simulation are not integrated; no fictional structures or
                  shaking values are drawn.
                </p>
                <Link href="/learn">Earthquake knowledge center</Link>
              </>
            )}
            {tab === 'faults' && selectedFault && (
              <div className="street-inline-fault">
                <FaultInformation
                  id={selectedFault}
                  reference={{ ...position }}
                  onClose={() => onFault(undefined)}
                />
              </div>
            )}
            {actionError && <p role="alert">{actionError}</p>}
            {d && (
              <details className="street-methods">
                <summary>Sources, query and limitations</summary>
                <p>
                  Generated {d.generated_at}. Data hash {d.data_hash}.
                </p>
                {d.sources.map((s) => (
                  <p key={s.url}>
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.name} ↗
                    </a>
                  </p>
                ))}
                {d.limitations.map((v) => (
                  <p key={v}>{v}</p>
                ))}
                <button
                  onClick={() => {
                    const url = URL.createObjectURL(
                      new Blob([JSON.stringify(d, null, 2)], { type: 'application/json' })
                    );
                    const a = document.createElement('a');
                    a.href = url;
                    a.download = 'seismoai-local-geological-profile.json';
                    a.click();
                    URL.revokeObjectURL(url);
                  }}
                >
                  Export scientific profile JSON
                </button>
              </details>
            )}
          </div>
        </aside>
      )}
    </div>
  );
}
