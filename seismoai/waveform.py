"""Optional, bounded FDSN data access. Detection is separate from future-event forecasts."""

import hashlib
import io
import json

import httpx

from .config import CONFIG, ROOT, utcnow

STATION_URL = "https://service.earthscope.org/fdsnws/station/1/query"
DATASELECT_URL = "https://service.earthscope.org/fdsnws/dataselect/1/query"


def station_text_to_geojson(text):
    import csv

    rows = list(csv.reader(io.StringIO(text), delimiter="|"))
    features = []
    for row in rows:
        if not row or row[0].startswith("#") or len(row) < 8:
            continue
        network, station, lat, lon, elevation, name, start, end = row[:8]
        lat, lon = float(lat), float(lon)
        if not (-90 <= lat <= 90 and -180 <= lon <= 180):
            raise ValueError("Invalid station coordinates")
        features.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [lon, lat]},
                "properties": {
                    "network": network,
                    "station": station,
                    "name": name,
                    "elevation_m": float(elevation),
                    "start": start,
                    "end": end,
                    "source": "EarthScope FDSN",
                },
            }
        )
    return {"type": "FeatureCollection", "features": features, "source": STATION_URL, "available": True}


def discover_stations():
    w, s, e, n = CONFIG["bounds"]
    response = httpx.get(
        STATION_URL,
        params={
            "format": "text",
            "level": "station",
            "minlatitude": s,
            "maxlatitude": n,
            "minlongitude": w,
            "maxlongitude": e,
            "includerestricted": "false",
        },
        timeout=60,
        follow_redirects=True,
    )
    response.raise_for_status()
    raw = ROOT / "data/raw/stations.txt"
    raw.write_text(response.text)
    geojson = station_text_to_geojson(response.text)
    (ROOT / "data/processed/stations.geojson").write_text(json.dumps(geojson))
    manifest = {
        "provider": "EarthScope",
        "dataset": "FDSN station metadata",
        "source_url": str(response.url),
        "downloaded_at": utcnow().isoformat() + "Z",
        "bounds": CONFIG["bounds"],
        "format": "FDSN pipe-separated station text",
        "records": len(geojson["features"]),
        "sha256": hashlib.sha256(response.content).hexdigest(),
        "license": "Network-specific data policies; metadata attribution retained. No waveform redistribution assumed.",
    }
    (ROOT / "data/manifests/stations.json").write_text(json.dumps(manifest, indent=2))
    return manifest


def download_waveform(network, station, location, channel, start, end):
    """Explicit single-station/channel request; at most ten minutes and 20 MiB."""
    from datetime import datetime

    duration = (datetime.fromisoformat(end) - datetime.fromisoformat(start)).total_seconds()
    if not 0 < duration <= 600:
        raise ValueError("Waveform budget is 1–600 seconds per request")
    if any("*" in value or "?" in value or "," in value for value in (network, station, location, channel)):
        raise ValueError("Wildcards and multi-station requests are disabled")
    from obspy import read

    params = dict(
        network=network,
        station=station,
        location=location or "--",
        channel=channel,
        starttime=start,
        endtime=end,
    )
    content = bytearray()
    with httpx.stream("GET", DATASELECT_URL, params=params, timeout=60, follow_redirects=True) as response:
        response.raise_for_status()
        for chunk in response.iter_bytes():
            content.extend(chunk)
            if len(content) > 20 * 1024**2:
                raise ValueError("Waveform byte budget exceeded")
    stream = read(io.BytesIO(content), format="MSEED")
    path = ROOT / "data/raw" / f"waveform-{hashlib.sha256(content).hexdigest()}.mseed"
    path.write_bytes(content)
    return stream, path


def preprocess(stream, sampling_rate=50, inventory=None):
    """Remove response only when supplied StationXML is available. No invented picks."""
    output = stream.copy()
    output.detrend("linear")
    output.taper(max_percentage=0.05)
    if inventory is not None:
        output.remove_response(inventory=inventory, output="VEL", pre_filt=[0.1, 0.2, 15, 20])
    output.filter("bandpass", freqmin=0.5, freqmax=min(15, sampling_rate * 0.4))
    output.resample(sampling_rate)
    return output
