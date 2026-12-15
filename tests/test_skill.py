"""Documentation / DSH skill wrapper / packaging tests."""
from __future__ import annotations

import json
import re
from pathlib import Path

import yaml

from conftest import EXPECTED_IDS, PACK_ROOT


def _split_frontmatter(text: str) -> tuple[dict, str]:
    assert text.startswith("---\n"), "SKILL.md must start with YAML frontmatter"
    _, rest = text.split("---\n", 1)
    fm_text, body = rest.split("---\n", 1)
    return yaml.safe_load(fm_text), body


def test_skill_frontmatter_and_body():
    skill_path = PACK_ROOT / "skill" / "cua-industry-sop" / "SKILL.md"
    text = skill_path.read_text(encoding="utf-8")
    frontmatter, body = _split_frontmatter(text)
    assert frontmatter["name"] == "cua-industry-sop"
    assert re.fullmatch(r"[a-z0-9]+(?:-[a-z0-9]+)*", frontmatter["name"])
    assert len(frontmatter["description"]) > 60
    assert "需现场验证" in frontmatter["description"] or "现场验证" in frontmatter["description"]
    for phrase in [
        "只读",
        "不自动资金",
        "不接触凭据",
        "人工审批门",
        "G0",
        "G1",
        "G2",
        "G3",
        "approve_once",
        "unexpected_write_dialog",
        "evidence/raw/",
        "脱敏",
        "需现场验证",
        "cua_run_code",
        "validate.py",
    ]:
        assert phrase in body, f"SKILL.md body missing {phrase!r}"
    for sid in EXPECTED_IDS:
        assert sid in body
        assert f"references/sops/{sid}.yaml" in body
    # No positive verification claim.
    assert not re.search(r"(?<!声称)(?:已(?:经)?(?:现场)?验证|已实测|已在真实.{0,10}实测)", text)


def test_skill_reference_copies_in_sync():
    for sid in EXPECTED_IDS:
        canonical = (PACK_ROOT / "sops" / f"{sid}.yaml").read_bytes()
        copy = (PACK_ROOT / "skill" / "cua-industry-sop" / "references" / "sops" / f"{sid}.yaml").read_bytes()
        assert copy == canonical, f"skill reference copy drift for {sid}; copy sops/*.yaml again"
    checklist = (PACK_ROOT / "skill" / "cua-industry-sop" / "references" / "execution-checklist.md").read_text(encoding="utf-8")
    for phrase in ["G0", "G1", "G2", "G3", "需现场验证", "不删除", "隔离", "审批人角色", "打印到文件", "不写回"]:
        assert phrase in checklist, f"execution checklist missing {phrase!r}"


def test_readme_required_boundaries():
    readme = (PACK_ROOT / "README.md").read_text(encoding="utf-8")
    for phrase in [
        "需现场验证",
        "not-field-validated",
        "validate.py",
        "dry_run.py",
        "python3 -m pytest tests -q",
        "不接",
        "不发布",
        "不 push",
        "未安装",
        "不声明兼容",
        "脱敏",
        "回滚",
        "G0",
        "G3",
        "MARKET-VERIFICATION.md",
        "bank-statement-export",
        "invoice-reconciliation-export",
        "legacy-erp-report-export",
    ]:
        assert phrase in readme, f"README missing {phrase!r}"
    for sid in EXPECTED_IDS:
        assert (PACK_ROOT / "sops" / f"{sid}.yaml").is_file()


def test_market_verification_document():
    text = (PACK_ROOT / "MARKET-VERIFICATION.md").read_text(encoding="utf-8")
    assert "2026-12-15" in text
    assert "仍为空白" in text
    for phrase in [
        "registry.npmjs.org",
        "GitHub",
        "代码搜索",
        "dsh-bankrec",
        "dsh-einvoice",
        "dsh-fintax",
        "dsh-kingdee",
        "GuoMonth/dsh-erp",
        "wenxueliu/dsh-sop",
        "Aaronaferns/cua-replay",
        "yutthaphon/cua-driver-local",
        "graft-org/graft",
        "dsh-cua",
        "未核实",
        "局限",
        "复跑",
        "策略",
        "不发布",
    ]:
        assert phrase in text, f"MARKET-VERIFICATION missing {phrase!r}"
    # No credential material should ever be in the document.
    assert not re.search(r"ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|sk-[A-Za-z0-9]{20,}", text)
    # Every URL is well-formed enough to be a source link.
    for match in re.findall(r"https?://[^\s)）]+", text):
        assert len(match) > 12


def test_packaging_and_ci():
    pkg = json.loads((PACK_ROOT / "package.json").read_text(encoding="utf-8"))
    assert pkg["name"] == "dsh-cua-industry-sop"
    assert pkg["version"] == "0.1.0"
    assert pkg["private"] is False
    scripts = pkg["scripts"]
    for key in ("dry-run", "validate", "test", "verify"):
        assert key in scripts and "python3" in scripts[key]
    joined = " ".join(scripts.values())
    assert "npm publish" not in joined and "git push" not in joined and "twine" not in joined
    reqs = (PACK_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "PyYAML" in reqs and "jsonschema" in reqs
    dev = (PACK_ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "pytest" in dev
    ci = yaml.safe_load((PACK_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    steps = ci["jobs"]["verify"]["steps"]
    runs = "\n".join(s.get("run", "") for s in steps)
    for fragment in ("sim/dry_run.py --all", "git diff --exit-code", "validate.py --all", "pytest tests"):
        assert fragment in runs, f"CI missing {fragment!r}"
    license_text = (PACK_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text and "Version 2.0" in license_text


def test_expected_file_inventory():
    expected = [
        "README.md",
        "MARKET-VERIFICATION.md",
        "validate.py",
        "package.json",
        "requirements.txt",
        "requirements-dev.txt",
        "LICENSE",
        "schema/sop.schema.json",
        "schema/evidence.schema.json",
        "validator/__init__.py",
        "validator/sop.py",
        "validator/manifest.py",
        "validator/redaction.py",
        "validator/cli.py",
        "sim/dry_run.py",
        "skill/cua-industry-sop/SKILL.md",
        "skill/cua-industry-sop/references/execution-checklist.md",
        "examples/mock-data/README.md",
        "tests/fixtures/step-scan-cases.yaml",
        "tests/conftest.py",
        "tests/test_sops.py",
        "tests/test_validator_negative.py",
        "tests/test_redaction.py",
        "tests/test_manifest.py",
        "tests/test_dry_run.py",
        "tests/test_skill.py",
    ]
    for sid in EXPECTED_IDS:
        expected += [
            f"sops/{sid}.yaml",
            f"examples/scenarios/{sid}.yaml",
            f"skill/cua-industry-sop/references/sops/{sid}.yaml",
            f"examples/dry-run/{sid}/manifest.json",
            f"examples/dry-run/{sid}/runlog.jsonl",
            f"examples/dry-run/{sid}/reports/redaction-report.json",
        ]
    missing = [rel for rel in expected if not (PACK_ROOT / rel).is_file()]
    assert not missing, f"missing files: {missing}"
