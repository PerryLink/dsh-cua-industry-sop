"""End-to-end tests for the synthetic dry-run harness and its artifacts."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest
import yaml

from conftest import EXPECTED_IDS, PACK_ROOT, raw_values_for
from sim.dry_run import RUNNERS, SOP_IDS, run_one
from validator.manifest import validate_manifest
from validator.redaction import scan_sensitive_patterns, sha256_file
from validator.sop import load_sop

ALLOWED_RUNLOG_ACTION_CLASSES = {
    "preflight",
    "authorize",
    "observe",
    "screenshot",
    "navigate",
    "query",
    "run_report",
    "set_filter",
    "download",
    "export",
    "hash",
    "redact",
    "reconcile",
    "normalize",
    "signoff",
    "cleanup",
    "pause",
    "stop",
    "log",
}
FORBIDDEN_RUNLOG_ACTION_CLASSES = {
    "transfer",
    "payment",
    "tax_filing",
    "erp_write",
    "delete",
    "credential_entry",
    "submit_business",
    "approve_business",
    "modify",
}


def run_fresh(sop_id: str, tmp_path: Path) -> Path:
    out = tmp_path / sop_id
    run_one(sop_id, out)
    return out


def load(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_fresh_dry_run_validates(sop_id, tmp_path):
    out = run_fresh(sop_id, tmp_path)
    manifest = load(out / "manifest.json")
    result = validate_manifest(out / "manifest.json", pack_root=PACK_ROOT)
    assert result.ok, [i.to_dict() for i in result.issues]
    assert manifest["mode"] == "dry-run-mock"
    assert manifest["synthetic"] is True
    assert manifest["sop_id"] == sop_id
    assert manifest["environment"]["app_version_verified"] is False
    assert "mock" in manifest["environment"]["app"].lower() or "synthetic" in manifest["environment"]["app"].lower()
    assert manifest["attestation"]["read_only_asserted"] is True
    assert manifest["attestation"]["credentials_entered_by_agent"] is False
    assert manifest["attestation"]["approval_gates_respected"] is True
    assert manifest["attestation"]["forbidden_actions_executed"] == []
    assert manifest["rollback"]["state"] == "clean"
    assert manifest["rollback"]["external_side_effects"] == "none"
    assert manifest["rollback"]["partial_files_quarantined"] == []
    assert list((out / "quarantine").iterdir()) == []
    assert manifest["checks"]["all_passed"] is True
    expected_cp = {"bank-statement-export": 47, "invoice-reconciliation-export": 48, "legacy-erp-report-export": 47}[sop_id]
    assert manifest["checks"]["checkpoint_count"] == manifest["checks"]["passed_count"] == expected_cp
    assert len(manifest["approvals"]) == 4
    assert len(manifest["steps"]) == 14
    assert all(s["status"] == "completed" for s in manifest["steps"])
    assert all(cp["passed"] for s in manifest["steps"] for cp in s["checkpoints"])


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_dry_run_is_deterministic_and_matches_committed_examples(sop_id, tmp_path):
    out = run_fresh(sop_id, tmp_path)
    committed = PACK_ROOT / "examples" / "dry-run" / sop_id
    assert (out / "manifest.json").read_bytes() == (committed / "manifest.json").read_bytes(), "committed manifest is stale; re-run dry_run.py --all"
    assert (out / "runlog.jsonl").read_bytes() == (committed / "runlog.jsonl").read_bytes()
    fresh = load(out / "manifest.json")
    old = load(committed / "manifest.json")
    assert {a["id"]: (a["sha256"], a["raw_sha256"]) for a in fresh["artifacts"]} == {
        a["id"]: (a["sha256"], a["raw_sha256"]) for a in old["artifacts"]
    }
    # Second fresh run in a different directory must byte-match the first.
    out2 = tmp_path / "second" / sop_id
    run_one(sop_id, out2)
    assert (out / "manifest.json").read_bytes() == (out2 / "manifest.json").read_bytes()


def test_bank_control_totals_and_inventory(tmp_path):
    out = run_fresh("bank-statement-export", tmp_path)
    manifest = load(out / "manifest.json")
    totals = manifest["checks"]["control_totals"]
    assert totals["row_count"] == 8
    assert totals["income_total"] == "193300.00"
    assert totals["expense_total"] == "134879.50"
    assert totals["net_change"] == "58420.50"
    assert totals["opening_balance"] == "100000.00"
    assert totals["closing_balance"] == "158420.50"
    assert totals["reconciled"] is True
    assert totals["duplicate_transaction_refs"] == []
    assert totals["date_min"] == "2026-11-01" and totals["date_max"] == "2026-11-30"
    assert totals["raw_statement_sha256"] == sha256_file(PACK_ROOT / "examples/mock-data/bank/statement-2026-11.csv")
    rows = list(csv.DictReader((out / "exports" / "bank_inventory.csv").open(encoding="utf-8")))
    assert len(rows) == 8
    assert all(r["amount"] == "***" and r["balance"] == "***" for r in rows)
    assert all(r["counterparty_tax_id"].count("*") >= 8 for r in rows)
    assert any(a["type"] == "screenshot" for a in manifest["artifacts"])
    assert any(a["type"] == "export_file" for a in manifest["artifacts"])
    assert any(a["type"] == "report" for a in manifest["artifacts"])


def test_invoice_reconciliation_results(tmp_path):
    out = run_fresh("invoice-reconciliation-export", tmp_path)
    manifest = load(out / "manifest.json")
    summary = load(out / "reports" / "reconciliation_summary.json")
    cats = summary["categories"]
    assert summary["source_row_count"] == 10
    assert summary["ledger_row_count"] == 11
    assert summary["matched_total"] == "116390.00"
    assert summary["exception_count"] == 4
    assert summary["ledger_minus_source_total"] == "1070.00"
    assert summary["unadjusted"] is True and summary["no_writeback"] is True
    assert cats["matched"]["count"] == 8
    assert cats["amount_mismatch"]["count"] == 1 and cats["amount_mismatch"]["diff_total"] == "-60.00"
    assert cats["source_only"]["count"] == 1 and cats["source_only"]["source_total"] == "28250.00"
    assert cats["ledger_only"]["count"] == 1 and cats["ledger_only"]["ledger_total"] == "12430.00"
    assert cats["duplicate_ledger"]["count"] == 1 and cats["duplicate_ledger"]["ledger_total"] == "16950.00"
    rows = list(csv.DictReader((out / "reports" / "reconciliation_report.csv").open(encoding="utf-8")))
    counts: dict[str, int] = {}
    for row in rows:
        counts[row["category"]] = counts.get(row["category"], 0) + 1
    assert counts == {"matched": 8, "amount_mismatch": 1, "source_only": 1, "ledger_only": 1, "duplicate_ledger": 1}
    # No auto-adjustment: raw fixture untouched; ledger copy hash matches.
    totals = manifest["checks"]["control_totals"]
    assert totals["ledger"]["sha256"] == sha256_file(PACK_ROOT / "examples/mock-data/invoice/ledger-2026-11.csv")
    assert (out / "evidence/raw/ledger/ledger-2026-11.csv").read_bytes() == (PACK_ROOT / "examples/mock-data/invoice/ledger-2026-11.csv").read_bytes()
    assert (out / "evidence/raw/exports/invoices-2026-11.csv").read_bytes() == (PACK_ROOT / "examples/mock-data/invoice/invoices-2026-11.csv").read_bytes()
    # Every redacted reconciliation row masks names/tax IDs/amounts.
    for row in rows:
        assert row["buyer_name"].endswith("***") and row["buyer_tax_id"].count("*") >= 8
        assert row["source_total_amount"] in {"***", ""} and row["invoice_no"].startswith("****")


def test_erp_encoding_and_totals(tmp_path):
    out = run_fresh("legacy-erp-report-export", tmp_path)
    manifest = load(out / "manifest.json")
    totals = manifest["checks"]["control_totals"]
    assert totals["encoding"] == "gb18030"
    assert totals["raw_utf8_decoded"] is False
    assert totals["row_count"] == 8
    assert totals["debit_total"] == "171200.50"
    assert totals["credit_total"] == "171200.50"
    assert totals["quantity_total"] == "12"
    assert totals["voucher_count"] == 3
    assert totals["cost_center_count"] == 2
    assert totals["balanced"] is True
    assert totals["period"] == "2026-11"
    assert totals["expected_match"] is True
    raw = (out / "evidence/raw/exports/report-2026-11.csv").read_bytes()
    with pytest.raises(UnicodeDecodeError):
        raw.decode("utf-8")
    assert raw.decode("gb18030").startswith("row_no,cost_center_code,cost_center_name")
    assert raw == (PACK_ROOT / "examples/mock-data/erp/report-2026-11.csv").read_bytes()
    normalized = (out / "exports" / "erp_report_normalized.csv").read_text(encoding="utf-8")
    assert "杭州***" in normalized and "杭州示例科技有限公司" not in normalized
    assert totals["normalized_utf8_sha256"] == sha256_file(out / "evidence/raw/generated/erp_report_normalized.raw.csv")


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_runlog_and_gates(sop_id, tmp_path):
    out = run_fresh(sop_id, tmp_path)
    manifest = load(out / "manifest.json")
    sop = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    gates = {g["id"]: g for g in sop["approval_gates"]}
    assert [a["gate_id"] for a in manifest["approvals"]] == ["G0", "G1", "G2", "G3"]
    for approval in manifest["approvals"]:
        gate = gates[approval["gate_id"]]
        assert approval["decision"] == "approve_once"
        assert approval["synthetic"] is True
        assert approval["approver_role"] == gate["approver"]["role"]
        assert approval["approver_id"].startswith("dry-run-approver-")
    entries = [json.loads(line) for line in (out / "runlog.jsonl").read_text(encoding="utf-8").splitlines() if line.strip()]
    assert len(entries) == manifest["run_log"]["entries"]
    assert {e["action_class"] for e in entries} <= ALLOWED_RUNLOG_ACTION_CLASSES
    assert not ({e["action_class"] for e in entries} & FORBIDDEN_RUNLOG_ACTION_CLASSES)
    events = [e["event"] for e in entries]
    assert events.count("step_start") == 14 and events.count("step_end") == 14
    starts = {e["step_id"] for e in entries if e["event"] == "step_start"}
    assert starts == {f"S{i}" for i in range(1, 15)}
    decisions = {e["gate_id"] for e in entries if e["event"] == "gate_decision"}
    assert decisions == {"G0", "G1", "G2", "G3"}
    raw_values = raw_values_for(sop_id)
    log_text = (out / "runlog.jsonl").read_text(encoding="utf-8")
    for value in raw_values:
        assert value not in log_text, f"raw value leaked into runlog: {value[:24]}"
    assert scan_sensitive_patterns(log_text) == []
    # Gate order: G0 before S1, G1 before S6, G2 before S9, G3 before S13.
    first_idx: dict[str, int] = {}
    for i, e in enumerate(entries):
        if e["event"] == "step_start":
            first_idx.setdefault(e["step_id"], i)
        if e["event"] == "gate_decision":
            first_idx.setdefault(f"gate:{e['gate_id']}", i)
    for gid, sid in (("G0", "S1"), ("G1", "S6"), ("G2", "S9"), ("G3", "S13")):
        assert first_idx[f"gate:{gid}"] < first_idx[sid], f"{gid} must be decided before {sid}"


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_artifact_hashes_and_redaction_pairs(sop_id, tmp_path):
    out = run_fresh(sop_id, tmp_path)
    manifest = load(out / "manifest.json")
    types = {a["type"] for a in manifest["artifacts"]}
    assert {"screenshot", "export_file", "report"} <= types
    for art in manifest["artifacts"]:
        safe_path = out / art["path"]
        raw_path = out / art["raw_path"]
        assert safe_path.is_file() and raw_path.is_file()
        assert safe_path.resolve().is_relative_to(out.resolve())
        assert raw_path.resolve().is_relative_to(out.resolve())
        assert art["raw_path"].startswith("evidence/raw/")
        assert not art["path"].startswith("evidence/raw/")
        assert art["sha256"] == sha256_file(safe_path)
        assert art["raw_sha256"] == sha256_file(raw_path)
        assert art["bytes"] == safe_path.stat().st_size
        assert art["redacted"] is True
        assert art["redaction"]["masked_fields"]
        assert art["synthetic"] is True
        if art["type"] in {"screenshot", "export_file"}:
            assert raw_path.read_bytes() != safe_path.read_bytes(), f"{art['id']}: raw and redacted are identical"
    assert manifest["redaction"]["applied"] is True
    assert manifest["redaction"]["raw_local_only"] is True
    report_path = out / manifest["redaction"]["report_path"]
    assert report_path.is_file()
    report = load(report_path)
    assert report["violations"] == []
    for rel in manifest["redaction"]["model_visible_paths"]:
        p = out / rel
        assert p.is_file()
        assert not rel.startswith("evidence/raw/")
        text = p.read_text(encoding="utf-8")
        assert scan_sensitive_patterns(text) == []


def test_dry_run_has_no_network_or_real_system_access():
    src = (PACK_ROOT / "sim" / "dry_run.py").read_text(encoding="utf-8")
    for forbidden_import in ("import requests", "import urllib", "import httpx", "import socket", "from urllib", "http.client"):
        assert forbidden_import not in src, f"dry-run must not perform network I/O: {forbidden_import}"
    for sop_id in EXPECTED_IDS:
        scenario = yaml.safe_load((PACK_ROOT / "examples" / "scenarios" / f"{sop_id}.yaml").read_text(encoding="utf-8"))
        assert scenario["synthetic"] is True
        assert scenario["environment"]["app_version_verified"] is False
        assert "mock" in scenario["environment"]["app"].lower() or "synthetic" in scenario["environment"]["app"].lower()
    assert set(RUNNERS) == set(SOP_IDS) == set(EXPECTED_IDS)
