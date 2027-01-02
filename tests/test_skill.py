"""Documentation / DSH skill wrapper / packaging tests."""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
from pathlib import Path

import yaml

from conftest import EXPECTED_IDS, PACK_ROOT

SKILL_SRC = PACK_ROOT / "skill" / "cua-industry-sop"
INSTALLER = PACK_ROOT / "install_skill.py"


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
    docs = "\n".join(
        (PACK_ROOT / rel).read_text(encoding="utf-8")
        for rel in ("README.md", "skill/cua-industry-sop/SKILL.md", "MARKET-VERIFICATION.md")
    )
    for phrase in [
        "需现场验证",
        "not-field-validated",
        "validate.py",
        "dry_run.py",
        "pytest",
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
        "PILOT.md",
        "bank-statement-export",
        "invoice-reconciliation-export",
        "legacy-erp-report-export",
    ]:
        assert phrase in docs, f"docs missing {phrase!r}"
    for sid in EXPECTED_IDS:
        assert (PACK_ROOT / "sops" / f"{sid}.yaml").is_file()
    for phrase in (
        "dsh plugin --profile <profile> add dsh-cua-industry-sop",
        "子代理沿用根会话的应用授权",
        "不包含 CUA 工具",
    ):
        assert phrase in docs, f"docs missing bundle instruction/boundary {phrase!r}"


def test_rc3_cua_baseline_and_standard_mode_documented():
    readme = (PACK_ROOT / "README.md").read_text(encoding="utf-8")
    skill = (SKILL_SRC / "SKILL.md").read_text(encoding="utf-8")
    market = (PACK_ROOT / "MARKET-VERIFICATION.md").read_text(encoding="utf-8")
    for name, text in (("SKILL.md", skill), ("MARKET-VERIFICATION", market)):
        for phrase in (
            "0.3.0-rc.3",
            "Standard",
            "web_search",
            "web_fetch",
            "offerSkill",
            "真机",
            "真账户",
        ):
            assert phrase in text, f"{name} missing rc.3 fact {phrase!r}"
    docs = readme + "\n" + skill + "\n" + market
    for phrase in ("ui-cua.enabled", "默认开启", "install_skill.py", "WSL"):
        assert phrase in docs, f"docs missing {phrase!r}"
    assert "0.4.0-rc.1" in readme
    assert "自动电脑操作默认关闭" not in readme
    assert "自动电脑操作默认关闭" not in skill
    assert "按 0.3.0-rc.2" not in readme
    # README states the current compatibility line; the detailed rc.3 CUA facts live in SKILL/MARKET docs.
    assert "Chat" in readme or "chat" in readme
    assert "Cordis bundle" in readme
    assert "DSH bundle 评估（未实现）" not in readme
    # SOPs and skill reference copies must carry the rc.3 on-site item.
    for sid in EXPECTED_IDS:
        sop = (PACK_ROOT / "sops" / f"{sid}.yaml").read_text(encoding="utf-8")
        assert "0.3.0-rc.3" in sop and "0.3.0-rc.2" not in sop, f"{sid} still cites rc.2"
        scenario = (PACK_ROOT / "examples" / "scenarios" / f"{sid}.yaml").read_text(encoding="utf-8")
        assert "0.3.0-rc.3" in scenario and "0.3.0-rc.2" not in scenario, f"{sid} scenario still cites rc.2"
        manifest = (PACK_ROOT / "examples" / "dry-run" / sid / "manifest.json").read_text(encoding="utf-8")
        assert "0.3.0-rc.3" in manifest and "0.3.0-rc.2" not in manifest, f"{sid} dry-run manifest still cites rc.2"
    # The historical market-verification record is preserved and annotated, not rewritten.
    assert "2026-12-15" in market
    assert "已改为默认开启" in market
    assert "未做真机验证" in market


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
    assert pkg["version"] == "0.2.10"
    assert pkg["private"] is False
    assert pkg["type"] == "module"
    assert pkg["main"] == "lib/index.js"
    assert pkg["exports"]["."] == "./lib/index.js"
    assert pkg["exports"]["./locale/*.json"] == "./locale/*.json"
    assert pkg["exports"]["./icon"] == "./icon.svg"
    assert pkg["dsh"]["bundle"]["patch"] == "./cordis.patch.yml"
    assert pkg["engines"]["dsh"] == ">=0.3.0-rc.4 <0.4.0-0 || >=0.4.0-alpha.1 <0.5.0-0"
    assert not pkg.get("dependencies"), "the DSH plugin must have no runtime npm dependencies"
    scripts = pkg["scripts"]
    for key in ("dry-run", "validate", "test", "verify"):
        assert key in scripts and "node scripts/run-python.mjs" in scripts[key]
    assert "node --test tests/plugin.test.mjs tests/dsh-catalog.test.mjs" in scripts["test"]
    assert scripts["test:python"] == "node scripts/run-python.mjs -m pytest tests -q"
    assert scripts["test:node"] == "node --test tests/plugin.test.mjs tests/dsh-catalog.test.mjs"
    assert scripts["install-skill"] == "node scripts/run-python.mjs install_skill.py"
    assert "install_skill.py" in pkg["files"]
    for entry in ("lib", "cordis.patch.yml", "locale", "icon.svg", "skill", "CHANGELOG.md", "PUBLISHING.md", "PILOT.md"):
        assert entry in pkg["files"], f"package.json files must include {entry}"
    for rel in (
        "lib/index.js",
        "cordis.patch.yml",
        "locale/en.json",
        "locale/zh.json",
        "icon.svg",
        "CHANGELOG.md",
        "tests/plugin.test.mjs",
        "tests/dsh-catalog.test.mjs",
    ):
        assert (PACK_ROOT / rel).is_file(), f"missing {rel}"
    patch_lines = [
        line.rstrip()
        for line in (PACK_ROOT / "cordis.patch.yml").read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    assert patch_lines == [
        "- insert:",
        "    - id: perrylink-cua-industry-sop",
        "      name: dsh-cua-industry-sop",
    ]
    joined = " ".join(scripts.values())
    assert "npm publish" not in joined and "git push" not in joined and "twine" not in joined
    reqs = (PACK_ROOT / "requirements.txt").read_text(encoding="utf-8")
    assert "PyYAML" in reqs and "jsonschema" in reqs
    dev = (PACK_ROOT / "requirements-dev.txt").read_text(encoding="utf-8")
    assert "pytest" in dev
    ci = yaml.safe_load((PACK_ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8"))
    steps = ci["jobs"]["verify"]["steps"]
    runs = "\n".join(s.get("run", "") for s in steps)
    for fragment in (
        "sim/dry_run.py --all",
        "validate.py --all",
        "pytest tests",
        "node --test tests/plugin.test.mjs tests/dsh-catalog.test.mjs",
    ):
        assert fragment in runs, f"CI missing {fragment!r}"
    license_text = (PACK_ROOT / "LICENSE").read_text(encoding="utf-8")
    assert "Apache License" in license_text and "Version 2.0" in license_text


def _run_installer(*args: str, cwd: Path | None = None, home: Path | None = None):
    env = os.environ.copy()
    if home is not None:
        env["HOME"] = str(home)
    return subprocess.run(
        [sys.executable, str(INSTALLER), *args],
        cwd=str(cwd) if cwd else None,
        env=env,
        capture_output=True,
        text=True,
    )


def test_install_skill_dry_run_then_install_and_force_backup(tmp_path):
    project = tmp_path / "project"
    project.mkdir()
    fake_home = tmp_path / "home"
    fake_home.mkdir()
    target = project / ".dsh" / "skills" / "cua-industry-sop"

    dry = _run_installer("--project-root", str(project), "--dry-run", home=fake_home)
    assert dry.returncode == 0, dry.stderr
    assert "would install skill cua-industry-sop" in dry.stdout
    assert not target.exists()
    assert not (fake_home / ".dsh").exists()

    result = _run_installer("--project-root", str(project), home=fake_home)
    assert result.returncode == 0, result.stderr
    assert "installed skill cua-industry-sop" in result.stdout
    source = sorted(p.relative_to(SKILL_SRC) for p in SKILL_SRC.rglob("*") if p.is_file())
    installed = sorted(p.relative_to(target) for p in target.rglob("*") if p.is_file())
    assert source == installed
    for rel in source:
        assert (target / rel).read_bytes() == (SKILL_SRC / rel).read_bytes()
    # Project-level install must not touch a home-level skills directory.
    assert not (fake_home / ".dsh").exists()

    refused = _run_installer("--project-root", str(project), home=fake_home)
    assert refused.returncode != 0
    assert "refusing to overwrite" in refused.stderr
    sentinel = target / "keep-me.txt"
    sentinel.write_text("old install", encoding="utf-8")
    forced = _run_installer("--project-root", str(project), "--force", home=fake_home)
    assert forced.returncode == 0, forced.stderr
    backups = sorted(target.parent.glob("cua-industry-sop.backup-*"))
    assert len(backups) == 1
    assert (backups[0] / "keep-me.txt").read_text(encoding="utf-8") == "old install"
    assert not sentinel.exists()
    assert (target / "SKILL.md").read_bytes() == (SKILL_SRC / "SKILL.md").read_bytes()


def test_install_skill_project_root_discovery_and_user_target(tmp_path):
    project = tmp_path / "repo"
    nested = project / "src" / "nested"
    nested.mkdir(parents=True)
    (project / ".git").mkdir()
    dry = _run_installer("--dry-run", cwd=nested)
    assert dry.returncode == 0, dry.stderr
    assert str((project / ".dsh" / "skills" / "cua-industry-sop").resolve()) in dry.stdout
    assert not (project / ".dsh").exists()

    fake_home = tmp_path / "home"
    fake_home.mkdir()
    no_home = _run_installer("--target", "user", home=fake_home)
    assert no_home.returncode != 0
    assert "--dsh-home" in no_home.stderr
    assert not (fake_home / ".dsh").exists()
    assert not (fake_home / "skills").exists()

    dsh_home = tmp_path / "isolated-dsh"
    ok = _run_installer("--target", "user", "--dsh-home", str(dsh_home))
    assert ok.returncode == 0, ok.stderr
    assert (dsh_home / "skills" / "cua-industry-sop" / "SKILL.md").read_bytes() == (
        SKILL_SRC / "SKILL.md"
    ).read_bytes()
    assert not (fake_home / "skills").exists()


def test_expected_file_inventory():
    expected = [
        "README.md",
        "CHANGELOG.md",
        "PUBLISHING.md",
        "MARKET-VERIFICATION.md",
        "PILOT.md",
        "validate.py",
        "install_skill.py",
        "package.json",
        "requirements.txt",
        "requirements-dev.txt",
        "LICENSE",
        "lib/index.js",
        "cordis.patch.yml",
        "locale/en.json",
        "locale/zh.json",
        "icon.svg",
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
        "tests/plugin.test.mjs",
        "tests/dsh-catalog.test.mjs",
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
