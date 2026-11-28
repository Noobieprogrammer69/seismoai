"""Plan or install supported project-scoped native Codex agent definitions; no global config edits."""

import argparse
import hashlib
import shutil
import tomllib
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true", help="Run from your own terminal if .codex is protected here")
    args = parser.parse_args()
    sources = sorted((ROOT / "configs/agent-office/agents").glob("*.toml"))
    destination = ROOT / ".codex/agents"
    for source in sources:
        data = tomllib.loads(source.read_text())
        assert {"name", "description", "developer_instructions"} <= data.keys()
        target = destination / source.name
        digest = hashlib.sha256(source.read_bytes()).hexdigest()
        same = target.exists() and target.read_bytes() == source.read_bytes()
        print(f"{'Unchanged' if same else 'Install'} .codex/agents/{source.name} sha256={digest}")
        if args.apply and not same:
            destination.mkdir(parents=True, exist_ok=True)
            if target.exists():
                stamp = datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
                backup = ROOT / ".local/agent-office/backups" / stamp
                backup.mkdir(parents=True, mode=0o700)
                shutil.copy2(target, backup / source.name)
            from seismoai.durable import atomic_path

            with atomic_path(target) as temporary:
                temporary.write_bytes(source.read_bytes())
    print("Global Codex config, authentication and permission settings are unchanged.")


if __name__ == "__main__":
    main()
