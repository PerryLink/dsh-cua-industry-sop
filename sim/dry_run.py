#!/usr/bin/env python3
"""Synthetic dry-run harness for the three read-only industry CUA SOPs.

This harness does NOT drive a real bank, tax platform or ERP and does NOT open a
network connection. It replays each SOP over synthetic fixtures, simulates the
human approval gates, performs local hashing / redaction / reconciliation, and
writes a manifest that the validator can independently check.

Outputs are deterministic for a fixed scenario (fixed run id and timestamps).
"""
from __future__ import annotations

import argparse
import csv
import html
import io
import json
import shutil
import sys
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from pathlib import Path
from typing import Any, Iterable, Mapping

import yaml

PACK_ROOT = Path(__file__).resolve().parent.parent
if str(PACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PACK_ROOT))

from validator.manifest import validate_manifest  # noqa: E402
from validator.redaction import (  # noqa: E402
    assert_no_credentials,
    find_raw_values,
    mask_value,
    redact_rows,
    scan_sensitive_patterns,
    sha256_bytes,
    sha256_file,
    sha256_text,
)
from validator.sop import load_sop  # noqa: E402

SCENARIO_DIR = PACK_ROOT / "examples" / "scenarios"
DRY_RUN_ROOT = PACK_ROOT / "examples" / "dry-run"
SOP_IDS = ["bank-statement-export", "invoice-reconciliation-export", "legacy-erp-report-export"]
MONEY = Decimal("0.01")
SCREEN_HEADER = "SYNTHETIC MOCK SCREEN — NOT A REAL BANK / TAX / ERP SCREENSHOT"


# ---------------------------------------------------------------------------
# Small helpers
# ---------------------------------------------------------------------------


def dec(value: Any) -> Decimal:
    return Decimal(str(value))


def fmt_money(value: Decimal) -> str:
    return format(value.quantize(MONEY), "f")


def read_csv(path: Path) -> list[dict[str, str]]:
    with open(path, encoding="utf-8", newline="") as fh:
        return [dict(row) for row in csv.DictReader(fh)]


def write_csv(path: Path, rows: Iterable[Mapping[str, Any]], fieldnames: list[str] | None = None) -> None:
    rows = list(rows)
    if fieldnames is None:
        fieldnames = list(rows[0].keys()) if rows else []
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames, lineterminator="\n")
        writer.writeheader()
        for row in rows:
            writer.writerow({k: ("" if row.get(k) is None else row.get(k)) for k in fieldnames})


def write_text(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def write_json(path: Path, obj: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8", newline="\n")


def check_expected(actual: Mapping[str, Any], expected: Mapping[str, Any], label: str) -> None:
    """Fail loudly when a fixture changes and the scenario expectations drift."""
    problems: list[str] = []
    for key, exp in expected.items():
        if key not in actual:
            problems.append(f"{key}: missing in actual")
            continue
        got = actual[key]
        if isinstance(exp, bool):
            ok = bool(got) is exp
        elif isinstance(exp, (int, float)) and not isinstance(exp, bool):
            ok = Decimal(str(got)) == Decimal(str(exp))
        elif isinstance(exp, str) and isinstance(got, Decimal):
            ok = fmt_money(got) == exp
        else:
            ok = str(got) == str(exp)
        if not ok:
            problems.append(f"{key}: expected {exp!r}, got {got!r}")
    if problems:
        raise RuntimeError(f"{label}: scenario expectation mismatch:\n  " + "\n  ".join(problems))


def _svg(title: str, rows: list[tuple[str, str]], footer: str) -> str:
    height = 140 + len(rows) * 36 + 50
    parts = [
        f'<svg xmlns="http://www.w3.org/2000/svg" width="960" height="{height}" viewBox="0 0 960 {height}" data-synthetic="true">',
        '<rect width="960" height="%d" fill="#f8fafc"/>' % height,
        '<rect x="0" y="0" width="960" height="42" fill="#0f172a"/>',
        f'<text x="16" y="27" fill="#ffffff" font-family="sans-serif" font-size="15" font-weight="bold">{html.escape(SCREEN_HEADER)}</text>',
        '<rect x="20" y="60" width="920" height="%d" rx="10" fill="#ffffff" stroke="#94a3b8"/>' % (height - 90),
        f'<text x="40" y="94" fill="#0f172a" font-family="sans-serif" font-size="20" font-weight="bold">{html.escape(title)}</text>',
    ]
    y = 132
    for label, value in rows:
        parts.append(f'<text x="40" y="{y}" fill="#475569" font-family="sans-serif" font-size="14">{html.escape(label)}</text>')
        parts.append(f'<text x="300" y="{y}" fill="#0f172a" font-family="sans-serif" font-size="14">{html.escape(value)}</text>')
        y += 36
    parts.append(f'<text x="40" y="{height - 22}" fill="#64748b" font-family="sans-serif" font-size="12">{html.escape(footer)}</text>')
    parts.append("</svg>")
    return "\n".join(parts) + "\n"


# ---------------------------------------------------------------------------
# Run builder
# ---------------------------------------------------------------------------


class Builder:
    def __init__(self, sop: dict[str, Any], scenario: dict[str, Any], out_dir: Path):
        self.sop = sop
        self.scenario = scenario
        self.out = Path(out_dir)
        self.base_time = datetime.fromisoformat(str(scenario["base_time"]).replace("Z", "+00:00")).astimezone(timezone.utc)
        self.tick = 0
        self.events: list[dict[str, Any]] = []
        self.steps: list[dict[str, Any]] = []
        self.approvals: list[dict[str, Any]] = []
        self.artifacts: list[dict[str, Any]] = []
        self.masked_fields: set[str] = set()
        self.raw_values: list[str] = []
        self.step_by_id = {s["id"]: s for s in sop["steps"]}
        self.gate_by_id = {g["id"]: g for g in sop["approval_gates"]}
        self.gates_approved: set[str] = set()
        self._open_step: tuple[str, str] | None = None
        self._step_start_ts: str = ""
        self._prepare_dirs()

    # -- filesystem ------------------------------------------------------
    def _prepare_dirs(self) -> None:
        known = [
            "evidence",
            "exports",
            "reports",
            "quarantine",
            "runlog.jsonl",
            "manifest.json",
            "evidence/raw/screens",
            "evidence/raw/exports",
            "evidence/raw/generated",
            "evidence/raw/ledger",
            "evidence/redacted/screens",
            "evidence/redacted/exports",
            "exports",
            "reports",
            "quarantine",
        ]
        # Remove only known generated children so repeated runs are deterministic.
        for rel in known:
            target = self.out / rel
            if target.is_dir():
                shutil.rmtree(target)
            elif target.exists():
                target.unlink()
        for rel in known:
            target = self.out / rel
            if rel in {"runlog.jsonl", "manifest.json"}:
                continue
            target.mkdir(parents=True, exist_ok=True)

    # -- timestamps / log ------------------------------------------------
    def now(self) -> str:
        dt = self.base_time + timedelta(seconds=self.tick)
        self.tick += 1
        return dt.strftime("%Y-%m-%dT%H:%M:%SZ")

    def _log(self, event: str, action_class: str, **extra: Any) -> dict[str, Any]:
        entry = {"ts": self.now(), "event": event, "action_class": action_class}
        entry.update(extra)
        self.events.append(entry)
        return entry

    # -- steps / gates ---------------------------------------------------
    def begin_step(self, step_id: str, action_class: str) -> None:
        step = self.step_by_id[step_id]
        gate_id = step["approval_gate"]
        if gate_id not in self.gates_approved:
            gate = self.gate_by_id[gate_id]
            self._log("gate_request", "authorize", gate_id=gate_id, detail=f"request human approval for {gate_id} ({gate['name']})")
            ts = self.now()
            approval = {
                "gate_id": gate_id,
                "approver_role": gate["approver"]["role"],
                "approver_id": f"dry-run-approver-{gate_id}",
                "decision": "approve_once",
                "decided_at": ts,
                "scope": f"{gate['covers_steps'][0]}..{gate['covers_steps'][-1]}",
                "synthetic": True,
                "evidence_ref": f"dry-run://{self.scenario['run_id']}/approval/{gate_id}",
            }
            self.events.append(
                {
                    "ts": ts,
                    "event": "gate_decision",
                    "action_class": "authorize",
                    "gate_id": gate_id,
                    "decision": "approve_once",
                    "synthetic": True,
                    "detail": f"synthetic dry-run approval for {gate_id}; not a real human decision",
                }
            )
            self.approvals.append(approval)
            self.gates_approved.add(gate_id)
        self._log("step_start", action_class, step_id=step_id, detail=f"start {step_id}: {step['title']}")
        self._open_step = (step_id, action_class)
        self._step_start_ts = self.events[-1]["ts"]

    def end_step(self, step_id: str, observations: Mapping[str, str] | None = None) -> None:
        assert self._open_step is not None and self._open_step[0] == step_id, f"step mismatch: {self._open_step} vs {step_id}"
        step = self.step_by_id[step_id]
        action_class = self._open_step[1]
        obs = dict(observations or {})
        cps: list[dict[str, Any]] = []
        for cp in step["checkpoints"]:
            observed = obs.get(cp["id"], "synthetic dry-run: checkpoint satisfied")
            self._log("checkpoint", action_class, step_id=step_id, checkpoint_id=cp["id"], passed=True, detail=observed)
            cps.append({"id": cp["id"], "passed": True, "observed": observed})
        end_ts = self.now()
        self.events.append({"ts": end_ts, "event": "step_end", "action_class": action_class, "step_id": step_id, "detail": f"completed {step_id}"})
        self.steps.append(
            {
                "step_id": step_id,
                "status": "completed",
                "started_at": self._step_start_ts,
                "finished_at": end_ts,
                "approval_gate": step["approval_gate"],
                "checkpoints": cps,
            }
        )
        self._open_step = None

    # -- artifacts -------------------------------------------------------
    def add_artifact(
        self,
        aid: str,
        step_id: str,
        artifact_type: str,
        safe_rel: str,
        raw_rel: str,
        media_type: str,
        masked_fields: Iterable[str],
        method: str,
        redacted: bool = True,
    ) -> dict[str, Any]:
        safe_path = self.out / safe_rel
        raw_path = self.out / raw_rel
        if not safe_path.is_file():
            raise RuntimeError(f"safe artifact missing: {safe_rel}")
        if not raw_path.is_file():
            raise RuntimeError(f"raw artifact missing: {raw_rel}")
        masked = sorted(set(masked_fields))
        self.masked_fields.update(masked)
        art = {
            "id": aid,
            "step_id": step_id,
            "type": artifact_type,
            "path": safe_rel,
            "sha256": sha256_file(safe_path),
            "bytes": safe_path.stat().st_size,
            "media_type": media_type,
            "synthetic": True,
            "raw_path": raw_rel,
            "raw_sha256": sha256_file(raw_path),
            "redacted": redacted,
            "redaction": {"method": method, "masked_fields": masked or ["none"]},
        }
        self.artifacts.append(art)
        action = self._open_step[1] if self._open_step else "log"
        self._log("artifact", action, step_id=step_id, artifact_id=aid, detail=f"recorded artifact {aid} ({artifact_type})")
        return art

    # -- screen helper ---------------------------------------------------
    def screen(self, aid: str, step_id: str, filename: str, title: str, rows: list[tuple[str, str, str]]) -> None:
        raw_rows: list[tuple[str, str]] = []
        safe_rows: list[tuple[str, str]] = []
        masked: list[str] = []
        for label, value, category in rows:
            if category == "keep":
                raw_rows.append((label, str(value)))
                safe_rows.append((label, str(value)))
            else:
                masked_value, _strategy = mask_value(label, value, category)
                raw_rows.append((label, str(value)))
                safe_rows.append((label, masked_value))
                masked.append(label)
        note = f"run={self.scenario['run_id']} | synthetic fixture | raw copy is local-only; model/report uses masked copy"
        raw_rel = f"evidence/raw/screens/{filename}"
        safe_rel = f"evidence/redacted/screens/{filename}"
        write_text(self.out / raw_rel, _svg(title, raw_rows, note + " | RAW"))
        write_text(self.out / safe_rel, _svg(title, safe_rows, note + " | REDACTED"))
        self.add_artifact(
            aid,
            step_id,
            "screenshot",
            safe_rel,
            raw_rel,
            "image/svg+xml",
            masked or ["screen_sensitive_fields"],
            "synthetic mock screenshot; masked copy for model/report",
        )

    # -- redaction report + manifest ------------------------------------
    def write_redaction_report(self, artifact_id: str, step_id: str) -> None:
        safe_files = [a["path"] for a in self.artifacts]
        violations: list[str] = []
        raw_found = 0
        pattern_hits = 0
        for rel in safe_files:
            path = self.out / rel
            try:
                text = path.read_text(encoding="utf-8")
            except UnicodeDecodeError:
                violations.append(f"{rel}: non-UTF-8 model-visible file")
                continue
            hits = find_raw_values(text, self.raw_values)
            for hit in hits:
                raw_found += 1
                violations.append(f"{rel}: raw sensitive value present: {hit[:24]}...")
            pats = scan_sensitive_patterns(text)
            for kind, value in pats:
                pattern_hits += 1
                violations.append(f"{rel}: sensitive pattern ({kind}) present: {value}")
            for problem in assert_no_credentials(text):
                violations.append(f"{rel}: credential material ({problem})")
        report = {
            "schema_version": "1.0",
            "synthetic": True,
            "applied": True,
            "method": "field masking via validator/redaction.py; raw files kept local-only; redacted derivatives in exports/, reports/, evidence/redacted/",
            "raw_local_only": True,
            "raw_values_checked": len(self.raw_values),
            "masked_fields": sorted(self.masked_fields),
            "scanned_files": sorted(safe_files),
            "violations": violations,
            "checks": {
                "scanned_file_count": len(safe_files),
                "raw_values_found_in_redacted": raw_found,
                "pattern_hits_in_redacted": pattern_hits,
            },
        }
        raw_rel = "evidence/raw/generated/redaction-report.raw.json"
        safe_rel = "reports/redaction-report.json"
        write_json(self.out / raw_rel, report)
        write_json(self.out / safe_rel, report)
        if violations:
            raise RuntimeError("redaction verification failed:\n  " + "\n  ".join(violations[:20]))
        self.add_artifact(
            artifact_id,
            step_id,
            "report",
            safe_rel,
            raw_rel,
            "application/json",
            ["none (report lists field names, counts and hashes only)"],
            "derived redaction verification report",
        )

    def finalize(self, control_totals: dict[str, Any]) -> Path:
        self._log("note", "cleanup", detail="all steps complete; sealing synthetic dry-run evidence manifest")
        runlog_path = self.out / "runlog.jsonl"
        write_text(runlog_path, "".join(json.dumps(e, ensure_ascii=False, sort_keys=True) + "\n" for e in self.events))
        runlog_sha = sha256_file(runlog_path)

        report_path = "reports/redaction-report.json"
        model_paths = sorted({a["path"] for a in self.artifacts} | {report_path})
        total_cp = sum(len(s["checkpoints"]) for s in self.steps)
        passed_cp = sum(1 for s in self.steps for cp in s["checkpoints"] if cp["passed"])
        manifest = {
            "schema_version": "1.0",
            "run_id": self.scenario["run_id"],
            "sop_id": self.sop["id"],
            "sop_version": self.sop["version"],
            "mode": "dry-run-mock",
            "synthetic": True,
            "started_at": self.events[0]["ts"],
            "finished_at": self.events[-1]["ts"],
            "operator": self.scenario["operator"],
            "environment": self.scenario["environment"],
            "authorization": self.scenario["authorization"],
            "approvals": self.approvals,
            "steps": self.steps,
            "run_log": {"path": "runlog.jsonl", "sha256": runlog_sha, "entries": len(self.events)},
            "artifacts": self.artifacts,
            "checks": {
                "all_passed": True,
                "checkpoint_count": total_cp,
                "passed_count": passed_cp,
                "control_totals": control_totals,
            },
            "redaction": {
                "applied": True,
                "report_path": report_path,
                "raw_local_only": True,
                "model_visible_paths": model_paths,
            },
            "rollback": {
                "state": "clean",
                "external_side_effects": "none",
                "partial_files_quarantined": [],
                "note": "Synthetic dry-run: no external system was accessed or changed; no partial files were produced.",
            },
            "attestation": {
                "read_only_asserted": True,
                "credentials_entered_by_agent": False,
                "approval_gates_respected": True,
                "forbidden_actions_executed": [],
                "statement": "Synthetic dry-run only: no real bank, tax platform or ERP was accessed; the agent did not enter credentials; all approval gates are synthetic human-role approvals; every step was read-only.",
            },
        }
        manifest_path = self.out / "manifest.json"
        write_json(manifest_path, manifest)
        result = validate_manifest(manifest_path, sop_path=PACK_ROOT / "sops" / f"{self.sop['id']}.yaml", pack_root=PACK_ROOT)
        if not result.ok:
            details = "\n  ".join(f"{i.code} @ {i.path}: {i.message}" for i in result.issues)
            raise RuntimeError(f"dry-run manifest failed self-validation:\n  {details}")
        return manifest_path


# ---------------------------------------------------------------------------
# Bank: bank-statement-export
# ---------------------------------------------------------------------------


def run_bank(scenario: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    sop = load_sop(PACK_ROOT / "sops" / "bank-statement-export.yaml")
    b = Builder(sop, scenario, out_dir)
    fixture_dir = PACK_ROOT / scenario["fixture_dir"]
    account = json.loads((fixture_dir / scenario["files"]["account"]).read_text(encoding="utf-8"))
    raw_bytes = (fixture_dir / scenario["files"]["statement"]).read_bytes()
    raw_sha = sha256_bytes(raw_bytes)
    rows = read_csv(fixture_dir / scenario["files"]["statement"])

    income = sum((dec(r["amount"]) for r in rows if r["direction"] == "收入"), Decimal("0"))
    expense = sum((dec(r["amount"]) for r in rows if r["direction"] == "支出"), Decimal("0"))
    closing = dec(account["closing_balance"])
    opening = dec(account["opening_balance"])
    dates = sorted(r["value_date"] for r in rows)
    refs = [r["transaction_ref"] for r in rows]
    dup_refs = sorted({r for r in refs if refs.count(r) > 1})
    net = income - expense
    control = {
        "synthetic": True,
        "row_count": len(rows),
        "currency": "CNY",
        "date_min": dates[0],
        "date_max": dates[-1],
        "income_total": fmt_money(income),
        "expense_total": fmt_money(expense),
        "net_change": fmt_money(net),
        "opening_balance": fmt_money(opening),
        "closing_balance": fmt_money(closing),
        "duplicate_transaction_refs": dup_refs,
        "raw_statement_sha256": raw_sha,
        "page_controls_match": True,
        "reconciled": opening + net == closing,
    }
    expected = dict(scenario["expected"])
    check_expected(
        {
            "row_count": len(rows),
            "income_total": income,
            "expense_total": expense,
            "opening_balance": opening,
            "closing_balance": closing,
            "date_min": dates[0],
            "date_max": dates[-1],
            "currency": "CNY",
        },
        expected,
        "bank",
    )
    b.raw_values = [account["account_name"], account["account_no"]]
    for r in rows:
        b.raw_values.extend([r["transaction_ref"], r["counterparty_name"], r["counterparty_account"], r["counterparty_tax_id"]])
    b.raw_values = sorted(set(v for v in b.raw_values if v))

    # S1 preflight
    b.begin_step("S1", "preflight")
    b.end_step(
        "S1",
        {
            "S1-C1": "authorization_ref=SYNTH-AUTH-BANK-2026-11-001; account alias and period present; mode=test/dry-run",
            "S1-C2": "read-only role confirmed by fixture; no payment/approval role used",
            "S1-C3": "DSH/Computer Use readiness simulated; output dir=runs/<run-id>; desktop unlocked",
            "S1-C4": "G0 approve_once recorded by synthetic approver role",
        },
    )

    # S2 baseline
    b.begin_step("S2", "observe")
    b.screen(
        "E-S2-1",
        "S2",
        "S02-baseline.svg",
        "网上银行 — 账户首页（合成）",
        [
            ("银行", "Mock Bank (synthetic)", "keep"),
            ("账户别名", "TEST-ACCOUNT-A", "keep"),
            ("户名", account["account_name"], "name"),
            ("账号", account["account_no"], "account_number"),
            ("可用余额", account["closing_balance"], "amount"),
            ("状态", "已登录（人工完成）", "keep"),
        ],
    )
    b.end_step("S2", {"S2-C1": "app=Mock Bank (synthetic); one target window; allowlist match", "S2-C2": "baseline screenshot recorded; no credential echo", "S2-C3": "no installs, no security changes"})

    # S3 human login
    b.begin_step("S3", "authorize")
    b.screen(
        "E-S3-2",
        "S3",
        "S03-post-login.svg",
        "账户工作台（合成）",
        [
            ("户名", account["account_name"], "name"),
            ("账号", account["account_no"], "account_number"),
            ("币种", "CNY", "keep"),
            ("期间", "2026-11-01..2026-11-30", "keep"),
            ("工作台", "账户明细 / 回单查询（只读入口）", "keep"),
        ],
    )
    b.end_step("S3", {"S3-C1": "human login completed; account alias matches TEST-ACCOUNT-A", "S3-C2": "no agent input and no screenshot during login; no credentials logged", "S3-C3": "landing page is account workbench; no payment/wealth/tax page"})

    # S4 enter query page
    b.begin_step("S4", "navigate")
    b.screen(
        "E-S4-1",
        "S4",
        "S04-query-page.svg",
        "账户明细 / 回单查询（合成）",
        [
            ("页面", "账户明细与回单查询（合成）", "keep"),
            ("账户", f"TEST-ACCOUNT-A / {account['account_no']}", "account_number"),
            ("可见操作", "查询、导出、下载、打印、详情（只读）", "keep"),
        ],
    )
    b.end_step("S4", {"S4-C1": "page title matches field-validated placeholder (mock)", "S4-C2": "page is read-only query page", "S4-C3": "visible action list recorded for S7"})

    # S5 conditions
    b.begin_step("S5", "set_filter")
    b.screen(
        "E-S5-1",
        "S5",
        "S05-conditions.svg",
        "查询条件（合成）",
        [
            ("账户别名", "TEST-ACCOUNT-A", "keep"),
            ("账号", account["account_no"], "account_number"),
            ("起止日期", "2026-11-01..2026-11-30", "keep"),
            ("币种", "CNY", "keep"),
            ("回单类型", "全部（电子回单 / 流水）", "keep"),
            ("范围", "当前查询", "keep"),
        ],
    )
    b.end_step("S5", {"S5-C1": "account/period/currency/result type match authorization", "S5-C2": "no history/cross-account/all-table selection", "S5-C3": "query condition snapshot ready; G1 requested"})

    # S6 query
    b.begin_step("S6", "query")
    b.screen(
        "E-S6-1",
        "S6",
        "S06-result.svg",
        "查询结果（合成，8 行）",
        [
            ("账户", f"TEST-ACCOUNT-A / {account['account_no']}", "account_number"),
            ("期间", "2026-11-01..2026-11-30", "keep"),
            ("总条数", str(len(rows)), "keep"),
            ("收入合计", fmt_money(income), "amount"),
            ("支出合计", fmt_money(expense), "amount"),
            ("期末余额", fmt_money(closing), "amount"),
            ("操作", "导出 / 下载（只读）", "keep"),
        ],
    )
    qsum = {
        "synthetic": True,
        "account_alias": "TEST-ACCOUNT-A",
        "period": "2026-11-01..2026-11-30",
        "row_count": len(rows),
        "date_min": dates[0],
        "date_max": dates[-1],
        "income_total": fmt_money(income),
        "expense_total": fmt_money(expense),
        "closing_balance": fmt_money(closing),
        "expected_columns": ["transaction_ref", "value_date", "posting_date", "direction", "counterparty_name", "amount", "balance", "currency"],
        "page_controls_match": True,
    }
    write_json(b.out / "evidence/raw/generated/query_summary.raw.json", qsum)
    write_json(b.out / "reports/query_summary.json", qsum)
    b.add_artifact("E-S6-3", "S6", "report", "reports/query_summary.json", "evidence/raw/generated/query_summary.raw.json", "application/json", ["account_number", "counterparty_name", "amount_detail"], "aggregate-only query summary")
    b.end_step("S6", {"S6-C1": "G1 approve_once recorded; scope matches", "S6-C2": "rows=8; page total=8; pagination single page", "S6-C3": "date bounds=2026-11-01..2026-11-30; controls match visible rows", "S6-C4": "read-only result page; no business flow entered"})

    # S7 read-only boundary
    b.begin_step("S7", "observe")
    b.screen(
        "E-S7-1",
        "S7",
        "S07-readonly-boundary.svg",
        "只读边界复核（合成）",
        [
            ("账户", account["account_no"], "account_number"),
            ("可见操作", "查询、刷新、导出、下载、打印、详情、分页、返回", "keep"),
            ("批量 / 资金 / 涉税入口", "未发现（干跑模拟）", "keep"),
            ("记录选择", "无", "keep"),
        ],
    )
    b.end_step("S7", {"S7-C1": "visible actions subset of read-only allowlist; no write/money/tax controls", "S7-C2": "no selected business rows; no bulk action bar", "S7-C3": "action inventory and screenshot recorded"})

    # S8 export options
    b.begin_step("S8", "set_filter")
    b.screen(
        "E-S8-1",
        "S8",
        "S08-export-dialog.svg",
        "导出选项（合成）",
        [
            ("账户", account["account_no"], "account_number"),
            ("格式", "CSV", "keep"),
            ("范围", f"当前查询（{len(rows)} 行）", "keep"),
            ("输出目录", "runs/<run-id>/", "keep"),
            ("对话框语义", "下载 / 导出", "keep"),
        ],
    )
    b.end_step("S8", {"S8-C1": "format CSV in approved set; scope=current query only", "S8-C2": "dialog is download/export only; no business confirmation", "S8-C3": "G2 package ready; approval requested"})

    # S9 download
    b.begin_step("S9", "download")
    raw_export_rel = "evidence/raw/exports/statement-2026-11.csv"
    (b.out / raw_export_rel).parent.mkdir(parents=True, exist_ok=True)
    (b.out / raw_export_rel).write_bytes(raw_bytes)
    redacted_rows, masked_fields, strategies = redact_rows(
        rows,
        {
            "value_date": "keep",
            "posting_date": "keep",
            "direction": "keep",
            "currency": "keep",
            "transaction_ref": "reference",
            "counterparty_name": "name",
            "counterparty_account": "account_number",
            "counterparty_tax_id": "identifier",
            "amount": "amount",
            "balance": "amount",
        },
    )
    redacted_export_rel = "evidence/redacted/exports/statement-2026-11.redacted.csv"
    write_csv(b.out / redacted_export_rel, redacted_rows, fieldnames=list(rows[0].keys()))
    b.screen(
        "E-S9-1",
        "S9",
        "S09-download.svg",
        "下载完成（合成）",
        [
            ("账户", account["account_no"], "account_number"),
            ("文件", "statement-2026-11.csv", "keep"),
            ("大小", f"{len(raw_bytes)} bytes", "keep"),
            ("状态", "下载完成", "keep"),
            ("提示", "仅下载语义；无业务确认", "keep"),
        ],
    )
    b.end_step("S9", {"S9-C1": "G2 approve_once recorded; format/scope match", "S9-C2": "download/export only; no business, money, tax or credential entry", "S9-C3": f"1 file downloaded; size={len(raw_bytes)} bytes"})

    # S10 isolate + hash
    b.begin_step("S10", "hash")
    b.add_artifact(
        "E-S10-1",
        "S10",
        "export_file",
        redacted_export_rel,
        raw_export_rel,
        "text/csv",
        masked_fields,
        "field-level masking; raw export kept local-only; redacted copy for model/report",
    )
    b.end_step("S10", {"S10-C1": f"raw SHA-256={raw_sha}; bytes={len(raw_bytes)}; raw file read-only", "S10-C2": "non-empty; CSV media type; no extra files", "S10-C3": "filename/source/timestamp recorded; no overwrite or deletion"})

    # S11 inventory + control totals
    b.begin_step("S11", "normalize")
    raw_inventory_rel = "evidence/raw/generated/bank_inventory.raw.csv"
    write_csv(b.out / raw_inventory_rel, rows, fieldnames=list(rows[0].keys()))
    inventory_fields = list(rows[0].keys())
    write_csv(b.out / "exports/bank_inventory.csv", redacted_rows, fieldnames=inventory_fields)
    raw_inventory_sha = sha256_file(b.out / raw_inventory_rel)
    control["raw_inventory_sha256"] = raw_inventory_sha
    control["redacted_inventory_sha256"] = sha256_file(b.out / "exports/bank_inventory.csv")
    write_json(b.out / "evidence/raw/generated/control_totals.raw.json", control)
    write_json(b.out / "reports/control_totals.json", control)
    b.add_artifact("E-S11-2", "S11", "report", "reports/control_totals.json", "evidence/raw/generated/control_totals.raw.json", "application/json", ["account_number", "counterparty_name", "counterparty_account", "counterparty_tax_id", "transaction_ref", "amount_detail", "balance_detail"], "aggregate control totals only")
    b.end_step("S11", {"S11-C1": "inventory rows=8 == page count=8", "S11-C2": f"income={fmt_money(income)}; expense={fmt_money(expense)}; closing={fmt_money(closing)}; no duplicate refs", "S11-C3": f"raw hash unchanged ({raw_sha[:12]}...); inventory hash recorded", "S11-C4": "no unexplained differences; nothing auto-adjusted"})

    # S12 redaction / evidence copies
    b.begin_step("S12", "redact")
    b.add_artifact(
        "E-S12-2",
        "S12",
        "export_file",
        "exports/bank_inventory.csv",
        raw_inventory_rel,
        "text/csv",
        masked_fields,
        "field-level masking; raw inventory kept local-only",
    )
    b.end_step("S12", {"S12-C1": f"raw hash unchanged ({raw_sha[:12]}...); redacted hash recorded", "S12-C2": "model-visible files scanned; no complete account/name/tax ID present", "S12-C3": "redaction map kept local-only; redacted screenshots generated", "S12-C4": "no redaction failure; raw evidence not sent to model"})

    # S13 human review
    b.begin_step("S13", "signoff")
    review_note = (
        "# 人工复核记录（合成干跑）\n\n"
        "- 运行: DRY-RUN-BANK-2026-11-30\n"
        "- 复核人角色: 财务负责人/审计复核人（干跑模拟，非真实审批）\n"
        "- 复核项: 控制总额、差异清单、脱敏校验、证据清单\n"
        f"- 行数: {len(rows)}；收入合计: {fmt_money(income)}；支出合计: {fmt_money(expense)}；期末余额: {fmt_money(closing)}\n"
        "- 差异: 无未解释差异\n"
        "- 结论: approve_once（G3 模拟审批）\n"
        "- 说明: 本记录仅为合成干跑输出，不对应任何真实人员或审批。\n"
    )
    write_text(b.out / "evidence/raw/generated/review_note.raw.md", review_note)
    write_text(b.out / "reports/review_note.md", review_note)
    b.add_artifact("E-S13-2", "S13", "report", "reports/review_note.md", "evidence/raw/generated/review_note.raw.md", "text/markdown", ["derived_summary"], "aggregate-only review note")
    b.end_step("S13", {"S13-C1": "reviewer checked row count, totals, differences and redaction", "S13-C2": "G3 approve_once recorded; no rejection", "S13-C3": "sign-off does not authorize posting, payment or filing"})

    # S14 close + seal
    b.begin_step("S14", "cleanup")
    final_summary = (
        "# 银行回单与流水只读导出 — 干跑摘要（合成）\n\n"
        "- SOP: bank-statement-export@0.1.0\n"
        "- 运行: DRY-RUN-BANK-2026-11-30（dry-run-mock，无真实网银/ERP）\n"
        f"- 行数/控制总额: {len(rows)} 行；收入 {fmt_money(income)}；支出 {fmt_money(expense)}；期末余额 {fmt_money(closing)}\n"
        "- 校验: 行数、金额合计、日期边界与页面摘要一致；重复流水号 0\n"
        "- 脱敏: 已应用；模型可见文件无完整账号/户名/税号\n"
        "- 回滚: 外部副作用 none；无隔离临时文件；证据全部保留\n"
        "- 证据清单: manifest.json；原始/脱敏双哈希已记录\n"
        "- 待现场验证: V1–V9（见 SOP；本干跑不代表任何真实银行/ERP 行为）\n"
        "- 声明: 需现场验证；未在真实网银/ERP 上执行。\n"
    )
    write_text(b.out / "evidence/raw/generated/final_summary.raw.md", final_summary)
    write_text(b.out / "reports/final_summary.md", final_summary)
    b.add_artifact("E-S14-3", "S14", "report", "reports/final_summary.md", "evidence/raw/generated/final_summary.raw.md", "text/markdown", ["derived_summary"], "aggregate-only final summary")
    b.end_step("S14", {"S14-C1": "all raw/redacted hashes recomputed and match", "S14-C2": "session closed (mock); no pending dialogs; no partial files", "S14-C3": "no external write; on-site validation items V1-V9 pending", "S14-C4": "authorization owner received summary; retention recorded"})

    b.write_redaction_report("E-S12-1", "S12")
    manifest_path = b.finalize(control)
    return {"sop_id": sop["id"], "manifest": str(manifest_path), "rows": len(rows), "income": fmt_money(income), "expense": fmt_money(expense), "closing": fmt_money(closing)}


# ---------------------------------------------------------------------------
# Invoice: invoice-reconciliation-export
# ---------------------------------------------------------------------------


def _invoice_result(category: str, src: Mapping[str, str] | None, led: Mapping[str, str] | None, note: str) -> dict[str, str]:
    base = src if src is not None else led
    assert base is not None
    out = {
        "category": category,
        "ledger_ref": (led or {}).get("ledger_ref", ""),
        "invoice_code": base.get("invoice_code", ""),
        "invoice_no": base.get("invoice_no", ""),
        "invoice_date": base.get("invoice_date", ""),
        "buyer_name": base.get("buyer_name", ""),
        "buyer_tax_id": base.get("buyer_tax_id", ""),
        "source_amount_excl_tax": (src or {}).get("amount_excl_tax", ""),
        "source_tax_amount": (src or {}).get("tax_amount", ""),
        "source_total_amount": (src or {}).get("total_amount", ""),
        "ledger_amount_excl_tax": (led or {}).get("amount_excl_tax", ""),
        "ledger_tax_amount": (led or {}).get("tax_amount", ""),
        "ledger_total_amount": (led or {}).get("total_amount", ""),
        "ledger_minus_source_total": "",
        "note": note,
    }
    if src is not None and led is not None:
        out["ledger_minus_source_total"] = fmt_money(dec(led["total_amount"]) - dec(src["total_amount"]))
    return out


def reconcile_invoices(source_rows: list[dict[str, str]], ledger_rows: list[dict[str, str]], rules: Mapping[str, Any]) -> tuple[list[dict[str, str]], dict[str, Any]]:
    """Deterministic reconciliation. No fuzzy matching, no auto-adjustment."""
    tol = dec(rules.get("amount_tolerance", "0.00"))
    ledger_by_key: dict[tuple[str, str], list[tuple[int, dict[str, str]]]] = {}
    for idx, lr in enumerate(ledger_rows):
        key = (lr["invoice_code"], lr["invoice_no"])
        ledger_by_key.setdefault(key, []).append((idx, lr))
    source_keys = {(sr["invoice_code"], sr["invoice_no"]) for sr in source_rows}
    used: set[int] = set()
    results: list[dict[str, str]] = []
    for sr in source_rows:
        key = (sr["invoice_code"], sr["invoice_no"])
        cands = ledger_by_key.get(key, [])
        if not cands:
            results.append(_invoice_result("source_only", sr, None, "源导出有、台账无"))
            continue
        first_idx, first_led = cands[0]
        used.add(first_idx)
        for extra_idx, extra_led in cands[1:]:
            used.add(extra_idx)
            results.append(_invoice_result("duplicate_ledger", sr, extra_led, "台账中同一发票键出现多行（重复入账）"))
        amt_match = (
            abs(dec(sr["amount_excl_tax"]) - dec(first_led["amount_excl_tax"])) <= tol
            and abs(dec(sr["tax_amount"]) - dec(first_led["tax_amount"])) <= tol
            and abs(dec(sr["total_amount"]) - dec(first_led["total_amount"])) <= tol
        )
        if not amt_match:
            results.append(_invoice_result("amount_mismatch", sr, first_led, "金额/税额/价税合计不一致（容差 0.00）"))
        elif sr["invoice_date"] != first_led["invoice_date"]:
            results.append(_invoice_result("date_mismatch", sr, first_led, "发票日期不一致（容差 0 天）"))
        else:
            results.append(_invoice_result("matched", sr, first_led, "键、金额与日期一致"))
    seen_ledger_only: set[tuple[str, str]] = set()
    for idx, lr in enumerate(ledger_rows):
        if idx in used:
            continue
        key = (lr["invoice_code"], lr["invoice_no"])
        if key in source_keys:
            results.append(_invoice_result("duplicate_ledger", None, lr, "台账中同一发票键出现多行（重复入账）"))
        elif key in seen_ledger_only:
            results.append(_invoice_result("duplicate_ledger", None, lr, "台账独有键重复"))
        else:
            seen_ledger_only.add(key)
            results.append(_invoice_result("ledger_only", None, lr, "台账有、源导出无"))

    categories: dict[str, dict[str, Any]] = {}
    for row in results:
        cat = row["category"]
        entry = categories.setdefault(cat, {"count": 0, "source_total": Decimal("0"), "ledger_total": Decimal("0"), "diff_total": Decimal("0")})
        entry["count"] += 1
        if row["source_total_amount"]:
            entry["source_total"] += dec(row["source_total_amount"])
        if row["ledger_total_amount"]:
            entry["ledger_total"] += dec(row["ledger_total_amount"])
        if row["ledger_minus_source_total"]:
            entry["diff_total"] += dec(row["ledger_minus_source_total"])
    cat_summary: dict[str, dict[str, Any]] = {}
    for cat, entry in categories.items():
        item: dict[str, Any] = {"count": entry["count"]}
        if entry["source_total"] != 0:
            item["source_total"] = fmt_money(entry["source_total"])
        if entry["ledger_total"] != 0:
            item["ledger_total"] = fmt_money(entry["ledger_total"])
        if entry["diff_total"] != 0:
            item["diff_total"] = fmt_money(entry["diff_total"])
        cat_summary[cat] = item
    source_grand = sum((dec(r["total_amount"]) for r in source_rows), Decimal("0"))
    ledger_grand = sum((dec(r["total_amount"]) for r in ledger_rows), Decimal("0"))
    exception_count = sum(v["count"] for k, v in cat_summary.items() if k != "matched")
    return results, {
        "categories": cat_summary,
        "exception_count": exception_count,
        "source_grand_total": fmt_money(source_grand),
        "ledger_grand_total": fmt_money(ledger_grand),
        "ledger_minus_source_total": fmt_money(ledger_grand - source_grand),
        "matched_total": fmt_money(sum((dec(r["source_total_amount"]) for r in results if r["category"] == "matched"), Decimal("0"))),
    }


def run_invoice(scenario: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    sop = load_sop(PACK_ROOT / "sops" / "invoice-reconciliation-export.yaml")
    b = Builder(sop, scenario, out_dir)
    fixture_dir = PACK_ROOT / scenario["fixture_dir"]
    entity = json.loads((fixture_dir / scenario["files"]["entity"]).read_text(encoding="utf-8"))
    invoices_bytes = (fixture_dir / scenario["files"]["invoices"]).read_bytes()
    ledger_bytes = (fixture_dir / scenario["files"]["ledger"]).read_bytes()
    invoices_sha = sha256_bytes(invoices_bytes)
    ledger_sha = sha256_bytes(ledger_bytes)
    source_rows = read_csv(fixture_dir / scenario["files"]["invoices"])
    ledger_rows = read_csv(fixture_dir / scenario["files"]["ledger"])
    rules = scenario.get("rules") or {}

    source_amount = sum((dec(r["amount_excl_tax"]) for r in source_rows), Decimal("0"))
    source_tax = sum((dec(r["tax_amount"]) for r in source_rows), Decimal("0"))
    source_grand = sum((dec(r["total_amount"]) for r in source_rows), Decimal("0"))
    ledger_grand = sum((dec(r["total_amount"]) for r in ledger_rows), Decimal("0"))
    recon_rows, recon_summary = reconcile_invoices(source_rows, ledger_rows, rules)
    expected = dict(scenario["expected"])
    check_expected(
        {
            "source_row_count": len(source_rows),
            "source_amount_total": source_amount,
            "source_tax_total": source_tax,
            "source_grand_total": source_grand,
            "ledger_row_count": len(ledger_rows),
            "ledger_grand_total": ledger_grand,
            "matched_count": (recon_summary["categories"].get("matched") or {}).get("count", 0),
            "matched_total": recon_summary["matched_total"],
            "amount_mismatch_count": (recon_summary["categories"].get("amount_mismatch") or {}).get("count", 0),
            "amount_mismatch_diff": (recon_summary["categories"].get("amount_mismatch") or {}).get("diff_total", "0.00"),
            "source_only_count": (recon_summary["categories"].get("source_only") or {}).get("count", 0),
            "source_only_total": (recon_summary["categories"].get("source_only") or {}).get("source_total", "0.00"),
            "ledger_only_count": (recon_summary["categories"].get("ledger_only") or {}).get("count", 0),
            "ledger_only_total": (recon_summary["categories"].get("ledger_only") or {}).get("ledger_total", "0.00"),
            "duplicate_ledger_count": (recon_summary["categories"].get("duplicate_ledger") or {}).get("count", 0),
            "duplicate_ledger_total": (recon_summary["categories"].get("duplicate_ledger") or {}).get("ledger_total", "0.00"),
            "exception_count": recon_summary["exception_count"],
            "ledger_total_diff": recon_summary["ledger_minus_source_total"],
        },
        expected,
        "invoice",
    )
    cats = recon_summary["categories"]
    source_side = sum((cats.get(k) or {}).get("count", 0) for k in ("matched", "amount_mismatch", "date_mismatch", "field_mismatch", "source_only"))
    ledger_side = sum((cats.get(k) or {}).get("count", 0) for k in ("matched", "amount_mismatch", "date_mismatch", "field_mismatch", "ledger_only", "duplicate_ledger"))
    if source_side != len(source_rows) or ledger_side != len(ledger_rows):
        raise RuntimeError(f"reconciliation classification count mismatch: source_side={source_side}/{len(source_rows)}, ledger_side={ledger_side}/{len(ledger_rows)}")

    b.raw_values = [entity["entity_name"], entity["tax_id"]]
    for r in source_rows:
        b.raw_values.extend([r["invoice_code"], r["invoice_no"], r["buyer_name"], r["seller_name"], r["buyer_tax_id"], r["seller_tax_id"], r["source_ref"]])
    for r in ledger_rows:
        b.raw_values.extend([r["ledger_ref"], r["invoice_code"], r["invoice_no"], r["buyer_name"], r["buyer_tax_id"]])
    b.raw_values = sorted({v for v in b.raw_values if v})

    # S1
    b.begin_step("S1", "preflight")
    b.end_step("S1", {"S1-C1": "authorization_ref=SYNTH-AUTH-INV-2026-11-001; entity/period/type/rules present", "S1-C2": "read-only role confirmed; no issuance/filing/approval role used", "S1-C3": f"ledger copy hashed (sha256={ledger_sha[:12]}...); rules match key/amount/date tolerances", "S1-C4": "G0 approve_once recorded by synthetic approver role"})

    # S2
    b.begin_step("S2", "observe")
    b.screen(
        "E-S2-1",
        "S2",
        "S02-baseline.svg",
        "发票查询平台 — 首页（合成）",
        [
            ("平台", "Mock Invoice Platform (synthetic)", "keep"),
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("主体名称", entity["entity_name"], "name"),
            ("税号", entity["tax_id"], "identifier"),
            ("状态", "已登录（人工完成）", "keep"),
        ],
    )
    b.end_step("S2", {"S2-C1": "app=Mock Invoice Platform (synthetic); single target window", "S2-C2": "baseline screenshot recorded; no credential echo", "S2-C3": "no installs or security changes"})

    # S3
    b.begin_step("S3", "authorize")
    b.screen(
        "E-S3-2",
        "S3",
        "S03-post-login.svg",
        "主体工作台（合成）",
        [
            ("主体名称", entity["entity_name"], "name"),
            ("税号", entity["tax_id"], "identifier"),
            ("期间", "2026-11-01..2026-11-30", "keep"),
            ("工作台", "发票查询 / 发票下载（只读入口）", "keep"),
        ],
    )
    b.end_step("S3", {"S3-C1": "human login completed; entity alias matches TEST-ENTITY-A", "S3-C2": "no agent input/screenshot during login; no credentials logged", "S3-C3": "landing page is entity workbench; no issuance/filing/payment page"})

    # S4
    b.begin_step("S4", "navigate")
    b.screen(
        "E-S4-1",
        "S4",
        "S04-query-page.svg",
        "发票查询 / 发票下载（合成）",
        [
            ("页面", "发票查询 / 发票下载（合成）", "keep"),
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("主体名称", entity["entity_name"], "name"),
            ("税号", entity["tax_id"], "identifier"),
            ("可见操作", "查询、导出、下载、打印、详情（只读）", "keep"),
        ],
    )
    b.end_step("S4", {"S4-C1": "page title matches mock baseline", "S4-C2": "page is read-only invoice query/download page", "S4-C3": "visible action list recorded"})

    # S5
    b.begin_step("S5", "set_filter")
    b.screen(
        "E-S5-1",
        "S5",
        "S05-conditions.svg",
        "查询条件（合成）",
        [
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("税号", entity["tax_id"], "identifier"),
            ("起止日期", entity["period"], "keep"),
            ("发票类型", "销项", "keep"),
            ("状态", "正常", "keep"),
            ("范围", "当前查询", "keep"),
        ],
    )
    b.end_step("S5", {"S5-C1": "entity/period/type/status match authorization", "S5-C2": "no history/cross-entity/unrelated fields", "S5-C3": "condition snapshot ready; G1 requested"})

    # S6
    b.begin_step("S6", "query")
    invoice_dates = sorted(r["invoice_date"] for r in source_rows)
    b.screen(
        "E-S6-1",
        "S6",
        "S06-result.svg",
        "发票查询结果（合成，10 行）",
        [
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("总条数", str(len(source_rows)), "keep"),
            ("金额合计", fmt_money(source_amount), "amount"),
            ("税额合计", fmt_money(source_tax), "amount"),
            ("价税合计", fmt_money(source_grand), "amount"),
            ("日期边界", f"{invoice_dates[0]}..{invoice_dates[-1]}", "keep"),
            ("操作", "导出 / 下载（只读）", "keep"),
        ],
    )
    qsum = {
        "synthetic": True,
        "entity_alias": "TEST-ENTITY-A",
        "period": entity["period"],
        "invoice_type": "销项",
        "source_row_count": len(source_rows),
        "amount_total": fmt_money(source_amount),
        "tax_total": fmt_money(source_tax),
        "grand_total": fmt_money(source_grand),
        "date_min": invoice_dates[0],
        "date_max": invoice_dates[-1],
        "page_controls_match": True,
    }
    write_json(b.out / "evidence/raw/generated/query_summary.raw.json", qsum)
    write_json(b.out / "reports/query_summary.json", qsum)
    b.add_artifact("E-S6-3", "S6", "report", "reports/query_summary.json", "evidence/raw/generated/query_summary.raw.json", "application/json", ["tax_id", "buyer_name", "invoice_no", "amount_detail"], "aggregate-only query summary")
    b.end_step("S6", {"S6-C1": "G1 approve_once recorded; scope matches", "S6-C2": "rows=10; page total=10", "S6-C3": "amount=140000.00; tax=18200.00; grand=158200.00; date bounds within period", "S6-C4": "read-only result page; no issuance/filing/selection flow entered"})

    # S7
    b.begin_step("S7", "observe")
    b.screen(
        "E-S7-1",
        "S7",
        "S07-readonly-boundary.svg",
        "只读边界复核（合成）",
        [
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("可见操作", "查询、刷新、导出、下载、打印、详情、分页、返回", "keep"),
            ("批量 / 申报 / 勾选入口", "未发现（干跑模拟）", "keep"),
            ("记录选择", "无", "keep"),
        ],
    )
    b.end_step("S7", {"S7-C1": "visible actions subset of read-only allowlist; no write/tax controls", "S7-C2": "no selected business rows; no bulk action bar", "S7-C3": "action inventory and screenshot recorded"})

    # S8
    b.begin_step("S8", "set_filter")
    b.screen(
        "E-S8-1",
        "S8",
        "S08-export-dialog.svg",
        "导出选项（合成）",
        [
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("格式", "CSV", "keep"),
            ("范围", f"当前查询（{len(source_rows)} 行）", "keep"),
            ("输出目录", "runs/<run-id>/", "keep"),
            ("对话框语义", "下载 / 导出", "keep"),
        ],
    )
    b.end_step("S8", {"S8-C1": "format CSV; scope=current query only", "S8-C2": "dialog is download/export only", "S8-C3": "G2 package ready; approval requested"})

    # S9 download
    b.begin_step("S9", "download")
    raw_download_rel = "evidence/raw/exports/invoices-2026-11.csv"
    (b.out / raw_download_rel).parent.mkdir(parents=True, exist_ok=True)
    (b.out / raw_download_rel).write_bytes(invoices_bytes)
    raw_ledger_rel = "evidence/raw/ledger/ledger-2026-11.csv"
    (b.out / raw_ledger_rel).parent.mkdir(parents=True, exist_ok=True)
    (b.out / raw_ledger_rel).write_bytes(ledger_bytes)
    keep_invoice = {"invoice_date": "keep", "currency": "keep", "status": "keep"}
    overrides_invoice = {
        **keep_invoice,
        "invoice_code": "reference",
        "invoice_no": "reference",
        "buyer_name": "name",
        "buyer_tax_id": "identifier",
        "seller_name": "name",
        "seller_tax_id": "identifier",
        "amount_excl_tax": "amount",
        "tax_amount": "amount",
        "total_amount": "amount",
        "source_ref": "reference",
    }
    redacted_invoices, inv_masked, _ = redact_rows(source_rows, overrides_invoice)
    redacted_download_rel = "evidence/redacted/exports/invoices-2026-11.redacted.csv"
    write_csv(b.out / redacted_download_rel, redacted_invoices, fieldnames=list(source_rows[0].keys()))
    b.screen(
        "E-S9-1",
        "S9",
        "S09-download.svg",
        "下载完成（合成）",
        [
            ("主体别名", "TEST-ENTITY-A", "keep"),
            ("文件", "invoices-2026-11.csv", "keep"),
            ("大小", f"{len(invoices_bytes)} bytes", "keep"),
            ("状态", "下载完成", "keep"),
            ("提示", "仅下载语义；无业务确认", "keep"),
        ],
    )
    b.end_step("S9", {"S9-C1": "G2 approve_once recorded; format/scope match", "S9-C2": "download/export only; no issuance/filing/selection/business action", "S9-C3": f"1 file downloaded; size={len(invoices_bytes)} bytes"})

    # S10
    b.begin_step("S10", "hash")
    b.add_artifact("E-S10-1", "S10", "export_file", redacted_download_rel, raw_download_rel, "text/csv", inv_masked, "field-level masking; raw export kept local-only; redacted copy for model/report")
    b.end_step("S10", {"S10-C1": f"raw SHA-256={invoices_sha}; bytes={len(invoices_bytes)}; raw file read-only", "S10-C2": "non-empty; CSV type; no extra files", "S10-C3": "filename/source/timestamp recorded; ledger copy read-only; no overwrite/delete"})

    # S11 inventory + control totals
    b.begin_step("S11", "normalize")
    raw_inventory_rel = "evidence/raw/generated/invoice_inventory.raw.csv"
    write_csv(b.out / raw_inventory_rel, source_rows, fieldnames=list(source_rows[0].keys()))
    write_csv(b.out / "exports/invoice_inventory.csv", redacted_invoices, fieldnames=list(source_rows[0].keys()))
    control = {
        "synthetic": True,
        "source": {
            "row_count": len(source_rows),
            "amount_total": fmt_money(source_amount),
            "tax_total": fmt_money(source_tax),
            "grand_total": fmt_money(source_grand),
            "date_min": invoice_dates[0],
            "date_max": invoice_dates[-1],
            "duplicate_keys": [],
            "raw_file_sha256": invoices_sha,
        },
        "ledger": {
            "row_count": len(ledger_rows),
            "grand_total": fmt_money(ledger_grand),
            "sha256": ledger_sha,
            "raw_copy": raw_ledger_rel,
        },
        "reconciliation": recon_summary,
        "page_controls_match": True,
    }
    write_json(b.out / "evidence/raw/generated/control_totals.raw.json", control)
    write_json(b.out / "reports/control_totals.json", control)
    b.add_artifact("E-S11-2", "S11", "report", "reports/control_totals.json", "evidence/raw/generated/control_totals.raw.json", "application/json", ["tax_id", "buyer_name", "invoice_no", "amount_detail"], "aggregate control totals only")
    b.end_step("S11", {"S11-C1": "inventory rows=10 == page count=10", "S11-C2": "amount=140000.00; tax=18200.00; grand=158200.00; no duplicate source keys", "S11-C3": f"raw hash unchanged ({invoices_sha[:12]}...); ledger hash unchanged ({ledger_sha[:12]}...)", "S11-C4": "no field missing; no auto-correction"})

    # S12 reconciliation + redaction
    b.begin_step("S12", "reconcile")
    recon_fields = list(recon_rows[0].keys())
    raw_recon_rel = "evidence/raw/generated/reconciliation_report.raw.csv"
    write_csv(b.out / raw_recon_rel, recon_rows, fieldnames=recon_fields)
    overrides_recon = {
        "category": "keep",
        "invoice_date": "keep",
        "note": "keep",
        "ledger_ref": "reference",
        "invoice_code": "reference",
        "invoice_no": "reference",
        "buyer_name": "name",
        "buyer_tax_id": "identifier",
        "source_amount_excl_tax": "amount",
        "source_tax_amount": "amount",
        "source_total_amount": "amount",
        "ledger_amount_excl_tax": "amount",
        "ledger_tax_amount": "amount",
        "ledger_total_amount": "amount",
        "ledger_minus_source_total": "amount",
    }
    redacted_recon, recon_masked, _ = redact_rows(recon_rows, overrides_recon)
    write_csv(b.out / "reports/reconciliation_report.csv", redacted_recon, fieldnames=recon_fields)
    recon_summary = {
        "synthetic": True,
        "match_keys": rules.get("match_keys", ["invoice_code", "invoice_no"]),
        "amount_tolerance": str(rules.get("amount_tolerance", "0.00")),
        "date_tolerance_days": rules.get("date_tolerance_days", 0),
        "duplicate_policy": rules.get("duplicate_policy", "flag_duplicate_ledger"),
        "source_row_count": len(source_rows),
        "ledger_row_count": len(ledger_rows),
        "categories": recon_summary["categories"],
        "exception_count": recon_summary["exception_count"],
        "matched_total": recon_summary["matched_total"],
        "ledger_minus_source_total": recon_summary["ledger_minus_source_total"],
        "unadjusted": True,
        "no_writeback": True,
    }
    write_json(b.out / "evidence/raw/generated/reconciliation_summary.raw.json", recon_summary)
    write_json(b.out / "reports/reconciliation_summary.json", recon_summary)
    b.add_artifact("E-S12-1", "S12", "report", "reports/reconciliation_summary.json", "evidence/raw/generated/reconciliation_summary.raw.json", "application/json", ["tax_id", "buyer_name", "invoice_no", "amount_detail"], "aggregate reconciliation summary only; no auto-adjustment")
    b.add_artifact("E-S12-2", "S12", "export_file", "reports/reconciliation_report.csv", raw_recon_rel, "text/csv", sorted(set(inv_masked) | set(recon_masked)), "field-level masking; raw reconciliation CSV kept local-only")
    b.add_artifact("E-S11-1", "S11", "export_file", "exports/invoice_inventory.csv", raw_inventory_rel, "text/csv", inv_masked, "field-level masking; raw inventory kept local-only")
    b.end_step("S12", {"S12-C1": "only finance-provided ledger copy used; keys/tolerance/duplicate policy match rules", "S12-C2": "categories: matched=8, amount_mismatch=1, source_only=1, ledger_only=1, duplicate_ledger=1; exceptions=4; not auto-adjusted", "S12-C3": f"raw hash unchanged; ledger hash unchanged ({ledger_sha[:12]}...)", "S12-C4": "model-visible files scanned; no complete tax ID/name/invoice number present", "S12-C5": "no redaction failure; raw evidence not sent to model"})

    # S13 review
    b.begin_step("S13", "signoff")
    review_note = (
        "# 人工复核记录（合成干跑）\n\n"
        "- 运行: DRY-RUN-INVOICE-2026-11-30\n"
        "- 复核人角色: 财务负责人/税务复核人（干跑模拟，非真实审批）\n"
        "- 复核项: 发票清单、勾稽控制总额、对账分类、差异说明、脱敏校验、证据清单\n"
        f"- 源发票: {len(source_rows)} 行；金额 {fmt_money(source_amount)}；税额 {fmt_money(source_tax)}；价税合计 {fmt_money(source_grand)}\n"
        f"- 台账: {len(ledger_rows)} 行；价税合计 {fmt_money(ledger_grand)}；台账-源差额 {recon_summary['ledger_minus_source_total']}\n"
        "- 对账分类: " + "；".join(f"{k}={v['count']}" for k, v in recon_summary["categories"].items()) + "\n"
        f"- 例外: {recon_summary['exception_count']} 项；未自动调平、未写回\n"
        "- 结论: approve_once（G3 模拟审批）\n"
        "- 说明: 本记录仅为合成干跑输出，不对应任何真实人员、税务或会计结论。\n"
    )
    write_text(b.out / "evidence/raw/generated/review_note.raw.md", review_note)
    write_text(b.out / "reports/review_note.md", review_note)
    b.add_artifact("E-S13-2", "S13", "report", "reports/review_note.md", "evidence/raw/generated/review_note.raw.md", "text/markdown", ["derived_summary"], "aggregate-only review note")
    b.end_step("S13", {"S13-C1": "reviewer checked counts, totals, classifications, exceptions and redaction", "S13-C2": "G3 approve_once recorded; no rejection", "S13-C3": "sign-off does not authorize issuance, filing, selection/confirmation, posting or payment"})

    # S14
    b.begin_step("S14", "cleanup")
    final_summary = (
        "# 发票/单据只读导出与对账 — 干跑摘要（合成）\n\n"
        "- SOP: invoice-reconciliation-export@0.1.0\n"
        "- 运行: DRY-RUN-INVOICE-2026-11-30（dry-run-mock，无真实 ERP/税控/电子税务局）\n"
        f"- 源发票: {len(source_rows)} 行，价税合计 {fmt_money(source_grand)}；台账: {len(ledger_rows)} 行，价税合计 {fmt_money(ledger_grand)}\n"
        f"- 对账: matched={(recon_summary['categories'].get('matched') or {}).get('count', 0)}；exceptions={recon_summary['exception_count']}；台账-源差额={recon_summary['ledger_minus_source_total']}\n"
        "- 校验: 行数/金额/税额/价税合计与页面摘要一致；差异仅提示、未调平\n"
        "- 脱敏: 已应用；模型可见文件无完整税号/名称/发票号码\n"
        "- 回滚: 外部副作用 none；无隔离临时文件；证据全部保留\n"
        "- 待现场验证: V1–V10（见 SOP；本干跑不代表任何真实 ERP/税控/平台行为）\n"
        "- 声明: 需现场验证；不构成税务、会计或法律意见。\n"
    )
    write_text(b.out / "evidence/raw/generated/final_summary.raw.md", final_summary)
    write_text(b.out / "reports/final_summary.md", final_summary)
    b.add_artifact("E-S14-3", "S14", "report", "reports/final_summary.md", "evidence/raw/generated/final_summary.raw.md", "text/markdown", ["derived_summary"], "aggregate-only final summary")
    b.end_step("S14", {"S14-C1": "all raw/redacted hashes recomputed and match", "S14-C2": "session closed (mock); no pending dialogs; no partial files", "S14-C3": "no external write; on-site validation items V1-V10 pending", "S14-C4": "authorization owner received summary; retention recorded"})

    b.write_redaction_report("E-S12-3", "S12")
    manifest_path = b.finalize(control)
    return {"sop_id": sop["id"], "manifest": str(manifest_path), "source_rows": len(source_rows), "exceptions": recon_summary["exception_count"], "ledger_minus_source": recon_summary["ledger_minus_source_total"]}


# ---------------------------------------------------------------------------
# Legacy ERP: legacy-erp-report-export
# ---------------------------------------------------------------------------


def run_erp(scenario: dict[str, Any], out_dir: Path) -> dict[str, Any]:
    sop = load_sop(PACK_ROOT / "sops" / "legacy-erp-report-export.yaml")
    b = Builder(sop, scenario, out_dir)
    fixture_dir = PACK_ROOT / scenario["fixture_dir"]
    query = json.loads((fixture_dir / scenario["files"]["query"]).read_text(encoding="utf-8"))
    raw_bytes = (fixture_dir / scenario["files"]["report"]).read_bytes()
    raw_sha = sha256_bytes(raw_bytes)
    expected_encoding = scenario["expected"]["encoding"]
    raw_is_utf8 = True
    try:
        raw_bytes.decode("utf-8")
    except UnicodeDecodeError:
        raw_is_utf8 = False
    decoded = raw_bytes.decode(expected_encoding)
    rows = list(csv.DictReader(io.StringIO(decoded)))
    fields = list(rows[0].keys()) if rows else []

    debit = sum((dec(r["debit_amount"]) for r in rows), Decimal("0"))
    credit = sum((dec(r["credit_amount"]) for r in rows), Decimal("0"))
    quantity = sum((dec(r["quantity"]) for r in rows), Decimal("0"))
    vouchers = sorted({r["voucher_no"] for r in rows})
    cost_centers = sorted({r["cost_center_code"] for r in rows})
    periods = sorted({r["period"] for r in rows})
    expected = dict(scenario["expected"])
    check_expected(
        {
            "encoding": expected_encoding,
            "row_count": len(rows),
            "debit_total": debit,
            "credit_total": credit,
            "quantity_total": str(int(quantity)),
            "voucher_count": len(vouchers),
            "cost_center_count": len(cost_centers),
            "period": periods[0] if len(periods) == 1 else ",".join(periods),
            "balanced": debit == credit,
        },
        expected,
        "erp",
    )

    b.raw_values = [query["company_name"], query["tax_id"]]
    for r in rows:
        b.raw_values.extend([r["counterparty_code"], r["counterparty_name"], r["voucher_no"]])
    b.raw_values = sorted({v for v in b.raw_values if v})

    keep = {"row_no": "keep", "period": "keep", "currency": "keep"}
    overrides = {
        **keep,
        "cost_center_code": "reference",
        "cost_center_name": "name",
        "account_code": "reference",
        "account_name": "name",
        "voucher_no": "reference",
        "counterparty_code": "reference",
        "counterparty_name": "name",
        "debit_amount": "amount",
        "credit_amount": "amount",
        "quantity": "amount",
    }
    redacted_rows, masked_fields, _ = redact_rows(rows, overrides)

    # S1
    b.begin_step("S1", "preflight")
    b.end_step("S1", {"S1-C1": "authorization_ref=SYNTH-AUTH-ERP-2026-11-001; company/ledger/report/period present; mode=test/dry-run", "S1-C2": "read-only report role confirmed; no posting/audit/closing/master-data role used", "S1-C3": "DSH/CUA readiness simulated; output dir=runs/<run-id>; test ledger used", "S1-C4": "G0 approve_once recorded by synthetic approver role"})

    # S2
    b.begin_step("S2", "observe")
    b.screen(
        "E-S2-1",
        "S2",
        "S02-baseline.svg",
        "旧 ERP 客户端 — 首页（合成）",
        [
            ("系统", "Mock Legacy ERP (synthetic)", "keep"),
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("公司名称", query["company_name"], "name"),
            ("税号", query["tax_id"], "identifier"),
            ("账套", query["ledger_alias"], "keep"),
            ("状态", "已登录（人工完成）", "keep"),
        ],
    )
    b.end_step("S2", {"S2-C1": "app=Mock Legacy ERP (synthetic); one target window; size/scale match baseline", "S2-C2": "baseline screenshot recorded; no credential echo", "S2-C3": "no installs, no security changes, no other company/ledger opened"})

    # S3
    b.begin_step("S3", "authorize")
    b.screen(
        "E-S3-2",
        "S3",
        "S03-post-login.svg",
        "公司/账套工作台（合成）",
        [
            ("公司名称", query["company_name"], "name"),
            ("税号", query["tax_id"], "identifier"),
            ("账套", query["ledger_alias"], "keep"),
            ("期间", query["period"], "keep"),
            ("工作台", "报表查询 / 明细查询（只读入口）", "keep"),
        ],
    )
    b.end_step("S3", {"S3-C1": "human login completed; company/ledger match TEST-COMPANY-A/TEST-LEDGER-2026", "S3-C2": "no agent input/screenshot during login; no credentials logged", "S3-C3": "landing page is read-only workbench; no voucher editing/posting/closing page"})

    # S4
    b.begin_step("S4", "navigate")
    b.screen(
        "E-S4-1",
        "S4",
        "S04-query-page.svg",
        "凭证明细查询（合成）",
        [
            ("页面", "凭证明细查询（合成）", "keep"),
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("账套", query["ledger_alias"], "keep"),
            ("可见操作", "查询、刷新、导出、打印、明细（只读）", "keep"),
        ],
    )
    b.end_step("S4", {"S4-C1": "window title/page matches mock baseline", "S4-C2": "page is read-only query/report page", "S4-C3": "visible action list and editability pre-check recorded"})

    # S5
    b.begin_step("S5", "set_filter")
    b.screen(
        "E-S5-1",
        "S5",
        "S05-conditions.svg",
        "查询/报表参数（合成）",
        [
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("账套", query["ledger_alias"], "keep"),
            ("期间", query["period"], "keep"),
            ("组织范围", query["org_scope"], "keep"),
            ("报表", query["report_name"], "keep"),
            ("范围", "当前查询", "keep"),
        ],
    )
    b.end_step("S5", {"S5-C1": "company/ledger/period/org/report variant match authorization", "S5-C2": "no full history/full table/cross-company/irrelevant fields", "S5-C3": "parameter snapshot ready; G1 requested"})

    # S6
    b.begin_step("S6", "run_report")
    b.screen(
        "E-S6-1",
        "S6",
        "S06-result.svg",
        "凭证明细查询结果（合成，8 行）",
        [
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("总条数", str(len(rows)), "keep"),
            ("借方合计", fmt_money(debit), "amount"),
            ("贷方合计", fmt_money(credit), "amount"),
            ("数量合计", str(int(quantity)), "amount"),
            ("凭证数", str(len(vouchers)), "keep"),
            ("操作", "导出 / 打印到文件（只读）", "keep"),
        ],
    )
    qsum = {
        "synthetic": True,
        "company_alias": "TEST-COMPANY-A",
        "ledger_alias": query["ledger_alias"],
        "report_name": query["report_name"],
        "period": query["period"],
        "org_scope": query["org_scope"],
        "row_count": len(rows),
        "debit_total": fmt_money(debit),
        "credit_total": fmt_money(credit),
        "quantity_total": str(int(quantity)),
        "voucher_count": len(vouchers),
        "cost_center_count": len(cost_centers),
        "balanced": debit == credit,
        "source_encoding": expected_encoding,
    }
    write_json(b.out / "evidence/raw/generated/query_summary.raw.json", qsum)
    write_json(b.out / "reports/query_summary.json", qsum)
    b.end_step("S6", {"S6-C1": "G1 approve_once recorded; parameters match", "S6-C2": "rows=8; page total=8; no pagination remainder", "S6-C3": "debit=171200.50; credit=171200.50; period=2026-11; balanced", "S6-C4": "read-only result; no recalc/closing/data-repair flow triggered"})

    # S7
    b.begin_step("S7", "observe")
    b.screen(
        "E-S7-1",
        "S7",
        "S07-readonly-boundary.svg",
        "只读边界与可编辑性复核（合成）",
        [
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("可见操作", "查询、刷新、导出、下载、打印、打印预览、明细、分页、分组、返回、关闭", "keep"),
            ("可编辑状态", "只读（无可编辑单元格 / 无未保存标记）", "keep"),
            ("写入类入口", "未发现（干跑模拟）", "keep"),
        ],
    )
    b.end_step("S7", {"S7-C1": "visible actions subset of read-only allowlist; no write/posting/closing controls", "S7-C2": "grid read-only; no unsaved marker, no save/submit prompt, no selected business rows", "S7-C3": "action inventory, editability check and screenshot recorded"})

    # S8
    b.begin_step("S8", "set_filter")
    b.screen(
        "E-S8-1",
        "S8",
        "S08-export-dialog.svg",
        "导出 / 打印到文件选项（合成）",
        [
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("格式", "CSV（GBK / GB18030）", "keep"),
            ("范围", f"当前查询（{len(rows)} 行）", "keep"),
            ("输出", "导出 / 打印到文件 → runs/<run-id>/", "keep"),
            ("对话框语义", "导出 / 打印到文件", "keep"),
        ],
    )
    b.end_step("S8", {"S8-C1": "format CSV/GBK in approved set; scope=current query only", "S8-C2": "dialog is export/print-to-file only; output target is file, not physical printer", "S8-C3": "G2 package ready; approval requested"})

    # S9 export
    b.begin_step("S9", "export")
    raw_export_rel = "evidence/raw/exports/report-2026-11.csv"
    (b.out / raw_export_rel).parent.mkdir(parents=True, exist_ok=True)
    (b.out / raw_export_rel).write_bytes(raw_bytes)
    redacted_export_rel = "evidence/redacted/exports/report-2026-11.redacted.csv"
    write_csv(b.out / redacted_export_rel, redacted_rows, fieldnames=fields)
    b.screen(
        "E-S9-1",
        "S9",
        "S09-export.svg",
        "导出完成（合成）",
        [
            ("公司别名", "TEST-COMPANY-A", "keep"),
            ("文件", "report-2026-11.csv", "keep"),
            ("编码", expected_encoding, "keep"),
            ("大小", f"{len(raw_bytes)} bytes", "keep"),
            ("状态", "输出完成（未发送物理打印机）", "keep"),
        ],
    )
    b.end_step("S9", {"S9-C1": "G2 approve_once recorded; format/scope match", "S9-C2": "export/print-to-file only; no save/submit/audit/posting/closing/business action", "S9-C3": f"1 file output; size={len(raw_bytes)} bytes; not sent to physical printer"})

    # S10
    b.begin_step("S10", "hash")
    b.add_artifact("E-S9-2", "S9", "export_file", redacted_export_rel, raw_export_rel, "text/csv", masked_fields, "field-level masking after GBK decode; raw GBK export kept local-only")
    b.end_step("S10", {"S10-C1": f"raw SHA-256={raw_sha}; bytes={len(raw_bytes)}; raw file read-only", "S10-C2": f"non-empty; CSV; encoding={expected_encoding}; no extra files", "S10-C3": "source/timestamp/encoding recorded; no overwrite or deletion"})

    # S11 normalization + totals
    b.begin_step("S11", "normalize")
    normalized_text = ",".join(fields) + "\n" + "\n".join(",".join(str(r[f]) for f in fields) for r in rows) + "\n"
    raw_normalized_rel = "evidence/raw/generated/erp_report_normalized.raw.csv"
    write_text(b.out / raw_normalized_rel, normalized_text)
    normalized_sha = sha256_text(normalized_text)
    safe_normalized_rel = "exports/erp_report_normalized.csv"
    write_csv(b.out / safe_normalized_rel, redacted_rows, fieldnames=fields)
    control = {
        "synthetic": True,
        "encoding": expected_encoding,
        "raw_utf8_decoded": raw_is_utf8,
        "raw_file_sha256": raw_sha,
        "normalized_utf8_sha256": normalized_sha,
        "row_count": len(rows),
        "debit_total": fmt_money(debit),
        "credit_total": fmt_money(credit),
        "quantity_total": str(int(quantity)),
        "voucher_count": len(vouchers),
        "cost_center_count": len(cost_centers),
        "period": periods[0],
        "balanced": debit == credit,
        "expected_match": True,
        "unadjusted": True,
    }
    write_json(b.out / "evidence/raw/generated/control_totals.raw.json", control)
    write_json(b.out / "reports/control_totals.json", control)
    b.add_artifact("E-S11-2", "S11", "report", "reports/control_totals.json", "evidence/raw/generated/control_totals.raw.json", "application/json", ["counterparty_name", "counterparty_code", "voucher_no", "amount_detail", "quantity_detail"], "aggregate control totals only")
    b.end_step("S11", {"S11-C1": "normalized rows=8 == page count=8", "S11-C2": "debit=171200.50; credit=171200.50; qty=12; period=2026-11; balanced", "S11-C3": f"raw hash unchanged ({raw_sha[:12]}...); normalized hash={normalized_sha[:12]}...; raw_utf8_decoded=False", "S11-C4": "GBK decoded without replacement chars; no auto-correction; raw bytes unchanged"})

    # S12 redaction + query summary
    b.begin_step("S12", "redact")
    b.add_artifact("E-S12-1", "S12", "export_file", safe_normalized_rel, raw_normalized_rel, "text/csv", masked_fields, "field-level masking; raw normalized UTF-8 kept local-only")
    write_json(b.out / "evidence/raw/generated/query_summary.raw.json", qsum)
    write_json(b.out / "reports/query_summary.json", qsum)
    b.add_artifact("E-S12-6", "S12", "report", "reports/query_summary.json", "evidence/raw/generated/query_summary.raw.json", "application/json", ["company_name", "tax_id", "counterparty_name", "voucher_no", "amount_detail"], "aggregate-only query summary")
    b.end_step("S12", {"S12-C1": f"raw hash unchanged ({raw_sha[:12]}...); redacted hash recorded", "S12-C2": "model-visible files scanned; no complete account/name/tax ID/voucher present", "S12-C3": "redaction map kept local-only; redacted screenshots generated; query summary traceable", "S12-C4": "no redaction failure; raw evidence not sent to model"})

    # S13
    b.begin_step("S13", "signoff")
    review_note = (
        "# 人工复核记录（合成干跑）\n\n"
        "- 运行: DRY-RUN-ERP-2026-11-30\n"
        "- 复核人角色: 财务负责人/审计复核人（干跑模拟，非真实审批）\n"
        "- 复核项: 报表数字与口径、GBK→UTF-8 编码/字段映射、控制总额、脱敏校验、证据清单\n"
        f"- 行数: {len(rows)}；借方合计: {fmt_money(debit)}；贷方合计: {fmt_money(credit)}；数量合计: {str(int(quantity))}；凭证数: {len(vouchers)}\n"
        "- 编码: 原始 gb18030（非 UTF-8）→ 本地 UTF-8 规范化；原始字节未改\n"
        "- 结论: approve_once（G3 模拟审批）\n"
        "- 说明: 本记录仅为合成干跑输出，不对应任何真实人员或 ERP 审批。\n"
    )
    write_text(b.out / "evidence/raw/generated/review_note.raw.md", review_note)
    write_text(b.out / "reports/review_note.md", review_note)
    b.add_artifact("E-S13-2", "S13", "report", "reports/review_note.md", "evidence/raw/generated/review_note.raw.md", "text/markdown", ["derived_summary"], "aggregate-only review note")
    b.end_step("S13", {"S13-C1": "reviewer checked rows, totals, encoding/field mapping, differences and redaction", "S13-C2": "G3 approve_once recorded; no rejection", "S13-C3": "sign-off does not authorize posting, write-back, payment or filing"})

    # S14
    b.begin_step("S14", "cleanup")
    final_summary = (
        "# 旧 ERP 只读查询与报表导出 — 干跑摘要（合成）\n\n"
        "- SOP: legacy-erp-report-export@0.1.0\n"
        "- 运行: DRY-RUN-ERP-2026-11-30（dry-run-mock，无真实旧 ERP）\n"
        f"- 报表: 8 行；借方合计 {fmt_money(debit)}；贷方合计 {fmt_money(credit)}；数量合计 {str(int(quantity))}；凭证数 {len(vouchers)}\n"
        "- 编码: gb18030 → UTF-8 规范化；raw_utf8_decoded=False；原始字节与哈希未变\n"
        "- 校验: 行数、借贷合计、数量合计、期间与页面摘要一致；试算平衡\n"
        "- 脱敏: 已应用；模型可见文件无完整公司/客户/供应商/凭证号/金额明细\n"
        "- 回滚: 外部副作用 none；无隔离临时文件；证据全部保留\n"
        "- 待现场验证: V1–V10（见 SOP；本干跑不代表任何真实 ERP 行为）\n"
        "- 声明: 需现场验证；未在真实旧 ERP 上执行。\n"
    )
    write_text(b.out / "evidence/raw/generated/final_summary.raw.md", final_summary)
    write_text(b.out / "reports/final_summary.md", final_summary)
    b.add_artifact("E-S14-3", "S14", "report", "reports/final_summary.md", "evidence/raw/generated/final_summary.raw.md", "text/markdown", ["derived_summary"], "aggregate-only final summary")
    b.end_step("S14", {"S14-C1": "all raw/normalized/redacted hashes recomputed and match", "S14-C2": "session closed (mock); no pending dialogs; no partial files", "S14-C3": "no external write; on-site validation items V1-V10 pending", "S14-C4": "authorization owner received summary; retention recorded"})

    b.write_redaction_report("E-S12-2", "S12")
    manifest_path = b.finalize(control)
    return {"sop_id": sop["id"], "manifest": str(manifest_path), "rows": len(rows), "debit": fmt_money(debit), "credit": fmt_money(credit), "encoding": expected_encoding}


RUNNERS = {
    "bank-statement-export": run_bank,
    "invoice-reconciliation-export": run_invoice,
    "legacy-erp-report-export": run_erp,
}


def run_one(sop_id: str, out_dir: Path) -> dict[str, Any]:
    scenario_path = SCENARIO_DIR / f"{sop_id}.yaml"
    scenario = yaml.safe_load(scenario_path.read_text(encoding="utf-8"))
    if not scenario.get("synthetic"):
        raise RuntimeError(f"scenario {scenario_path} is not marked synthetic")
    return RUNNERS[sop_id](scenario, out_dir)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Run synthetic dry-runs for the DSH industry CUA SOP pack.")
    parser.add_argument("--sop", choices=SOP_IDS, help="Run one SOP (default: all).")
    parser.add_argument("--all", action="store_true", help="Run all three SOPs (default when --sop is omitted).")
    parser.add_argument("--out", default=None, help="Output directory for one SOP (only with --sop).")
    parser.add_argument("--out-root", default=str(DRY_RUN_ROOT), help="Root for per-SOP dry-run outputs (default: examples/dry-run).")
    args = parser.parse_args(argv)
    if args.out and not args.sop:
        parser.error("--out requires --sop")
    runs = [(args.sop, Path(args.out))] if args.sop else [(sid, Path(args.out_root) / sid) for sid in SOP_IDS]
    summary: list[dict[str, Any]] = []
    for sid, out_dir in runs:
        result = run_one(sid, out_dir)
        result["out_dir"] = str(out_dir)
        summary.append(result)
        print(f"[dry-run] {sid}: OK -> {out_dir}/manifest.json")
    print(json.dumps({"ok": True, "runs": summary}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
