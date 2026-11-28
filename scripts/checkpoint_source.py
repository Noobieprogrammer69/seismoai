"""Source-only local Git history, separate from the unavailable managed .git mount."""

import subprocess
import sys
from pathlib import Path

root = Path(__file__).resolve().parents[1]
metadata = root / "artifacts/recovery/source.git"
roots = [
    "seismoai",
    "scripts",
    "tests",
    "configs",
    "infrastructure",
    "docs",
    ".github",
    ".vscode",
    "apps/web/app",
    "apps/web/components",
    "apps/web/scripts",
    "apps/web/tests",
    "data/manifests",
    "apps/web/public",
]
files = [
    p
    for name in roots
    for p in (root / name).rglob("*")
    if p.is_file()
    and not p.is_symlink()
    and "__pycache__" not in p.parts
    and "vendor" not in p.parts
    and p.suffix in {".py", ".sh", ".ts", ".tsx", ".css", ".md", ".json", ".yml", ".mjs", ".geojson", ".svg", ".toml"}
]
files += [
    p
    for p in root.iterdir()
    if p.is_file()
    and (
        p.suffix in {".md", ".toml", ".lock", ".yml", ".ini"}
        or p.name
        in {
            "Makefile",
            ".gitignore",
            ".dockerignore",
            ".env.example",
            "requirements-postgres.txt",
            "requirements-integrity.json",
            ".python-version",
            ".node-version",
        }
    )
]
files += [
    root / "apps/web" / name
    for name in [
        "package.json",
        "package-lock.json",
        "playwright.config.ts",
        "next.config.ts",
        "tsconfig.json",
        "eslint.config.mjs",
        "postcss.config.mjs",
        ".prettierrc.json",
        "components.json",
    ]
]
files += list((root / "apps/web/public/maps").glob("*.json"))
files += list((root / "infrastructure").glob("Dockerfile*"))
files += [root / "tools/agent-office" / name for name in ("package.json", "package-lock.json")]
files = sorted(set(p for p in files if p.stat().st_size < 1024 * 1024))
prefix = ["git", f"--git-dir={metadata}", f"--work-tree={root}", "-c", "core.hooksPath=/dev/null"]
if not metadata.exists():
    metadata.parent.mkdir(parents=True, exist_ok=True)
    subprocess.run(prefix + ["init", "--initial-branch=local-recovery"], check=True, cwd=root)
paths = [str(p.relative_to(root)) for p in files]
ignored = subprocess.run(
    prefix + ["check-ignore", "--no-index", "-z", "--stdin"],
    input="\0".join(paths).encode() + b"\0", capture_output=True, cwd=root,
)
if ignored.returncode not in (0, 1):
    raise RuntimeError("Cannot evaluate source checkpoint exclusions")
excluded = set(ignored.stdout.decode().strip("\0").split("\0"))
paths = [p for p in paths if p not in excluded]
subprocess.run(prefix + ["add", "--"] + paths, check=True, cwd=root)
changed = subprocess.run(prefix + ["diff", "--cached", "--quiet"], cwd=root)
if changed.returncode:
    subprocess.run(
        prefix
        + [
            "-c",
            "user.name=SeismoAI local checkpoint",
            "-c",
            "user.email=local-checkpoint@localhost",
            "commit",
            "--quiet",
            "-m",
            " ".join(sys.argv[1:]) or "Verified source milestone",
        ],
        check=True,
        cwd=root,
    )
    subprocess.run(prefix + ["log", "-1", "--oneline"], check=True, cwd=root)
else:
    print("Source matches the last checkpoint")
