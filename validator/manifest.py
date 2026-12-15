"""Validation of evidence manifests written by a CUA SOP run.

Re-hashes artifacts, verifies gate coverage and synthetic/live separation,
checks the run log for forbidden action classes and verifies redaction claims.
All paths are resolved relative to the manifest's run directory; path traversal
and raw artifacts in model-visible paths are rejected.
"""
from __future__ import annotations

import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator

from . import EVIDENCE_SCHEMA_PATH, PACK_ROOT
from .redaction import assert_no_credentials, scan_sensitive_patterns, sha256_file
from .sop import AUTO_APPROVER_PATTERN, Issue, ValidationResult, load_sop

ALLOWED_RUNLOG_EVENTS = {
    "step_start",
    "step_end",
    "checkpoint",
    "gate_request",
    "gate_decision",
    "artifact",
    "recovery",
    "note",
}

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

_TS_RE = re.compile(r"^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?(?:Z|[+-]\d{2}:\d{2})$")


def _is_ts(value: Any) -> bool:
    if not isinstance(value, str) or not _TS_RE.match(value):
        return False
    try:
        datetime.fromisoformat(value.replace("Z", "+00:00"))
        return True
    except ValueError:
        return False


def _load_evidence_schema() -> dict[str, Any]:
    return json.loads(EVIDENCE_SCHEMA_PATH.read_text(encoding="utf-8"))


def _resolve_under(base: Path, rel: str) -> Path | None:
    """Resolve a relative path under base; return None if absolute or escaping."""
    if not isinstance(rel, str) or not rel or rel.startswith("/"):
        return None
    candidate = (base / rel).resolve()
    try:
        candidate.relative_to(base.resolve())
    except ValueError:
        return None
    return candidate


def validate_manifest(
    manifest_path: str | Path,
    *,
    sop_path: str | Path | None = None,
    pack_root: Path = PACK_ROOT,
) -> ValidationResult:
    manifest_path = Path(manifest_path)
    base = manifest_path.parent
    result = ValidationResult(file=str(manifest_path), id=None)

    def add(code: str, path: str, message: str) -> None:
        result.add(code, path, message)

    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except Exception as exc:  # noqa: BLE001
        add("E_MANIFEST_PARSE", "<root>", f"failed to parse manifest JSON: {exc}")
        return result

    result.id = manifest.get("run_id") if isinstance(manifest, dict) else None
    schema = _load_evidence_schema()
    for err in sorted(Draft202012Validator(schema).iter_errors(manifest), key=lambda e: list(e.absolute_path)):
        path = "/".join(str(p) for p in err.absolute_path) or "<root>"
        add("E_MANIFEST_SCHEMA", path, err.message)

    if not isinstance(manifest, dict):
        return result

    # Load the SOP the manifest claims to belong to.
    sop_id = manifest.get("sop_id")
    if sop_path is None:
        sop_path = pack_root / "sops" / f"{sop_id}.yaml"
    sop: dict[str, Any] | None = None
    try:
        sop = load_sop(sop_path)
    except Exception as exc:  # noqa: BLE001
        add("E_MANIFEST_SOP", "sop_id", f"cannot load SOP for manifest (sop_id={sop_id!r}): {exc}")
    if sop is not None:
        if manifest.get("sop_id") != sop.get("id"):
            add("E_MANIFEST_SOP", "sop_id", f"manifest sop_id {manifest.get('sop_id')!r} != SOP id {sop.get('id')!r}")
        if manifest.get("sop_version") != sop.get("version"):
            add("E_MANIFEST_SOP", "sop_version", f"manifest sop_version {manifest.get('sop_version')!r} != SOP version {sop.get('version')!r}")

    # --- synthetic / live separation -------------------------------------
    mode = manifest.get("mode")
    synthetic = manifest.get("synthetic")
    if mode == "dry-run-mock":
        if synthetic is not True:
            add("E_MANIFEST_SYNTHETIC", "synthetic", "dry-run-mock manifest must set synthetic: true")
        if not (manifest.get("operator") or {}).get("synthetic"):
            add("E_MANIFEST_SYNTHETIC", "operator.synthetic", "dry-run-mock operator must be synthetic")
        for idx, ap in enumerate(manifest.get("approvals") or []):
            if isinstance(ap, dict) and ap.get("synthetic") is not True:
                add("E_MANIFEST_SYNTHETIC", f"approvals[{idx}].synthetic", "dry-run-mock approvals must be synthetic")
        for idx, art in enumerate(manifest.get("artifacts") or []):
            if isinstance(art, dict) and art.get("synthetic") is not True:
                add("E_MANIFEST_SYNTHETIC", f"artifacts[{idx}].synthetic", "dry-run-mock artifacts must be synthetic")
        if not (manifest.get("authorization") or {}).get("test_data_only"):
            add("E_MANIFEST_SYNTHETIC", "authorization.test_data_only", "dry-run-mock must set test_data_only: true")
    elif mode == "live-readonly":
        if synthetic is not False:
            add("E_MANIFEST_SYNTHETIC", "synthetic", "live-readonly manifest must set synthetic: false")
        if (manifest.get("operator") or {}).get("synthetic"):
            add("E_MANIFEST_SYNTHETIC", "operator.synthetic", "live-readonly operator must not be synthetic")
        for idx, ap in enumerate(manifest.get("approvals") or []):
            if isinstance(ap, dict) and ap.get("synthetic") is not False:
                add("E_MANIFEST_SYNTHETIC", f"approvals[{idx}].synthetic", "live-readonly approvals must not be synthetic")
        for idx, art in enumerate(manifest.get("artifacts") or []):
            if isinstance(art, dict) and art.get("synthetic") is not False:
                add("E_MANIFEST_SYNTHETIC", f"artifacts[{idx}].synthetic", "live-readonly artifacts must not be synthetic")
        if sop is not None and not (sop.get("validation") or {}).get("field_verified"):
            add("E_MANIFEST_UNVERIFIED_SOP", "mode", "live-readonly requires a field-validated SOP; otherwise only dry-run-mock or test-data runs are allowed")
            if not (manifest.get("authorization") or {}).get("test_data_only"):
                add("E_MANIFEST_UNVERIFIED_SOP", "authorization.test_data_only", "unverified SOP live run must be limited to test data")

    # --- environment / authorization -------------------------------------
    env = manifest.get("environment") or {}
    if env.get("app_version_verified") is True:
        if sop is None or not (sop.get("validation") or {}).get("field_verified"):
            add("E_MANIFEST_APP_VERSION", "environment.app_version_verified", "app_version_verified cannot be true for an unverified SOP")
    auth = manifest.get("authorization") or {}
    if auth.get("read_only_role_confirmed") is not True:
        add("E_MANIFEST_AUTH", "authorization.read_only_role_confirmed", "read-only role must be confirmed before export")
    if not str(auth.get("authorization_ref") or "").strip():
        add("E_MANIFEST_AUTH", "authorization.authorization_ref", "authorization_ref is required")
    if not str(auth.get("period") or "").strip():
        add("E_MANIFEST_AUTH", "authorization.period", "period is required")

    # --- approvals --------------------------------------------------------
    gates = (sop or {}).get("approval_gates") or []
    gate_by_id = {g.get("id"): g for g in gates if isinstance(g, dict)}
    approvals = manifest.get("approvals") or []
    seen_gates: set[str] = set()
    for idx, ap in enumerate(approvals):
        if not isinstance(ap, dict):
            continue
        gid = ap.get("gate_id")
        if gid in seen_gates:
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].gate_id", f"duplicate approval for gate {gid}")
        seen_gates.add(gid)
        gate = gate_by_id.get(gid)
        if gate is None:
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].gate_id", f"approval gate {gid!r} is not defined by the SOP")
            continue
        if ap.get("decision") != "approve_once":
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].decision", "approval decision must be approve_once")
        expected_role = str((gate.get("approver") or {}).get("role") or "")
        actual_role = str(ap.get("approver_role") or "")
        if AUTO_APPROVER_PATTERN.search(actual_role):
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].approver_role", "approver role must be human")
        if expected_role and actual_role and expected_role != actual_role:
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].approver_role", f"approver role {actual_role!r} does not match gate role {expected_role!r}")
        if not _is_ts(ap.get("decided_at")):
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].decided_at", "decided_at must be ISO-8601")
        if not str(ap.get("evidence_ref") or "").strip():
            add("E_MANIFEST_APPROVAL", f"approvals[{idx}].evidence_ref", "approval requires evidence_ref")
    for gid in sorted(set(gate_by_id) - seen_gates):
        add("E_MANIFEST_APPROVAL", "approvals", f"missing approval record for gate {gid}")

    # --- steps / checkpoints ---------------------------------------------
    sop_steps = (sop or {}).get("steps") or []
    sop_step_by_id = {s.get("id"): s for s in sop_steps if isinstance(s, dict)}
    manifest_steps = manifest.get("steps") or []
    seen_steps: list[str] = []
    total_cp = 0
    passed_cp = 0
    for idx, st in enumerate(manifest_steps):
        if not isinstance(st, dict):
            continue
        sid = st.get("step_id")
        seen_steps.append(sid)
        if sid not in sop_step_by_id:
            add("E_MANIFEST_STEP", f"steps[{idx}].step_id", f"step {sid!r} is not defined by the SOP")
            continue
        sstep = sop_step_by_id[sid]
        if st.get("status") != "completed":
            add("E_MANIFEST_STEP", f"steps[{idx}].status", f"step {sid} not completed: {st.get('status')!r}")
        if st.get("approval_gate") != sstep.get("approval_gate"):
            add("E_MANIFEST_STEP", f"steps[{idx}].approval_gate", f"step {sid} gate mismatch: manifest {st.get('approval_gate')!r} vs SOP {sstep.get('approval_gate')!r}")
        if not _is_ts(st.get("started_at")) or not _is_ts(st.get("finished_at")):
            add("E_MANIFEST_STEP", f"steps[{idx}]", f"step {sid} requires ISO-8601 started_at/finished_at")
        expected_cps = {c.get("id") for c in (sstep.get("checkpoints") or []) if isinstance(c, dict)}
        got_cps: set[str] = set()
        for cp in st.get("checkpoints") or []:
            if not isinstance(cp, dict):
                continue
            cid = cp.get("id")
            if cid in got_cps:
                add("E_MANIFEST_CHECKPOINT", f"steps[{idx}].checkpoints", f"duplicate checkpoint {cid}")
            got_cps.add(cid)
            total_cp += 1
            if cp.get("passed") is True:
                passed_cp += 1
            else:
                add("E_MANIFEST_CHECKPOINT", f"steps[{sid}].checkpoints[{cid}]", "checkpoint did not pass")
        missing_cps = sorted(expected_cps - got_cps)
        extra_cps = sorted(got_cps - expected_cps)
        if missing_cps:
            add("E_MANIFEST_CHECKPOINT", f"steps[{sid}].checkpoints", f"missing checkpoints: {', '.join(missing_cps)}")
        if extra_cps:
            add("E_MANIFEST_CHECKPOINT", f"steps[{sid}].checkpoints", f"unknown checkpoints: {', '.join(extra_cps)}")
    sop_step_ids = [s.get("id") for s in sop_steps if isinstance(s, dict)]
    if seen_steps != sop_step_ids:
        add("E_MANIFEST_STEP", "steps", f"manifest steps must match SOP steps in order: expected {sop_step_ids}, got {seen_steps}")

    # --- run log ----------------------------------------------------------
    run_log_meta = manifest.get("run_log") or {}
    run_log_rel = run_log_meta.get("path")
    run_log_path = _resolve_under(base, run_log_rel) if isinstance(run_log_rel, str) else None
    if run_log_path is None or not run_log_path.is_file():
        add("E_RUNLOG", "run_log.path", f"run log not found or escapes run dir: {run_log_rel!r}")
    else:
        if sha256_file(run_log_path) != run_log_meta.get("sha256"):
            add("E_RUNLOG_HASH", "run_log.sha256", "run log SHA-256 mismatch")
        raw_log = run_log_path.read_text(encoding="utf-8")
        for problem in assert_no_credentials(raw_log):
            add("E_RUNLOG_CREDENTIALS", "run_log", f"run log contains credential material: {problem}")
        for kind, value in scan_sensitive_patterns(raw_log):
            add("E_RUNLOG_SENSITIVE", "run_log", f"run log contains sensitive pattern ({kind}): {value}")
        lines = [ln for ln in raw_log.splitlines() if ln.strip()]
        if len(lines) != run_log_meta.get("entries"):
            add("E_RUNLOG", "run_log.entries", f"run log entries {len(lines)} != manifest entries {run_log_meta.get('entries')}")
        events: list[dict[str, Any]] = []
        for lidx, line in enumerate(lines):
            try:
                entry = json.loads(line)
            except Exception as exc:  # noqa: BLE001
                add("E_RUNLOG", f"run_log[{lidx}]", f"invalid JSONL line: {exc}")
                continue
            if not isinstance(entry, dict):
                add("E_RUNLOG", f"run_log[{lidx}]", "run log entry must be an object")
                continue
            events.append(entry)
            if not _is_ts(entry.get("ts")):
                add("E_RUNLOG", f"run_log[{lidx}].ts", "run log entry requires ISO-8601 ts")
            if entry.get("event") not in ALLOWED_RUNLOG_EVENTS:
                add("E_RUNLOG_EVENT", f"run_log[{lidx}].event", f"unexpected run log event: {entry.get('event')!r}")
            ac = entry.get("action_class")
            if ac in FORBIDDEN_RUNLOG_ACTION_CLASSES:
                add("E_RUNLOG_FORBIDDEN_ACTION", f"run_log[{lidx}].action_class", f"forbidden action class executed: {ac}")
            elif ac not in ALLOWED_RUNLOG_ACTION_CLASSES:
                add("E_RUNLOG_ACTION_CLASS", f"run_log[{lidx}].action_class", f"unknown action class: {ac!r}")
            if entry.get("event") == "step_start":
                if entry.get("step_id") not in sop_step_by_id:
                    add("E_RUNLOG", f"run_log[{lidx}].step_id", f"unknown step in run log: {entry.get('step_id')!r}")
            if entry.get("event") == "gate_decision":
                if entry.get("gate_id") not in gate_by_id:
                    add("E_RUNLOG", f"run_log[{lidx}].gate_id", f"unknown gate in run log: {entry.get('gate_id')!r}")
                if entry.get("decision") != "approve_once":
                    add("E_RUNLOG", f"run_log[{lidx}].decision", "gate decision in run log must be approve_once")
                if entry.get("synthetic") is False and synthetic is True:
                    add("E_RUNLOG", f"run_log[{lidx}].synthetic", "synthetic run cannot record a non-synthetic gate decision")
        started_steps = {e.get("step_id") for e in events if e.get("event") == "step_start"}
        ended_steps = {e.get("step_id") for e in events if e.get("event") == "step_end"}
        missing_start = [s for s in sop_step_ids if s not in started_steps]
        missing_end = [s for s in sop_step_ids if s not in ended_steps]
        if missing_start:
            add("E_RUNLOG", "run_log", f"steps without step_start: {', '.join(missing_start)}")
        if missing_end:
            add("E_RUNLOG", "run_log", f"steps without step_end: {', '.join(missing_end)}")
        for gate in gate_by_id:
            decisions = [e for e in events if e.get("event") == "gate_decision" and e.get("gate_id") == gate]
            if not decisions:
                add("E_RUNLOG", "run_log", f"no gate_decision run log entry for gate {gate}")

    # --- artifacts / hashes / redaction ----------------------------------
    artifacts = manifest.get("artifacts") or []
    artifact_types: set[str] = set()
    seen_art_ids: set[str] = set()
    model_paths_declared = set((manifest.get("redaction") or {}).get("model_visible_paths") or [])
    artifact_paths: set[str] = set()
    for idx, art in enumerate(artifacts):
        if not isinstance(art, dict):
            continue
        aid = art.get("id")
        if aid in seen_art_ids:
            add("E_MANIFEST_ARTIFACT", f"artifacts[{idx}].id", f"duplicate artifact id: {aid}")
        seen_art_ids.add(aid)
        if aid not in {e.get("id") for s in sop_steps if isinstance(s, dict) for e in (s.get("evidence") or []) if isinstance(e, dict)}:
            add("E_MANIFEST_ARTIFACT", f"artifacts[{idx}].id", f"artifact id {aid!r} is not declared by the SOP evidence plan")
        if art.get("step_id") not in sop_step_by_id:
            add("E_MANIFEST_ARTIFACT", f"artifacts[{idx}].step_id", f"unknown step: {art.get('step_id')!r}")
        artifact_types.add(art.get("type"))
        art_path = art.get("path")
        art_paths = _resolve_under(base, art_path) if isinstance(art_path, str) else None
        raw_path = art.get("raw_path")
        raw_resolved = _resolve_under(base, raw_path) if isinstance(raw_path, str) else None
        if art_paths is None or not art_paths.is_file():
            add("E_MANIFEST_ARTIFACT", f"artifacts[{aid}].path", f"artifact file missing or escapes run dir: {art_path!r}")
        else:
            artifact_paths.add(art_path)
            if isinstance(art_path, str) and art_path.startswith("evidence/raw/"):
                add("E_MANIFEST_ARTIFACT", f"artifacts[{aid}].path", "model-visible artifact path must not point into evidence/raw/")
            if art_path not in model_paths_declared:
                add("E_MANIFEST_ARTIFACT", f"artifacts[{aid}].path", "artifact path must be listed in redaction.model_visible_paths")
            if sha256_file(art_paths) != art.get("sha256"):
                add("E_MANIFEST_HASH", f"artifacts[{aid}].sha256", "artifact SHA-256 mismatch")
            if art_paths.stat().st_size != art.get("bytes"):
                add("E_MANIFEST_HASH", f"artifacts[{aid}].bytes", "artifact byte size mismatch")
        if raw_resolved is None or not raw_resolved.is_file():
            add("E_MANIFEST_ARTIFACT", f"artifacts[{aid}].raw_path", f"raw artifact missing or escapes run dir: {raw_path!r}")
        else:
            if not (raw_path or "").startswith("evidence/raw/"):
                add("E_MANIFEST_ARTIFACT", f"artifacts[{aid}].raw_path", "raw artifact must live under evidence/raw/")
            if sha256_file(raw_resolved) != art.get("raw_sha256"):
                add("E_MANIFEST_HASH", f"artifacts[{aid}].raw_sha256", "raw artifact SHA-256 mismatch")
        if art.get("type") in {"screenshot", "export_file"} and art.get("redacted") is not True:
            add("E_MANIFEST_REDACTION", f"artifacts[{aid}].redacted", "screenshot/export artifact must be a redacted derivative")
        if art.get("redacted") and not (art.get("redaction") or {}).get("masked_fields"):
            add("E_MANIFEST_REDACTION", f"artifacts[{aid}].redaction.masked_fields", "redacted artifact must list masked fields")
    for required_type in ("screenshot", "export_file", "report"):
        if required_type not in artifact_types:
            add("E_MANIFEST_ARTIFACT", "artifacts", f"manifest must include at least one artifact of type {required_type}")

    redaction = manifest.get("redaction") or {}
    if redaction.get("applied") is not True:
        add("E_MANIFEST_REDACTION", "redaction.applied", "redaction must be applied")
    if redaction.get("raw_local_only") is not True:
        add("E_MANIFEST_REDACTION", "redaction.raw_local_only", "raw evidence must be local-only")
    report_rel = redaction.get("report_path")
    report_path = _resolve_under(base, report_rel) if isinstance(report_rel, str) else None
    if report_path is None or not report_path.is_file():
        add("E_MANIFEST_REDACTION", "redaction.report_path", f"redaction report missing or escapes run dir: {report_rel!r}")
    else:
        try:
            report = json.loads(report_path.read_text(encoding="utf-8"))
        except Exception as exc:  # noqa: BLE001
            add("E_MANIFEST_REDACTION", "redaction.report_path", f"redaction report is not valid JSON: {exc}")
        else:
            if report.get("applied") is not True:
                add("E_MANIFEST_REDACTION", "redaction.report_path", "redaction report must state applied: true")
            if not report.get("masked_fields"):
                add("E_MANIFEST_REDACTION", "redaction.report_path", "redaction report must list masked fields")
            if report.get("violations"):
                add("E_MANIFEST_REDACTION", "redaction.report_path", f"redaction report has unresolved violations: {report.get('violations')}")
            for rel in report.get("scanned_files") or []:
                resolved = _resolve_under(base, rel) if isinstance(rel, str) else None
                if resolved is None or not resolved.is_file():
                    add("E_MANIFEST_REDACTION", "redaction.report_path", f"scanned file missing or escapes run dir: {rel!r}")
    if not model_paths_declared:
        add("E_MANIFEST_REDACTION", "redaction.model_visible_paths", "model_visible_paths must not be empty")
    for rel in model_paths_declared:
        if not isinstance(rel, str) or rel.startswith("evidence/raw/") or rel.startswith("/") or ".." in Path(rel).parts:
            add("E_MANIFEST_REDACTION", "redaction.model_visible_paths", f"invalid model-visible path: {rel!r}")
        elif _resolve_under(base, rel) is None or not _resolve_under(base, rel).is_file():  # type: ignore[union-attr]
            add("E_MANIFEST_REDACTION", "redaction.model_visible_paths", f"model-visible path missing: {rel!r}")

    # --- checks / rollback / attestation ---------------------------------
    checks = manifest.get("checks") or {}
    if checks.get("all_passed") is not True:
        add("E_MANIFEST_CHECKS", "checks.all_passed", "checks.all_passed must be true")
    if checks.get("checkpoint_count") != total_cp:
        add("E_MANIFEST_CHECKS", "checks.checkpoint_count", f"checkpoint_count {checks.get('checkpoint_count')} != {total_cp}")
    if checks.get("passed_count") != passed_cp or passed_cp != total_cp:
        add("E_MANIFEST_CHECKS", "checks.passed_count", f"passed_count {checks.get('passed_count')} != {passed_cp}/{total_cp}")
    if not isinstance(checks.get("control_totals"), dict) or not checks.get("control_totals"):
        add("E_MANIFEST_CHECKS", "checks.control_totals", "control_totals must be a non-empty object")

    rollback = manifest.get("rollback") or {}
    if rollback.get("external_side_effects") != "none":
        add("E_MANIFEST_ROLLBACK", "rollback.external_side_effects", "rollback must declare external_side_effects: none")
    if rollback.get("state") == "clean" and rollback.get("partial_files_quarantined"):
        add("E_MANIFEST_ROLLBACK", "rollback.partial_files_quarantined", "clean rollback state must not list quarantined partials")

    attestation = manifest.get("attestation") or {}
    if attestation.get("read_only_asserted") is not True:
        add("E_MANIFEST_ATTESTATION", "attestation.read_only_asserted", "attestation must assert read-only")
    if attestation.get("credentials_entered_by_agent") is not False:
        add("E_MANIFEST_ATTESTATION", "attestation.credentials_entered_by_agent", "agent must not enter credentials")
    if attestation.get("approval_gates_respected") is not True:
        add("E_MANIFEST_ATTESTATION", "attestation.approval_gates_respected", "attestation must assert gates were respected")
    if attestation.get("forbidden_actions_executed"):
        add("E_MANIFEST_ATTESTATION", "attestation.forbidden_actions_executed", "forbidden actions executed must be empty")

    return result
