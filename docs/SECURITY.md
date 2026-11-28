# Local security model

The API binds loopback in native development; Compose publishes to 127.0.0.1 only. SQLAlchemy binds query parameters. Pydantic/FastAPI validate query limits and coordinates. Administration defaults disabled and requires a token of at least 24 characters, checked in constant time. Expensive jobs run one at a time with a cross-process lock. GET endpoints do not start training or downloads. Public notifications are disabled.

Event popup content uses DOM text, React escapes text, CSV export neutralizes formula-leading characters, raw paths use generated checksums and models load only from locally generated registry paths with checksum verification. Uploaded arbitrary model files are unsupported. Never load untrusted pickle/joblib. HTTPS verification remains enabled; PHIVOLCS certificate verification failure was recorded rather than bypassed.

SQLite backups use the online backup API. No destructive migration downgrade is offered. Forecast archive mutation is blocked by triggers. Restore backups only after explicitly stopping owned writers. Use pg_dump for the optional PostgreSQL profile.

The production npm dependency audit completed with zero reported vulnerabilities on 2026-11-26. This is not a blanket security guarantee. Python advisory auditing, external penetration testing, distributed auth/rate limiting and independent scientific review remain future work. Do not expose this development research stack directly to the public internet without those controls.
