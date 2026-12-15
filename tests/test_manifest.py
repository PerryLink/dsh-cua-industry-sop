"""Negative tests for evidence-manifest verification."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from conftest import EXPECTED_IDS, PACK_ROOT
from validator.manifest import validate_manifest
from validator.redaction import sha256_file


def copy_run(sop_id: str, tmp_path: Path) -> tuple[Path, Path]:
    src = PACK_ROOT / "examples" / "dry-run" / sop_id
    dst = tmp_path / sop_id
    shutil.copytree(src, dst)
    return dst, dst / "manifest.json"


def load_json(path: Path):
    return json.loads(path.read_text(encoding="utf-8"))


def save_json(path: Path, obj) -> None:
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")


def mutate_run(sop_id: str, tmp_path: Path, fn):
    run_dir, mpath = copy_run(sop_id, tmp_path)
    manifest = load_json(mpath)
    fn(manifest, run_dir, mpath)
    save_json(mpath, manifest)
    result = validate_manifest(mpath, pack_root=PACK_ROOT)
    return result, {i.code for i in result.issues}


def rewrite_runlog(run_dir: Path, manifest: dict, fn) -> None:
    log_path = run_dir / "runlog.jsonl"
    entries = [json.loads(line) for line in log_path.read_text(encoding="utf-8").splitlines() if line.strip()]
    fn(entries)
    log_path.write_text("".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in entries), encoding="utf-8")
    manifest["run_log"]["sha256"] = sha256_file(log_path)
    manifest["run_log"]["entries"] = len(entries)


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_committed_examples_validate(sop_id):
    manifest_path = PACK_ROOT / "examples" / "dry-run" / sop_id / "manifest.json"
    result = validate_manifest(manifest_path, pack_root=PACK_ROOT)
    assert result.ok, [i.to_dict() for i in result.issues]


def test_tampered_model_visible_artifact(tmp_path):
    def fn(m, run_dir, _mp):
        p = run_dir / "reports" / "final_summary.md"
        p.write_text(p.read_text(encoding="utf-8") + "\ntampered\n", encoding="utf-8")

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_HASH" in codes


def test_tampered_raw_artifact(tmp_path):
    def fn(m, run_dir, _mp):
        p = run_dir / "evidence/raw/screens/S02-baseline.svg"
        p.write_bytes(p.read_bytes() + b" ")

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_HASH" in codes


def test_missing_approval(tmp_path):
    def fn(m, _run_dir, _mp):
        m["approvals"] = [a for a in m["approvals"] if a["gate_id"] != "G2"]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_APPROVAL" in codes


def test_duplicate_approval(tmp_path):
    def fn(m, _run_dir, _mp):
        m["approvals"].append(dict(m["approvals"][0]))

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_APPROVAL" in codes


def test_agent_approver_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["approvals"][1]["approver_role"] = "agent"

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_APPROVAL" in codes


def test_wrong_approver_role_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["approvals"][1]["approver_role"] = "出纳"

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_APPROVAL" in codes


def test_non_synthetic_dry_run_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["synthetic"] = False

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_SYNTHETIC" in codes


def test_live_run_against_unverified_sop_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["mode"] = "live-readonly"
        m["synthetic"] = False
        m["operator"]["synthetic"] = False
        for a in m["approvals"]:
            a["synthetic"] = False
        for a in m["artifacts"]:
            a["synthetic"] = False

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_UNVERIFIED_SOP" in codes


def test_app_version_verified_claim_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["environment"]["app_version_verified"] = True

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_APP_VERSION" in codes


def test_runlog_forbidden_action_class(tmp_path):
    def fn(m, run_dir, _mp):
        def edit(entries):
            entries.append(
                {
                    "ts": "2026-12-15T02:59:59Z",
                    "event": "note",
                    "action_class": "payment",
                    "detail": "synthetic forbidden action class",
                }
            )

        rewrite_runlog(run_dir, m, edit)

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_RUNLOG_FORBIDDEN_ACTION" in codes


def test_runlog_unknown_action_class(tmp_path):
    def fn(m, run_dir, _mp):
        def edit(entries):
            entries.append({"ts": "2026-12-15T02:59:59Z", "event": "note", "action_class": "mystery", "detail": "x"})

        rewrite_runlog(run_dir, m, edit)

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_RUNLOG_ACTION_CLASS" in codes


def test_runlog_hash_mismatch(tmp_path):
    def fn(m, run_dir, _mp):
        p = run_dir / "runlog.jsonl"
        p.write_text(p.read_text(encoding="utf-8") + "\n", encoding="utf-8")

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_RUNLOG_HASH" in codes


def test_runlog_missing_gate_decision(tmp_path):
    def fn(m, run_dir, _mp):
        def edit(entries):
            entries[:] = [e for e in entries if not (e.get("event") == "gate_decision" and e.get("gate_id") == "G2")]

        rewrite_runlog(run_dir, m, edit)

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_RUNLOG" in codes


def test_missing_step_entry(tmp_path):
    def fn(m, _run_dir, _mp):
        m["steps"] = m["steps"][:-1]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_STEP" in codes


def test_failed_checkpoint_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["steps"][0]["checkpoints"][0]["passed"] = False

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_CHECKPOINT" in codes
    assert "E_MANIFEST_CHECKS" in codes


def test_missing_checkpoint_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["steps"][1]["checkpoints"] = m["steps"][1]["checkpoints"][:1]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_CHECKPOINT" in codes


def test_path_traversal_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["artifacts"][0]["path"] = "../escape.svg"

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_ARTIFACT" in codes or "E_MANIFEST_REDACTION" in codes


def test_raw_path_in_model_visible_paths_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["redaction"]["model_visible_paths"].append("evidence/raw/screens/S02-baseline.svg")

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_REDACTION" in codes


def test_missing_screenshot_artifact_type(tmp_path):
    def fn(m, _run_dir, _mp):
        m["artifacts"] = [a for a in m["artifacts"] if a["type"] != "screenshot"]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_ARTIFACT" in codes


def test_redaction_report_with_violations_rejected(tmp_path):
    def fn(m, run_dir, _mp):
        p = run_dir / "reports" / "redaction-report.json"
        report = load_json(p)
        report["violations"] = ["synthetic violation"]
        save_json(p, report)
        # update hashes so only the semantic violation is reported
        for art in m["artifacts"]:
            if art["path"] == "reports/redaction-report.json":
                art["sha256"] = sha256_file(p)
                art["bytes"] = p.stat().st_size
        rawp = run_dir / "evidence/raw/generated/redaction-report.raw.json"
        report_raw = load_json(rawp)
        report_raw["violations"] = ["synthetic violation"]
        save_json(rawp, report_raw)
        for art in m["artifacts"]:
            if art["raw_path"] == "evidence/raw/generated/redaction-report.raw.json":
                art["raw_sha256"] = sha256_file(rawp)

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_REDACTION" in codes


def test_clean_rollback_with_partials_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["rollback"]["partial_files_quarantined"] = ["partial.csv"]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_ROLLBACK" in codes


def test_sop_version_mismatch(tmp_path):
    def fn(m, _run_dir, _mp):
        m["sop_version"] = "9.9.9"

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_SOP" in codes


def test_attestation_forbidden_actions_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["attestation"]["forbidden_actions_executed"] = ["payment"]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_SCHEMA" in codes
    assert "E_MANIFEST_ATTESTATION" in codes


def test_credentials_entered_attestation_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["attestation"]["credentials_entered_by_agent"] = True

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_SCHEMA" in codes
    assert "E_MANIFEST_ATTESTATION" in codes


def test_missing_attestation_key_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        del m["attestation"]

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_SCHEMA" in codes


def test_check_counts_mismatch_rejected(tmp_path):
    def fn(m, _run_dir, _mp):
        m["checks"]["passed_count"] = 1

    _, codes = mutate_run("bank-statement-export", tmp_path, fn)
    assert "E_MANIFEST_CHECKS" in codes


def test_cli_manifest_valid_and_tampered(tmp_path):
    good = PACK_ROOT / "examples" / "dry-run" / "bank-statement-export" / "manifest.json"
    ok = subprocess.run([sys.executable, str(PACK_ROOT / "validate.py"), "--manifest", str(good), "--json"], cwd=PACK_ROOT, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    assert json.loads(ok.stdout)["ok"] is True

    run_dir, mpath = copy_run("bank-statement-export", tmp_path)
    p = run_dir / "reports" / "final_summary.md"
    p.write_text(p.read_text(encoding="utf-8") + "x", encoding="utf-8")
    bad = subprocess.run([sys.executable, str(PACK_ROOT / "validate.py"), "--manifest", str(mpath), "--json"], cwd=PACK_ROOT, capture_output=True, text=True)
    assert bad.returncode == 1
    payload = json.loads(bad.stdout)
    assert payload["ok"] is False
    codes = {i["code"] for r in payload["manifests"] for i in r["issues"]}
    assert "E_MANIFEST_HASH" in codes
