# DATA-001 independent review

Reviewer: Sentinel. Decision: approved for Atlas integration of this scoped recovery fix; this does not approve native Agent Office installation/control or any scientific model.

Inspected `scripts/verify_street_services.py`, its source dependencies, durable write helpers, the previous filename-only recovery diff and all new offline tests. On 2026-11-28, independently ran:

```bash
.venv/bin/python -m pytest -q tests/test_street_verification.py
```

Result: **15 passed in 0.60 seconds**. No public provider requests, image downloads, catalog writes, training, forecasts or scientific performance measurements were performed by this review. Fixtures are isolated synthetic checkpoint data.

Verified behavior:

- A matching query/provider/source identity reuses completed stages without provider calls.
- Payload digests and registered stage file digests are checked; corrupt or missing later stages stop recovery before new provider requests.
- Legacy or incompatible evidence requires explicit refresh, which creates a separate run and preserves exact old pointer, manifest and stage bytes.
- Atomic create protects committed stages against duplicate replacement; an interrupted stage-to-registry commit can recover the already valid stage.
- Per-folder cross-process locking rejects duplicate CLI ownership. Source identity includes the verifier, provider adapter, configuration, durable writes and geographical calculation source.
- Production requests remain bounded and photographs remain separate from earthquake forecasting inputs.

Reviewed source SHA256:

```text
e4e842fb405ac64d1595a8f8bbe1f2553c182969276963140b2e56fa76683acd  scripts/verify_street_services.py
74f4ec11248b2180fcd195ffde253f7df1acf04bc42c58d2574efe1ffd7172b0  tests/test_street_verification.py
```

Limits: this is independent offline recovery verification, not a fresh imagery availability survey or country-wide coverage claim. Current legacy provider evidence was intentionally not refreshed. Checksums detect inconsistent local artifacts; they do not create an external cryptographic trust authority against a user deliberately rewriting every artifact. Existing provider delivery and Mapillary credential limitations remain unchanged. Atlas still needs the complete application regression/lint run before final integration.
