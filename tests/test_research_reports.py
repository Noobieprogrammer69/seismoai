import hashlib
import json

from seismoai import research_reports


def test_research_reader_distinguishes_absent_corrupt_and_completed_reports(tmp_path, monkeypatch):
    monkeypatch.setattr(research_reports, "ROOT", tmp_path)
    assert not research_reports.aftershock_report()["available"]
    directory = tmp_path / "artifacts/research/synthetic-test-only"
    directory.mkdir(parents=True)
    report = directory / "report.json"
    report.write_text(json.dumps({"status": "completed", "synthetic_fixture": True}))
    pointer = directory.parent / "aftershock-benchmark-latest.json"
    pointer.write_text(
        json.dumps(
            {
                "directory": "artifacts/research/synthetic-test-only",
                "sha256": hashlib.sha256(report.read_bytes()).hexdigest(),
            }
        )
    )
    assert research_reports.aftershock_report()["available"]
    report.write_text("corrupted fixture")
    assert not research_reports.aftershock_report()["available"]
    pointer.write_text(json.dumps({"directory": "../outside", "sha256": "x"}))
    assert "Invalid report directory" in research_reports.aftershock_report()["reason"]
