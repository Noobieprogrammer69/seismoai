# Integration decisions

1. Use requested upstream bas3line/agent-office0.3.0, MIT, source169b5490b8cf42f4e89e079ae2ae6b3b96d15137. Avoid similarly named incompatible projects. Package integrity is registry-verified and lockfile-pinned.
2. Isolated developer package; no change to Next/FastAPI production dependencies. No lifecycle scripts, optional node-pty or global npm install. Upstream supports a Python terminal fallback; doctor reports it on the host. Browser launching still requires actual local validation.
3. Explicit localhost/local-only flags. No cloud discovery, key import, transcript upload, service installation or public bind. The restricted-session Docker fallback intentionally offers observation only.
4. Preserve Codex ChatGPT login/security. No auth files copied; no API key or provider override; no unrestricted execution flags. User config remains unchanged here. Private config backups are ignored and not published.
5. Official documented native custom-agent format staged, not invented slash commands. The protected project `.codex` cannot be written from this session. Role prompts/native delegation work independently of installing those templates.
6. Simple SQLite task ledger rather than another orchestration server. Atomic claims, scoped ownership, one active specialist, review gates and append-only task history; no uncontrolled autonomous loop. Existing foreground Codex session remains the coordinator.
7. Managed `.git` is readonly/empty. Reuse `artifacts/recovery/source.git` and `scripts/checkpoint_source.py`; avoid worktrees/branches that would write the protected mount. Sequential scoped ownership is the supported local alternative. Never push automatically.
8. First specialist task improves recovery evidence integrity without downloading data or retraining models. It does not alter forecast inference, archived competition windows, geological geometry or model selection.
9. Cosmetic office departments/SeismoAI artwork are deferred. The real office accurately shows only running sessions, with upstream Codex nicknames and genuine role status lines.
