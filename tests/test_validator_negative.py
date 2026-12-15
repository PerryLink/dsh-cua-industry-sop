"""Negative tests: the validator must reject unsafe or incomplete SOPs."""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

from conftest import (
    EXPECTED_IDS,
    PACK_ROOT,
    error_codes,
    forbidden_hits,
    mutate,
    strip_negated_clauses,
    validate_doc,
    validate_pack,
)


def codes_for_bank(bank_doc, fn):
    mutated = mutate(bank_doc, fn)
    result = validate_doc(mutated, file="<mutated>")
    return error_codes(result)


def test_forbidden_scanner_cases():
    cases = yaml.safe_load((PACK_ROOT / "tests" / "fixtures" / "step-scan-cases.yaml").read_text(encoding="utf-8"))["cases"]
    for case in cases:
        hits = forbidden_hits(case["text"])
        if case["hit"]:
            assert hits, f"expected a hit for {case['text']!r}"
            if "category" in case:
                assert case["category"] in {h[0] for h in hits}, f"{case['text']!r}: expected {case['category']}, got {hits}"
        else:
            assert hits == [], f"unexpected hit for {case['text']!r}: {hits}"


def test_negation_stripping_keeps_positive_action():
    assert "点击支付" in strip_negated_clauses("先查询，再点击支付（不要转账）")
    stripped = strip_negated_clauses("点击支付（不要转账）")
    assert "点击支付" in stripped and "转账" not in stripped
    assert any(h[0] == "payment" for h in forbidden_hits("点击支付（不要转账）"))


def test_missing_forbidden_category(bank_doc):
    def fn(d):
        d["forbidden_actions"] = [a for a in d["forbidden_actions"] if a["category"] != "credentials"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_FORBIDDEN_CATEGORIES" in codes
    assert "E_SCHEMA" in codes


def test_forbidden_rule_missing_keywords(bank_doc):
    def fn(d):
        for a in d["forbidden_actions"]:
            if a["category"] == "credentials":
                a["rule"] = "禁止泄露任何东西。"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_FORBIDDEN_KEYWORDS" in codes


def test_gate_auto_approver_role(bank_doc):
    def fn(d):
        d["approval_gates"][0]["approver"]["role"] = "agent"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_GATE_HUMAN" in codes


def test_gate_must_be_human(bank_doc):
    def fn(d):
        d["approval_gates"][1]["approver"]["must_be_human"] = False

    codes = codes_for_bank(bank_doc, fn)
    assert "E_GATE_HUMAN" in codes
    assert "E_SCHEMA" in codes


def test_gate_fail_closed(bank_doc):
    def fn(d):
        d["approval_gates"][2]["default_on_no_response"] = "allow"
        d["approval_gates"][2]["on_reject"] = "continue"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_GATE_FAIL_CLOSED" in codes


def test_gate_standing_decision_rejected(bank_doc):
    def fn(d):
        d["approval_gates"][0]["decision"] = "approve_always"
        d["approval_gates"][0]["single_use"] = False

    codes = codes_for_bank(bank_doc, fn)
    assert "E_GATE_DECISION" in codes
    assert "E_GATE_SINGLE_USE" in codes


def test_gate_coverage_gap(bank_doc):
    def fn(d):
        d["approval_gates"][3]["covers_steps"] = ["S13"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_GATE_COVERAGE" in codes
    assert "E_GATE_FINAL" in codes


def test_gate_coverage_overlap(bank_doc):
    def fn(d):
        d["approval_gates"][1]["covers_steps"] = ["S5", "S6", "S7", "S8"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_GATE_COVERAGE" in codes


def test_step_unknown_gate(bank_doc):
    def fn(d):
        d["steps"][8]["approval_gate"] = "G99"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_GATE_REF" in codes


def test_step_action_payment_forbidden(bank_doc):
    def fn(d):
        d["steps"][8]["action"] = "点击确认转账并完成支付。"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_FORBIDDEN_ACTION" in codes


def test_step_action_credential_forbidden(bank_doc):
    def fn(d):
        d["steps"][2]["action"] = "代理输入密码和验证码后继续。"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_FORBIDDEN_ACTION" in codes


def test_step_cua_credential_forbidden(bank_doc):
    def fn(d):
        d["steps"][5]["cua"] = "await win.typeText(password);"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_FORBIDDEN_ACTION" in codes


def test_step_cua_paste_otp_forbidden(bank_doc):
    def fn(d):
        d["steps"][5]["cua"] = "await win.paste(otp);"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_FORBIDDEN_ACTION" in codes


def test_step_action_tax_and_write_forbidden(bank_doc):
    def fn(d):
        d["steps"][5]["action"] = "点击确认并提交增值税申报。"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_FORBIDDEN_ACTION" in codes


def test_step_read_only_false(bank_doc):
    def fn(d):
        d["steps"][5]["read_only"] = False

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_READONLY" in codes


def test_step_external_side_effect(bank_doc):
    def fn(d):
        d["steps"][8]["side_effect"] = "external_write"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_SIDE_EFFECT" in codes


def test_step_without_checkpoints(bank_doc):
    def fn(d):
        d["steps"][0]["checkpoints"] = []

    codes = codes_for_bank(bank_doc, fn)
    assert "E_CHECKPOINT" in codes


def test_step_unknown_on_fail(bank_doc):
    def fn(d):
        d["steps"][5]["on_fail"] = "R99"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_ON_FAIL" in codes


def test_human_step_with_cua(bank_doc):
    def fn(d):
        d["steps"][2]["cua"] = "inspect(await app.getWindows());"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_HUMAN_CUA" in codes


def test_step_ids_not_contiguous(bank_doc):
    def fn(d):
        d["steps"][1]["id"] = "S9"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_STEP_IDS" in codes


def test_duplicate_evidence_id(bank_doc):
    def fn(d):
        d["steps"][1]["evidence"][1]["id"] = d["steps"][1]["evidence"][0]["id"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_EVIDENCE_ID" in codes


def test_evidence_coverage_missing_screenshot(bank_doc):
    def fn(d):
        for step in d["steps"]:
            for ev in step["evidence"]:
                if ev["type"] == "screenshot":
                    ev["type"] = "report"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_EVIDENCE_COVERAGE" in codes


def test_evidence_plan_missing_required(bank_doc):
    def fn(d):
        d["evidence_plan"]["required_artifacts"] = ["approval_record", "screenshot", "export_file", "sha256", "run_log", "manifest"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_EVIDENCE_PLAN" in codes


def test_recovery_missing_unexpected_write_class(bank_doc):
    def fn(d):
        for r in d["failure_recovery"]:
            if r["class"] == "unexpected_write_dialog":
                r["class"] = "empty_result"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_RECOVERY_CLASSES" in codes


def test_unexpected_write_recovery_must_abort(bank_doc):
    def fn(d):
        for r in d["failure_recovery"]:
            if r["class"] == "unexpected_write_dialog":
                r["abort"] = False
                r["resume"] = "S9"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_RECOVERY_UNEXPECTED_WRITE" in codes


def test_recovery_immediate_action_forbidden(bank_doc):
    def fn(d):
        for r in d["failure_recovery"]:
            if r["class"] == "unexpected_write_dialog":
                r["immediate_action"] = "点击确认支付后继续。"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_RECOVERY_FORBIDDEN_ACTION" in codes


def test_data_handling_missing_credential_and_visibility(bank_doc):
    def fn(d):
        fields = d["data_handling"]["sensitive_fields"]
        fields[:] = [f for f in fields if f["category"] != "credential"]
        fields[0]["model_visible"] = "allowed"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_DATA_FIELDS" in codes
    assert "E_DATA_VISIBILITY" in codes


def test_data_handling_credential_visible(bank_doc):
    def fn(d):
        for f in d["data_handling"]["sensitive_fields"]:
            if f["category"] == "credential":
                f["model_visible"] = "masked"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_DATA_CREDENTIALS" in codes


def test_redaction_not_required(bank_doc):
    def fn(d):
        d["data_handling"]["redaction"]["required"] = False

    codes = codes_for_bank(bank_doc, fn)
    assert "E_REDACTION" in codes


def test_rollback_external_side_effect(bank_doc):
    def fn(d):
        d["rollback"]["external_side_effects"] = "local_file"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_ROLLBACK" in codes


def test_unverified_sop_cannot_claim_field_verification(bank_doc):
    def fn(d):
        d["validation"]["field_verified"] = True
        d["validation"]["validated_against"] = ["Mock Bank 9.9"]
        d["title"] = "已验证兼容某银行 9.9 的回单导出 SOP"
        d["summary"] = "已在真实银行实测的 SOP。" + d["summary"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_VALIDATION_CONFLICT" in codes
    assert "E_FALSE_VERIFICATION_CLAIM" in codes


def test_field_validated_requires_evidence(bank_doc):
    def fn(d):
        d["validation"]["status"] = "field-validated"
        d["validation"]["field_verified"] = True
        d["validation"]["validated_against"] = ["Mock Bank 9.9"]
        d["validation"]["validation_evidence"] = ["does/not/exist.md"]
        d["maturity"] = "field-validated"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_VALIDATION_EVIDENCE" in codes


def test_on_site_validation_items_required(bank_doc):
    def fn(d):
        d["needs_on_site_validation"] = d["needs_on_site_validation"][:2]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_ONSITE" in codes


def test_on_site_items_cannot_be_confirmed_while_unverified(bank_doc):
    def fn(d):
        d["needs_on_site_validation"][0]["status"] = "confirmed"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_ONSITE" in codes


def test_dry_run_scenario_must_exist(bank_doc):
    def fn(d):
        d["dry_run"]["scenario"] = "examples/scenarios/does-not-exist.yaml"

    codes = codes_for_bank(bank_doc, fn)
    assert "E_DRY_RUN_SCENARIO" in codes


def test_objective_required(bank_doc):
    def fn(d):
        del d["objective"]

    codes = codes_for_bank(bank_doc, fn)
    assert "E_SCHEMA" in codes
    assert "E_OBJECTIVE" in codes


def test_duplicate_pack_ids_and_expected_ids(tmp_path):
    # Copy the bank SOP under two names -> duplicate id.
    for name in ("a.yaml", "b.yaml"):
        shutil.copy(PACK_ROOT / "sops" / "bank-statement-export.yaml", tmp_path / name)
    report = validate_pack(tmp_path, pack_root=PACK_ROOT, expected_ids=EXPECTED_IDS)
    codes = {i["code"] for r in report["results"] for i in r["issues"]}
    assert report["ok"] is False
    assert "E_DUPLICATE_ID" in codes
    assert "E_PACK_IDS" in codes


def test_cli_valid_and_invalid(tmp_path):
    cmd = [sys.executable, str(PACK_ROOT / "validate.py"), "--sops-only", "--json"]
    ok = subprocess.run(cmd, cwd=PACK_ROOT, capture_output=True, text=True)
    assert ok.returncode == 0, ok.stderr
    payload = json.loads(ok.stdout)
    assert payload["ok"] is True
    assert payload["sops"]["count"] == 3

    bad_dir = tmp_path / "bad-sops"
    bad_dir.mkdir()
    bad_doc = yaml.safe_load((PACK_ROOT / "sops" / "bank-statement-export.yaml").read_text(encoding="utf-8"))
    bad_doc["steps"][8]["action"] = "点击确认转账。"
    (bad_dir / "bad.yaml").write_text(yaml.safe_dump(bad_doc, allow_unicode=True, sort_keys=False), encoding="utf-8")
    bad = subprocess.run(
        [sys.executable, str(PACK_ROOT / "validate.py"), "--sops-dir", str(bad_dir), "--sops-only", "--json"],
        cwd=PACK_ROOT,
        capture_output=True,
        text=True,
    )
    assert bad.returncode == 1
    bad_payload = json.loads(bad.stdout)
    assert bad_payload["ok"] is False
    all_codes = {i["code"] for r in bad_payload["sops"]["results"] for i in r["issues"]}
    assert "E_STEP_FORBIDDEN_ACTION" in all_codes
