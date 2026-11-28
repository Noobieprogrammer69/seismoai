// Public client tokens only. No credentials are accepted from a remote URL or another application.
export const mapillaryToken = process.env.NEXT_PUBLIC_MAPILLARY_ACCESS_TOKEN || '';
export type StreetPoint = { latitude: number; longitude: number };
export type StreetImage = StreetPoint & {
  id: string;
  provider: 'mapillary' | 'kartaview' | 'panoramax';
  captured_at: string | null;
  capture_timezone: string;
  heading: number | null;
  panorama: boolean;
  projection: string;
  sequence_id: string;
  sequence_index: number | null;
  creator: string;
  location_name?: string;
  accuracy_m: number | null;
  image_url?: string;
  source_url: string;
  attribution: string;
  license_url: string;
  distance_m?: number;
  provider_metadata: Record<string, unknown>;
};
export type ImageryResult = {
  status: 'available' | 'no_images' | 'unavailable' | 'setup';
  provider: string;
  images: StreetImage[];
  reason?: string;
  has_more?: boolean;
  discarded_outside_radius?: number;
};
export type Coverage = { type: 'vector'; tiles: string[]; attribution: string } | null;
export interface ImageryProvider {
  id: string;
  discoverCoverage(): Coverage;
  searchNearbyImages(point: StreetPoint, signal: AbortSignal): Promise<ImageryResult>;
  getImageMetadata(id: string, signal: AbortSignal): Promise<StreetImage>;
  getImageSequence(image: StreetImage, signal: AbortSignal): Promise<ImageryResult>;
  getNavigationOptions(
    image: StreetImage,
    images: StreetImage[]
  ): { previous?: StreetImage; next?: StreetImage };
  getAttribution(image?: StreetImage): string;
  getProviderStatus(): string;
}

async function json(url: string, signal: AbortSignal, headers?: HeadersInit) {
  const r = await fetch(url, { signal, headers });
  if (!r.ok) throw Error('Imagery provider request failed or was throttled. Use the map or retry later.');
  return r.json();
}
function distance(a: StreetPoint, b: StreetPoint) {
  const rad = Math.PI / 180;
  const dl = (((b.longitude - a.longitude + 540) % 360) - 180) * rad;
  const x =
    Math.sin(((b.latitude - a.latitude) * rad) / 2) ** 2 +
    Math.cos(a.latitude * rad) * Math.cos(b.latitude * rad) * Math.sin(dl / 2) ** 2;
  return 6371008.8 * 2 * Math.asin(Math.min(1, Math.sqrt(x)));
}
function navigation(image: StreetImage, images: StreetImage[]) {
  const ordered = images
    .filter((v) => v.sequence_id && v.sequence_id === image.sequence_id)
    .sort((a, b) =>
      a.sequence_index !== null && b.sequence_index !== null
        ? a.sequence_index - b.sequence_index
        : (a.captured_at || '').localeCompare(b.captured_at || '')
    );
  const index = ordered.findIndex((v) => v.id === image.id);
  return {
    previous: index > 0 ? ordered[index - 1] : undefined,
    next: index >= 0 ? ordered[index + 1] : undefined,
  };
}
function normalizeMapillary(raw: Record<string, unknown>): StreetImage {
  const geometry = raw.geometry as { coordinates?: number[] };
  const coords = geometry?.coordinates;
  if (
    !coords ||
    !Number.isFinite(coords[0]) ||
    !Number.isFinite(coords[1]) ||
    Math.abs(coords[0]) > 180 ||
    Math.abs(coords[1]) > 90 ||
    !/^\d+$/.test(String(raw.id))
  )
    throw Error('Mapillary returned invalid image coordinates or identity');
  const creator = raw.creator as { username?: string } | undefined;
  return {
    id: String(raw.id),
    provider: 'mapillary',
    latitude: coords[1],
    longitude: coords[0],
    captured_at: typeof raw.captured_at === 'number' ? new Date(raw.captured_at).toISOString() : null,
    capture_timezone: 'UTC',
    heading: typeof raw.compass_angle === 'number' ? raw.compass_angle : null,
    panorama: raw.is_pano === true,
    projection: raw.is_pano ? 'spherical' : 'perspective',
    sequence_id:
      typeof raw.sequence === 'string' ? raw.sequence : String((raw.sequence as { id?: string })?.id || ''),
    sequence_index: null,
    creator: creator?.username || 'Contributor not supplied',
    accuracy_m: typeof raw.gps_accuracy === 'number' ? raw.gps_accuracy : null,
    source_url: `https://www.mapillary.com/app/?pKey=${raw.id}&focus=photo`,
    attribution: `Mapillary · ${creator?.username || 'contributors'} · CC BY-SA`,
    license_url: 'https://creativecommons.org/licenses/by-sa/4.0/',
    provider_metadata: raw,
  };
}
const mapFields = 'id,geometry,captured_at,compass_angle,is_pano,sequence,creator';
async function graph(path: string, params: URLSearchParams, signal: AbortSignal) {
  if (!mapillaryToken) throw Error('Configure a free Mapillary client token to use this provider');
  return json('https://graph.mapillary.com/' + path + '?' + params, signal, {
    Authorization: 'OAuth ' + mapillaryToken,
  });
}
export const mapillary: ImageryProvider = {
  id: 'mapillary',
  discoverCoverage: () =>
    mapillaryToken
      ? {
          type: 'vector',
          tiles: [
            `https://tiles.mapillary.com/maps/vtp/mly1_public/2/{z}/{x}/{y}?access_token=${encodeURIComponent(mapillaryToken)}`,
          ],
          attribution: '© Mapillary contributors · CC BY-SA',
        }
      : null,
  async searchNearbyImages(point, signal) {
    if (!mapillaryToken)
      return {
        status: 'setup',
        provider: 'mapillary',
        images: [],
        reason: 'A free browser client token is required; account registration cannot be automated.',
      };
    const data = await graph(
      'images',
      new URLSearchParams({
        lat: String(point.latitude),
        lng: String(point.longitude),
        radius: '50',
        limit: '30',
        fields: mapFields,
      }),
      signal
    );
    if (!Array.isArray(data.data)) throw Error('Mapillary search response could not be validated');
    const images = data.data
      .map(normalizeMapillary)
      .map((v: StreetImage) => ({ ...v, distance_m: distance(point, v) }))
      .filter((v: StreetImage) => v.distance_m! <= 51)
      .sort(
        (a: StreetImage, b: StreetImage) =>
          Number(b.panorama) - Number(a.panorama) || a.distance_m! - b.distance_m!
      );
    return {
      status: images.length ? 'available' : 'no_images',
      provider: 'mapillary',
      images,
      reason: 'Bounded 50 m search, not a complete imagery census',
    };
  },
  async getImageMetadata(id, signal) {
    if (!/^\d+$/.test(id)) throw Error('Invalid Mapillary image identifier');
    return normalizeMapillary(await graph(id, new URLSearchParams({ fields: mapFields }), signal));
  },
  async getImageSequence(image, signal) {
    if (!image.sequence_id) return { status: 'no_images', provider: 'mapillary', images: [] };
    const result = await graph('image_ids', new URLSearchParams({ sequence_id: image.sequence_id }), signal);
    const ids = (Array.isArray(result.data) ? result.data : []).map((v: string | { id: string }) =>
      typeof v === 'string' ? v : v.id
    );
    const at = ids.indexOf(image.id);
    const nearby = ids.slice(Math.max(0, at - 2), Math.max(0, at - 2) + 5);
    const images: StreetImage[] = [];
    for (const id of nearby) images.push(await mapillary.getImageMetadata(id, signal));
    return {
      status: images.length ? 'available' : 'no_images',
      provider: 'mapillary',
      images,
      has_more: ids.length > images.length,
    };
  },
  getNavigationOptions: navigation,
  getAttribution: (image) => image?.attribution || '© Mapillary contributors · CC BY-SA',
  getProviderStatus: () =>
    mapillaryToken
      ? 'Client token configured; availability is checked on request'
      : 'Free client token not configured',
};
export const kartaview: ImageryProvider = {
  id: 'kartaview',
  discoverCoverage: () => null,
  searchNearbyImages: (point, signal) =>
    json(
      '/api/street/nearby?' +
        new URLSearchParams({
          latitude: String(point.latitude),
          longitude: String(point.longitude),
          radius_m: '250',
        }),
      signal
    ),
  async getImageMetadata(id, signal) {
    const d = await json('/api/street/images/' + encodeURIComponent(id), signal);
    if (!d.images?.[0]) throw Error(d.reason || 'KartaView photograph unavailable');
    return d.images[0];
  },
  getImageSequence: (image, signal) =>
    image.sequence_id
      ? json(
          `/api/street/sequence/${encodeURIComponent(image.sequence_id)}?index=${image.sequence_index || 0}`,
          signal
        )
      : Promise.resolve({ status: 'no_images', provider: 'kartaview', images: [] }),
  getNavigationOptions: navigation,
  getAttribution: (image) =>
    image?.attribution || '© Telenav and OpenStreetCam Contributors / KartaView · CC BY-SA 4.0',
  getProviderStatus: () => 'Keyless public service; requests may fail or be limited',
};
export const panoramax: ImageryProvider = {
  id: 'panoramax',
  discoverCoverage: () => null,
  searchNearbyImages: (point, signal) =>
    json(
      '/api/street/panoramax/nearby?' +
        new URLSearchParams({
          latitude: String(point.latitude),
          longitude: String(point.longitude),
          radius_m: '250',
        }),
      signal
    ),
  async getImageMetadata(id, signal) {
    const d = await json('/api/street/panoramax/images/' + encodeURIComponent(id), signal);
    if (!d.images?.[0]) throw Error(d.reason || 'Panoramax image unavailable');
    return d.images[0];
  },
  getImageSequence: (image, signal) =>
    json('/api/street/panoramax/images/' + encodeURIComponent(image.id) + '?sequence=true', signal),
  getNavigationOptions(image, images) {
    const navigation = image.provider_metadata.navigation as { prev?: string; next?: string };
    return {
      previous: images.find((v) => v.id === navigation?.prev),
      next: images.find((v) => v.id === navigation?.next),
    };
  },
  getAttribution: (image) => image?.attribution || 'Panoramax contributors · image-specific license',
  getProviderStatus: () =>
    'Keyless public federation; partial coverage and reviewed CC BY-SA 4.0 sources only',
};
export const providers = { mapillary, kartaview, panoramax };
export async function discoverNearby(point: StreetPoint, choice: string, signal: AbortSignal) {
  const results: ImageryResult[] = [];
  for (const provider of choice === 'auto'
    ? [mapillary, kartaview, panoramax]
    : [providers[choice as keyof typeof providers]]) {
    try {
      const result = await provider.searchNearbyImages(point, signal);
      results.push(result);
      if (result.images.length) return { images: result.images, results };
    } catch (error) {
      if (signal.aborted) throw error;
      results.push({
        status: 'unavailable',
        provider: provider.id,
        images: [],
        reason: 'Provider failed; no coverage conclusion is possible',
      });
    }
  }
  return { images: [] as StreetImage[], results };
}
