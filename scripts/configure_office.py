"""Codex-only upstream integration. Plan first; apply from a writable local terminal."""

import argparse
import os
import shutil
import subprocess
import sys
from datetime import UTC, datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--apply", action="store_true")
    args = parser.parse_args()
    cli = ROOT / "tools/agent-office/node_modules/theagentoffice/dist/cli.js"
    state = ROOT / ".local/agent-office"
    node = shutil.which("node")
    config_dir = Path.home() / ".codex"
    skill_dir = Path.home() / ".agents"
    install = [node, str(cli), "install", "--agents", "codex"]
    env = os.environ | {"AGENT_OFFICE_HOME": str(state)}
    result = subprocess.run([*install, "--dry-run"], cwd=ROOT, env=env)
    if result.returncode:
        raise SystemExit(result.returncode)
    if not args.apply:
        print("Plan only. --apply also installs project roles and pins the MCP's local state directory.")
        return
    for path in (config_dir, skill_dir, ROOT / ".codex"):
        parent = path
        while not parent.exists():
            parent = parent.parent
        if not os.access(parent, os.W_OK):
            parser.exit(1, f"Protected read-only directory: {path}. Run this command from your own terminal.\n")
    backup = state / "backups" / datetime.now(UTC).strftime("%Y%m%dT%H%M%S%f")
    backup.mkdir(parents=True, mode=0o700)
    for label, source in (("codex-config.toml", config_dir / "config.toml"),
                          ("office-skill.md", skill_dir / "skills/agent-office/SKILL.md")):
        if source.exists():
            target = backup / label
            shutil.copyfile(source, target)
            target.chmod(0o600)
    subprocess.run([*install, "--yes"], cwd=ROOT, env=env, check=True)
    subprocess.run(["codex", "mcp", "add", "agentoffice", "--env", f"AGENT_OFFICE_HOME={state}",
                    "--", node, str(cli), "mcp", "--agent", "codex"], cwd=ROOT, env=env, check=True)
    subprocess.run([sys.executable, "-m", "scripts.install_team_agents", "--apply"], cwd=ROOT, check=True)
    print("Codex-only setup installed. Restart Codex to discover MCP tools and project agents.")


if __name__ == "__main__":
    main()
