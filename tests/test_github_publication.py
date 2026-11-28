"""Publication boundaries: credentials, binaries, links and previous output stay protected."""

import shutil
from pathlib import Path

import pytest

from scripts.prepare_github import audit, export

pytestmark = pytest.mark.skipif(
    shutil.which("git") is None, reason="Publication tooling requires Git CLI; API runtime does not bundle it",
)


@pytest.fixture
def publication_tree(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / ".gitignore").write_text((Path(__file__).resolve().parents[1] / ".gitignore").read_text())
    (root / "README.md").write_text("Test source\n")
    (root / "seismoai").mkdir()
    return root


def test_private_inputs_are_excluded_at_root_and_nested(publication_tree):
    root = publication_tree
    for name in (".env", "apps/web/.env.production", ".codex/config.toml", ".aws/credentials",
                 "data/seismoai.db", "data/raw/events.json", "artifacts/models/bundle.joblib",
                 "apps/web/node_modules/private.txt", "tools/agent-office-observer-fork/private.md"):
        path = root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("local-only")
    (root / ".env.example").write_text("SEISMOAI_ADMIN_TOKEN=\n")
    result = audit(root)
    assert result["findings"] == []
    names = {record["path"] for record in result["files"]}
    assert names == {".gitignore", ".env.example", "README.md"}


def test_literal_credential_fails_without_echoing_value(publication_tree):
    secret = "ghp_" + "Q" * 36
    (publication_tree / "seismoai/leak.py").write_text(f'token = "{secret}"\n')
    result = audit(publication_tree)
    assert result["findings"] == [{"path": "seismoai/leak.py", "line": 1, "reason": "GitHub token"}]
    assert secret not in str(result)


def test_links_and_large_files_fail(publication_tree, tmp_path):
    root = publication_tree
    outside = tmp_path / "private"
    outside.write_text("private")
    (root / "seismoai/link.py").symlink_to(outside)
    (root / "seismoai/large.json").write_bytes(b" " * (5 * 1024**2 + 1))
    result = audit(root)
    assert {finding["reason"] for finding in result["findings"]} == {
        "linked or nonregular file", "exceeds 5 MiB publication budget",
    }
    with pytest.raises(ValueError, match="Unresolved"):
        export(root, tmp_path / "refused", result)
    assert not (tmp_path / "refused").exists()


def test_export_is_hash_checked_and_never_replaces_existing(publication_tree, tmp_path):
    root = publication_tree
    report = audit(root)
    destination = tmp_path / "export"
    export(root, destination, report)
    assert (destination / "README.md").read_text() == "Test source\n"
    assert not (destination / ".git").exists()
    with pytest.raises(ValueError, match="must be new"):
        export(root, destination, report)
    (root / "README.md").write_text("changed after audit\n")
    with pytest.raises(ValueError, match="Source changed"):
        export(root, tmp_path / "changed", report)
    assert not (tmp_path / "changed").exists()
