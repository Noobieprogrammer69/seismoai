# Local environment

Use Python3.13 and Node26.7.0. `scripts/setup.sh` / `make setup` install the pinned Python CPU/geology requirements with uv, run `npm ci`, and initialize SQLite. `requirements-postgres.txt` is optional; Obspy/waveform work is not part of the tested default. No deployment is needed.

| Variable | Local purpose |
|---|---|
| `DATABASE_URL` | Native default SQLite path under `data/`; Docker default `sqlite:////app/data/seismoai.db`. Comment out the relative example value for Docker. |
| `SEISMOAI_ADMIN_TOKEN` | Optional private administrator credential, minimum24 characters when enabled. Blank disables administration. Do not publish a real value. |
| `WEB_ORIGIN` | Native allowed frontend origin, default `http://localhost:3100`; Compose sets this explicitly. |
| `API_INTERNAL_URL` | Web server's API URL; native `http://127.0.0.1:8000`, Compose `http://api:8000`. Export in the web terminal when overriding; root `.env` is not automatically Next.js's app-local env. |
| `SEISMOAI_WEB_PORT`, `SEISMOAI_API_PORT` | Helpers' native ports; Compose port mappings are explicitly8000/3100 and do not use these overrides. |
| `SEISMOAI_SYNC_SECONDS` | Optional scheduler sync interval, default300s (bounded by code). No worker starts from setting this variable. |
| `SEISMOAI_CONFIG` | Optional config path, default `configs/lightweight.json`; changing it does not validate a new forecast region. |
| `SEISMOAI_TORCH_THREADS` | CPU research thread cap, default2; Makefile also sets BLAS/OpenMP limits. |
| `SEISMOAI_MIN_AVAILABLE_MB`, `SEISMOAI_MAX_RSS_MB` | Existing application job gate defaults900/1200MiB. The separate agent launch gate is1500MiB available /3GiB disk. Keep existing gates; do not lower them to force work. |
| `NEXT_PUBLIC_MAPILLARY_ACCESS_TOKEN` | Optional **public browser client token**, your own app only. Anything prefixed NEXT_PUBLIC is public in the built JS. Leave blank for publication; Docker accepts it as a build arg only when explicitly supplied. |
| `POSTGRES_PASSWORD` | Only for the optional PostGIS profile; private, not required for SQLite. |
| `SEISMOAI_CATALOG_SNAPSHOT`, `SEISMOAI_AS_OF` | Optional explicitly pinned local catalog and feature cutoff for scientific reproduction. Require original hash-verified inputs. |

Never put secrets in source, URLs, screenshots or command-line commit messages. `.env` files are ignored at every level, except the blank `.env.example`. Python loads the root `.env`; a standalone Next.js process needs exported overrides or its own ignored app-local env. Do not overwrite an existing `.env` with the example.

The default UI and catalogs use online free public sources. Imagery and maps have availability, rights and attribution restrictions ([FREE_SERVICES.md](../FREE_SERVICES.md)). No credentials are required for normal basemap/USGS operation. The existing scheduler no longer registers unattended training; manual training still changes research artifacts/active state and must be deliberate.

On the8GB laptop, run one heavy job at a time, use two numerical threads, and keep other specialists idle. No fresh installation, dependency download, training or service restart was performed for the publication handoff. Local API/web already running are left alone; worker remains resource-blocked.
