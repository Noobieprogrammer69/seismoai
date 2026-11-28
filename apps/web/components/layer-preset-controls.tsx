'use client';
import { useEffect, useState } from 'react';
import { modes, preset, validLayers, type LayerSettings } from './layer-presets';
const key = 'seismoai-layer-presets-v1';
export function LayerPresetControls({
  current,
  apply,
}: {
  current: LayerSettings;
  apply: (value: LayerSettings) => void;
}) {
  const [saved, setSaved] = useState<{ name: string; layers: LayerSettings }[]>([]);
  const [name, setName] = useState('');
  const [notice, setNotice] = useState('');
  useEffect(() => {
    try {
      const data: unknown = JSON.parse(localStorage.getItem(key) || '[]');
      if (Array.isArray(data))
        queueMicrotask(() =>
          setSaved(
            data
              .filter((v) => v && typeof v.name === 'string' && v.name.length <= 64 && validLayers(v.layers))
              .slice(0, 10)
          )
        );
    } catch {
      /* Invalid local preferences do not block real map data. */
    }
  }, []);
  function persist(next: typeof saved) {
    try {
      localStorage.setItem(key, JSON.stringify(next));
      setSaved(next);
      setNotice('Saved locally on this browser.');
    } catch {
      setNotice('Browser storage unavailable. Export a map view instead.');
    }
  }
  return (
    <details className="layer-preset-controls">
      <summary>Layer studio · presets</summary>
      <label>
        Scientific preset
        <select
          aria-label="Scientific layer preset"
          defaultValue=""
          onChange={(e) => {
            const found = modes.find((v) => v.id === e.target.value);
            if (found) apply(preset(found.id));
            e.target.value = '';
          }}
        >
          <option value="">Choose layers…</option>
          {modes.map((m) => (
            <option key={m.id} value={m.id}>
              {m.title === 'Surface'
                ? 'Global Seismicity'
                : m.title === 'Geology'
                  ? 'Tectonic Explorer'
                  : m.title === 'Underground'
                    ? 'Underground Research'
                    : m.title === 'Forecast'
                      ? 'Forecast Analysis'
                      : 'Historical Earthquakes'}
            </option>
          ))}
        </select>
      </label>
      <p>
        Presets arrange available layers. They do not generate new observations, forecasts or underground
        geometry.
      </p>
      <label>
        Save current layers
        <input
          aria-label="Layer preset name"
          maxLength={64}
          value={name}
          onChange={(e) => setName(e.target.value)}
          placeholder="Research view name"
        />
      </label>
      <button
        disabled={!name.trim() || saved.length >= 10}
        onClick={() => {
          persist(
            [...saved.filter((v) => v.name !== name.trim()), { name: name.trim(), layers: current }].slice(
              0,
              10
            )
          );
          setName('');
        }}
      >
        Save layer preset
      </button>
      {saved.map((v) => (
        <div className="preset-row" key={v.name}>
          <button onClick={() => apply(v.layers)}>{v.name}</button>
          <button
            aria-label={'Delete layer preset ' + v.name}
            onClick={() => persist(saved.filter((p) => p.name !== v.name))}
          >
            ×
          </button>
        </div>
      ))}
      {notice && <p role="status">{notice}</p>}
    </details>
  );
}
