# GitHub source backup: owner-controlled upload

Prepared28November2026. **No push, remote, deployment, hosting, paid service, model training or data download was performed.** All upload commands below are manual, for the owner to run only after approving the upload.

## What is ready

- Application source, tests, migrations, pinned dependencies, blank `.env.example`, docs, provenance JSON and one attributed real screenshot.
- `AGENTS.md`, all nine reusable templates under `configs/agent-office/agents/`, role instructions, policy/task seeds, Office integration scripts and pinned dependency manifests. No auth/config/transcripts/live task database.
- `.gitignore` excludes env variants, credential formats, machine configs, databases, raw/processed datasets, models, checkpoints, caches, generated artifacts and the unreviewed observer fork. `.dockerignore` also excludes private/generated inputs.
- `scripts/prepare_github.py` independently audits an allowlisted source tree, applies Git ignore rules, checks file sizes and common secret patterns, and verifies copied bytes by SHA256. Findings contain paths/line numbers, never secret values. It refuses unresolved findings and existing export directories.
- The existing GitHub workflow is **manual `workflow_dispatch` only**. It defines tests/builds, no deployment. Do not enable/run hosted jobs without checking your GitHub plan's usage/billing. You do not need Actions to back up source.

The project-wide software license is undecided. **Create a private repository** for this backup. Do not select an arbitrary license, redistribute excluded datasets or assume dependency licenses cover original code. Existing notices are retained in [NOTICE.md](NOTICE.md).

## Existing Git limitation and backup boundary

This workspace's `.git` is empty/read-only; `git status --short` returns “not a git repository.” Do **not** remove, chmod, replace or initialize over that mount. The existing source checkpoint history is separately stored at `artifacts/recovery/source.git`; it may contain historical machine information, so it is deliberately not exported/imported.

The prepared upload directory is:

```text
/home/jover/seismicAi/.local/github-publication-20261128
```

It is a new source-only copy, without `.git`, remotes or commits. No original file was moved or deleted. Your original datasets, SQLite, model/reference artifacts, raw history, forecast archive, task ledger, Office fork and source checkpoints remain at their existing laptop paths. **GitHub will back up source only, not those excluded local files.** Existing SQLite backup commands are documented in README/PROGRESS; a separate local/offline backup is still needed for datasets/models. No large backup copy was made here.

## 1. Review the prepared files locally

The publication helper requires Python3 and the Git CLI on PATH (available on this laptop). It does not require the application environment or install dependencies.

```bash
cd /home/jover/seismicAi/.local/github-publication-20261128
python3 scripts/prepare_github.py
```

Require zero findings. Read `.gitignore`, `.env.example`, `NOTICE.md`, `docs/PUBLICATION_REVIEW.md` and README. The scan is heuristic, not proof that every possible secret is absent. Keep real admin/Mapillary tokens blank in this copy. The copied provenance describes excluded local scientific inputs; it does not bundle or independently license them.

If the original source changes later, create **another new directory** instead of overwriting this snapshot:

```bash
cd /home/jover/seismicAi
python3 scripts/prepare_github.py --export .local/github-publication-NEXT
```

Choose a new name; the script refuses existing destinations. It never creates commits/remotes or pushes. After publication, edit the working tree of a normal cloned repository, and preserve your original scientific state separately. For later transfers, generate a fresh audited snapshot, review its diff in the clone, and never copy the old managed Git metadata or use a blind destructive sync.

## 2. Create an empty repository on GitHub

Sign in through your own browser. Choose **New repository**, enter `SeismoAI` (or your preferred name), select **Private**, and create it **without** initializing a README, license or `.gitignore` because those files already exist locally. This does not publish a website. Leave Pages and all deployment integrations disabled.

Copy its SSH or HTTPS repository URL. GitHub authentication is separate from Codex authentication: reuse an existing trusted GitHub SSH/credential-manager session if available. Never paste a password/access token into a remote URL, source file, Office message or this document.

## 3. Initialize only the source-only copy and review staging

```bash
cd /home/jover/seismicAi/.local/github-publication-20261128
git init -b main
# Set repository-local author identity only if not already configured:
git config user.name "YOUR NAME"
git config user.email "YOUR GITHUB NOREPLY EMAIL"
git add --dry-run .
git add .
git diff --cached --stat
git diff --cached --check
git status --short
# Expect no output from this check:
git ls-files '.env' '.env.*' ':!*.example' '*.db' '*.sqlite*' '*.joblib' '*.pt' '.codex/*' '.aws/*' '.local/*'
```

Check all staged paths before committing; `.env.example` should be included and contain blank credentials. Do not use `git add -f`. `.gitignore` does not remove files already tracked in an existing repository; this clean initial repository avoids importing that history. If you discover a secret, stop and remove it from the publication copy/index, rotate it when appropriate, and regenerate/review a clean snapshot before any push. Do not print actual secrets in logs.

## 4. Commit locally and connect the repository

```bash
git commit -m "Prepare SeismoAI source, documentation and reproducible workflows"
# Replace OWNER and repository name; choose ONE existing authentication method:
git remote add origin git@github.com:OWNER/SeismoAI.git
# HTTPS alternative: git remote add origin https://github.com/OWNER/SeismoAI.git
git remote -v
```

If a remote already exists, inspect it and intentionally correct its URL; do not overwrite someone else's remote or history. If the remote is not empty, stop and inspect/clone it. Do not force-push.

## 5. Push only after the owner approves the upload

```bash
# MANUAL OWNER ACTION AFTER APPROVAL; not executed by Atlas:
git push -u origin main
```

Verify the GitHub file listing, private visibility, README screenshot, source notices and absence of scientific binaries/private configuration. No Pages, Vercel, Render, Railway or hosting setup is needed. This preparation leaves specialists idle and new task assignment paused; explicit `make team-resume` is a future owner decision, not a publication prerequisite.
