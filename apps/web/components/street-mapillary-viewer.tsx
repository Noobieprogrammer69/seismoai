'use client';
import { useEffect, useRef, useState } from 'react';
import type { Viewer } from 'mapillary-js';
import 'mapillary-js/dist/mapillary.css';
import { mapillary, mapillaryToken, type StreetImage } from './street-providers';

export function StreetMapillaryViewer({
  image,
  onImage,
  onBearing,
}: {
  image: StreetImage;
  onImage: (image: StreetImage) => void;
  onBearing: (value: number) => void;
}) {
  const container = useRef<HTMLDivElement>(null);
  const viewer = useRef<Viewer | null>(null);
  const shownId = useRef<string | null>(null);
  const callbacks = useRef({ onImage, onBearing });
  const [ready, setReady] = useState(false);
  const [error, setError] = useState('');
  useEffect(() => {
    callbacks.current = { onImage, onBearing };
  }, [onImage, onBearing]);
  useEffect(() => {
    let disposed = false;
    let resize: ResizeObserver | undefined;
    let metadata: AbortController | undefined;
    let lastBearing = 0;
    import('mapillary-js')
      .then(({ Viewer }) => {
        if (disposed || !container.current) return;
        const v = new Viewer({
          accessToken: mapillaryToken,
          container: container.current,
          imageTiling: false,
          component: {
            cover: false,
            spatial: false,
            cache: { depth: { sequence: 1, spherical: 0, step: 0, turn: 0 } },
          },
        });
        viewer.current = v;
        resize = new ResizeObserver(() => v.resize());
        resize.observe(container.current);
        v.on('image', (event) => {
          metadata?.abort();
          const controller = new AbortController();
          metadata = controller;
          const point = event.image.lngLat;
          const shown = event.image;
          shownId.current = shown.id;
          // SDK core metadata belongs to the photograph already on screen. Do not leave
          // the previous photograph's scientific coordinates active during a Graph refresh.
          if (
            Number.isFinite(point.lat) &&
            Number.isFinite(point.lng) &&
            Math.abs(point.lat) <= 90 &&
            Math.abs(point.lng) <= 180 &&
            /^\d+$/.test(shown.id)
          ) {
            callbacks.current.onImage({
              id: shown.id,
              provider: 'mapillary',
              latitude: point.lat,
              longitude: point.lng,
              captured_at:
                Number.isFinite(shown.capturedAt) && shown.capturedAt > 0
                  ? new Date(shown.capturedAt).toISOString()
                  : null,
              capture_timezone: 'UTC',
              heading: Number.isFinite(shown.compassAngle) ? shown.compassAngle : null,
              panorama: shown.cameraType === 'spherical',
              projection: shown.cameraType,
              sequence_id: shown.sequenceId,
              sequence_index: null,
              creator: shown.creatorUsername || 'Contributor not supplied',
              accuracy_m: null,
              source_url: 'https://www.mapillary.com/app/?pKey=' + shown.id + '&focus=photo',
              attribution: 'Mapillary · ' + (shown.creatorUsername || 'contributors') + ' · CC BY-SA',
              license_url: 'https://creativecommons.org/licenses/by-sa/4.0/',
              provider_metadata: {
                viewer_position: point,
                metadata_source: 'Official MapillaryJS displayed image core metadata',
              },
            });
          }
          mapillary
            .getImageMetadata(event.image.id, controller.signal)
            .then((value) => {
              if (
                !disposed &&
                !controller.signal.aborted &&
                Number.isFinite(point.lat) &&
                Number.isFinite(point.lng) &&
                Math.abs(point.lat) <= 90 &&
                Math.abs(point.lng) <= 180
              ) {
                setError('');
                callbacks.current.onImage({
                  ...value,
                  latitude: point.lat,
                  longitude: point.lng,
                  provider_metadata: {
                    ...value.provider_metadata,
                    viewer_position: point,
                    coordinate_meaning:
                      'MapillaryJS displayed image position; may use SfM adjustments. Original API geometry retained.',
                  },
                });
              }
            })
            .catch(() => {
              if (!disposed && !controller.signal.aborted)
                setError(
                  'Supplemental metadata could not be refreshed. Analysis uses the valid, labelled MapillaryJS image position when available.'
                );
            });
        });
        v.on('bearing', (event) => {
          if (performance.now() - lastBearing < 100) return;
          lastBearing = performance.now();
          callbacks.current.onBearing((event.bearing + 360) % 360);
        });
        setReady(true);
      })
      .catch(() => setError('Interactive viewer could not start. Use the map or retry.'));
    return () => {
      disposed = true;
      metadata?.abort();
      resize?.disconnect();
      viewer.current?.remove();
      viewer.current = null;
    };
  }, []);
  useEffect(() => {
    if (!ready || !viewer.current || shownId.current === image.id) return;
    let cancelled = false;
    viewer.current.moveTo(image.id).catch(() => {
      if (!cancelled)
        setError(
          'Mapillary image could not load. Check your client token, provider availability or choose another photograph.'
        );
    });
    return () => {
      cancelled = true;
    };
  }, [image.id, ready]);
  return (
    <div className="street-interactive-viewer">
      <div
        ref={container}
        className="street-mapillary-canvas"
        aria-label="Interactive Mapillary street imagery"
      />
      {error && (
        <p className="street-viewer-error" role="alert">
          {error}
        </p>
      )}
      <button
        className="street-reset-direction"
        onClick={() => {
          viewer.current?.setCenter([0.5, 0.5]);
          viewer.current?.setZoom(0);
        }}
      >
        Reset image direction
      </button>
    </div>
  );
}
