'use client';
import { useCallback, useSyncExternalStore } from 'react';
function subscribe(listener: () => void) {
  window.addEventListener('storage', listener);
  window.addEventListener('seismoai-preferences', listener);
  return () => {
    window.removeEventListener('storage', listener);
    window.removeEventListener('seismoai-preferences', listener);
  };
}
export function usePreference(
  key: string,
  fallback: string,
  allowed: string[]
): [string, (value: string) => void] {
  const value = useSyncExternalStore(
    subscribe,
    () => {
      try {
        const saved = window.localStorage.getItem(key);
        return saved && allowed.includes(saved) ? saved : fallback;
      } catch {
        return fallback;
      }
    },
    () => fallback
  );
  // Stable writers keep map/chart effects independent of ordinary component renders.
  const allowedIdentity = JSON.stringify(allowed);
  const save = useCallback(
    (next: string) => {
      if (!(JSON.parse(allowedIdentity) as string[]).includes(next)) return;
      try {
        window.localStorage.setItem(key, next);
        window.dispatchEvent(new Event('seismoai-preferences'));
      } catch {
        /* Storage may be disabled; retain the safe default. */
      }
    },
    [key, allowedIdentity]
  );
  return [value, save];
}

function mediaSubscribe(listener: () => void) {
  const media = window.matchMedia('(prefers-color-scheme: dark)');
  media.addEventListener('change', listener);
  return () => media.removeEventListener('change', listener);
}
export function useTheme(): [string, (v: string) => void, string] {
  const [choice, setChoice] = usePreference('seismoai-theme', 'system', ['light', 'dark', 'system']);
  const dark = useSyncExternalStore(
    mediaSubscribe,
    () => window.matchMedia('(prefers-color-scheme: dark)').matches,
    () => true
  );
  return [choice, setChoice, choice === 'system' ? (dark ? 'dark' : 'light') : choice];
}
export function useDensity(): [string, (v: string) => void] {
  return usePreference('seismoai-density', 'comfortable', ['compact', 'comfortable', 'large']);
}
