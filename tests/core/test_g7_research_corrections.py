"""The REPL correction view reads existing versions without research side effects."""
from hashlib import sha256
from io import StringIO
import json

import pytest
from rich.console import Console

import start
from src.cli import main as cli
from src.data import research_store


def run(command):
    mode, args = start.parse_input(command)
    assert mode == "research"
    start.run_cli(mode, args)


def store_bytes(path):
    return {p.relative_to(path): p.read_bytes() for p in path.rglob("*") if p.is_file()}


def add(store, code, day, amount, *, supersedes_ref=None, period="2024-03-31", **status):
    payload = f"{code}:{day}:{period}:{amount}"
    digest = sha256(payload.encode()).hexdigest()
    entry = dict(security_id=code, period_end=period, file_hash=digest, field="revenue",
                 issuer_value=amount, unit="元", disclosure_date=day,
                 source_url=f"https://example.test/{code}/{day}.pdf", raw_evidence_ref=digest, **status)
    if supersedes_ref:
        entry["supersedes_ref"] = supersedes_ref
    return store.save_original_verification(entry)


@pytest.fixture
def isolated_store(tmp_path, monkeypatch):
    root = tmp_path / "research"
    monkeypatch.setattr(research_store, "RESEARCH_DIR", root)
    return root, research_store.ResearchStore(root)


def test_public_correction_query_shows_only_linked_versions(isolated_store, capsys, monkeypatch):
    root, store = isolated_store
    before = add(store, "603322", "2024-04-30", "10.00")
    after = add(store, "603322", "2025-05-01", "8.00", supersedes_ref=before["verification_id"])
    add(store, "603322", "2024-08-28", "12.00", period="2024-06-30")
    other = add(store, "600519", "2024-04-25", "99.00")
    add(store, "600519", "2025-04-25", "88.00", supersedes_ref=other["verification_id"])
    saved = store_bytes(root)

    run("research 603322 --corrections --json")
    result = json.loads(capsys.readouterr().out)
    assert result["security_id"] == "603322"
    correction, = result["corrections"]
    assert correction["period_end"] == "2024-03-31"
    assert correction["previous"]["verification_id"] == before["verification_id"]
    assert correction["previous"]["evidence_id"] == before["raw_evidence_ref"]
    assert correction["previous"]["value"] == "10.00"
    assert correction["current"]["verification_id"] == after["verification_id"]
    assert correction["current"]["value"] == "8.00"
    assert correction["current"]["disclosure_date"] == "2025-05-01"

    text = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=text, width=220, height=40))
    run("研究 603322 --corrections")
    for value in ("2024-03-31", "10.00", "8.00", "2025-05-01", after["source_url"]):
        assert value in text.getvalue()
    assert "600519" not in text.getvalue()
    assert store_bytes(root) == saved


def test_empty_local_store_is_not_the_absence_of_market_corrections(isolated_store, capsys):
    root, _ = isolated_store
    run("research 603322 --corrections --json")
    result = json.loads(capsys.readouterr().out)
    assert result["corrections"] == []
    assert "未联网" in result["scope"]
    assert not root.exists()


@pytest.mark.parametrize("command", [
    "research 603322 --corrections --capture --json",
    "research 603322 --corrections --cash-verify --json",
    "research 603322 --corrections --corrections --json",
    "research not-a-code --corrections --json",
])
def test_query_rejects_mixed_and_invalid_parameters(isolated_store, capsys, command):
    root, _ = isolated_store
    run(command)
    result = json.loads(capsys.readouterr().out)
    assert result["result"] == "FAILED"
    assert not root.exists()


def test_wrong_period_old_reference_is_reported_missing(isolated_store, capsys):
    root, store = isolated_store
    old = add(store, "603322", "2024-08-28", "99.00", period="2024-06-30")
    add(store, "603322", "2025-05-01", "8.00", supersedes_ref=old["verification_id"])
    saved = store_bytes(root)
    run("research 603322 --corrections --json")
    correction, = json.loads(capsys.readouterr().out)["corrections"]
    assert correction["previous"] is None
    assert correction["previous_id"] == old["verification_id"]
    assert store_bytes(root) == saved

def test_correction_query_retains_known_verification_and_search_status(isolated_store, capsys, monkeypatch):
    root, store = isolated_store
    old = add(store, "603322", "2024-04-30", "10.00", verification_level="pending",
              correction_search_status="not_performed")
    add(store, "603322", "2025-05-01", "8.00", supersedes_ref=old["verification_id"],
        verification_level="pending", correction_search_status="verified_notice_found")
    saved = store_bytes(root)
    run("research 603322 --corrections --json")
    row, = json.loads(capsys.readouterr().out)["corrections"]
    assert row["previous"]["verification_level"] == "pending"
    assert row["current"]["verification_level"] == "pending"
    assert row["previous"]["correction_search_status"] == "not_performed"
    assert row["current"]["correction_search_status"] == "verified_notice_found"
    text = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=text, width=220))
    run("research 603322 --corrections")
    output = text.getvalue()
    assert output.count("待人工核定") == 2
    assert "未执行更正检索" in output and "已找到更正公告" in output
    assert store_bytes(root) == saved


def test_missing_correction_status_is_explicitly_unrecorded(isolated_store, capsys, monkeypatch):
    _, store = isolated_store
    old = add(store, "603322", "2024-04-30", "10.00")
    add(store, "603322", "2025-05-01", "8.00", supersedes_ref=old["verification_id"])
    run("research 603322 --corrections --json")
    row, = json.loads(capsys.readouterr().out)["corrections"]
    for label in ("previous", "current"):
        assert row[label]["verification_level"] is None
        assert row[label]["correction_search_status"] is None
    text = StringIO()
    monkeypatch.setattr(cli, "console", Console(file=text, width=220))
    run("research 603322 --corrections")
    output = text.getvalue()
    assert output.count("核定：未记录") == 2
    assert output.count("更正检索：未记录") == 2
