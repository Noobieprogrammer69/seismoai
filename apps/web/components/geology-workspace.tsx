'use client';
import { useEffect, useMemo, useState } from 'react';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import { Term } from './knowledge';
import { FaultCoverage } from './fault-coverage';
import type { FeatureCollection } from 'geojson';
import type { FaultFeature, GeologyLayer } from './fault-information';
const Map = dynamic(() => import('./earthquake-map').then((m) => m.EarthquakeMap), { ssr: false });
const globalExtent = [-180, -90, 180, 90];
const philippineExtent = [116, 4, 128, 22];
type Place = { name: string; latitude: number; longitude: number };
type Proximity = {
  items: { id: string; name: string; distance_km: number }[];
  measurement: FeatureCollection;
  limitations: string;
  method: string;
  coverage: string;
};
async function get<T>(path: string): Promise<T> {
  const r = await fetch('/api/' + path);
  if (!r.ok) throw Error('Geological data request failed (' + r.status + ').');
  return r.json();
}
export function GeologyWorkspace({ tectonics = false }: { tectonics?: boolean }) {
  const [inventory, setInventory] = useState<'global' | 'philippines'>('global');
  const [compared, setCompared] = useState<string[]>([]);
  const [search, setSearch] = useState(''),
    [movement, setMovement] = useState('all'),
    [selected, setSelected] = useState<string | undefined>(),
    [location, setLocation] = useState<Place | null>(null),
    [latitude, setLatitude] = useState('7.111963'),
    [longitude, setLongitude] = useState('125.62805'),
    [picking, setPicking] = useState(false),
    [bandDistance, setBandDistance] = useState('0'),
    [saved, setSaved] = useState<Place[]>([]),
    [error, setError] = useState('');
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
  const faults = useQuery({
    queryKey: ['fault-inventory', inventory],
    queryFn: () => get<GeologyLayer>(inventory === 'global' ? 'global/faults' : 'faults'),
    staleTime: 3600000,
  });
  const near = useQuery({
    queryKey: ['fault-proximity', inventory, location?.latitude, location?.longitude],
    enabled: !!location,
    queryFn: () =>
      get<Proximity>(
        `${inventory === 'global' ? 'global/' : ''}faults/proximity?latitude=${location!.latitude}&longitude=${location!.longitude}`
      ),
    staleTime: 300000,
  });
  const band = useQuery({
    queryKey: ['fault-band', selected, bandDistance],
    enabled: selected !== undefined && Number(bandDistance) > 0,
    queryFn: () => get<FeatureCollection>(`faults/${selected}/band?distance_km=${bandDistance}`),
    staleTime: 300000,
  });
  const features = (faults.data?.features || []) as FaultFeature[];
  const filtered = features.filter(
    (f) =>
      [f.properties.name, f.properties.fault_system_name, f.properties.catalog_id, f.id]
        .filter(Boolean)
        .join(' ')
        .toLowerCase()
        .includes(search.toLowerCase()) &&
      (movement === 'all' || f.properties.movement_class === movement)
  );
  const geometry = useMemo<FeatureCollection>(
    () => ({
      type: 'FeatureCollection',
      features: [
        ...(near.data?.measurement.features || []),
        ...(Number(bandDistance) > 0 ? band.data?.features || [] : []),
        ...(location
          ? [
              {
                type: 'Feature' as const,
                properties: { name: location.name },
                geometry: { type: 'Point' as const, coordinates: [location.longitude, location.latitude] },
              },
            ]
          : []),
      ],
    }),
    [near.data, band.data, bandDistance, location]
  );
  const chooseLocation = (place: Place) => {
    setLocation(place);
    setLatitude(String(place.latitude));
    setLongitude(String(place.longitude));
    setPicking(false);
    setError('');
  };
  return (
    <div className="geology-workspace">
      <div className="geology-toolbar">
        <p>
          {tectonics ? (
            <>
              <Term name="Tectonic plate" /> boundaries describe broad-scale structure; cyan dashed traces
              mark PB2002 subduction boundaries.
            </>
          ) : (
            <>
              Inspect genuine mapped fault segments. Search on the map to analyze a place, or choose a point.
            </>
          )}
        </p>
        <label>
          <input type="checkbox" checked={picking} onChange={(e) => setPicking(e.target.checked)} />
          Pick analysis location on map
        </label>
        <label>
          Latitude
          <input
            aria-label="Fault analysis latitude"
            type="number"
            min="-90"
            max="90"
            value={latitude}
            onChange={(e) => setLatitude(e.target.value)}
          />
        </label>
        <label>
          Longitude
          <input
            aria-label="Fault analysis longitude"
            type="number"
            min="-180"
            max="180"
            value={longitude}
            onChange={(e) => setLongitude(e.target.value)}
          />
        </label>
        <button
          onClick={() => {
            const a = Number(latitude),
              b = Number(longitude);
            if (
              latitude.trim() &&
              longitude.trim() &&
              Number.isFinite(a) &&
              Number.isFinite(b) &&
              Math.abs(a) <= 90 &&
              Math.abs(b) <= 180
            )
              chooseLocation({ name: 'Selected coordinates', latitude: a, longitude: b });
            else setError('Enter latitude −90…90 and longitude −180…180.');
          }}
        >
          Find nearby faults
        </button>
        {saved.length > 0 && (
          <select
            aria-label="Fault analysis saved location"
            defaultValue=""
            onChange={(e) => {
              if (e.target.value !== '') chooseLocation(saved[Number(e.target.value)]);
            }}
          >
            <option value="">Choose saved location…</option>
            {saved.map((p, i) => (
              <option key={i} value={i}>
                {p.name}
              </option>
            ))}
          </select>
        )}
      </div>
      {error && <p role="alert">{error}</p>}
      <div className="geology-layout">
        <aside className="fault-catalog" aria-label="Fault catalog">
          <h1>{tectonics ? 'Tectonic plates' : 'Global Fault Explorer'}</h1>
          <label>
            Fault catalog
            <select
              aria-label="Geological inventory"
              value={inventory}
              onChange={(e) => {
                setInventory(e.target.value as 'global' | 'philippines');
                setSelected(undefined);
                setCompared([]);
              }}
            >
              <option value="global">Global GEM harmonized</option>
              <option value="philippines">Philippines reference · 116 segments</option>
            </select>
          </label>
          {inventory === 'global' && <FaultCoverage />}
          <label>
            Search mapped faults
            <input
              aria-label="Search mapped faults"
              value={search}
              onChange={(e) => setSearch(e.target.value)}
              placeholder="Fault name, group or segment ID…"
            />
          </label>
          <label>
            Movement
            <select
              aria-label="Fault movement filter"
              value={movement}
              onChange={(e) => setMovement(e.target.value)}
            >
              {['all', 'strike-slip', 'reverse', 'normal', 'oblique', 'unspecified'].map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          {location && (
            <section className="proximity-results">
              <h3>Nearby mapped traces</h3>
              <p>
                {location.name} · {location.latitude.toFixed(4)}°, {location.longitude.toFixed(4)}°
              </p>
              {near.isLoading && <p>Calculating WGS84 distances…</p>}
              {near.isError && <p role="alert">{near.error.message}</p>}
              {near.data?.items.map((f, i) => (
                <button
                  key={f.id}
                  onClick={() => setSelected(f.id)}
                  className={selected === f.id ? 'selected' : ''}
                >
                  <strong>
                    {i === 0 ? 'Nearest: ' : ''}
                    {f.name}
                  </strong>
                  <span>{f.distance_km.toFixed(2)} km · surface trace</span>
                </button>
              ))}
              <details>
                <summary>Distance method & coverage</summary>
                <p>{near.data?.method}</p>
                <p>{near.data?.coverage}</p>
              </details>
            </section>
          )}
          <label>
            Selected fault proximity band
            <select
              aria-label="Fault proximity band"
              value={bandDistance}
              onChange={(e) => setBandDistance(e.target.value)}
            >
              {['0', '1', '5', '10', '25', '50'].map((v) => (
                <option key={v} value={v}>
                  {v === '0' ? 'Off' : v + ' km'}
                </option>
              ))}
            </select>
          </label>
          <label>
            Custom band (km, 0.1–50)
            <input
              aria-label="Custom fault band"
              type="number"
              min="0.1"
              max="50"
              step="0.1"
              onBlur={(e) => {
                const n = Number(e.target.value);
                if (Number.isFinite(n) && n >= 0.1 && n <= 50) setBandDistance(String(n));
              }}
            />
          </label>
          <p className="inspector-note">
            Bands show approximate geographic distance only. They are not official hazard boundaries or safety
            zones. Being farther from a mapped trace does not establish safety.
          </p>
          {band.isError && <p role="alert">{band.error.message}</p>}
          {selected !== undefined && (
            <button
              disabled={compared.includes(selected) || compared.length >= 3}
              onClick={() => setCompared([...compared, selected])}
            >
              Compare selected segment
            </button>
          )}
          {compared.length > 0 && (
            <details open>
              <summary>Compare mapped segments · {compared.length}/3</summary>
              <div className="table-scroll">
                <table>
                  <thead>
                    <tr>
                      <th>Segment</th>
                      <th>Length (km)</th>
                      <th>Movement</th>
                      <th>Remove</th>
                    </tr>
                  </thead>
                  <tbody>
                    {compared.map((id) => {
                      const f = features.find((f) => String(f.id) === id);
                      return (
                        <tr key={id}>
                          <td>{f?.properties.name}</td>
                          <td>{f?.properties.mapped_length_km?.toFixed(1)}</td>
                          <td>{f?.properties.slip_type || 'Not supplied'}</td>
                          <td>
                            <button
                              aria-label={'Remove comparison ' + f?.properties.name}
                              onClick={() => setCompared(compared.filter((v) => v !== id))}
                            >
                              ×
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            </details>
          )}
          <p>{filtered.length} matching mapped segments · first 150 listed · GEM, CC BY-SA 4.0</p>
          <details>
            <summary>Why do some traces have no name?</summary>
            <p>
              Source catalogs do not name every segment. When available, we show the source group/system name
              and a segment identifier. Otherwise, the identifier is shown alone. Open a trace to inspect its
              source; names are never inferred from nearby cities or faults.
            </p>
          </details>
          {faults.isError && <p role="alert">{faults.error.message}</p>}
          {faults.data?.available === false && <p>{faults.data.reason}</p>}
          <div className="fault-list">
            {filtered.slice(0, 150).map((f) => (
              <button
                key={String(f.id)}
                className={selected === String(f.id) ? 'selected' : ''}
                aria-pressed={selected === String(f.id)}
                onClick={() => setSelected(String(f.id))}
              >
                <strong>{f.properties.name}</strong>
                <span>
                  {f.properties.name_status === 'group_only'
                    ? 'Group name · '
                    : f.properties.name_status === 'not_supplied'
                      ? 'Name not supplied · '
                      : ''}
                  {f.properties.slip_type || 'Movement not supplied'} ·{' '}
                  {f.properties.mapped_length_km !== undefined
                    ? f.properties.mapped_length_km.toFixed(1) + ' km mapped'
                    : String(f.properties.source_catalog || 'GEM constituent')}
                </span>
              </button>
            ))}
          </div>
        </aside>
        <div className="geology-map">
          <Map
            events={[]}
            bounds={inventory === 'global' ? globalExtent : philippineExtent}
            faultInventory={inventory}
            onFaultInventoryChange={setInventory}
            geologyDefault={tectonics ? 'plates' : 'faults'}
            selectedFaultId={selected}
            selectedFaultBounds={features.find((f) => String(f.id) === selected)?.bbox}
            onFaultSelect={setSelected}
            onLocationSelect={chooseLocation}
            pickingLocation={picking}
            analysisGeometry={geometry}
          />
        </div>
      </div>
      <p className="inspector-note">
        GEM active-fault compilation: Styron & Pagani (2020), constituent mapping dates vary. PB2002: Bird
        (2003); Nordpil / Ahlenius (2014), ODC-By 1.0. Source metadata and licenses are available in Map
        layers. These reference layers are not authoritative site assessments.
      </p>
    </div>
  );
}
