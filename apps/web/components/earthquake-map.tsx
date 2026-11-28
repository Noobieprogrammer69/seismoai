'use client';
import { useCallback, useEffect, useMemo, useRef, useState, type RefObject } from 'react';
import * as ml from 'maplibre-gl';
import dynamic from 'next/dynamic';
import { useQuery } from '@tanstack/react-query';
import { FaultInformation, type GeologyLayer } from './fault-information';
import { RegionalModelInformation } from './regional-model-information';
import { LayerPresetControls } from './layer-preset-controls';
import type { LayerSettings } from './layer-presets';
import { Term } from './knowledge';
import type { FeatureCollection } from 'geojson';
import {
  Bookmark,
  Check,
  Crosshair,
  Expand,
  Layers,
  LocateFixed,
  Search,
  X,
  Ruler,
  Camera,
  Footprints,
} from 'lucide-react';
import type { Cell, Event } from './types';
import { usePreference, useTheme } from './preferences';
import { mapillary, type StreetImage, type StreetPoint } from './street-providers';
const StreetExplorer = dynamic(() => import('./street-explorer').then((m) => m.StreetExplorer), {
  ssr: false,
});

const empty: FeatureCollection = { type: 'FeatureCollection', features: [] };
const styles = {
  dark: '/maps/dark.json',
  light: '/maps/light.json',
  natural: '/maps/natural.json',
  satellite: '/maps/blue-marble.json',
};
function useGeoSource(
  map: RefObject<ml.Map | null>,
  id: string,
  data: FeatureCollection | undefined,
  ready: boolean,
  revision: number
) {
  useEffect(() => {
    if (!ready) return;
    const source = map.current?.getSource(id) as ml.GeoJSONSource | undefined;
    if (!source) return;
    source
      .setData(data || empty)
      .then(async () => {
        if (id === 'events' && map.current?.getSource(id) === source) {
          const actual = await source.getData();
          map.current
            ?.getContainer()
            .setAttribute('data-source-events', String((actual as FeatureCollection).features?.length || 0));
        }
      })
      .catch(() => {});
  }, [map, id, data, ready, revision]);
}
function wrapLongitude(x: number) {
  return ((((x + 180) % 360) + 360) % 360) - 180;
}
function globalCamera(map: ml.Map, projection = String(map.getProjection().type)) {
  const diameter = Math.max(200, Math.min(map.getCanvas().clientWidth, map.getCanvas().clientHeight) * 0.84);
  return {
    center: [20, 15] as [number, number],
    zoom: Math.log2((diameter * (projection === 'globe' ? Math.PI : 1)) / 512),
    bearing: 0,
    pitch: 0,
  };
}
type Country = { name: string; bounds: number[] };
type Place = { name: string; country: string; region: string; latitude: number; longitude: number };
type View = { center: [number, number]; zoom: number; bearing: number; pitch: number };
export type Viewport = { west: number; south: number; east: number; north: number };
type Props = {
  onStreetSection?: (section: {
    start_latitude: number;
    start_longitude: number;
    end_latitude: number;
    end_longitude: number;
    width_km: number;
  }) => void;
  layerPreset?: { serial: number; settings: LayerSettings };
  showRegionalModels?: boolean;
  externalFaultPanel?: boolean;
  faultInventory?: 'global' | 'philippines';
  onFaultInventoryChange?: (value: 'global' | 'philippines') => void;
  compact?: boolean;
  geologyDefault?: 'faults' | 'plates';
  selectedFaultId?: string;
  selectedFaultBounds?: number[];
  onFaultSelect?: (id: string | undefined) => void;
  pickingLocation?: boolean;
  events: Event[];
  cells?: Cell[];
  bounds?: number[];
  showForecast?: boolean;
  stations?: FeatureCollection;
  selectedId?: string;
  focusedEvent?: Event;
  observationTime?: string | null;
  onSelect?: (event: Event) => void;
  onCellSelect?: (cell: Cell) => void;
  onViewport?: (bounds: Viewport) => void;
  onLocationSelect?: (location: Place) => void;
  analysisGeometry?: FeatureCollection;
  onAnalysisSelect?: (properties: Record<string, unknown>) => void;
};
function ageColor(reference = Date.now()): ml.ExpressionSpecification {
  return [
    'step',
    ['/', ['-', reference, ['get', 'origin_ms']], 86400000],
    '#df865e',
    1,
    '#d6aa67',
    7,
    '#69aaa6',
    30,
    '#929ba7',
  ];
}
const colors: Record<string, ml.ExpressionSpecification | string> = {
  depth: ['step', ['coalesce', ['get', 'depth'], -1], '#a2a7ac', 0, '#d6aa67', 70, '#69aaa6', 300, '#929cc4'],
  magnitude: ['step', ['get', 'magnitude'], '#69aaa6', 5, '#d6aa67', 6, '#df865e', 7, '#d96059'],
  age: ['step', ['get', 'age'], '#df865e', 1, '#d6aa67', 7, '#69aaa6', 30, '#929ba7'],
  source: '#69aaa6',
};
export function EarthquakeMap({
  onStreetSection,
  events,
  layerPreset,
  showRegionalModels = false,
  compact = false,
  externalFaultPanel = false,
  faultInventory,
  onFaultInventoryChange,
  geologyDefault,
  selectedFaultId,
  selectedFaultBounds,
  onFaultSelect,
  pickingLocation = false,
  cells = [],
  bounds = [116, 4, 128, 22],
  showForecast = false,
  stations,
  selectedId,
  focusedEvent,
  observationTime,
  onSelect,
  onCellSelect,
  onViewport,
  onLocationSelect,
  analysisGeometry,
  onAnalysisSelect,
}: Props) {
  const container = useRef<HTMLDivElement>(null),
    mapRef = useRef<ml.Map | null>(null);
  const lastSelected = useRef<string | undefined>(undefined);
  const pendingView = useRef<View | null>(null);
  const [styleRetry, setStyleRetry] = useState(0);
  const [styleRevision, setStyleRevision] = useState(0);
  const [renderedStyle, setRenderedStyle] = useState('');
  const streetDirection = useRef<FeatureCollection>(empty);
  const [streetTarget, setStreetTarget] = useState<StreetPoint | null>(null);
  const [streetClicked, setStreetClicked] = useState<string>();
  const [streetFault, setStreetFault] = useState<string>();
  const [streetGeometry, setStreetGeometry] = useState<FeatureCollection>(empty);
  const [streetPhotos, setStreetPhotos] = useState<StreetImage[]>([]);
  const [cityView, setCityView] = useState(false);
  const [remotePlaces, setRemotePlaces] = useState<Place[]>([]);
  const [geocoding, setGeocoding] = useState(false);
  const geocoderAbort = useRef<AbortController | null>(null);
  const streetState = useRef(false);
  const streetPrevious = useRef<(View & { projection: string; rotate: boolean; city: boolean }) | null>(null);
  const streetCurrent = useRef<StreetPoint | null>(null);
  useEffect(() => {
    streetState.current = Boolean(streetTarget);
  }, [streetTarget]);
  const latest = useRef({ events, cells, onSelect, onCellSelect, onViewport, onLocationSelect });
  useEffect(() => {
    latest.current = { events, cells, onSelect, onCellSelect, onViewport, onLocationSelect };
  }, [events, cells, onSelect, onCellSelect, onViewport, onLocationSelect]);
  const [faultMovement, setFaultMovement] = useState('all');
  const [regionalLayer, setRegionalLayer] = useState(showRegionalModels);
  const [regionalModel, setRegionalModel] = useState<Record<string, unknown> | null>(null);
  const regionKey = bounds.join(':');
  useEffect(() => {
    queueMicrotask(() => setRegionalModel(null));
  }, [regionKey]);
  useEffect(() => {
    queueMicrotask(() => {
      setRegionalLayer(showRegionalModels);
      setRegionalModel(null);
    });
  }, [showRegionalModels]);
  const isQuality = analysisGeometry?.features.some((f) => f.properties?.support !== undefined) || false;
  const [internalFault, setInternalFault] = useState<string | undefined>();
  const faultId = selectedFaultId ?? internalFault;
  const [faultLayer, setFaultLayer] = useState(geologyDefault === 'faults'),
    [plateLayer, setPlateLayer] = useState(geologyDefault === 'plates');
  const [education, setEducation] = usePreference('seismoai-education', 'off', ['off', 'on']);
  const [hoverName, setHoverName] = useState(''),
    [plateInfo, setPlateInfo] = useState('');
  const geologyState = useRef({ onFaultSelect, pickingLocation, onAnalysisSelect });
  useEffect(() => {
    geologyState.current = { onFaultSelect, pickingLocation, onAnalysisSelect };
  }, [onFaultSelect, pickingLocation, onAnalysisSelect]);
  const lastFault = useRef<string | undefined>(undefined);
  const lastFaultFocus = useRef<string | undefined>(undefined);
  const [internalScope, setInternalScope] = useState<'global' | 'philippines'>(
    faultInventory ?? (geologyDefault === 'faults' ? 'philippines' : 'global')
  );
  useEffect(() => {
    if (faultInventory) queueMicrotask(() => setInternalScope(faultInventory));
  }, [faultInventory]);
  const faultScope = onFaultInventoryChange ? (faultInventory ?? internalScope) : internalScope;
  const setFaultScope = (value: string) => {
    if (value !== 'global' && value !== 'philippines') return;
    setInternalScope(value);
    onFaultInventoryChange?.(value);
  };
  const [geologicalViewport, setGeologicalViewport] = useState<Viewport | null>(null);
  const regionalStatus = useQuery({
    queryKey: ['efsm20-status'],
    enabled: !compact,
    queryFn: async () => {
      const r = await fetch('/api/geology/efsm20/status');
      if (!r.ok) throw Error('Regional model availability could not be checked');
      return r.json() as Promise<{
        available: boolean;
        metadata?: GeologyLayer['metadata'];
        reason?: string;
      }>;
    },
    staleTime: 3600000,
  });
  const regionalQuery = useQuery({
    queryKey: ['efsm20-models', geologicalViewport],
    enabled: regionalLayer && !compact,
    queryFn: async () => {
      const params = new URLSearchParams(
        Object.entries(geologicalViewport || {}).map(([k, v]) => [k, String(v)])
      );
      const r = await fetch('/api/geology/efsm20?' + params);
      if (!r.ok) throw Error('EFSM20 model geometry unavailable');
      return r.json() as Promise<GeologyLayer>;
    },
    staleTime: 3600000,
  });
  const faultQuery = useQuery({
    queryKey: ['geology-faults', faultScope, geologicalViewport],
    enabled: !compact,
    queryFn: async () => {
      const params = geologicalViewport
        ? new URLSearchParams(Object.entries(geologicalViewport).map(([k, v]) => [k, String(v)]))
        : new URLSearchParams();
      // Bounded at 12k: the entire current GEM inventory fits without dropping countries by order.
      params.set('limit', '12000');
      const r = await fetch(faultScope === 'philippines' ? '/api/faults' : '/api/global/faults?' + params);
      if (!r.ok) throw Error('Fault geometry unavailable');
      return r.json() as Promise<GeologyLayer>;
    },
    staleTime: 3600000,
  });
  const plateQuery = useQuery({
    queryKey: ['geology-plates'],
    enabled: !compact,
    queryFn: async () => {
      const r = await fetch('/api/tectonics');
      if (!r.ok) throw Error('Plate geometry unavailable');
      return r.json() as Promise<GeologyLayer>;
    },
    staleTime: 3600000,
  });
  const [platePolygons, setPlatePolygons] = useState(false);
  const polygonQuery = useQuery({
    queryKey: ['global-plate-polygons'],
    enabled: platePolygons,
    queryFn: async () => {
      const r = await fetch('/api/geography/plates');
      if (!r.ok) throw Error('Plate polygons unavailable');
      return r.json() as Promise<GeologyLayer>;
    },
    staleTime: 3600000,
  });
  const [projection, setProjection] = usePreference('seismoai-projection', 'globe', ['globe', 'mercator']);
  const projectionRef = useRef(projection);
  useEffect(() => {
    projectionRef.current = projection;
  }, [projection]);
  const [rotate, setRotate] = useState(false);
  const [pitch, setPitch] = useState(0);
  const [measuring, setMeasuring] = useState(false);
  const measuringRef = useRef(false),
    measurementPoints = useRef<number[][]>([]);
  const [distance, setDistance] = useState('');
  const [ready, setReady] = useState(false),
    [observed, setObserved] = useState(false),
    [tiles, setTiles] = useState(false);
  const [error, setError] = useState(''),
    [layerPanel, setLayerPanel] = useState(false),
    [query, setQuery] = useState('');
  const [countries, setCountries] = useState<Country[]>([]);
  const [places, setPlaces] = useState<Place[]>([]),
    [cursor, setCursor] = useState('Move over the map for coordinates');
  const [styleChoice, setStyle] = usePreference('seismoai-basemap-v2', 'auto', [
    'auto',
    'dark',
    'light',
    'natural',
    'satellite',
  ]);
  const [, , theme] = useTheme();
  const style = styleChoice === 'auto' ? theme : styleChoice;
  const appliedStyle = useRef(style);
  const [color, setColor] = usePreference('seismoai-map-color', 'depth', [
    'depth',
    'magnitude',
    'age',
    'source',
  ]);
  const [quakeLayer, setQuakeLayer] = useState(true),
    [density, setDensity] = useState(false),
    [stationLayer, setStationLayer] = useState(false);
  const [boundary, setBoundary] = useState(true),
    [forecastLayer, setForecastLayer] = useState(showForecast);
  const [opacityTarget, setOpacityTarget] = useState('events');
  const [opacities, setOpacities] = useState<Record<string, number>>({
    events: 0.9,
    forecast: 0.45,
    density: 0.6,
    stations: 1,
    boundaries: 0.65,
    faults: 1,
    plates: 0.9,
    regionalModels: 0.9,
  });
  const opacity = opacities[opacityTarget];
  const applyLayers = useCallback(
    (value: LayerSettings) => {
      setQuakeLayer(value.visible.events);
      setDensity(value.visible.density);
      setFaultLayer(value.visible.faults);
      setPlateLayer(value.visible.plates);
      setPlatePolygons(value.visible.plateAreas);
      setStationLayer(value.visible.stations);
      setForecastLayer(value.visible.forecast);
      setRegionalLayer(value.visible.regionalModels);
      setColor(value.color);
      setOpacities((prior) => ({ ...prior, ...value.opacities }));
    },
    [setColor]
  );
  useEffect(() => {
    if (layerPreset) queueMicrotask(() => applyLayers(layerPreset.settings));
  }, [layerPreset, applyLayers]);
  const layerSettings: LayerSettings = {
    visible: {
      events: quakeLayer,
      density,
      faults: faultLayer,
      plates: plateLayer,
      plateAreas: platePolygons,
      stations: stationLayer,
      forecast: forecastLayer,
      regionalModels: regionalLayer,
    },
    color: color as LayerSettings['color'],
    opacities,
  };
  const [saved, setSaved] = useState<View | null>(null),
    [notice, setNotice] = useState('');
  useEffect(() => {
    fetch('/countries-naturalearth.json')
      .then((r) => r.json())
      .then(setCountries)
      .catch(() => {});
    fetch('/places-naturalearth.json')
      .then((r) => r.json())
      .then(setPlaces)
      .catch(() => setNotice('Place search unavailable. Coordinates still work.'));
    try {
      const value = JSON.parse(localStorage.getItem('seismoai-map-view') || 'null');
      if (
        value &&
        Array.isArray(value.center) &&
        value.center.length === 2 &&
        value.center.every(Number.isFinite) &&
        Number.isFinite(value.zoom)
      )
        queueMicrotask(() => setSaved(value));
    } catch {
      /* Invalid stored view is ignored. */
    }
  }, []);
  useEffect(() => {
    if (!container.current) return;
    ml.setWorkerUrl('/vendor/maplibre-gl-worker.mjs');
    let map: ml.Map;
    try {
      map = new ml.Map({
        container: container.current,
        style: styles[style as keyof typeof styles],
        center: [20, 15],
        zoom: 0.8,
        minZoom: -1,
        maxZoom: 17,
        attributionControl: {
          customAttribution: '<a href="/maps/LICENSES.md" target="_blank">Style / licenses</a>',
        },
        renderWorldCopies: false,
        canvasContextAttributes: { preserveDrawingBuffer: true },
      });
    } catch {
      queueMicrotask(() =>
        setError('WebGL could not start. Enable hardware acceleration or use the event list.')
      );
      return;
    }
    mapRef.current = map;
    map.addControl(new ml.NavigationControl({ visualizePitch: true }), 'top-right');
    map.addControl(new ml.ScaleControl({ unit: 'metric', maxWidth: 100 }), 'bottom-left');
    map.on('mousemove', (e) => {
      const lon = wrapLongitude(e.lngLat.lng);
      setCursor(
        Math.abs(e.lngLat.lat).toFixed(3) +
          (e.lngLat.lat < 0 ? '° S  ' : '° N  ') +
          Math.abs(lon).toFixed(3) +
          (lon < 0 ? '° W' : '° E')
      );
    });
    map.on('idle', () => {
      if (container.current) {
        container.current.dataset.mapIdle = 'true';
        container.current.dataset.basemapFeatures = String(
          map.queryRenderedFeatures().filter((f) => f.source === 'openmaptiles').length
        );
      }
    });
    map.on('movestart', () => {
      if (container.current) container.current.dataset.mapIdle = 'false';
    });
    map.on('dataloading', () => {
      if (container.current) container.current.dataset.mapIdle = 'false';
    });
    const reportView = () => {
      const b = map.getBounds();
      const wrap = (x: number) => ((((x + 180) % 360) + 360) % 360) - 180;
      const full = b.getEast() - b.getWest() >= 359.9;
      const viewport = {
        west: full ? -180 : wrap(b.getWest()),
        south: Math.max(-90, b.getSouth()),
        east: full ? 180 : wrap(b.getEast()),
        north: Math.min(90, b.getNorth()),
      };
      latest.current.onViewport?.(viewport);
      setGeologicalViewport(map.getZoom() >= 4 ? viewport : null);
      setPitch(Math.round(map.getPitch()));
      if (container.current)
        container.current.dataset.camera = JSON.stringify({
          center: map.getCenter().toArray(),
          zoom: map.getZoom(),
          bearing: map.getBearing(),
          pitch: map.getPitch(),
        });
    };
    map.on('moveend', reportView);
    map.on('resize', reportView);
    map.on('error', (e) => {
      if (String((e as typeof e & { sourceId?: string }).sourceId || '').startsWith('street-')) {
        setNotice(
          'Street imagery coverage unavailable. The geographic map and local analysis remain usable.'
        );
        return;
      }
      if (e.error?.message && !e.error.message.includes('abort'))
        setError('A geographic resource could not load. Check your connection or retry the basemap.');
    });
    map.on('sourcedata', (e) => {
      if (e.sourceId === 'events' && e.isSourceLoaded) setObserved(true);
      if (['openmaptiles', 'blue-marble'].includes(e.sourceId) && e.isSourceLoaded) {
        setTiles(true);
        setError('');
      }
    });
    map.on('style.load', () => {
      setRenderedStyle(appliedStyle.current);
      try {
        map.setProjection({ type: projectionRef.current as 'globe' | 'mercator' });
      } catch {
        map.setProjection({ type: 'mercator' });
        setProjection('mercator');
        setNotice('Globe projection unavailable; using the interactive 2D map.');
      }
      if (pendingView.current) {
        map.jumpTo(pendingView.current);
        pendingView.current = null;
      }
      if (container.current) container.current.dataset.activeProjection = String(map.getProjection().type);
      map.addSource('plate-polygons', {
        type: 'geojson',
        data: empty,
        attribution:
          '<a href="https://github.com/fraxen/tectonicplates" target="_blank">PB2002 plate areas · ODC-By 1.0</a>',
      });
      map.addLayer({
        id: 'plate-areas',
        type: 'fill',
        source: 'plate-polygons',
        paint: { 'fill-color': '#4b9eaa', 'fill-opacity': 0.1 },
      });
      map.addLayer({
        id: 'plate-area-outline',
        type: 'line',
        source: 'plate-polygons',
        paint: { 'line-color': '#4b9eaa', 'line-width': 0.7 },
      });
      map.addSource('analysis-region', { type: 'geojson', data: empty });
      map.addLayer({
        id: 'analysis-fill',
        type: 'fill',
        source: 'analysis-region',
        paint: {
          'fill-color': [
            'case',
            ['has', 'support'],
            [
              'case',
              ['==', ['get', 'mc_maxc'], null],
              '#858b92',
              ['interpolate', ['linear'], ['get', 'mc_maxc'], 3, '#c0ddd0', 4.5, '#4b9eaa', 6, '#284d64'],
            ],
            '#4b9eaa',
          ],
          'fill-opacity': ['case', ['has', 'support'], 0.65, 0.09],
        },
        filter: ['==', ['geometry-type'], 'Polygon'],
      });
      map.addLayer({
        id: 'analysis-outline',
        type: 'line',
        source: 'analysis-region',
        paint: { 'line-color': '#4b9eaa', 'line-width': 2 },
      });
      map.addLayer({
        id: 'analysis-points',
        type: 'circle',
        source: 'analysis-region',
        filter: ['==', ['geometry-type'], 'Point'],
        paint: {
          'circle-color': '#4b9eaa',
          'circle-radius': 6,
          'circle-stroke-width': 2,
          'circle-stroke-color': '#ffffff',
        },
      });
      map.addSource('regional-models', {
        type: 'geojson',
        data: empty,
        attribution:
          '<a href="https://seismofaults.eu/efsm20" target="_blank">INGV EFSM20 · Basili et al. · CC BY 4.0</a>',
      });
      map.addLayer({
        id: 'regional-model-outline',
        type: 'line',
        source: 'regional-models',
        paint: { 'line-color': '#0d1014', 'line-width': ['interpolate', ['linear'], ['zoom'], 2, 3, 8, 6] },
      });
      map.addLayer({
        id: 'regional-model-lines',
        type: 'line',
        source: 'regional-models',
        paint: {
          'line-color': '#a5b8ed',
          'line-width': ['interpolate', ['linear'], ['zoom'], 2, 1.5, 8, 3],
          'line-dasharray': [4, 2],
        },
      });
      map.addSource('faults', {
        type: 'geojson',
        data: empty,
        promoteId: 'segment_id',
        attribution:
          '<a href="https://github.com/GEMScienceTools/gem-global-active-faults" target="_blank">GEM GAF-DB · CC BY-SA 4.0</a>',
      });
      map.addSource('plates', {
        type: 'geojson',
        data: empty,
        attribution:
          '<a href="https://github.com/fraxen/tectonicplates" target="_blank">PB2002 · Bird / Nordpil · ODC-By</a>',
      });
      map.addLayer({
        id: 'fault-halo',
        type: 'line',
        source: 'faults',
        paint: {
          'line-color': '#10151b',
          'line-width': ['interpolate', ['linear'], ['zoom'], 3, 3, 7, 5, 12, 9],
        },
      });
      map.addLayer({
        id: 'fault-traces',
        type: 'line',
        source: 'faults',
        paint: {
          'line-color': '#dd806f',
          'line-width': ['interpolate', ['linear'], ['zoom'], 3, 1.5, 7, 2.5, 12, 5],
        },
      });
      map.addLayer({
        id: 'fault-highlight',
        type: 'line',
        source: 'faults',
        paint: {
          'line-color': '#f4cc75',
          'line-width': ['interpolate', ['linear'], ['zoom'], 3, 3, 7, 4.5, 12, 7],
          'line-opacity': [
            'case',
            [
              'any',
              ['boolean', ['feature-state', 'hover'], false],
              ['boolean', ['feature-state', 'selected'], false],
            ],
            1,
            0,
          ],
        },
      });
      map.addLayer({
        id: 'fault-names',
        type: 'symbol',
        source: 'faults',
        minzoom: 7,
        layout: {
          'symbol-placement': 'line',
          'text-field': ['coalesce', ['get', 'map_label'], ['get', 'name']],
          'text-font': ['Noto Sans Regular'],
          'text-size': 14,
          'text-max-angle': 35,
        },
        paint: { 'text-color': '#e6edf3', 'text-halo-color': '#11151a', 'text-halo-width': 2 },
      });
      map.addLayer({
        id: 'plate-lines',
        type: 'line',
        source: 'plates',
        paint: {
          'line-color': '#5ab9ca',
          'line-width': [
            'interpolate',
            ['linear'],
            ['zoom'],
            2,
            ['case', ['==', ['get', 'Type'], 'subduction'], 2, 1],
            7,
            ['case', ['==', ['get', 'Type'], 'subduction'], 4, 2],
          ],
          'line-dasharray': [
            'case',
            ['==', ['get', 'Type'], 'subduction'],
            ['literal', [2, 2]],
            ['literal', [6, 2]],
          ],
        },
      });
      map.addSource('distance-measurement', { type: 'geojson', data: empty });
      map.addLayer({
        id: 'distance-line',
        type: 'line',
        source: 'distance-measurement',
        paint: { 'line-color': '#d6aa67', 'line-width': 2 },
      });
      map.addSource('forecasts', { type: 'geojson', data: empty });
      map.addLayer({
        id: 'forecast-cells',
        type: 'fill',
        source: 'forecasts',
        paint: {
          'fill-color': [
            'interpolate',
            ['linear'],
            ['get', 'probability'],
            0,
            '#edf3c9',
            0.25,
            '#a2cfb1',
            0.5,
            '#4b9eaa',
            0.75,
            '#376580',
            1,
            '#283a61',
          ],
          'fill-opacity': 0.65,
        },
      });
      map.addLayer({
        id: 'forecast-outline',
        type: 'line',
        source: 'forecasts',
        paint: { 'line-color': '#91b0b6', 'line-width': 0.7, 'line-opacity': 0.8 },
      });
      map.addSource('density-data', { type: 'geojson', data: empty });
      map.addLayer({
        id: 'density',
        type: 'heatmap',
        source: 'density-data',
        paint: {
          'heatmap-weight': 1,
          'heatmap-radius': 30,
          'heatmap-opacity': 0.6,
          'heatmap-color': [
            'interpolate',
            ['linear'],
            ['heatmap-density'],
            0,
            'rgba(75,158,170,0)',
            0.3,
            '#4b9eaa',
            0.65,
            '#d6aa67',
            1,
            '#df865e',
          ],
        },
      });
      map.addSource('events', {
        type: 'geojson',
        data: empty,
        cluster: true,
        clusterRadius: 36,
        clusterMaxZoom: 8,
      });
      map.addLayer({
        id: 'clusters',
        type: 'circle',
        source: 'events',
        filter: ['has', 'point_count'],
        paint: {
          'circle-color': '#4b747a',
          'circle-radius': ['step', ['get', 'point_count'], 15, 20, 20, 100, 25],
          'circle-stroke-color': '#b5cece',
          'circle-stroke-width': 1,
          'circle-opacity': 0.9,
        },
      });
      map.addLayer({
        id: 'cluster-count',
        type: 'symbol',
        source: 'events',
        filter: ['has', 'point_count'],
        layout: {
          'text-field': ['get', 'point_count_abbreviated'],
          'text-font': ['Noto Sans Regular'],
          'text-size': 14,
        },
        paint: { 'text-color': '#ffffff' },
      });
      map.addLayer({
        id: 'epicenters',
        type: 'circle',
        source: 'events',
        filter: ['!', ['has', 'point_count']],
        paint: {
          'circle-radius': [
            'interpolate',
            ['linear'],
            ['get', 'magnitude'],
            3,
            3,
            4,
            4.5,
            5,
            6.5,
            6,
            9,
            7,
            13,
            9,
            20,
          ],
          'circle-color': colors.depth,
          'circle-opacity': 0.88,
          'circle-stroke-color': '#182128',
          'circle-stroke-width': 1,
        },
      });
      map.addSource('selected-event', { type: 'geojson', data: empty });
      map.addLayer({
        id: 'selected-ring',
        type: 'circle',
        source: 'selected-event',
        paint: {
          'circle-radius': ['interpolate', ['linear'], ['get', 'magnitude'], 4, 9, 6, 14, 9, 24],
          'circle-color': 'rgba(0,0,0,0)',
          'circle-stroke-color': '#eef4f2',
          'circle-stroke-width': 2,
        },
      });
      map.addSource('stations', { type: 'geojson', data: empty });
      map.addLayer({
        id: 'station-points',
        type: 'circle',
        source: 'stations',
        paint: {
          'circle-radius': 4,
          'circle-color': '#c1d0d8',
          'circle-stroke-color': '#28363b',
          'circle-stroke-width': 1.5,
        },
      });
      setStyleRevision((v) => v + 1);
      setReady(true);
      setError('');
      for (const id of ['street-science', 'street-photos', 'street-direction'])
        map.addSource(id, {
          type: 'geojson',
          data: id === 'street-direction' ? streetDirection.current : empty,
        });
      map.addLayer({
        id: 'street-science-lines',
        type: 'line',
        source: 'street-science',
        paint: { 'line-color': '#d6aa67', 'line-width': 2 },
        filter: [
          'all',
          ['==', ['geometry-type'], 'LineString'],
          ['!=', ['get', 'meaning'], 'Geographic analysis radius only; not a hazard boundary or safe zone'],
        ],
      });
      map.addLayer({
        id: 'street-science-points',
        type: 'circle',
        source: 'street-science',
        filter: [
          'all',
          ['==', ['geometry-type'], 'Point'],
          ['==', ['get', 'meaning'], 'Recorded earthquake epicenter'],
        ],
        paint: {
          'circle-color': '#d6aa67',
          'circle-radius': 4,
          'circle-stroke-color': '#26343c',
          'circle-stroke-width': 1,
        },
      });
      map.addLayer({
        id: 'street-radius-line',
        type: 'line',
        source: 'street-science',
        filter: [
          'all',
          ['==', ['geometry-type'], 'LineString'],
          ['==', ['get', 'meaning'], 'Geographic analysis radius only; not a hazard boundary or safe zone'],
        ],
        paint: { 'line-color': '#4b9eaa', 'line-width': 1.5, 'line-dasharray': [3, 2] },
      });
      map.addLayer({
        id: 'street-nearest-fault-point',
        type: 'circle',
        source: 'street-science',
        filter: [
          'all',
          ['==', ['geometry-type'], 'Point'],
          ['==', ['get', 'meaning'], 'Calculated nearest point on acquired mapped fault trace'],
        ],
        paint: {
          'circle-radius': 5,
          'circle-color': '#f4f4ef',
          'circle-stroke-color': '#ad7838',
          'circle-stroke-width': 2,
        },
      });
      map.addLayer({
        id: 'street-photo-points',
        type: 'circle',
        source: 'street-photos',
        paint: {
          'circle-radius': 5,
          'circle-color': '#4b9eaa',
          'circle-stroke-color': '#f4f4ef',
          'circle-stroke-width': 1.5,
        },
      });
      const marker = document.createElement('canvas');
      marker.width = 32;
      marker.height = 32;
      const ctx = marker.getContext('2d')!;
      ctx.fillStyle = '#4b9eaa';
      ctx.strokeStyle = '#ffffff';
      ctx.lineWidth = 2;
      ctx.beginPath();
      ctx.moveTo(16, 2);
      ctx.lineTo(27, 28);
      ctx.lineTo(16, 22);
      ctx.lineTo(5, 28);
      ctx.closePath();
      ctx.fill();
      ctx.stroke();
      map.addImage('street-bearing-arrow', ctx.getImageData(0, 0, 32, 32));
      map.addLayer({
        id: 'street-direction-marker',
        type: 'symbol',
        source: 'street-direction',
        filter: ['==', ['get', 'known'], true],
        layout: {
          'icon-image': 'street-bearing-arrow',
          'icon-rotate': ['get', 'bearing'],
          'icon-rotation-alignment': 'map',
          'icon-allow-overlap': true,
        },
      });
      map.addLayer({
        id: 'street-location-dot',
        type: 'circle',
        source: 'street-direction',
        filter: ['==', ['get', 'known'], false],
        paint: {
          'circle-radius': 7,
          'circle-color': '#4b9eaa',
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 2,
        },
      });
      if (map.getSource('openmaptiles'))
        map.addLayer({
          id: 'scientific-buildings-3d',
          type: 'fill-extrusion',
          source: 'openmaptiles',
          'source-layer': 'building',
          minzoom: 14,
          filter: ['all', ['has', 'render_height'], ['>', ['get', 'render_height'], 0]],
          layout: { visibility: 'none' },
          paint: {
            'fill-extrusion-height': ['get', 'render_height'],
            'fill-extrusion-base': ['coalesce', ['get', 'render_min_height'], 0],
            'fill-extrusion-color': '#8b9ba2',
            'fill-extrusion-opacity': 0.7,
          },
        });
    });
    map.on('click', 'analysis-fill', (e) => {
      if (!measuringRef.current) geologyState.current.onAnalysisSelect?.(e.features?.[0]?.properties || {});
    });
    map.on('click', 'epicenters', (e) => {
      if (measuringRef.current || streetState.current) return;
      setPlateInfo('');
      setRegionalModel(null);
      const id = e.features?.[0]?.properties?.id;
      const found = latest.current.events.find((v) => v.id === id);
      if (found) latest.current.onSelect?.(found);
    });
    let hoveredFault: string | undefined;
    map.on('mousemove', 'fault-traces', (e) => {
      if (hoveredFault !== undefined)
        map.setFeatureState({ source: 'faults', id: hoveredFault }, { hover: false });
      hoveredFault = e.features?.[0]?.properties?.segment_id;
      if (hoveredFault !== undefined)
        map.setFeatureState({ source: 'faults', id: hoveredFault }, { hover: true });
      setHoverName(e.features?.[0]?.properties?.name || 'Mapped fault');
    });
    map.on('mouseleave', 'fault-traces', () => {
      if (hoveredFault !== undefined)
        map.setFeatureState({ source: 'faults', id: hoveredFault }, { hover: false });
      setHoverName('');
    });
    map.on('click', 'fault-traces', (e) => {
      if (measuringRef.current || geologyState.current.pickingLocation) return;
      const id = e.features?.[0]?.properties?.segment_id;
      if (id !== undefined) {
        setRegionalModel(null);
        setInternalFault(String(id));
        if (streetState.current) setStreetFault(String(id));
        geologyState.current.onFaultSelect?.(String(id));
        setPlateInfo('');
      }
    });
    map.on('mousemove', 'regional-model-lines', (e) => {
      setHoverName(String(e.features?.[0]?.properties?.display_name || 'EFSM20 modeled top edge'));
    });
    map.on('mouseleave', 'regional-model-lines', () => setHoverName(''));
    map.on('click', 'regional-model-lines', (e) => {
      if (measuringRef.current || geologyState.current.pickingLocation) return;
      // A surface trace remains the primary selectable object where the layers overlap.
      if (map.queryRenderedFeatures(e.point, { layers: ['fault-traces'] }).length) return;
      setInternalFault(undefined);
      geologyState.current.onFaultSelect?.(undefined);
      setPlateInfo('');
      setRegionalModel(e.features?.[0]?.properties || null);
    });
    map.on('click', 'plate-areas', (e) => {
      if (!measuringRef.current && !geologyState.current.pickingLocation)
        setPlateInfo(
          `${e.features?.[0]?.properties?.PlateName || 'Tectonic plate'} · PB2002 code ${e.features?.[0]?.properties?.Code || 'not supplied'}`
        );
    });
    map.on('dragstart', () => setRotate(false));
    map.on('click', 'plate-lines', (e) => {
      if (!measuringRef.current)
        setPlateInfo(
          `${e.features?.[0]?.properties?.Name || 'Plate boundary'} · ${e.features?.[0]?.properties?.Type || 'boundary type not supplied'}`
        );
    });
    map.on('click', (e) => {
      if (streetState.current) {
        if (map.queryRenderedFeatures(e.point, { layers: ['fault-traces'] }).length) return;
        const photo = map.queryRenderedFeatures(e.point, {
          layers: [
            'street-photo-points',
            ...(map.getLayer('street-mapillary-images') ? ['street-mapillary-images'] : []),
          ],
        })[0];
        setStreetClicked(
          photo
            ? String(photo.properties?.provider || 'mapillary') + ':' + String(photo.properties?.id)
            : undefined
        );
        setStreetTarget({ latitude: e.lngLat.lat, longitude: wrapLongitude(e.lngLat.lng) });
        return;
      }
      if (geologyState.current.pickingLocation && !measuringRef.current) {
        latest.current.onLocationSelect?.({
          name: 'Selected map point',
          latitude: e.lngLat.lat,
          longitude: wrapLongitude(e.lngLat.lng),
          country: '',
          region: '',
        });
        return;
      }
      if (!measuringRef.current) return;
      const points = measurementPoints.current;
      if (points.length >= 2) points.splice(0);
      points.push([wrapLongitude(e.lngLat.lng), e.lngLat.lat]);
      if (points.length === 2) {
        const rad = (x: number) => (x * Math.PI) / 180;
        const a =
          Math.sin(rad(points[1][1] - points[0][1]) / 2) ** 2 +
          Math.cos(rad(points[0][1])) *
            Math.cos(rad(points[1][1])) *
            Math.sin(rad(points[1][0] - points[0][0]) / 2) ** 2;
        setDistance(
          (6371.0088 * 2 * Math.asin(Math.sqrt(Math.min(1, a)))).toFixed(1) + ' km · great-circle distance'
        );
        const signature = JSON.stringify(points);
        const params = new URLSearchParams({
          a_lat: String(points[0][1]),
          a_lon: String(points[0][0]),
          b_lat: String(points[1][1]),
          b_lon: String(points[1][0]),
        });
        fetch('/api/analysis/distance?' + params)
          .then((r) => {
            if (!r.ok) throw Error();
            return r.json();
          })
          .then((d: { distance_km: number; geometry: FeatureCollection }) => {
            if (signature !== JSON.stringify(measurementPoints.current) || !measuringRef.current) return;
            setDistance(d.distance_km.toFixed(2) + ' km · WGS84 ellipsoidal geodesic');
            (map.getSource('distance-measurement') as ml.GeoJSONSource | undefined)
              ?.setData(d.geometry)
              .catch(() => {});
          })
          .catch(() =>
            setNotice('Exact geodesic service unavailable; approximate great-circle distance is shown.')
          );
        (map.getSource('distance-measurement') as ml.GeoJSONSource).setData({
          type: 'FeatureCollection',
          features: [
            { type: 'Feature', properties: {}, geometry: { type: 'LineString', coordinates: [...points] } },
          ],
        });
      } else setDistance('Select the second point');
    });
    map.on('click', 'clusters', async (e) => {
      const f = e.features?.[0];
      if (!f || f.geometry.type !== 'Point') return;
      try {
        const zoom = await (map.getSource('events') as ml.GeoJSONSource).getClusterExpansionZoom(
          f.properties?.cluster_id
        );
        map.easeTo({ center: f.geometry.coordinates as [number, number], zoom });
      } catch {
        /* Source may change during style switching. */
      }
    });
    map.on('click', 'forecast-cells', (e) => {
      const found = latest.current.cells.find((c) => c.id === e.features?.[0]?.properties?.id);
      if (found) latest.current.onCellSelect?.(found);
    });
    for (const name of ['epicenters', 'clusters', 'forecast-cells', 'fault-traces', 'plate-lines']) {
      map.on('mouseenter', name, () => {
        map.getCanvas().style.cursor = 'pointer';
      });
      map.on('mouseleave', name, () => {
        map.getCanvas().style.cursor = '';
      });
    }
    const resize = new ResizeObserver(() => {
      map.resize();
      if (streetState.current) {
        const attribution = map
          .getContainer()
          .querySelector('.maplibregl-ctrl-attrib.maplibregl-compact.maplibregl-compact-show');
        (attribution?.querySelector('summary') as HTMLElement | undefined)?.click();
      }
    });
    resize.observe(container.current);
    return () => {
      resize.disconnect();
      map.remove();
      mapRef.current = null;
    };
    // The map owns its lifecycle; subsequent style and data changes use the effects below.
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, []);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || (appliedStyle.current === style && styleRetry === 0)) return;
    const controller = new AbortController();
    fetch(styles[style as keyof typeof styles], { signal: controller.signal })
      .then((r) => {
        if (!r.ok) throw Error();
        return r.json();
      })
      .then((spec: ml.StyleSpecification) => {
        if (controller.signal.aborted || mapRef.current !== map) return;
        map.stop();
        pendingView.current = {
          center: map.getCenter().toArray(),
          zoom: map.getZoom(),
          bearing: map.getBearing(),
          pitch: map.getPitch(),
        };
        setReady(false);
        setTiles(false);
        setObserved(false);
        // Embed the current projection so style replacement never transiently resets the globe to Mercator.
        map.setStyle(
          { ...spec, projection: { type: projectionRef.current as 'globe' | 'mercator' } },
          { diff: false }
        );
        appliedStyle.current = style;
      })
      .catch(() => {
        if (!controller.signal.aborted)
          setError('Map style could not load. The previous geographic view is preserved.');
      });
    return () => controller.abort();
  }, [style, styleRetry]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map) return;
    if (bounds[2] - bounds[0] >= 359 && bounds[3] - bounds[1] < 90 && (bounds[1] <= -89 || bounds[3] >= 89))
      map.easeTo({ center: [0, bounds[1] <= -89 ? -78 : 78], zoom: 2, bearing: 0, pitch: 0, duration: 650 });
    else if (bounds[2] - bounds[0] >= 359)
      map.easeTo({ ...globalCamera(map, projectionRef.current), duration: 650 });
    else
      map.fitBounds(
        [
          [bounds[0], bounds[1]],
          [bounds[2], bounds[3]],
        ],
        { padding: 55, duration: 650, maxZoom: 9 }
      );
  }, [bounds]);
  useEffect(() => {
    if (!mapRef.current || !ready) return;
    const map = mapRef.current;
    try {
      if (map.getProjection().type === projection) return;
      const view: View = {
        center: map.getCenter().toArray(),
        zoom: map.getZoom(),
        bearing: map.getBearing(),
        pitch: map.getPitch(),
      };
      map.setProjection({ type: projection as 'globe' | 'mercator' });
      map.jumpTo(view);
      if (container.current) container.current.dataset.activeProjection = String(map.getProjection().type);
    } catch {
      map.setProjection({ type: 'mercator' });
      queueMicrotask(() => {
        setProjection('mercator');
        setNotice('Using the 2D geographic fallback.');
      });
    }
  }, [projection, ready, setProjection]);
  useEffect(() => {
    if (!rotate || !ready || !mapRef.current || window.matchMedia('(prefers-reduced-motion: reduce)').matches)
      return;
    const map = mapRef.current;
    let previous = performance.now();
    const timer = setInterval(() => {
      const current = performance.now();
      if (!document.hidden && !map.isMoving())
        map.jumpTo({ center: [map.getCenter().lng + (current - previous) * 0.0015, map.getCenter().lat] });
      previous = current;
    }, 100);
    return () => clearInterval(timer);
  }, [rotate, ready]);
  const geo = useMemo<FeatureCollection>(
    () => ({
      type: 'FeatureCollection',
      features: events.map((e) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [e.longitude, e.latitude] },
        properties: {
          id: e.id,
          magnitude: e.magnitude,
          depth: e.depth,
          source: e.source,
          origin_ms: new Date(e.time).getTime(),
        },
      })),
    }),
    [events]
  );
  useEffect(() => {
    if (!ready || color !== 'age' || observationTime) return;
    const timer = setInterval(() => {
      mapRef.current?.setPaintProperty('epicenters', 'circle-color', ageColor());
    }, 60000);
    return () => clearInterval(timer);
  }, [ready, color, observationTime]);
  const cellGeo = useMemo<FeatureCollection>(
    () => ({
      type: 'FeatureCollection',
      features: cells.map((c) => ({
        type: 'Feature',
        properties: { id: c.id, probability: c.probability },
        geometry: {
          type: 'Polygon',
          coordinates: [
            [
              [c.bounds[0], c.bounds[1]],
              [c.bounds[2], c.bounds[1]],
              [c.bounds[2], c.bounds[3]],
              [c.bounds[0], c.bounds[3]],
              [c.bounds[0], c.bounds[1]],
            ],
          ],
        },
      })),
    }),
    [cells]
  );
  useGeoSource(mapRef, 'events', geo, ready, styleRevision);
  useGeoSource(mapRef, 'density-data', geo, ready, styleRevision);
  useGeoSource(mapRef, 'forecasts', cellGeo, ready, styleRevision);
  useGeoSource(mapRef, 'stations', stations, ready, styleRevision);
  useGeoSource(mapRef, 'faults', faultQuery.data, ready, styleRevision);
  useGeoSource(mapRef, 'regional-models', regionalQuery.data, ready, styleRevision);
  useGeoSource(mapRef, 'plates', plateQuery.data, ready, styleRevision);
  useGeoSource(mapRef, 'plate-polygons', polygonQuery.data, ready, styleRevision);
  useGeoSource(mapRef, 'street-science', streetGeometry, ready, styleRevision);
  const photoGeometry = useMemo<FeatureCollection>(
    () => ({
      type: 'FeatureCollection',
      features: streetPhotos.map((v) => ({
        type: 'Feature',
        geometry: { type: 'Point', coordinates: [v.longitude, v.latitude] },
        properties: { id: v.id, provider: v.provider, captured_at: v.captured_at },
      })),
    }),
    [streetPhotos]
  );
  useGeoSource(mapRef, 'street-photos', photoGeometry, ready, styleRevision);
  const moveStreet = useCallback((point: StreetPoint, fromImage = false) => {
    streetCurrent.current = point;
    if (!fromImage) {
      setStreetTarget(point);
      setStreetClicked(undefined);
    }
    mapRef.current?.easeTo({
      center: [point.longitude, point.latitude],
      zoom: 15,
      pitch: 0,
      bearing: 0,
      duration: 350,
    });
  }, []);
  const headingStreet = useCallback((point: StreetPoint, bearing: number | null) => {
    const source = mapRef.current?.getSource('street-direction') as ml.GeoJSONSource | undefined;
    streetDirection.current = {
      type: 'FeatureCollection',
      features: [
        {
          type: 'Feature',
          geometry: { type: 'Point', coordinates: [point.longitude, point.latitude] },
          properties: { bearing: bearing ?? 0, known: bearing !== null },
        },
      ],
    };
    source?.setData(streetDirection.current).catch(() => {});
  }, []);
  const exitStreet = useCallback(
    (point: StreetPoint) => {
      setStreetTarget(null);
      streetState.current = false;
      setStreetPhotos([]);
      setStreetGeometry(empty);
      setStreetFault(undefined);
      setStreetClicked(undefined);
      const previous = streetPrevious.current;
      if (previous) {
        setProjection(previous.projection);
        setRotate(previous.rotate);
        setCityView(previous.city);
        mapRef.current?.jumpTo({
          center: [point.longitude, point.latitude],
          zoom: Math.max(14, previous.zoom),
          bearing: previous.bearing,
          pitch: previous.pitch,
        });
      }
    },
    [setProjection]
  );
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    for (const id of [
      'street-science-lines',
      'street-science-points',
      'street-radius-line',
      'street-nearest-fault-point',
      'street-photo-points',
      'street-direction-marker',
      'street-location-dot',
    ])
      if (map.getLayer(id)) map.setLayoutProperty(id, 'visibility', streetTarget ? 'visible' : 'none');
    const coverage = streetTarget ? mapillary.discoverCoverage() : null;
    if (coverage && !map.getSource('street-mapillary')) {
      map.addSource('street-mapillary', {
        type: 'vector',
        tiles: coverage.tiles,
        minzoom: 6,
        maxzoom: 14,
        attribution: coverage.attribution,
      });
      map.addLayer({
        id: 'street-mapillary-sequences',
        type: 'line',
        source: 'street-mapillary',
        'source-layer': 'sequence',
        minzoom: 12,
        paint: { 'line-color': '#61a89c', 'line-width': 3, 'line-opacity': 0.7 },
      });
      map.addLayer({
        id: 'street-mapillary-images',
        type: 'circle',
        source: 'street-mapillary',
        'source-layer': 'image',
        minzoom: 14,
        paint: {
          'circle-color': '#61a89c',
          'circle-radius': 4,
          'circle-stroke-color': '#ffffff',
          'circle-stroke-width': 1,
        },
      });
    } else if (!coverage && map.getSource('street-mapillary')) {
      for (const id of ['street-mapillary-sequences', 'street-mapillary-images'])
        if (map.getLayer(id)) map.removeLayer(id);
      map.removeSource('street-mapillary');
    }
    if (map.getLayer('scientific-buildings-3d'))
      map.setLayoutProperty(
        'scientific-buildings-3d',
        'visibility',
        cityView && !streetTarget ? 'visible' : 'none'
      );
  }, [streetTarget, cityView, ready, styleRevision]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    const feature =
      geo.features.find((f) => f.properties?.id === selectedId) ||
      (focusedEvent && focusedEvent.id === selectedId
        ? {
            type: 'Feature' as const,
            properties: { id: focusedEvent.id, magnitude: focusedEvent.magnitude },
            geometry: {
              type: 'Point' as const,
              coordinates: [focusedEvent.longitude, focusedEvent.latitude],
            },
          }
        : undefined);
    (map.getSource('selected-event') as ml.GeoJSONSource)
      ?.setData({ type: 'FeatureCollection', features: feature ? [feature] : [] })
      .catch(() => {});
    if (feature && feature.geometry.type === 'Point' && lastSelected.current !== selectedId)
      map.easeTo({
        center: feature.geometry.coordinates as [number, number],
        zoom: Math.max(map.getZoom(), 8.5),
        duration: 650,
      });
    lastSelected.current = selectedId;
  }, [selectedId, focusedEvent, geo, ready, styleRevision]);
  useEffect(() => {
    const map = mapRef.current;
    if (!map || !ready) return;
    for (const [ids, visible] of [
      [['epicenters', 'clusters', 'cluster-count'], quakeLayer && !streetTarget],
      [['selected-ring'], !streetTarget],
      [['density'], density && !streetTarget],
      [['fault-halo', 'fault-traces', 'fault-highlight', 'fault-names'], faultLayer || Boolean(streetTarget)],
      [['regional-model-outline', 'regional-model-lines'], regionalLayer],
      [['plate-lines'], plateLayer],
      [['plate-areas', 'plate-area-outline'], platePolygons],
      [['station-points'], stationLayer],
      [['forecast-cells', 'forecast-outline'], forecastLayer && cells.length > 0],
    ] as [string[], boolean][]) {
      for (const id of ids) map.setLayoutProperty(id, 'visibility', visible ? 'visible' : 'none');
    }
    map.getContainer().dataset.catalogObservationVisibility = String(
      map.getLayoutProperty('epicenters', 'visibility')
    );
    for (const id of ['fault-halo', 'fault-traces', 'fault-highlight', 'fault-names'])
      map.setFilter(id, faultMovement === 'all' ? null : ['==', ['get', 'movement_class'], faultMovement]);
    const light = style === 'light' || style === 'natural';
    map.setPaintProperty('regional-model-outline', 'line-color', light ? '#fffef9' : '#0d1014');
    map.setPaintProperty('regional-model-lines', 'line-color', [
      'case',
      ['==', ['get', 'idfs'], String(regionalModel?.idfs || '')],
      light ? '#71530a' : '#f4cc75',
      light ? '#4f5798' : '#a5b8ed',
    ]);
    for (const id of ['regional-model-outline', 'regional-model-lines'])
      map.setPaintProperty(id, 'line-opacity', opacities.regionalModels);
    map.setPaintProperty('fault-halo', 'line-color', light ? '#fffef9' : '#0d1014');
    map.setPaintProperty('fault-traces', 'line-color', [
      'match',
      ['get', 'movement_class'],
      'strike-slip',
      light ? '#ae3635' : '#ef8d7d',
      'reverse',
      light ? '#955513' : '#d9ad66',
      'normal',
      light ? '#306c86' : '#80becb',
      'oblique',
      light ? '#a34e5a' : '#d19eae',
      light ? '#765747' : '#d9ba9a',
    ]);
    map.setPaintProperty('fault-names', 'text-color', light ? '#57251e' : '#f1bcae');
    map.setPaintProperty('fault-names', 'text-halo-color', light ? '#fffef9' : '#0d1014');
    for (const id of ['fault-halo', 'fault-traces'])
      map.setPaintProperty(id, 'line-opacity', opacities.faults);
    map.setPaintProperty('plate-lines', 'line-opacity', opacities.plates);
    map.setPaintProperty('plate-lines', 'line-color', light ? '#126c80' : '#61c2d2');
    map.setPaintProperty('selected-ring', 'circle-stroke-color', light ? '#23323c' : '#eef4f2');
    map.setPaintProperty(
      'epicenters',
      'circle-color',
      color === 'age' ? ageColor(observationTime ? Date.parse(observationTime) : Date.now()) : colors[color]
    );
    map.setPaintProperty('epicenters', 'circle-opacity', opacities.events);
    map.setPaintProperty('clusters', 'circle-opacity', opacities.events);
    map.setPaintProperty('density', 'heatmap-opacity', opacities.density);
    map.setPaintProperty('station-points', 'circle-opacity', opacities.stations);
    map.setPaintProperty('forecast-cells', 'fill-opacity', opacities.forecast);
    for (const l of map.getStyle().layers || []) {
      if ('source-layer' in l && l['source-layer'] === 'boundary') {
        map.setLayoutProperty(l.id, 'visibility', boundary ? 'visible' : 'none');
        if (l.type === 'line') map.setPaintProperty(l.id, 'line-opacity', opacities.boundaries);
      }
    }
  }, [
    ready,
    styleRevision,
    quakeLayer,
    density,
    stationLayer,
    forecastLayer,
    boundary,
    color,
    observationTime,
    opacities,
    cells.length,
    faultLayer,
    regionalLayer,
    regionalModel,
    faultMovement,
    plateLayer,
    platePolygons,
    style,
    streetTarget,
  ]);
  useEffect(() => {
    queueMicrotask(() => setForecastLayer(showForecast));
  }, [showForecast]);
  useEffect(() => {
    const map = mapRef.current;
    if (!ready || !map) return;
    if (lastFault.current !== undefined)
      map.setFeatureState({ source: 'faults', id: lastFault.current }, { selected: false });
    if (faultId !== undefined) {
      map.setFeatureState({ source: 'faults', id: faultId }, { selected: true });
      queueMicrotask(() => setFaultLayer(true));
      const f = faultQuery.data?.features.find((f) => String(f.id) === faultId);
      // The catalog can select a trace outside the current viewport's bounded source.
      const extent = selectedFaultBounds ?? f?.bbox;
      if (extent && lastFaultFocus.current !== faultId) {
        map.fitBounds(
          [
            [extent[0], extent[1]],
            [extent[2], extent[3]],
          ],
          {
            padding: {
              top: 75,
              bottom: 80,
              left: 40,
              right: !externalFaultPanel && map.getCanvas().clientWidth > 760 ? 460 : 55,
            },
            maxZoom: 10,
            duration: 500,
          }
        );
        lastFaultFocus.current = faultId;
      }
    } else {
      lastFaultFocus.current = undefined;
    }
    lastFault.current = faultId;
  }, [ready, faultId, selectedFaultBounds, faultQuery.data, externalFaultPanel, styleRevision]);
  const matches = useMemo(
    () =>
      query.length >= 2
        ? places
            .filter((p) =>
              (p.name + ' ' + p.country + ' ' + p.region).toLowerCase().includes(query.toLowerCase())
            )
            .sort((a, b) => {
              const q = query.toLowerCase();
              const score = (p: Place) =>
                p.name.toLowerCase() === q
                  ? 0
                  : p.name.toLowerCase().startsWith(q)
                    ? 1
                    : p.name.toLowerCase().includes(q)
                      ? 2
                      : 3;
              return score(a) - score(b) || a.name.localeCompare(b.name);
            })
            .slice(0, 8)
        : [],
    [query, places]
  );
  function goTo(p: Place) {
    mapRef.current?.flyTo({ center: [p.longitude, p.latitude], zoom: 8, duration: 800 });
    setQuery('');
    onLocationSelect?.(p);
  }
  function startStreet(point?: StreetPoint) {
    const map = mapRef.current;
    if (!map || !ready) return;
    const current = map.getCenter();
    streetPrevious.current = {
      center: current.toArray(),
      zoom: map.getZoom(),
      bearing: map.getBearing(),
      pitch: map.getPitch(),
      projection,
      rotate,
      city: cityView,
    };
    setStreetClicked(undefined);
    streetCurrent.current = point || { latitude: current.lat, longitude: wrapLongitude(current.lng) };
    setStreetTarget(point || { latitude: current.lat, longitude: wrapLongitude(current.lng) });
    streetState.current = true;
    setRotate(false);
    setCityView(false);
    setProjection('mercator');
    setMeasuring(false);
    measuringRef.current = false;
    map.easeTo({
      center: point ? [point.longitude, point.latitude] : current,
      zoom: 15,
      bearing: 0,
      pitch: 0,
      duration: 500,
    });
  }
  async function publicAddressSearch() {
    geocoderAbort.current?.abort();
    const controller = new AbortController();
    geocoderAbort.current = controller;
    setGeocoding(true);
    setNotice('This explicitly submitted place/address query is sent to public Nominatim.');
    try {
      const r = await fetch('/api/geocode?q=' + encodeURIComponent(query), { signal: controller.signal });
      if (!r.ok) throw Error();
      const data = await r.json();
      setRemotePlaces(
        data.items.map((p: Place) => ({
          ...p,
          country: 'OpenStreetMap / Nominatim',
          region: 'Address/place result',
        }))
      );
      if (!data.items.length)
        setNotice('No public geocoding result returned. Use coordinates or a bundled reference place.');
    } catch {
      if (!controller.signal.aborted)
        setNotice(
          'Public geocoder unavailable or throttled. Bundled places and coordinates remain available.'
        );
    } finally {
      if (!controller.signal.aborted) setGeocoding(false);
    }
  }
  function coordinates() {
    const pair = query
      .trim()
      .split(/[,\s]+/)
      .map(Number);
    if (
      pair.length === 2 &&
      pair.every(Number.isFinite) &&
      Math.abs(pair[0]) <= 90 &&
      Math.abs(pair[1]) <= 180
    ) {
      mapRef.current?.flyTo({ center: [pair[1], pair[0]], zoom: 8 });
      onLocationSelect?.({
        name: pair[0].toFixed(4) + ', ' + pair[1].toFixed(4),
        latitude: pair[0],
        longitude: pair[1],
        country: '',
        region: '',
      });
      setQuery('');
    }
  }
  useEffect(() => {
    if (ready)
      (mapRef.current?.getSource('analysis-region') as ml.GeoJSONSource | undefined)?.setData(
        analysisGeometry || empty
      );
  }, [ready, analysisGeometry, styleRevision]);
  function screenshot() {
    const map = mapRef.current;
    if (!map) return;
    const source = map.getCanvas(),
      output = document.createElement('canvas');
    output.width = source.width;
    output.height = source.height + 1;
    const ctx = output.getContext('2d');
    if (!ctx) return;
    const scale = Math.max(1, source.width / Math.max(1, source.clientWidth));
    ctx.font = `${16 * scale}px sans-serif`;
    const lines = ['SeismoAI · ' + new Date().toISOString()];
    for (const paragraph of [
      `Observed markers: ${events.length} loaded events. Color: ${color}; size: magnitude; clusters: event count.`,
      '© OpenStreetMap contributors (ODbL) · OpenMapTiles · OpenFreeMap.',
      ...(faultLayer
        ? [
            'Fault overlay: GEM GAF-DB / Styron & Pagani (2020), CC BY-SA 4.0, compiled reference traces; github.com/GEMScienceTools/gem-global-active-faults',
          ]
        : []),
      ...(plateLayer || platePolygons
        ? ['Plate overlay: Bird (2003) / Ahlenius, Nordpil, ODC-By 1.0; github.com/fraxen/tectonicplates']
        : []),
      ...(regionalLayer
        ? [
            'INGV EFSM20 / Basili et al. (2022), CC BY 4.0; doi.org/10.13127/efsm20. Modeled source top-edge projections; may be buried, not surface traces or forecasts.',
          ]
        : []),
      ...(forecastLayer && cells.length
        ? [
            'Experimental archived forecast cells, not observed shaking or hazard. Inspect original issuance, magnitude/horizon, model and validation before interpretation; cell probabilities cannot be summed.',
          ]
        : []),
      ...(focusedEvent && !events.some((e) => e.id === focusedEvent.id)
        ? [
            `Selected linked event ${focusedEvent.id}: M${focusedEvent.magnitude}, origin ${focusedEvent.time}, outside loaded filters.`,
          ]
        : []),
      ...(observationTime
        ? [
            `Historical observation replay cutoff: ${observationTime}. Loaded records only; not a historical forecast.`,
          ]
        : []),
      style === 'satellite'
        ? 'NASA Blue Marble shaded relief / bathymetry, historical composite; NASA GIBS. Not live imagery.'
        : 'Style adapted from CARTO (Stamen / Paul Norman), CC BY 3.0.',
      'Sources: openstreetmap.org/copyright · openmaptiles.org · openfreemap.org',
    ]) {
      let line = '';
      for (const word of paragraph.split(' ')) {
        if (line && ctx.measureText(line + ' ' + word).width > source.width - 28 * scale) {
          lines.push(line);
          line = word;
        } else line += (line ? ' ' : '') + word;
      }
      if (line) lines.push(line);
    }
    output.height = source.height + Math.ceil((lines.length * 23 + 14) * scale);
    const css = getComputedStyle(document.documentElement);
    ctx.fillStyle = css.getPropertyValue('--panel').trim();
    ctx.fillRect(0, 0, output.width, output.height);
    ctx.drawImage(source, 0, 0);
    ctx.fillStyle = css.getPropertyValue('--text').trim();
    ctx.font = `${16 * scale}px sans-serif`;
    lines.forEach((line, index) => ctx.fillText(line, 14 * scale, source.height + (24 + index * 23) * scale));
    const a = document.createElement('a');
    a.href = output.toDataURL('image/png');
    a.download = 'seismoai-map.png';
    a.click();
  }
  function saveView() {
    const m = mapRef.current;
    if (!m) return;
    const view: View = {
      center: m.getCenter().toArray(),
      zoom: m.getZoom(),
      bearing: m.getBearing(),
      pitch: m.getPitch(),
    };
    try {
      localStorage.setItem('seismoai-map-view', JSON.stringify(view));
      setSaved(view);
      setNotice('Map view saved in this browser.');
    } catch {
      setNotice('Browser storage unavailable.');
    }
  }
  return (
    <div
      className={'map-shell ' + (compact ? 'compact-map' : '') + (streetTarget ? ' street-open' : '')}
      data-ready={ready}
      data-events={events.length}
      data-observations-loaded={observed}
      data-basemap-loaded={tiles}
      data-map-style={style}
      data-city-view={cityView}
      data-applied-map-style={renderedStyle}
      data-projection={projection}
      data-fault-scope={faultScope}
      data-layer-visibility={JSON.stringify(layerSettings.visible)}
      data-faults-loaded={Boolean(faultQuery.data?.features.length)}
      data-selected-fault={faultId || ''}
      data-regional-models-visible={regionalLayer}
      data-regional-models-loaded={regionalQuery.data?.features.length || 0}
    >
      {hoverName && (faultLayer || regionalLayer) && (
        <div className="fault-hover-label" role="status">
          {hoverName} · select for source details
        </div>
      )}
      {regionalModel && regionalLayer && !compact && (
        <RegionalModelInformation
          properties={regionalModel}
          metadata={regionalStatus.data?.metadata}
          onClose={() => setRegionalModel(null)}
        />
      )}
      {faultId !== undefined && !compact && !externalFaultPanel && !streetTarget && (
        <FaultInformation
          id={faultId}
          reference={(() => {
            const f = analysisGeometry?.features.find((f) => f.geometry.type === 'Point');
            return f?.geometry.type === 'Point'
              ? { longitude: f.geometry.coordinates[0], latitude: f.geometry.coordinates[1] }
              : undefined;
          })()}
          onClose={() => {
            setInternalFault(undefined);
            onFaultSelect?.(undefined);
          }}
        />
      )}
      {plateInfo && (plateLayer || platePolygons) && (
        <section className="tectonic-information">
          <button aria-label="Close tectonic information" onClick={() => setPlateInfo('')}>
            ×
          </button>
          <h3>{plateInfo}</h3>
          <p>PB2002 global boundary model · Bird (2003), conversion Nordpil/Ahlenius (2014), ODC-By 1.0.</p>
          <Term name="Subduction zone" />
          <p>A reference boundary is not a mapped local fault, trench-depth surface or hazard zone.</p>
        </section>
      )}
      {distance && (
        <div className="measurement-readout" role="status">
          {distance}
        </div>
      )}
      <div ref={container} className="map-canvas" aria-label="Interactive geographic earthquake map" />
      {cityView && !streetTarget && (
        <div className="city-height-note">
          City geometry: provider building footprints with supplied render heights. Extrusions are
          approximate; source heights may be estimates or defaults. This is not an engineering model. Raster
          basemaps have no building extrusion layer.
        </div>
      )}
      {streetTarget && (
        <StreetExplorer
          target={streetTarget}
          contextEvent={
            events.find((v) => v.id === selectedId) ||
            (focusedEvent?.id === selectedId ? focusedEvent : undefined)
          }
          clickedImage={streetClicked}
          selectedFault={streetFault}
          inventory={faultScope}
          onLocation={moveStreet}
          onExit={exitStreet}
          onGeometry={setStreetGeometry}
          onCoverage={setStreetPhotos}
          onFit={() => {
            const map = mapRef.current;
            const origin = streetCurrent.current;
            if (!map || !origin) return;
            const points: number[][] = [];
            for (const feature of streetGeometry.features) {
              const visit = (value: unknown) => {
                if (!Array.isArray(value)) return;
                if (typeof value[0] === 'number' && typeof value[1] === 'number')
                  points.push([
                    origin.longitude + ((value[0] - origin.longitude + 540) % 360) - 180,
                    Math.max(-85, Math.min(85, value[1])),
                  ]);
                else value.forEach(visit);
              };
              if ('coordinates' in feature.geometry) visit(feature.geometry.coordinates);
            }
            if (points.length)
              map.fitBounds(
                [
                  [Math.min(...points.map((p) => p[0])), Math.min(...points.map((p) => p[1]))],
                  [Math.max(...points.map((p) => p[0])), Math.max(...points.map((p) => p[1]))],
                ],
                { padding: 25, maxZoom: 14, duration: 350 }
              );
          }}
          onHeading={headingStreet}
          onFault={(id) => {
            setStreetFault(id);
            setInternalFault(id);
            onFaultSelect?.(id);
          }}
          onSection={
            onStreetSection
              ? (section) => {
                  exitStreet(streetCurrent.current || streetTarget);
                  onStreetSection(section);
                }
              : undefined
          }
        />
      )}
      <div className="geosearch">
        <Search size={15} />
        <input
          aria-label="Geographic search"
          placeholder="Find a place or lat, lon"
          value={query}
          maxLength={160}
          onChange={(e) => {
            setQuery(e.target.value);
            setRemotePlaces([]);
            geocoderAbort.current?.abort();
            setGeocoding(false);
          }}
          onKeyDown={(e) => {
            if (e.key === 'Enter') {
              if (matches[0]) goTo(matches[0]);
              else coordinates();
            }
            if (e.key === 'Escape') setQuery('');
          }}
        />
        {query && (
          <button aria-label="Clear geographic search" onClick={() => setQuery('')}>
            <X size={14} />
          </button>
        )}
        {query.length >= 2 && (
          <div className="geo-results" aria-label="Geographic search results">
            {remotePlaces.map((p, i) => (
              <div className="geo-result-actions" key={'public' + i}>
                <button
                  onClick={() => {
                    mapRef.current?.flyTo({ center: [p.longitude, p.latitude], zoom: 16 });
                    setQuery('');
                    onLocationSelect?.(p);
                  }}
                >
                  {p.name}
                  <small>OpenStreetMap / Nominatim · submitted query</small>
                </button>
                <button
                  onClick={() => {
                    setQuery('');
                    startStreet(p);
                  }}
                >
                  Explore streets here
                </button>
              </div>
            ))}
            {countries
              .filter((c) => c.name.toLowerCase().includes(query.toLowerCase()))
              .slice(0, 3)
              .map((c) => (
                <button
                  key={c.name}
                  onClick={() => {
                    mapRef.current?.fitBounds(
                      [
                        [c.bounds[0], c.bounds[1]],
                        [c.bounds[2], c.bounds[3]],
                      ],
                      { padding: 55 }
                    );
                    setQuery('');
                  }}
                >
                  <span>{c.name}</span>
                  <small>Country extent · Natural Earth</small>
                </button>
              ))}
            {matches.map((p, i) => (
              <button key={i} onClick={() => goTo(p)}>
                <span>{p.name}</span>
                <small>
                  {p.country} · {p.region}
                </small>
              </button>
            ))}
            {!matches.length && (
              <button onClick={coordinates}>Go to coordinates (latitude, longitude)</button>
            )}
            <small>Natural Earth reference places · public domain</small>
            <button
              onClick={() => void publicAddressSearch()}
              disabled={geocoding || query.trim().length < 3}
            >
              Search public addresses
            </button>
            <small>
              Explicit search only · sent to Nominatim · © OpenStreetMap contributors. No external
              autocomplete.
            </small>
          </div>
        )}
      </div>
      <div className="globe-toolbar" aria-label="Earth view controls">
        <select
          aria-label="Earth projection"
          value={cityView ? 'city' : projection}
          onChange={(e) => {
            const city = e.target.value === 'city';
            setCityView(city);
            setProjection(city ? 'mercator' : e.target.value);
            if (city)
              mapRef.current?.easeTo({
                zoom: Math.max(15, mapRef.current.getZoom()),
                pitch: 55,
                duration: 650,
              });
          }}
        >
          <option value="globe">3D Globe</option>
          <option value="mercator">2D Map</option>
          {!compact && <option value="city">3D City · available building heights</option>}
        </select>
        {!compact && (
          <button
            aria-pressed={rotate}
            onClick={() => setRotate(!rotate)}
            title="Optional globe rotation; dragging stops rotation"
          >
            {rotate ? 'Stop rotation' : 'Rotate'}
          </button>
        )}
      </div>
      <div className="map-tools">
        {!compact && (
          <button
            disabled={!ready}
            title="Explore available real street imagery and local geological context"
            aria-label="Open Street Explorer"
            onClick={() => startStreet()}
          >
            <Footprints size={18} />
          </button>
        )}
        <button
          title="Measure distance between two map points"
          aria-label="Measure distance"
          aria-pressed={measuring}
          onClick={() => {
            measuringRef.current = !measuring;
            setMeasuring(!measuring);
            measurementPoints.current = [];
            setDistance(!measuring ? 'Select two points on the map' : '');
          }}
        >
          <Ruler size={17} />
        </button>
        <button
          title="Download map with attribution"
          aria-label="Download map screenshot"
          onClick={screenshot}
        >
          <Camera size={17} />
        </button>
        <button
          title="Fit selected region (F)"
          aria-label="Fit selected region"
          onClick={() =>
            bounds[2] - bounds[0] >= 359
              ? mapRef.current && mapRef.current.flyTo(globalCamera(mapRef.current))
              : mapRef.current?.fitBounds(
                  [
                    [bounds[0], bounds[1]],
                    [bounds[2], bounds[3]],
                  ],
                  { padding: 55 }
                )
          }
        >
          <LocateFixed size={17} />
        </button>
        <button
          title="Global view"
          aria-label="Global view"
          onClick={() => mapRef.current && mapRef.current.flyTo(globalCamera(mapRef.current))}
        >
          <Crosshair size={17} />
        </button>
        <button
          title="Map layers"
          aria-label="Map layers"
          aria-expanded={layerPanel}
          onClick={() => setLayerPanel(!layerPanel)}
        >
          <Layers size={17} />
        </button>
        <button
          title="Full screen"
          aria-label="Full screen map"
          onClick={() => {
            if (document.fullscreenElement) void document.exitFullscreen();
            else
              void container.current?.parentElement
                ?.requestFullscreen()
                .catch(() => setNotice('Full screen is unavailable in this browser.'));
          }}
        >
          <Expand size={17} />
        </button>
        <button title="Save current map view" aria-label="Save map view" onClick={saveView}>
          <Bookmark size={16} />
        </button>
        {saved && (
          <button
            title="Restore saved map view"
            aria-label="Restore saved map view"
            onClick={() => mapRef.current?.easeTo(saved)}
          >
            ↩
          </button>
        )}
      </div>
      {layerPanel && (
        <section className="layer-manager" aria-label="Layer manager">
          <header>
            <strong>Map layers</strong>
            <button aria-label="Close layers" onClick={() => setLayerPanel(false)}>
              <X size={16} />
            </button>
          </header>
          <LayerPresetControls current={layerSettings} apply={applyLayers} />
          <label>
            Basemap
            <select aria-label="Map style" value={styleChoice} onChange={(e) => setStyle(e.target.value)}>
              <option value="auto">Follow application theme</option>
              <option value="dark">Dark geographic</option>
              <option value="light">Light geographic</option>
              <option value="natural">Natural geographic</option>
              <option value="satellite">NASA Blue Marble · historical composite</option>
            </select>
          </label>
          <label>
            Viewing angle <output>{pitch}°</output>
            <input
              aria-label="Viewing angle"
              type="range"
              min="0"
              max="60"
              value={pitch}
              onChange={(e) => {
                setPitch(Number(e.target.value));
                mapRef.current?.setPitch(Number(e.target.value));
              }}
            />
          </label>
          {style === 'satellite' && (
            <p>
              NASA Blue Marble shaded relief / bathymetry. Historical composite imagery; maximum native level
              8, not a live satellite feed or measured 3D terrain. Polar raster coverage ends at 85.05°.
            </p>
          )}
          <label>
            Marker color
            <select aria-label="Marker color" value={color} onChange={(e) => setColor(e.target.value)}>
              <option value="depth">Depth</option>
              <option value="magnitude">Magnitude</option>
              <option value="age">Event age</option>
              <option value="source">Data source</option>
            </select>
          </label>
          <label className="check-label">
            <input
              type="checkbox"
              checked={education === 'on'}
              onChange={(e) => setEducation(e.target.checked ? 'on' : 'off')}
            />
            Educational mode
          </label>
          {education === 'on' && (
            <p>
              Select a fault for its geological meaning and mapped attributes. Select a plate boundary to
              learn about its context. <Term name="Depth" />
            </p>
          )}
          <strong>Seismic activity / geographic / monitoring</strong>
          <div className="layer-options">
            {[
              ['Observed earthquakes', quakeLayer, setQuakeLayer],
              ['Observed event density', density, setDensity],
              ['Administrative boundaries', boundary, setBoundary],
              ['Station epochs', stationLayer, setStationLayer],
              ['Experimental forecast cells', forecastLayer, setForecastLayer],
            ].map(([name, value, set]) => (
              <label key={String(name)}>
                <input
                  type="checkbox"
                  checked={Boolean(value)}
                  disabled={
                    (name === 'Station epochs' && !stations?.features.length) ||
                    (name === 'Experimental forecast cells' && !cells.length)
                  }
                  onChange={(e) => (set as (v: boolean) => void)(e.target.checked)}
                />
                {String(name)}
              </label>
            ))}
            {['Aftershock surface · no spatial model'].map((name) => (
              <label key={name}>
                <input type="checkbox" disabled />
                {name}
              </label>
            ))}
          </div>
          <strong>Geological reference layers</strong>
          <label>
            Fault movement
            <select
              aria-label="Map fault movement"
              value={faultMovement}
              onChange={(e) => setFaultMovement(e.target.value)}
            >
              {['all', 'strike-slip', 'reverse', 'normal', 'oblique', 'unspecified'].map((v) => (
                <option key={v} value={v}>
                  {v}
                </option>
              ))}
            </select>
          </label>
          <label>
            Fault inventory
            <select
              aria-label="Fault inventory"
              value={faultScope}
              onChange={(e) => {
                setFaultScope(e.target.value);
                setInternalFault(undefined);
                onFaultSelect?.(undefined);
              }}
            >
              <option value="global">Global GEM harmonized · source interpretations retained</option>
              <option value="philippines">Philippines constituent · 116 reference segments</option>
            </select>
          </label>
          <label className="check-label">
            <input
              type="checkbox"
              checked={platePolygons}
              onChange={(e) => setPlatePolygons(e.target.checked)}
            />
            PB2002 tectonic plate areas
          </label>
          <label className="check-label">
            <input
              type="checkbox"
              aria-label="Mapped active faults"
              checked={faultLayer}
              disabled={!faultQuery.data?.available}
              onChange={(e) => setFaultLayer(e.target.checked)}
            />
            Mapped active faults
          </label>
          <label className="check-label">
            <input
              type="checkbox"
              aria-label="Tectonic plate boundaries"
              checked={plateLayer}
              disabled={!plateQuery.data?.features.length}
              onChange={(e) => setPlateLayer(e.target.checked)}
            />
            Tectonic plate boundaries / subduction
          </label>
          {regionalStatus.data?.available && (
            <label className="check-label">
              <input
                type="checkbox"
                aria-label="European fault-source models (EFSM20)"
                checked={regionalLayer}
                onChange={(e) => setRegionalLayer(e.target.checked)}
              />
              European fault-source models (EFSM20)
            </label>
          )}
          {regionalLayer && (
            <p className="inspector-note">
              EFSM20 dashed lines: modeled source top-edge projections, which can be buried. Separate from GEM
              surface traces and proximity calculations.{' '}
              {regionalQuery.isError
                ? 'Geometry request failed; toggle the layer to retry.'
                : regionalQuery.data?.available && regionalQuery.data.features.length === 0
                  ? 'No EFSM20 model records in this view.'
                  : regionalQuery.data?.reason}
            </p>
          )}
          <p>
            {faultQuery.isError ? 'Fault geometry request failed.' : faultQuery.data?.reason}
            {plateQuery.isError ? ' Plate boundary request failed.' : plateQuery.data?.reason}
          </p>
          {faultScope === 'global' && (
            <p className="inspector-note">
              This inventory has gaps. No visible trace does not establish that faults are absent. Country
              coverage is available in the Global Fault Explorer.
            </p>
          )}
          {faultQuery.data?.truncated && (
            <p role="status">
              Showing {faultQuery.data.features.length.toLocaleString()} of{' '}
              {faultQuery.data.total?.toLocaleString()} matching traces. Zoom in to load a smaller area.
            </p>
          )}
          {faultQuery.data?.available && faultQuery.data.features.length === 0 && (
            <p role="status">No mapped fault records in the acquired inventory for the current view.</p>
          )}
          {faultMovement !== 'all' && (
            <p role="status">Faults are filtered to {faultMovement} movement. Other classes are hidden.</p>
          )}
          <label>
            Adjust layer
            <select
              aria-label="Opacity layer"
              value={opacityTarget}
              onChange={(e) => setOpacityTarget(e.target.value)}
            >
              <option value="faults">Mapped active faults</option>
              <option value="plates">Plate boundaries</option>
              {regionalStatus.data?.available && <option value="regionalModels">EFSM20 source models</option>}
              <option value="events">Observed earthquakes</option>
              <option value="forecast">Experimental cells</option>
              <option value="density">Observed density</option>
              <option value="stations">Station epochs</option>
              <option value="boundaries">Administrative boundaries</option>
            </select>
          </label>
          <label>
            Opacity <output>{Math.round(opacity * 100)}%</output>
            <input
              aria-label="Layer opacity"
              type="range"
              min="0.1"
              max="1"
              step="0.05"
              value={opacity}
              onChange={(e) => setOpacities({ ...opacities, [opacityTarget]: Number(e.target.value) })}
            />
          </label>
          <details>
            <summary>Sources & availability</summary>
            <p>
              Earthquakes: USGS ComCat. Latest visible origin:{' '}
              {events[0]?.time.slice(0, 16).replace('T', ' ') || 'No events'} UTC. Density is a smoothed count
              of loaded observations, not a forecast.
            </p>
            <p>Stations: EarthScope inventory epochs; not guaranteed currently operating.</p>
            <p>
              NASA Blue Marble is historical raster imagery. Elevation terrain, GNSS coverage and spatial
              aftershock surfaces are unavailable. No fictional layers are displayed.
            </p>
            {[faultQuery.data, plateQuery.data, regionalLayer ? regionalQuery.data : undefined]
              .filter(Boolean)
              .map((layer, i) => (
                <div key={i}>
                  <p>
                    {layer?.metadata?.provider} · {layer?.metadata?.publication}. Acquired{' '}
                    {layer?.metadata?.downloaded_at.slice(0, 10)}.
                  </p>
                  <p>{layer?.metadata?.limitations}</p>
                  <a href={layer?.metadata?.source_url} target="_blank" rel="noreferrer">
                    Original geographic dataset ↗
                  </a>
                  <p>
                    <a href={layer?.metadata?.license_url} target="_blank" rel="noreferrer">
                      {layer?.metadata?.license}
                    </a>
                  </p>
                </div>
              ))}
            <a href="https://openfreemap.org/quick_start/" target="_blank" rel="noreferrer">
              Basemap source and usage
            </a>
          </details>
        </section>
      )}
      {!ready && !error && <div className="map-loading-label">Loading geographic tiles…</div>}
      {error && (
        <div className="map-error" role="status">
          {error}
          <button
            onClick={() => {
              setStyleRetry((v) => v + 1);
              setError('');
            }}
          >
            Retry
          </button>
        </div>
      )}
      {notice && (
        <button className="map-notice" onClick={() => setNotice('')}>
          <Check size={13} />
          {notice}
          <X size={12} />
        </button>
      )}
      <details
        className="map-legend"
        aria-label="Map legend"
        open={bounds[2] - bounds[0] < 90 && !regionalModel && faultId === undefined && !plateInfo}
      >
        <summary>
          Legend ·{' '}
          {isQuality
            ? 'catalog support / MAXC'
            : forecastLayer && cells.length
              ? 'forecast probability'
              : color === 'depth'
                ? 'depth and magnitude'
                : color}
        </summary>
        {(faultLayer || plateLayer || platePolygons || regionalLayer) && (
          <div className="geological-legend">
            {faultLayer && (faultQuery.data?.features.length ?? 0) > 0 && (
              <>
                <strong>Fault traces · GEM · CC BY-SA 4.0</strong>
                <span>
                  Coral: strike-slip · amber: reverse · blue: normal · mauve: oblique · tan: unspecified
                </span>
              </>
            )}
            {faultLayer && faultQuery.data?.available && faultQuery.data.features.length === 0 && (
              <span>No GEM traces loaded in this view; source coverage is incomplete.</span>
            )}
            {platePolygons && (
              <span>Teal areas: PB2002 tectonic plates · generalized reference model (2003), ODC-By 1.0</span>
            )}
            {regionalLayer && (
              <span>
                Indigo dashes: EFSM20 modeled source top edges · can be buried; not surface traces · INGV /
                Basili et al., CC BY 4.0
              </span>
            )}
            {plateLayer && (
              <span>
                Cyan: PB2002 plate boundaries · short thick dashes: subduction; long thin dashes: other /
                unspecified · ODC-By 1.0
              </span>
            )}
            <small>Reference mapping; not hazard boundaries</small>
          </div>
        )}
        {isQuality ? (
          <>
            <strong>Descriptive MAXC · magnitude</strong>
            <div className="legend-items">
              {[
                ['#858b92', '<50 observations'],
                ['#c0ddd0', '≤M3'],
                ['#4b9eaa', 'M4.5'],
                ['#284d64', '≥M6'],
              ].map(([c, t]) => (
                <span key={t}>
                  <i style={{ background: c }} />
                  {t}
                </span>
              ))}
            </div>
            <small>10° acquired-catalog cells; not forecast or hazard.</small>
          </>
        ) : events.length === 0 && !cells.length ? (
          <span>No event observations loaded in this geological view.</span>
        ) : forecastLayer && cells.length ? (
          <>
            <strong>Experimental P(N ≥ 1) / cell</strong>
            <div className="probability-scale" />
            <div className="legend-ends">
              <span>0%</span>
              <span>100%</span>
            </div>
          </>
        ) : (
          <>
            <strong>
              {color === 'depth'
                ? 'Depth (km)'
                : color === 'age'
                  ? observationTime
                    ? 'Age at replay cutoff'
                    : 'Event age'
                  : color === 'magnitude'
                    ? 'Magnitude'
                    : 'Reporting source'}
            </strong>
            <div className="legend-items">
              {(color === 'depth'
                ? [
                    ['#d6aa67', '0–70'],
                    ['#69aaa6', '70–300'],
                    ['#929cc4', '≥300'],
                    ['#a2a7ac', 'Unknown'],
                  ]
                : color === 'age'
                  ? [
                      ['#df865e', '<1 day'],
                      ['#d6aa67', '1–7d'],
                      ['#69aaa6', '7–30d'],
                      ['#929ba7', '>30d'],
                    ]
                  : color === 'magnitude'
                    ? [
                        ['#69aaa6', '<5'],
                        ['#d6aa67', '5–6'],
                        ['#df865e', '6–7'],
                        ['#d96059', '≥7'],
                      ]
                    : [['#69aaa6', 'USGS catalog']]
              ).map(([c, t]) => (
                <span key={t}>
                  <i style={{ background: c }} />
                  {t}
                </span>
              ))}
            </div>
            <small>Circle size = magnitude · clusters = event count</small>
          </>
        )}
      </details>
      <div className="map-coordinates mono">{cursor}</div>
    </div>
  );
}
