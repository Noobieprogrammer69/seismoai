'use client';
import { useCallback, useEffect, useMemo, useState } from 'react';
import { useQuery } from '@tanstack/react-query';
import { Chart, axis } from './chart';
import type { Event } from './types';
import type { FeatureCollection } from 'geojson';

export function EarthTimeline({
  events,
  active,
  onCutoff,
}: {
  events: Event[];
  active: boolean;
  onCutoff: (cutoff: string | null) => void;
}) {
  const ordered = useMemo(() => [...events].sort((a, b) => a.time.localeCompare(b.time)), [events]);
  const [index, setIndex] = useState(Number.MAX_SAFE_INTEGER);
  const [playing, setPlaying] = useState(false);
  const [speed, setSpeed] = useState(10);
  const position = Math.min(index, ordered.length);
  useEffect(() => {
    if (!active) return;
    onCutoff(position ? ordered[position - 1].time : null);
  }, [position, ordered, onCutoff, active]);
  useEffect(() => {
    if (!active || position >= ordered.length) {
      if (playing) queueMicrotask(() => setPlaying(false));
      return;
    }
    if (!playing) return;
    const timer = setInterval(() => setIndex((i) => Math.min(ordered.length, i + speed)), 700);
    return () => clearInterval(timer);
  }, [playing, active, ordered.length, speed, position]);
  return (
    <section className="earth-tool-panel" hidden={!active} aria-label="Earth time machine">
      <div className="earth-tool-toolbar">
        <strong>Recorded history</strong>
        <button
          disabled={!ordered.length}
          onClick={() => {
            if (position >= ordered.length) setIndex(0);
            setPlaying(!playing);
          }}
        >
          {playing ? 'Pause history' : 'Play history'}
        </button>
        <select
          aria-label="Historical playback speed"
          value={speed}
          onChange={(e) => setSpeed(Number(e.target.value))}
        >
          {[1, 10, 50].map((v) => (
            <option key={v} value={v}>
              {v} events / step
            </option>
          ))}
        </select>
        <button
          onClick={() => {
            setPlaying(false);
            setIndex(ordered.length);
          }}
        >
          Reveal loaded history
        </button>
        <output className="mono">
          {position} / {ordered.length} loaded observations
        </output>
      </div>
      <input
        aria-label="Earth history timeline"
        type="range"
        min={0}
        max={ordered.length || 1}
        value={position}
        onChange={(e) => {
          setPlaying(false);
          setIndex(Number(e.target.value));
        }}
      />
      <p className="inspector-note">
        {position
          ? ordered[position - 1]?.time.slice(0, 19).replace('T', ' ') + ' UTC'
          : 'Before the first loaded event'}{' '}
        · Loaded, filtered catalog subset, not a complete historical census. Use date filters to investigate
        other periods. This is observation replay, not an as-of forecasting experiment.
      </p>
    </section>
  );
}

type SectionResult = {
  events: (Event & { along_km: number; cross_track_km: number })[];
  geometry: FeatureCollection;
  length_km: number;
  limitations: string;
  candidate_limit_reached: boolean;
};
export type SectionPick = { target: 'start' | 'end'; latitude: number; longitude: number };
export type SectionPreset = {
  serial: number;
  start_latitude: number;
  start_longitude: number;
  end_latitude: number;
  end_longitude: number;
  width_km: number;
};
export function EarthSection({
  active,
  preset,
  picked,
  onPick,
  onGeometry,
  onSelect,
}: {
  active: boolean;
  preset?: SectionPreset;
  picked: SectionPick | null;
  onPick: (target: 'start' | 'end' | null) => void;
  onGeometry: (geometry: FeatureCollection | undefined) => void;
  onSelect: (event: Event) => void;
}) {
  const [values, setValues] = useState({
    start_latitude: '10',
    start_longitude: '120',
    end_latitude: '10',
    end_longitude: '128',
    width_km: '100',
    minimum: '4.5',
    days: '3650',
  });
  const [applied, setApplied] = useState<typeof values | null>(null);
  useEffect(() => {
    if (preset)
      queueMicrotask(() =>
        setValues((v) => ({
          ...v,
          start_latitude: String(preset.start_latitude),
          start_longitude: String(preset.start_longitude),
          end_latitude: String(preset.end_latitude),
          end_longitude: String(preset.end_longitude),
          width_km: String(preset.width_km),
        }))
      );
  }, [preset]);
  useEffect(() => {
    if (picked)
      queueMicrotask(() =>
        setValues((v) => ({
          ...v,
          [picked.target + '_latitude']: picked.latitude.toFixed(5),
          [picked.target + '_longitude']: picked.longitude.toFixed(5),
        }))
      );
  }, [picked]);
  const q = useQuery({
    queryKey: ['unified-earth-section', applied],
    enabled: active && !!applied,
    queryFn: async () => {
      const r = await fetch('/api/analysis/cross-section?' + new URLSearchParams(applied!));
      if (!r.ok) throw Error('Section unavailable. Check coordinates, corridor and API.');
      return r.json() as Promise<SectionResult>;
    },
    staleTime: 300000,
  });
  useEffect(() => {
    onGeometry(active ? q.data?.geometry : undefined);
  }, [active, q.data, onGeometry]);
  const chart = useMemo(
    () => ({
      grid: { left: 75, right: 25, top: 25, bottom: 65 },
      tooltip: {
        trigger: 'item',
        formatter: (p: unknown) => {
          const e = q.data?.events[(p as { dataIndex: number }).dataIndex];
          return e
            ? `M${e.magnitude.toFixed(1)} · depth ${e.depth} km<br/>${e.along_km.toFixed(1)} km along section`
            : '';
        },
      },
      xAxis: {
        type: 'value',
        name: 'Distance along geodesic (km)',
        nameLocation: 'middle',
        nameGap: 35,
        min: 0,
        max: q.data?.length_km,
        ...axis,
        axisLabel: { ...axis.axisLabel, hideOverlap: true, formatter: (value: number) => value.toFixed(0) },
      },
      yAxis: {
        type: 'value',
        name: 'Depth (km)',
        inverse: true,
        nameLocation: 'middle',
        nameGap: 45,
        min: Math.min(0, ...(q.data?.events.map((e) => e.depth ?? 0) || [0])),
        ...axis,
      },
      series: [
        {
          type: 'scatter',
          data: q.data?.events.map((e) => [e.along_km, e.depth]),
          symbolSize: 7,
          itemStyle: { color: '#4b9eaa' },
        },
      ],
    }),
    [q.data]
  );
  const click = useCallback(
    (p: unknown) => {
      const e = q.data?.events[(p as { dataIndex: number }).dataIndex];
      if (e) onSelect(e);
    },
    [q.data, onSelect]
  );
  return (
    <section className="earth-tool-panel" hidden={!active} aria-label="Underground section tool">
      <form
        className="earth-section-form"
        onSubmit={(e) => {
          e.preventDefault();
          onPick(null);
          setApplied({ ...values });
        }}
      >
        <strong>Observed hypocenters</strong>
        <button type="button" onClick={() => onPick('start')}>
          Pick section start
        </button>
        <button type="button" onClick={() => onPick('end')}>
          Pick section end
        </button>
        {Object.entries(values).map(([k, v]) => (
          <label key={k}>
            {k.replaceAll('_', ' ')}
            <input
              aria-label={'Earth section ' + k.replaceAll('_', ' ')}
              required
              type="number"
              step="any"
              min={k.includes('latitude') ? -90 : k.includes('longitude') ? -180 : k === 'minimum' ? 0 : 1}
              max={
                k.includes('latitude')
                  ? 90
                  : k.includes('longitude')
                    ? 180
                    : k === 'width_km'
                      ? 250
                      : k === 'minimum'
                        ? 9
                        : 36525
              }
              value={v}
              onChange={(e) => setValues({ ...values, [k]: e.target.value })}
            />
          </label>
        ))}
        <button>Calculate depth section</button>
      </form>
      {q.isFetching && <p role="status">Querying bounded recorded hypocenters…</p>}
      {q.isError && <p role="alert">{q.error.message}</p>}
      {active && q.data && (
        <>
          <p className="section-result-context">
            Calculated section: {applied?.start_latitude}°, {applied?.start_longitude}° to{' '}
            {applied?.end_latitude}°, {applied?.end_longitude}° · {applied?.width_km} km corridor.
            {JSON.stringify(values) !== JSON.stringify(applied) && (
              <strong> Inputs changed. Recalculate to update the plotted observations.</strong>
            )}
          </p>
          <Chart label="Earth observed depth section" option={chart} onClick={click} />
          <p>
            {q.data.events.length} recorded hypocenters · {q.data.length_km.toFixed(1)} km section
            {q.data.candidate_limit_reached ? ' · bounded candidate sample' : ''}. Depth increases downward;
            axes are kilometers with independent screen scales, not a measured 3D Earth interior.
          </p>
          <p className="inspector-note">
            {q.data.limitations} No slab surface or underground fault planes are inferred.
          </p>
        </>
      )}
    </section>
  );
}
