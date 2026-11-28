"""Offline synthetic checkpoint fixtures only; never provider/country coverage observations."""

import fcntl
import hashlib
import json

import pytest

from scripts import verify_street_services as verify


@pytest.fixture
def offline(tmp_path, monkeypatch):
    calls = []

    def provider(*args):
        calls.append(args)
        return {"status": "unavailable", "images": [], "reason": "SYNTHETIC TEST ONLY"}

    monkeypatch.setattr(verify, "ROOT", tmp_path)
    monkeypatch.setattr(
        verify,
        "verification_identity",
        lambda cases: {"query": [list(case) for case in cases], "code": "test-only-v1"},
    )
    monkeypatch.setattr(verify, "karta", provider)
    monkeypatch.setattr(verify, "panoramax", provider)
    monkeypatch.setattr(verify.httpx, "Client", lambda **kw: pytest.fail("Unexpected HTTP request"))
    return tmp_path / "checkpoints", [("Test", 0, 0)], calls


def test_matching_checkpoint_reuses_completed_stages_without_requests(offline):
    folder, cases, calls = offline
    verify.verify_cases(folder, cases)
    assert len(calls) == 2
    original = {p.name: p.read_bytes() for p in folder.glob("runs-v2/*/*.json")}
    calls.clear()
    verify.verify_cases(folder, cases)
    assert not calls
    assert {p.name: p.read_bytes() for p in folder.glob("runs-v2/*/*.json")} == original


def test_legacy_evidence_requires_explicit_isolated_refresh(offline):
    folder, cases, calls = offline
    folder.mkdir()
    old = folder / "test.json"
    legacy = b'{"location":"SYNTHETIC LEGACY TEST ONLY"}\n'
    old.write_bytes(legacy)
    with pytest.raises(verify.CheckpointError, match="Legacy or orphaned"):
        verify.verify_cases(folder, cases)
    assert not calls and old.read_bytes() == legacy
    verify.verify_cases(folder, cases, refresh=True)
    assert len(calls) == 2 and old.read_bytes() == legacy


@pytest.mark.parametrize(
    "changed",
    [
        {"query": ["different"]},
        {"provider": "different"},
        {"code": "different"},
    ],
)
def test_query_provider_code_identity_mismatch_fails_closed(tmp_path, changed):
    identity = {"query": [0, 0, 250], "provider": "TEST ONLY", "code": "original"}
    run = verify.CheckpointRun(tmp_path, identity)
    run.save("test", {"lat": 0}, {"status": "TEST ONLY"})
    before = {str(p): p.read_bytes() for p in tmp_path.rglob("*.json")}
    with pytest.raises(verify.CheckpointError, match="incompatible"):
        verify.CheckpointRun(tmp_path, identity | changed)
    assert {str(p): p.read_bytes() for p in tmp_path.rglob("*.json")} == before


def test_corrupt_later_stage_detected_before_any_provider_request(offline):
    folder, cases, calls = offline
    verify.verify_cases(folder, cases)
    path = next(folder.glob("runs-v2/*/delivery.json"))
    path.write_text("{interrupted TEST ONLY")
    calls.clear()
    with pytest.raises(verify.CheckpointError, match="missing or altered"):
        verify.verify_cases(folder, cases)
    assert not calls and path.read_text() == "{interrupted TEST ONLY"


def test_missing_previously_committed_stage_is_not_silently_redownloaded(offline):
    folder, cases, calls = offline
    verify.verify_cases(folder, cases)
    next(folder.glob("runs-v2/*/test.json")).unlink()
    calls.clear()
    with pytest.raises(verify.CheckpointError, match="missing or altered"):
        verify.verify_cases(folder, cases)
    assert not calls


def test_payload_hash_checked_on_load_even_without_resume(tmp_path):
    run = verify.CheckpointRun(tmp_path, {"code": "TEST ONLY"})
    run.save("test", {"lat": 0}, {"count": 1})
    path = run.path / "test.json"
    item = json.loads(path.read_text())
    item["payload"]["count"] = 999
    path.write_text(json.dumps(item))
    with pytest.raises(verify.CheckpointError, match="integrity|incompatible"):
        run.load("test", {"lat": 0})


def test_crash_between_stage_and_registry_commit_recovers_without_repeating(tmp_path, monkeypatch):
    identity = {"code": "TEST ONLY"}
    run = verify.CheckpointRun(tmp_path, identity)
    original = verify.write_json

    def interrupted(path, payload, **kwargs):
        if path == run.pointer:
            raise OSError("SYNTHETIC interrupted registry commit")
        original(path, payload, **kwargs)

    with monkeypatch.context() as patch:
        patch.setattr(verify, "write_json", interrupted)
        with pytest.raises(OSError, match="interrupted"):
            run.save("test", {"lat": 0}, {"status": "TEST ONLY"})
    recovered = verify.CheckpointRun(tmp_path, identity)
    assert recovered.load("test", {"lat": 0}) == {"status": "TEST ONLY"}
    registry = verify.read_checkpoint(recovered.pointer, identity)["payload"]["stages"]
    assert registry["test"] == hashlib.sha256((recovered.path / "test.json").read_bytes()).hexdigest()


def test_explicit_refresh_preserves_old_run_pointer_and_manifest(offline):
    folder, cases, calls = offline
    manifest = verify.ROOT / "data/manifests/street-services-verification.json"
    verify.verify_cases(folder, cases)
    before = {p: p.read_bytes() for p in folder.glob("runs-v2/*/*.json")}
    pointer_before, manifest_before = (folder / "current-v2.json").read_bytes(), manifest.read_bytes()
    verify.verify_cases(folder, cases, refresh=True)
    assert len(calls) == 4
    assert all(p.read_bytes() == raw for p, raw in before.items())
    assert len(list((folder / "runs-v2").iterdir())) == 2
    assert (
        folder / "pointer-history" / (hashlib.sha256(pointer_before).hexdigest() + ".json")
    ).read_bytes() == pointer_before
    assert (
        folder / "manifest-history" / (hashlib.sha256(manifest_before).hexdigest() + ".json")
    ).read_bytes() == manifest_before


def test_failed_stage_write_and_duplicate_save_preserve_valid_artifact(tmp_path):
    run = verify.CheckpointRun(tmp_path, {"code": "TEST ONLY"})
    pointer = run.pointer.read_bytes()
    with pytest.raises(ValueError):
        run.save("bad", {}, {"invalid": float("nan")})
    assert run.pointer.read_bytes() == pointer and not (run.path / "bad.json").exists()
    run.save("test", {}, {"original": True})
    original = (run.path / "test.json").read_bytes()
    with pytest.raises(FileExistsError):
        run.save("test", {}, {"original": False})
    assert (run.path / "test.json").read_bytes() == original


def test_corrupt_pointer_refresh_retains_exact_old_bytes(tmp_path):
    identity = {"code": "TEST ONLY"}
    run = verify.CheckpointRun(tmp_path, identity)
    raw = b"{interrupted pointer TEST ONLY"
    run.pointer.write_bytes(raw)
    with pytest.raises(verify.CheckpointError, match="invalid or incompatible"):
        verify.CheckpointRun(tmp_path, identity)
    refreshed = verify.CheckpointRun(tmp_path, identity, refresh=True)
    assert refreshed.path != run.path and run.path.is_dir()
    archived = tmp_path / "pointer-history" / (hashlib.sha256(raw).hexdigest() + ".json")
    assert archived.read_bytes() == raw


def test_invalid_run_path_and_mismatched_stage_query_rejected(tmp_path):
    identity = {"code": "TEST ONLY"}
    run = verify.CheckpointRun(tmp_path, identity)
    run.save("test", {"lat": 0}, {"status": "TEST ONLY"})
    with pytest.raises(verify.CheckpointError, match="incompatible"):
        run.load("test", {"lat": 1})
    verify.write_json(run.pointer, verify.envelope(identity, {"run_id": "../outside", "stages": {}}))
    with pytest.raises(verify.CheckpointError, match="run identifier"):
        verify.CheckpointRun(tmp_path, identity)


def test_cli_folder_lock_prevents_duplicate_work(offline, monkeypatch):
    _, _, calls = offline
    folder = verify.ROOT / "artifacts/reports/street-verification"
    folder.mkdir(parents=True)
    monkeypatch.setattr("sys.argv", ["verify_street_services"])
    with (folder / ".verification.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        with pytest.raises(SystemExit) as error:
            verify.main()
    assert error.value.code == 2 and not calls


def test_real_identity_pins_query_endpoints_and_source_hashes():
    identity = verify.verification_identity([("TEST ONLY", 0, 0)])
    assert identity["cases"] == [["TEST ONLY", 0, 0]]
    assert identity["providers"]["kartaview"] == verify.street_services.KV
    source = "scripts/verify_street_services.py"
    assert (
        identity["source_sha256"][source] == hashlib.sha256((verify.ROOT / source).read_bytes()).hexdigest()
    )
