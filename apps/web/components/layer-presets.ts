export type EarthMode = 'surface' | 'geology' | 'underground' | 'forecast' | 'history';
export type LayerSettings = {
  visible: Record<
    'events' | 'density' | 'faults' | 'plates' | 'plateAreas' | 'stations' | 'forecast' | 'regionalModels',
    boolean
  >;
  color: 'depth' | 'magnitude' | 'age' | 'source';
  opacities: Record<string, number>;
};
export const modes: { id: EarthMode; title: string; description: string }[] = [
  {
    id: 'surface',
    title: 'Surface',
    description: 'Recorded earthquakes on real geography. Catalog coverage varies by place and period.',
  },
  {
    id: 'geology',
    title: 'Geology',
    description:
      'Mapped faults and broad tectonic structures. Missing traces do not establish absence of faults.',
  },
  {
    id: 'underground',
    title: 'Underground',
    description:
      'Draw a geodesic section and inspect recorded hypocenter depths. Slab geometry remains unavailable.',
  },
  {
    id: 'forecast',
    title: 'Forecast',
    description:
      'Actual archived cell probabilities where supported; no global model transfer or regional probability summation.',
  },
  {
    id: 'history',
    title: 'Historical',
    description:
      'Replay the loaded recorded catalog in chronological order. Sparse observations do not establish low past activity.',
  },
];
export function preset(id: EarthMode): LayerSettings {
  return {
    visible: {
      events: true,
      density: false,
      faults: id === 'geology',
      plates: id === 'geology',
      plateAreas: false,
      stations: false,
      forecast: id === 'forecast',
      regionalModels: false,
    },
    color: id === 'history' ? 'age' : 'depth',
    opacities: {
      events: 0.9,
      forecast: 0.45,
      density: 0.6,
      stations: 1,
      boundaries: 0.65,
      faults: 1,
      plates: 0.9,
      regionalModels: 0.9,
    },
  };
}
export function validLayers(value: unknown): value is LayerSettings {
  if (!value || typeof value !== 'object') return false;
  const v = value as LayerSettings;
  return (
    !!v.visible &&
    !!v.opacities &&
    ['depth', 'magnitude', 'age', 'source'].includes(v.color) &&
    Object.keys(preset('surface').visible).every(
      (k) => typeof v.visible[k as keyof LayerSettings['visible']] === 'boolean'
    ) &&
    Object.keys(v.opacities).length <= 12 &&
    Object.values(v.opacities).every((n) => typeof n === 'number' && Number.isFinite(n) && n >= 0.1 && n <= 1)
  );
}
