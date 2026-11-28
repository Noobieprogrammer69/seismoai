"""Audit/export a fresh source tree. Never copy Git history, credentials or scientific binaries."""

import argparse
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIRECTORIES = ("seismoai", "scripts", "tests", "configs", "infrastructure", "docs", ".github",
               "apps/api", "apps/web", "research", "services", "data/manifests", "tools/agent-office")
ROOT_FILES = {"Makefile", ".gitignore", ".dockerignore", ".env.example", ".node-version",
              ".python-version", "pyproject.toml", "alembic.ini", "docker-compose.yml"}
SKIP_DIRS = {".git", ".codex", ".agents", ".aws", ".local", ".venv", "node_modules", ".next",
             "__pycache__", ".cache", ".pytest_cache", ".ruff_cache", "vendor", "test-results"}
MAX_BYTES = 5 * 1024**2
PATTERNS = {
    "private key": re.compile(r"-----BEGIN (?:[A-Z0-9]+ )*PRIVATE KEY-----"),
    "GitHub token": re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})\b"),
    "cloud access key": re.compile(r"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b"),
    "API token": re.compile(r"\b(?:sk-[A-Za-z0-9_-]{24,}|xox[baprs]-[A-Za-z0-9-]{20,})\b"),
    "URL credential": re.compile(r"[a-z][a-z0-9+.-]*://[^\s/:@]+:[^\s/@]+@", re.I),
    "literal credential": re.compile(
        r'''(?im)^\s*["']?(?:[A-Z_]*(?:API_KEY|ACCESS_TOKEN|ADMIN_TOKEN|SECRET|PASSWORD|CLIENT_TOKEN))["']?\s*[:=]\s*["']([^"'\s]{16,})["']\s*[,;]?\s*$'''
    ),
}


def candidates(root):
    paths = {p for p in root.iterdir() if p.is_file() and
             (p.name in ROOT_FILES or p.suffix in {".md", ".lock", ".txt"} or p.name == "requirements-integrity.json")}
    for directory in DIRECTORIES:
        for base, dirs, files in os.walk(root / directory, followlinks=False):
            dirs[:] = sorted(d for d in dirs if d not in SKIP_DIRS and not (Path(base) / d).is_symlink())
            paths.update(Path(base) / name for name in files)
    return sorted(paths)


def ignored(root, paths):
    # Fresh, disposable metadata: never read, alter or export the workspace's managed .git/history.
    with tempfile.TemporaryDirectory(prefix="seismoai-github-audit-") as directory:
        subprocess.run(["git", "init", "--quiet", directory], check=True, capture_output=True)
        result = subprocess.run(
            ["git", f"--git-dir={directory}/.git", f"--work-tree={root}", "-c",
             "core.excludesFile=/dev/null", "check-ignore", "--no-index", "-z", "--stdin"],
            input="\0".join(paths).encode() + b"\0", capture_output=True, check=False,
        )
        if result.returncode not in (0, 1):
            raise RuntimeError("Git ignore evaluation failed")
        return set(result.stdout.decode().strip("\0").split("\0"))


def audit(root):
    paths = candidates(root)
    names = [p.relative_to(root).as_posix() for p in paths]
    excluded = ignored(root, names)
    records, findings = [], []
    for path, name in zip(paths, names, strict=True):
        if name in excluded:
            continue
        if path.is_symlink() or not path.is_file():
            findings.append({"path": name, "reason": "linked or nonregular file"})
            continue
        if path.stat().st_size > MAX_BYTES:
            findings.append({"path": name, "reason": "exceeds 5 MiB publication budget"})
            continue
        content = path.read_bytes()
        try:
            source = content.decode("utf-8")
        except UnicodeDecodeError:
            if path.suffix.lower() != ".png" or not name.startswith("docs/screenshots/"):
                findings.append({"path": name, "reason": "unapproved binary"})
                continue
        else:
            for kind, pattern in PATTERNS.items():
                for match in pattern.finditer(source):
                    findings.append({"path": name, "line": source.count("\n", 0, match.start()) + 1,
                                     "reason": kind})
        records.append({"path": name, "bytes": len(content), "sha256": hashlib.sha256(content).hexdigest()})
    return {"files": records, "file_count": len(records), "bytes": sum(p["bytes"] for p in records),
            "findings": findings, "note": "Heuristic scan; review findings and third-party notices before publication."}


def export(root, destination, report):
    if report["findings"]:
        raise ValueError("Unresolved publication findings; no export written")
    destination = destination.absolute()
    if destination.exists() or destination.is_symlink():
        raise ValueError("Export destination must be new; existing files are never replaced")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(prefix=".seismoai-export-", dir=destination.parent) as temporary:
        stage = Path(temporary) / "source"
        stage.mkdir()
        for record in report["files"]:
            source = root / record["path"]
            if source.is_symlink() or hashlib.sha256(source.read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError("Source changed since audit; rerun")
            target = stage / record["path"]
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)
            if hashlib.sha256(target.read_bytes()).hexdigest() != record["sha256"]:
                raise ValueError("Export copy failed integrity verification")
        stage.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--export", type=Path, help="New source-only directory; no Git history/commit/remote/push")
    args = parser.parse_args()
    if shutil.which("git") is None:
        parser.error("Git CLI is required for publication ignore-rule auditing")
    report = audit(ROOT)
    # Paths/line numbers only: never print matched secret values.
    print(json.dumps({k: v for k, v in report.items() if k != "files"}, indent=2))
    if report["findings"]:
        raise SystemExit(1)
    if args.export:
        export(ROOT, args.export, report)
        print(f"Source export ready: {args.export}; no Git actions performed.")


if __name__ == "__main__":
    main()
