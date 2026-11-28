'use client';
import { useQuery } from '@tanstack/react-query';
import Link from 'next/link';
import type { Event } from './types';
export function EventContext({
  event,
  reference,
}: {
  event: Event;
  reference?: { name: string; latitude: number; longitude: number } | null;
}) {
  const q = useQuery({
    queryKey: ['event-geography', event.id, reference?.latitude, reference?.longitude],
    queryFn: async () => {
      const r = await fetch(
        `/api/earthquakes/${event.id}/geography` +
          (reference ? `?latitude=${reference.latitude}&longitude=${reference.longitude}` : '')
      );
      if (!r.ok) throw Error('Fault context unavailable');
      return r.json() as Promise<{
        faults: { id: string; name: string; distance_km: number }[];
        reference_distance_km: number | null;
        nearby_places: { name: string; distance_km: number }[];
      }>;
    },
    staleTime: 3600000,
  });
  return (
    <details>
      <summary>Geographic context</summary>
      {q.data?.reference_distance_km != null && (
        <p>
          {q.data.reference_distance_km.toFixed(1)} km from {reference?.name} (WGS84 surface distance to
          epicenter).
        </p>
      )}
      <p>Closest mapped surface traces (GEM reference inventory):</p>
      {q.isLoading ? (
        <p>Measuring trace distances…</p>
      ) : q.isError ? (
        <p>Fault context unavailable.</p>
      ) : (
        q.data?.faults.map((f) => (
          <p key={f.id}>
            {f.name} · {f.distance_km.toFixed(1)} km
          </p>
        ))
      )}
      <p>
        These distances do not establish which fault caused this earthquake. Faults at depth and incomplete
        mapping limit interpretation.
      </p>
      <p>
        Nearby reference settlements (Natural Earth):{' '}
        {q.data?.nearby_places.length
          ? q.data.nearby_places.map((p) => p.name + ' ' + p.distance_km.toFixed(1) + ' km').join('; ')
          : 'No nearby place in the reference sample.'}
      </p>
      <Link href="/faults">Inspect mapped faults →</Link>
      <p>
        Available official shaking, focal-mechanism and other product metadata can be inspected in Event
        intelligence. Missing products remain unavailable; no official sequence attribution is inferred.
      </p>
    </details>
  );
}
