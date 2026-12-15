"""Positive tests for the 3 SOPs and their required safety content."""
from __future__ import annotations

import re
from pathlib import Path

import pytest

from conftest import (
    EXPECTED_IDS,
    PACK_ROOT,
    REQUIRED_EVIDENCE_TYPES,
    REQUIRED_FORBIDDEN_CATEGORIES,
    REQUIRED_RECOVERY_CLASSES,
    REQUIRED_SENSITIVE_CATEGORIES,
    SOP_FILES,
    error_codes,
    forbidden_hits,
    load_sop,
    validate_doc,
    validate_pack,
)

MACHINE_TYPES = {"assertion", "count", "hash", "value", "observation"}


def test_three_sops_present():
    files = sorted(p.name for p in (PACK_ROOT / "sops").glob("*.yaml"))
    assert files == sorted(SOP_FILES)


def test_pack_validates_cleanly():
    report = validate_pack(PACK_ROOT / "sops", pack_root=PACK_ROOT, expected_ids=EXPECTED_IDS)
    assert report["ok"] is True
    assert report["count"] == 3
    assert report["ids"] == EXPECTED_IDS
    assert report["errors"] == 0
    assert report["warnings"] == 0
    for res in report["results"]:
        assert res["ok"] is True, res["issues"]


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_required_sections(sop_id):
    doc = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    for key in (
        "schema_version",
        "id",
        "version",
        "title",
        "summary",
        "domain",
        "mode",
        "maturity",
        "validation",
        "objective",
        "scope",
        "risk",
        "prerequisites",
        "forbidden_actions",
        "approval_gates",
        "steps",
        "evidence_plan",
        "data_handling",
        "failure_recovery",
        "rollback",
        "outputs",
        "needs_on_site_validation",
        "references",
        "changelog",
    ):
        assert key in doc, f"{sop_id}: missing {key}"
    assert doc["id"] == sop_id
    assert doc["mode"] == "read_only"
    assert doc["maturity"] == "draft"
    assert doc["validation"]["status"] == "not-field-validated"
    assert doc["validation"]["field_verified"] is False
    assert doc["validation"]["validated_against"] == []
    assert "需现场验证" in doc["validation"]["disclaimer"]
    assert doc["objective"]
    assert len(doc["scope"]["applies_to"]) >= 2
    assert len(doc["scope"]["not_applicable"]) >= 4
    assert any("转账" in s or "支付" in s for s in doc["scope"]["not_applicable"])
    assert any("申报" in s or "涉税" in s or "开票" in s for s in doc["scope"]["not_applicable"])
    assert doc["risk"]["external_side_effects"] == "none"
    assert doc["risk"]["data_classification"] in {"confidential", "restricted"}


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_forbidden_actions_coverage(sop_id):
    doc = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    actions = doc["forbidden_actions"]
    cats = {a["category"] for a in actions}
    assert REQUIRED_FORBIDDEN_CATEGORIES <= cats
    assert len(actions) == len({a["id"] for a in actions})
    by_cat = {a["category"]: a for a in actions}
    # The three user-called-out prohibitions must be explicit in every SOP.
    assert "转账" in by_cat["payment"]["rule"] and "支付" in by_cat["payment"]["rule"]
    assert "申报" in by_cat["tax_filing"]["rule"] and ("开票" in by_cat["tax_filing"]["rule"] or "缴税" in by_cat["tax_filing"]["rule"])
    assert "密码" in by_cat["credentials"]["rule"] and any(w in by_cat["credentials"]["rule"] for w in ("验证码", "OTP", "PIN", "口令"))
    for a in actions:
        assert "validator" in a["enforcement"]
        assert "runtime_stop" in a["enforcement"]
        assert a["detection"]


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_steps_have_checkpoints_evidence_and_gate_coverage(sop_id):
    doc = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    steps = doc["steps"]
    gates = doc["approval_gates"]
    assert [s["id"] for s in steps] == [f"S{i}" for i in range(1, 15)]
    assert [g["id"] for g in gates] == ["G0", "G1", "G2", "G3"]
    cover: dict[str, str] = {}
    for g in gates:
        assert g["approver"]["must_be_human"] is True
        assert g["decision"] == "approve_once"
        assert g["single_use"] is True
        assert g["default_on_no_response"] == "deny"
        assert g["on_reject"] in {"abort", "hold_and_escalate"}
        for sid in g["covers_steps"]:
            assert sid not in cover, f"{sop_id}: step {sid} covered twice"
            cover[sid] = g["id"]
    assert set(cover) == {s["id"] for s in steps}
    assert gates[0]["when"] == "session_start"
    for g in gates[1:]:
        assert g["when"] == f"before_step:{g['covers_steps'][0]}"
    all_evidence_ids: set[str] = set()
    evidence_types: set[str] = set()
    for step in steps:
        sid = step["id"]
        assert step["read_only"] is True
        assert step["side_effect"] in {"none", "local_file", "local_state"}
        assert step["approval_gate"] == cover[sid]
        assert step["stop_if"], f"{sid}: no stop_if"
        assert step["on_fail"] in {r["id"] for r in doc["failure_recovery"]} | {"abort"}
        assert step["timeout_seconds"] > 0
        assert step["checkpoints"], f"{sid}: no checkpoints"
        assert any(cp["type"] in MACHINE_TYPES for cp in step["checkpoints"]), f"{sid}: no machine-checkable checkpoint"
        assert step["evidence"], f"{sid}: no evidence"
        ev_ids = set()
        for ev in step["evidence"]:
            assert ev["id"] not in all_evidence_ids, f"{sop_id}: duplicate evidence id {ev['id']}"
            all_evidence_ids.add(ev["id"])
            ev_ids.add(ev["id"])
            evidence_types.add(ev["type"])
            assert ev["capture"]
            assert ev["redaction"] in {"local-only", "masked", "synthetic", "none"}
            assert ev["id"].startswith(f"E-{sid}-")
        for cp in step["checkpoints"]:
            assert cp["id"].startswith(f"{sid}-C")
            assert cp["evidence"]
            assert set(cp["evidence"]) <= ev_ids, f"{sid}/{cp['id']}: unknown evidence ref"
        if step["actor"] == "human":
            assert not step.get("cua"), f"{sid}: human-only step has cua code"
        if step["sensitive"] and step["side_effect"] in {"local_file", "local_state"}:
            assert step["approval_gate"]
    assert REQUIRED_EVIDENCE_TYPES <= evidence_types
    assert {"approval_record", "screenshot", "export_file", "sha256", "run_log", "redaction_report", "manifest"} <= set(
        doc["evidence_plan"]["required_artifacts"]
    )
    # Approvals are needed for export/sensitive steps and the final sign-off.
    sensitive_local = [s for s in steps if s["sensitive"] and s["side_effect"] in {"local_file", "local_state"}]
    assert sensitive_local
    assert all(cover[s["id"]] != "G0" for s in sensitive_local)
    assert gates[-1]["covers_steps"][-1] == "S14"


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_no_forbidden_instructions_in_steps(sop_id):
    doc = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    for step in doc["steps"]:
        for field in ("action", "cua"):
            text = step.get(field) or ""
            hits = forbidden_hits(text)
            assert hits == [], f"{sop_id}/{step['id']}.{field}: forbidden instruction {hits} in {text!r}"


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_recovery_and_redaction_coverage(sop_id):
    doc = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    recs = doc["failure_recovery"]
    assert REQUIRED_RECOVERY_CLASSES <= {r["class"] for r in recs}
    by_class = {r["class"]: r for r in recs}
    write_rec = by_class["unexpected_write_dialog"]
    assert write_rec["abort"] is True and write_rec["resume"] == "abort"
    assert "停止" in write_rec["immediate_action"]
    for r in recs:
        if r["abort"]:
            assert r["resume"] == "abort"
        else:
            assert r["resume"] in {s["id"] for s in doc["steps"]}
    dh = doc["data_handling"]
    assert dh["redaction"]["required"] is True
    fields = {f["category"]: f for f in dh["sensitive_fields"]}
    assert REQUIRED_SENSITIVE_CATEGORIES <= set(fields)
    assert fields["credential"]["model_visible"] == "forbidden"
    for f in dh["sensitive_fields"]:
        assert f["model_visible"] in {"masked", "forbidden"}, f"field {f['field']} must not be raw-visible to model"
    assert "模型" in dh["model_boundary"]["screenshots_to_model"]
    assert dh["redaction"]["method"] and dh["redaction"]["verify"]
    rollback = doc["rollback"]
    assert rollback["external_side_effects"] == "none"
    assert any("不删除" in x or "保留" in x for x in rollback["rollback_steps"]) or any("保留" in x for x in rollback["cleanup"])


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_on_site_validation_and_no_false_claims(sop_id):
    doc = load_sop(PACK_ROOT / "sops" / f"{sop_id}.yaml")
    items = doc["needs_on_site_validation"]
    assert len(items) >= 5
    assert sum(1 for i in items if i["blocking"]) >= 3
    assert all(i["status"] == "pending" for i in items)
    assert "需现场验证" in doc["validation"]["disclaimer"]
    for field in ("title", "summary", "objective"):
        assert not re.search(r"已(?:经)?(?:现场)?验证|已实测|production[- ]ready", doc[field]), f"false claim in {field}"
    # No fake bank/ERP version compatibility in validated_against.
    assert doc["validation"]["validated_against"] == []


def test_market_verification_doc():
    text = (PACK_ROOT / "MARKET-VERIFICATION.md").read_text(encoding="utf-8")
    assert "2026-12-15" in text
    assert "npm" in text and "GitHub" in text
    assert "仍为空白" in text or "空白" in text
    assert "dsh-bankrec" in text and "dsh-einvoice" in text and "dsh-kingdee" in text
    assert "GuoMonth/dsh-erp" in text
    assert "cua-replay" in text
    # Key URLs were checked.
    assert "registry.npmjs.org" in text or "npmjs.com" in text
    assert "github.com" in text
    assert "未核实" in text or "不确定" in text or "局限" in text


def test_readme_and_skill_exist():
    readme = (PACK_ROOT / "README.md").read_text(encoding="utf-8")
    assert "需现场验证" in readme
    assert "validate.py" in readme and "dry_run.py" in readme
    assert "bank-statement-export" in readme and "invoice-reconciliation-export" in readme and "legacy-erp-report-export" in readme
    skill = (PACK_ROOT / "skill" / "cua-industry-sop" / "SKILL.md").read_text(encoding="utf-8")
    assert "cua-industry-sop" in skill
    assert "需现场验证" in skill
    for sid in EXPECTED_IDS:
        assert sid in skill
    # SKILL.md must be self-contained: reference copies must equal canonical SOPs.
    for sid in EXPECTED_IDS:
        canonical = (PACK_ROOT / "sops" / f"{sid}.yaml").read_bytes()
        copy = (PACK_ROOT / "skill" / "cua-industry-sop" / "references" / "sops" / f"{sid}.yaml").read_bytes()
        assert copy == canonical, f"skill reference copy drift for {sid}"
