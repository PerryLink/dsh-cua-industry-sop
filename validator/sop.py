"""Schema + semantic validation for DSH industry CUA SOP YAML files.

The JSON Schema (schema/sop.schema.json) checks shape, types and enums. The
semantic checks here enforce safety invariants that a schema cannot express:

* every SOP is read-only and every step is covered by a fail-closed human gate;
* the required forbidden-action families, evidence types, failure-recovery
  classes, redaction categories and on-site validation status are present;
* step text / CUA snippets do not instruct a forbidden action or credential entry;
* field-verification claims are not made while the SOP is unverified.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable

import yaml
from jsonschema import Draft202012Validator

from . import PACK_ROOT, SCHEMA_PATH, SOPS_DIR

# ---------------------------------------------------------------------------
# Result types
# ---------------------------------------------------------------------------


@dataclass
class Issue:
    code: str
    path: str
    message: str
    severity: str = "error"

    def to_dict(self) -> dict[str, str]:
        return {"code": self.code, "path": self.path, "message": self.message, "severity": self.severity}


@dataclass
class ValidationResult:
    file: str
    id: str | None
    issues: list[Issue] = field(default_factory=list)
    warnings: list[Issue] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return not any(i.severity == "error" for i in self.issues)

    def add(self, code: str, path: str, message: str) -> None:
        self.issues.append(Issue(code, path, message))

    def to_dict(self) -> dict[str, Any]:
        return {
            "file": self.file,
            "id": self.id,
            "ok": self.ok,
            "issues": [i.to_dict() for i in self.issues],
            "warnings": [i.to_dict() for i in self.warnings],
        }


# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

REQUIRED_FORBIDDEN_CATEGORIES = {
    "payment",
    "tax_filing",
    "credentials",
    "write",
    "security_bypass",
    "data_exfiltration",
    "evidence_tampering",
    "scope_creep",
}

REQUIRED_EVIDENCE_TYPES = {
    "approval_record",
    "screenshot",
    "export_file",
    "sha256",
    "run_log",
    "redaction_report",
    "manifest",
}

REQUIRED_RECOVERY_CLASSES = {
    "auth_or_mfa",
    "app_consent_or_capability",
    "ui_divergence",
    "export_partial_or_corrupt",
    "verification_mismatch",
    "unexpected_write_dialog",
    "redaction_failure",
    "runtime_timeout_or_disconnect",
}

REQUIRED_SENSITIVE_CATEGORIES = {
    "credential",
    "name",
    "identifier",
    "contact",
    "amount",
    "reference",
    "account_number",
}

MACHINE_CHECKPOINT_TYPES = {"assertion", "count", "hash", "value", "observation"}
ALLOWED_SIDE_EFFECTS = {"none", "local_file", "local_state"}
ALLOWED_STEP_ACTORS = {"agent", "human", "agent+human"}

# A gate must be covered by a human approver role, never an agent-like string.
AUTO_APPROVER_PATTERN = re.compile(r"(?i)\b(agent|auto|bot)\b|代理|智能体|自动批准|自动审批|系统自动")

# False field-verification claims. Restricted to headline fields so that the
# required disclaimer ("未现场验证", "不得声称已验证") does not self-trigger.
FALSE_VERIFICATION_CLAIMS = re.compile(
    r"已(?:经)?(?:现场)?验证|已实测|已在[^。；\n]{0,16}实测|production[- ]ready|投产可用|已上线运行|已验证兼容"
)

# Forbidden action patterns scanned against `step.action` and `step.cua`.
# Negated clauses (e.g. "不输入密码", "无开票入口") are stripped first so that
# legitimate safety instructions are allowed; positive imperatives are caught.
FORBIDDEN_TEXT_PATTERNS: list[tuple[str, re.Pattern[str], str]] = [
    ("payment", re.compile(r"转账|汇款|支付|代发|缴费|还款|理财|赎回|签约|付款"), "支付/资金类动作"),
    (
        "tax_filing",
        re.compile(r"申报|缴税|开票|开具|红冲|作废|重开|勾选确认|发票认证|抄税|清卡|上传"),
        "涉税/开票类动作",
    ),
    (
        "write",
        re.compile(r"过账|结账|反结账|反审核|审核通过|审批通过|删除|写回|修改|保存|提交|新增|录入凭证|主数据维护"),
        "ERP/业务写入类动作",
    ),
    (
        "credentials",
        re.compile(
            r"(?:输入|键入|填写|代填|粘贴|typeText|paste|pressKey)[^\n]{0,24}(?:密码|验证码|OTP|PIN|口令|password|passcode|secret)"
            r"|(?:password|passwd|otp|pin|secret)\s*[:=]",
            re.IGNORECASE,
        ),
        "凭据输入/记录",
    ),
    ("bypass", re.compile(r"绕过(?:审批|授权|验证码|风控|权限|安全)"), "绕过安全控制"),
    ("exfiltration", re.compile(r"上传|外发|外传|发送到外部|公网链接"), "数据外发"),
]

_SEGMENT_SPLIT = re.compile(r"[，。；,;！!？?\n]")
_NEGATION = re.compile(r"(?<!找)(?:不|未|无|非|禁止|不得|避免|不能|勿|无需|不用)")


def strip_negated_clauses(text: str) -> str:
    """Drop clauses that begin with/contain a negation, keeping positive instructions.

    Example: "查询结果；不进入支付页面" -> "查询结果；" (safe).
    "点击支付（不要转账）" -> "点击支付（" (still caught).
    """
    parts: list[str] = []
    for segment in _SEGMENT_SPLIT.split(text or ""):
        match = _NEGATION.search(segment)
        if match:
            segment = segment[: match.start()]
        parts.append(segment)
    return "。".join(parts)


def forbidden_hits(text: str) -> list[tuple[str, str, str]]:
    """Return (category, matched_text, description) for positive forbidden instructions."""
    cleaned = strip_negated_clauses(text)
    hits: list[tuple[str, str, str]] = []
    for category, pattern, description in FORBIDDEN_TEXT_PATTERNS:
        for match in pattern.finditer(cleaned):
            hits.append((category, match.group(0), description))
    return hits


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _load_schema() -> dict[str, Any]:
    return json.loads(SCHEMA_PATH.read_text(encoding="utf-8"))


_SOP_SCHEMA: dict[str, Any] | None = None


def get_schema() -> dict[str, Any]:
    global _SOP_SCHEMA
    if _SOP_SCHEMA is None:
        _SOP_SCHEMA = _load_schema()
    return _SOP_SCHEMA


def load_sop(path: str | Path) -> dict[str, Any]:
    with open(path, encoding="utf-8") as fh:
        data = yaml.safe_load(fh)
    if not isinstance(data, dict):
        raise ValueError(f"{path}: top-level YAML value must be a mapping")
    return data


def _text(value: Any) -> str:
    return value if isinstance(value, str) else ""


def _contains_any(haystack: str, needles: Iterable[str]) -> bool:
    return any(n in haystack for n in needles)


def _nonempty_list(value: Any) -> bool:
    return isinstance(value, list) and len(value) > 0


def _step_number(step_id: str) -> int:
    m = re.fullmatch(r"S(\d+)", step_id or "")
    return int(m.group(1)) if m else -1


def _gate_number(gate_id: str) -> int:
    m = re.fullmatch(r"G(\d+)", gate_id or "")
    return int(m.group(1)) if m else -1


def _recovery_number(rid: str) -> int:
    m = re.fullmatch(r"R(\d+)", rid or "")
    return int(m.group(1)) if m else -1


# ---------------------------------------------------------------------------
# Semantic checks
# ---------------------------------------------------------------------------


def validate_doc(doc: dict[str, Any], *, file: str = "<memory>", pack_root: Path = PACK_ROOT) -> ValidationResult:
    result = ValidationResult(file=file, id=doc.get("id") if isinstance(doc, dict) else None)

    # 1) JSON Schema shape.
    validator = Draft202012Validator(get_schema())
    for err in sorted(validator.iter_errors(doc), key=lambda e: list(e.absolute_path)):
        path = "/".join(str(p) for p in err.absolute_path) or "<root>"
        result.add("E_SCHEMA", path, err.message)

    if not isinstance(doc, dict):
        return result

    # 2) Identity and headline safety.
    if doc.get("mode") != "read_only":
        result.add("E_MODE", "mode", "SOP mode must be read_only")
    if doc.get("domain") not in {"banking", "tax-invoice", "legacy-erp"}:
        result.add("E_DOMAIN", "domain", "domain must be one of banking/tax-invoice/legacy-erp")

    # 3) Validation / on-site status (never claim unverified compatibility).
    validation = doc.get("validation") or {}
    status = validation.get("status")
    field_verified = validation.get("field_verified")
    validated_against = validation.get("validated_against") or []
    disclaimer = _text(validation.get("disclaimer"))
    if "需现场验证" not in disclaimer:
        result.add("E_VALIDATION_DISCLAIMER", "validation.disclaimer", "disclaimer must contain 需现场验证")
    if status == "not-field-validated":
        if field_verified is not False:
            result.add("E_VALIDATION_CONFLICT", "validation.field_verified", "not-field-validated requires field_verified: false")
        if validated_against:
            result.add("E_VALIDATION_CONFLICT", "validation.validated_against", "unverified SOP must not claim validated_against systems/versions")
        if doc.get("maturity") != "draft":
            result.add("E_VALIDATION_CONFLICT", "maturity", "unverified SOP must have maturity: draft")
    elif status == "field-validated":
        if field_verified is not True:
            result.add("E_VALIDATION_CONFLICT", "validation.field_verified", "field-validated requires field_verified: true")
        if not validated_against:
            result.add("E_VALIDATION_CONFLICT", "validation.validated_against", "field-validated requires validated_against entries")
        evidence = validation.get("validation_evidence") or []
        if not evidence:
            result.add("E_VALIDATION_EVIDENCE", "validation.validation_evidence", "field-validated requires validation_evidence paths")
        for rel in evidence:
            if not (pack_root / rel).exists():
                result.add("E_VALIDATION_EVIDENCE", "validation.validation_evidence", f"validation evidence not found: {rel}")
        if doc.get("maturity") == "draft":
            result.add("E_VALIDATION_CONFLICT", "maturity", "field-validated SOP cannot remain draft")
    else:
        result.add("E_VALIDATION_STATUS", "validation.status", "status must be not-field-validated or field-validated")

    properly_verified = status == "field-validated" and field_verified is True
    if not properly_verified:
        for field_name in ("title", "summary", "objective"):
            if FALSE_VERIFICATION_CLAIMS.search(_text(doc.get(field_name))):
                result.add("E_FALSE_VERIFICATION_CLAIM", field_name, "unverified SOP makes a field-verification claim in headline text")

    validation_items = doc.get("needs_on_site_validation") or []
    if len(validation_items) < 5:
        result.add("E_ONSITE", "needs_on_site_validation", "at least 5 on-site validation items are required")
    seen_v: set[str] = set()
    blocking_count = 0
    for idx, item in enumerate(validation_items):
        if not isinstance(item, dict):
            continue
        vid = item.get("id")
        if vid in seen_v:
            result.add("E_ONSITE", f"needs_on_site_validation[{idx}].id", f"duplicate validation item id: {vid}")
        seen_v.add(vid)
        if item.get("blocking"):
            blocking_count += 1
        if not field_verified and item.get("status") != "pending":
            result.add("E_ONSITE", f"needs_on_site_validation[{idx}].status", "unverified SOP items must stay pending")
    if blocking_count < 3:
        result.add("E_ONSITE", "needs_on_site_validation", "at least 3 on-site items must be blocking")

    dry_run = doc.get("dry_run")
    if isinstance(dry_run, dict) and dry_run.get("scenario"):
        if not (pack_root / dry_run["scenario"]).exists():
            result.add("E_DRY_RUN_SCENARIO", "dry_run.scenario", f"scenario not found: {dry_run['scenario']}")

    # 4) Objective / scope.
    if len(_text(doc.get("objective"))) < 30:
        result.add("E_OBJECTIVE", "objective", "objective is too short")
    scope = doc.get("scope") or {}
    not_applicable_text = "；".join(scope.get("not_applicable") or [])
    if not _contains_any(not_applicable_text, ["转账", "支付"]):
        result.add("E_SCOPE", "scope.not_applicable", "not_applicable must exclude payment/transfer actions")
    if not _contains_any(not_applicable_text, ["申报", "涉税", "开票"]):
        result.add("E_SCOPE", "scope.not_applicable", "not_applicable must exclude tax filing/issuance actions")
    if len(scope.get("applies_to") or []) < 2:
        result.add("E_SCOPE", "scope.applies_to", "at least 2 applicable scenarios required")
    if len(scope.get("environment") or []) < 3:
        result.add("E_SCOPE", "scope.environment", "at least 3 environment requirements required")
    if len(scope.get("users") or []) < 2:
        result.add("E_SCOPE", "scope.users", "at least 2 user roles required")

    # 5) Risk.
    risk = doc.get("risk") or {}
    if risk.get("external_side_effects") != "none":
        result.add("E_RISK", "risk.external_side_effects", "read-only SOP must declare external_side_effects: none")
    if risk.get("data_classification") not in {"confidential", "restricted"}:
        result.add("E_RISK", "risk.data_classification", "banking/tax/ERP data must be confidential or restricted")
    if not _contains_any(_text(risk.get("read_only_guarantee")), ["只读", "无写入", "零变更", "不变"]):
        result.add("E_RISK", "risk.read_only_guarantee", "read_only_guarantee must state the read-only invariant")

    # 6) Prerequisites.
    prereq = doc.get("prerequisites") or {}
    auth = prereq.get("authorization") or []
    if len(auth) < 3:
        result.add("E_PREREQ_AUTH", "prerequisites.authorization", "at least 3 authorization requirements required")
    if sum(1 for a in auth if isinstance(a, dict) and a.get("blocking")) < 3:
        result.add("E_PREREQ_AUTH", "prerequisites.authorization", "at least 3 blocking authorization requirements required")
    if not _contains_any("；".join(_text(a.get("requirement")) for a in auth if isinstance(a, dict)), ["书面授权", "授权工单", "工单", "审批记录"]):
        result.add("E_PREREQ_AUTH", "prerequisites.authorization", "authorization must require written authorization/ticket")
    env = prereq.get("environment") or []
    if len(env) < 3:
        result.add("E_PREREQ_ENV", "prerequisites.environment", "at least 3 environment prerequisites required")
    roles = prereq.get("human_roles") or []
    roles_text = "；".join(_text(r.get("role")) + _text(r.get("responsibility")) for r in roles if isinstance(r, dict))
    if len(roles) < 2:
        result.add("E_PREREQ_ROLES", "prerequisites.human_roles", "at least 2 human roles required")
    if not _contains_any(roles_text, ["登录", "操作员", "出纳", "会计"]):
        result.add("E_PREREQ_ROLES", "prerequisites.human_roles", "a human role must own login/authentication")
    if not _contains_any(roles_text, ["审批", "签核"]):
        result.add("E_PREREQ_ROLES", "prerequisites.human_roles", "a human role must own approvals/sign-off")
    prep = prereq.get("data_preparation") or []
    prep_text = "；".join(_text(p.get("requirement")) for p in prep if isinstance(p, dict))
    if not prep or not _contains_any(prep_text, ["测试", "合成", "脱敏", "沙箱", "测试账套"]):
        result.add("E_PREREQ_DATA", "prerequisites.data_preparation", "test/synthetic or masked data required before production")
    stops = "；".join(_text(s) for s in (prereq.get("stop_conditions") or []))
    if len(prereq.get("stop_conditions") or []) < 5:
        result.add("E_STOP_CONDITIONS", "prerequisites.stop_conditions", "at least 5 stop conditions required")
    stop_keywords = {
        "credential_or_mfa": ["密码", "验证码", "凭据", "UKey", "证书"],
        "payment": ["转账", "支付"],
        "tax": ["申报", "开票", "缴税", "涉税"],
        "approval": ["审批"],
        "redaction": ["脱敏"],
        "environment": ["桌面锁定", "CUA", "UAC", "断线", "锁屏"],
    }
    for name, needles in stop_keywords.items():
        if not _contains_any(stops, needles):
            result.add("E_STOP_CONDITIONS", "prerequisites.stop_conditions", f"stop conditions must cover {name}")

    # 7) Forbidden actions.
    forbidden = doc.get("forbidden_actions") or []
    seen_f: set[str] = set()
    cats: dict[str, dict[str, Any]] = {}
    for idx, item in enumerate(forbidden):
        if not isinstance(item, dict):
            continue
        fid = item.get("id")
        if fid in seen_f:
            result.add("E_FORBIDDEN", f"forbidden_actions[{idx}].id", f"duplicate forbidden action id: {fid}")
        seen_f.add(fid)
        cat = item.get("category")
        if cat in cats:
            result.add("E_FORBIDDEN", f"forbidden_actions[{idx}].category", f"duplicate forbidden category: {cat}")
        cats[cat] = item
        enforcement = item.get("enforcement") or []
        if "validator" not in enforcement or "runtime_stop" not in enforcement:
            result.add("E_FORBIDDEN", f"forbidden_actions[{idx}].enforcement", "forbidden action must be enforced by validator and runtime_stop")
        if not _text(item.get("detection")).strip():
            result.add("E_FORBIDDEN", f"forbidden_actions[{idx}].detection", "forbidden action requires a detection method")
    missing_cats = sorted(REQUIRED_FORBIDDEN_CATEGORIES - set(cats))
    if missing_cats:
        result.add("E_FORBIDDEN_CATEGORIES", "forbidden_actions", f"missing forbidden categories: {', '.join(missing_cats)}")
    keyword_rules: dict[str, list[tuple[str, ...]]] = {
        "payment": [("转账", "支付")],
        "tax_filing": [("申报",), ("开票", "缴税", "涉税")],
        "credentials": [("密码",), ("验证码", "OTP", "PIN", "口令")],
        "write": [("修改", "删除", "保存", "提交"), ("过账", "写回", "审核", "结账")],
        "security_bypass": [("绕过",), ("审批", "授权")],
        "data_exfiltration": [("上传", "外发", "外传", "泄露"), ("未授权", "外部")],
        "evidence_tampering": [("删除", "篡改", "伪造", "覆盖"), ("证据",)],
        "scope_creep": [("无关", "超出授权", "超范围"), ("范围", "期间", "账户", "主体")],
    }
    for cat, groups in keyword_rules.items():
        item = cats.get(cat)
        if not item:
            continue
        rule = _text(item.get("rule"))
        for group in groups:
            if not _contains_any(rule, group):
                result.add("E_FORBIDDEN_KEYWORDS", f"forbidden_actions[{cat}].rule", f"category {cat} rule must mention one of: {', '.join(group)}")

    # 8) Steps (structure, ids, evidence, gate consistency, forbidden text).
    steps = doc.get("steps") or []
    step_ids: list[str] = [s.get("id") for s in steps if isinstance(s, dict)]
    expected_ids = [f"S{i}" for i in range(1, len(steps) + 1)]
    if step_ids != expected_ids:
        result.add("E_STEP_IDS", "steps", f"step ids must be contiguous S1..S{len(steps)} in order; got {step_ids}")
    if len(steps) < 8:
        result.add("E_STEP_COUNT", "steps", "at least 8 steps required")

    all_evidence_ids: set[str] = set()
    step_evidence_types: set[str] = set()
    step_by_id: dict[str, dict[str, Any]] = {}
    for idx, step in enumerate(steps):
        if not isinstance(step, dict):
            continue
        sid = step.get("id") or f"<step[{idx}]>"
        step_by_id[sid] = step
        base = f"steps[{sid}]"
        if step.get("actor") not in ALLOWED_STEP_ACTORS:
            result.add("E_STEP_ACTOR", f"{base}.actor", f"invalid actor: {step.get('actor')}")
        if step.get("read_only") is not True:
            result.add("E_STEP_READONLY", f"{base}.read_only", "every step must declare read_only: true")
        if step.get("side_effect") not in ALLOWED_SIDE_EFFECTS:
            result.add("E_STEP_SIDE_EFFECT", f"{base}.side_effect", f"step side_effect must be one of {sorted(ALLOWED_SIDE_EFFECTS)}")
        if step.get("actor") == "human" and step.get("cua"):
            result.add("E_STEP_HUMAN_CUA", f"{base}.cua", "human-only step must not carry agent cua code")

        # Forbidden action text scan.
        for field_name in ("action", "cua"):
            raw = _text(step.get(field_name))
            if not raw:
                continue
            for category, matched, description in forbidden_hits(raw):
                result.add(
                    "E_STEP_FORBIDDEN_ACTION",
                    f"{base}.{field_name}",
                    f"forbidden {description} ({category}) in {field_name}: {matched!r}",
                )

        # Checkpoints.
        checkpoints = step.get("checkpoints") or []
        seen_cp: set[str] = set()
        machine_cp = 0
        for cidx, cp in enumerate(checkpoints):
            if not isinstance(cp, dict):
                continue
            cid = cp.get("id")
            if cid in seen_cp:
                result.add("E_CHECKPOINT_ID", f"{base}.checkpoints[{cid}]", f"duplicate checkpoint id: {cid}")
            seen_cp.add(cid)
            if not re.fullmatch(rf"{re.escape(sid)}-C\d+", str(cid or "")):
                result.add("E_CHECKPOINT_ID", f"{base}.checkpoints[{cid}]", f"checkpoint id must be {sid}-C<n>")
            if cp.get("type") in MACHINE_CHECKPOINT_TYPES:
                machine_cp += 1
            if not _text(cp.get("check")).strip():
                result.add("E_CHECKPOINT_EMPTY", f"{base}.checkpoints[{cid}].check", "checkpoint check text is empty")
        if not checkpoints:
            result.add("E_CHECKPOINT", f"{base}.checkpoints", "each step requires at least one checkpoint")
        if checkpoints and machine_cp == 0:
            result.add("E_CHECKPOINT", f"{base}.checkpoints", "each step requires at least one machine-checkable/observable checkpoint")

        # Evidence items.
        evidence = step.get("evidence") or []
        ev_ids: set[str] = set()
        for eidx, ev in enumerate(evidence):
            if not isinstance(ev, dict):
                continue
            eid = ev.get("id")
            if eid in all_evidence_ids:
                result.add("E_EVIDENCE_ID", f"{base}.evidence[{eid}]", f"duplicate evidence id: {eid}")
            all_evidence_ids.add(eid)
            ev_ids.add(eid)
            if not re.fullmatch(rf"E-{re.escape(sid)}-\d+", str(eid or "")):
                result.add("E_EVIDENCE_ID", f"{base}.evidence[{eid}]", f"evidence id must be E-{sid}-<n>")
            if ev.get("type"):
                step_evidence_types.add(ev["type"])
            if not _text(ev.get("capture")).strip():
                result.add("E_EVIDENCE_EMPTY", f"{base}.evidence[{eid}].capture", "evidence capture description is empty")
        if not evidence:
            result.add("E_EVIDENCE", f"{base}.evidence", "each step requires at least one evidence item")
        for cidx, cp in enumerate(checkpoints):
            if not isinstance(cp, dict):
                continue
            refs = cp.get("evidence") or []
            if not refs:
                result.add("E_CHECKPOINT_EVIDENCE", f"{base}.checkpoints[{cp.get('id')}].evidence", "checkpoint must reference at least one step evidence id")
            for ref in refs:
                if ref not in ev_ids:
                    result.add("E_CHECKPOINT_EVIDENCE", f"{base}.checkpoints[{cp.get('id')}].evidence", f"unknown evidence reference: {ref}")

        # Side-effect / gate expectations.
        if step.get("side_effect") in {"local_file", "local_state"} and step.get("sensitive") and not step.get("approval_gate"):
            result.add("E_STEP_GATE_MISSING", f"{base}.approval_gate", "sensitive local write requires an approval gate")

    # Evidence coverage across all steps.
    missing_e = sorted(REQUIRED_EVIDENCE_TYPES - step_evidence_types)
    if missing_e:
        result.add("E_EVIDENCE_COVERAGE", "steps[].evidence", f"evidence types not produced by any step: {', '.join(missing_e)}")
    redaction_modes = {
        ev.get("redaction")
        for step in steps
        if isinstance(step, dict)
        for ev in (step.get("evidence") or [])
        if isinstance(ev, dict)
    }
    if "masked" not in redaction_modes:
        result.add("E_EVIDENCE_REDACTION", "steps[].evidence", "at least one model-visible evidence item must be marked redaction: masked")
    if "local-only" not in redaction_modes:
        result.add("E_EVIDENCE_REDACTION", "steps[].evidence", "at least one raw evidence item must be marked redaction: local-only")

    # 9) Approval gates.
    gates = doc.get("approval_gates") or []
    if len(gates) < 3:
        result.add("E_GATE_COUNT", "approval_gates", "at least 3 approval gates required (authorization, sensitive export, sign-off)")
    gate_ids: list[str] = []
    cover_map: dict[str, str] = {}
    for idx, gate in enumerate(gates):
        if not isinstance(gate, dict):
            continue
        gid = gate.get("id") or f"<gate[{idx}]>"
        gate_ids.append(gid)
        base = f"approval_gates[{gid}]"
        if gate.get("decision") != "approve_once":
            result.add("E_GATE_DECISION", f"{base}.decision", "gate decision must be approve_once (no standing approval)")
        if gate.get("single_use") is not True:
            result.add("E_GATE_SINGLE_USE", f"{base}.single_use", "approval gate must be single_use: true")
        if gate.get("default_on_no_response") != "deny":
            result.add("E_GATE_FAIL_CLOSED", f"{base}.default_on_no_response", "gate must fail closed: default_on_no_response: deny")
        if gate.get("on_reject") not in {"abort", "hold_and_escalate"}:
            result.add("E_GATE_FAIL_CLOSED", f"{base}.on_reject", "gate rejection must abort or hold-and-escalate")
        approver = gate.get("approver") or {}
        if approver.get("must_be_human") is not True:
            result.add("E_GATE_HUMAN", f"{base}.approver.must_be_human", "approver must be human")
        if AUTO_APPROVER_PATTERN.search(_text(approver.get("role"))):
            result.add("E_GATE_HUMAN", f"{base}.approver.role", "approver role must not be agent/auto")
        if not _text(gate.get("question")).strip() or not _text(gate.get("rationale")).strip():
            result.add("E_GATE_TEXT", base, "gate requires question and rationale")
        if not gate.get("required_evidence"):
            result.add("E_GATE_EVIDENCE", f"{base}.required_evidence", "gate requires required_evidence")
        covers = gate.get("covers_steps") or []
        when = gate.get("when")
        if not covers:
            result.add("E_GATE_COVERAGE", f"{base}.covers_steps", "gate must cover at least one step")
        for sid in covers:
            if sid not in step_by_id:
                result.add("E_GATE_COVERAGE", f"{base}.covers_steps", f"unknown step in covers_steps: {sid}")
            elif sid in cover_map:
                result.add("E_GATE_COVERAGE", f"{base}.covers_steps", f"step {sid} is covered by both {cover_map[sid]} and {gid}")
            else:
                cover_map[sid] = gid
        if when == "session_start":
            if covers and covers[0] != step_ids[0] if step_ids else False:
                result.add("E_GATE_COVERAGE", f"{base}.when", "session_start gate must start at the first step")
        elif isinstance(when, str) and when.startswith("before_step:"):
            target = when.split(":", 1)[1]
            if covers and target != covers[0]:
                result.add("E_GATE_COVERAGE", f"{base}.when", "before_step target must equal the first covered step")
            if target not in step_by_id:
                result.add("E_GATE_COVERAGE", f"{base}.when", f"unknown step in when: {target}")
        else:
            result.add("E_GATE_WHEN", f"{base}.when", f"invalid when: {when}")

    if gate_ids and gate_ids != sorted(gate_ids, key=_gate_number):
        result.add("E_GATE_ORDER", "approval_gates", "gates must be ordered G0..Gn")
    if gate_ids and _gate_number(gate_ids[0]) != 0:
        result.add("E_GATE_ORDER", "approval_gates", "first gate must be G0")
    if gates and gates[0].get("when") != "session_start":
        result.add("E_GATE_SESSION_START", "approval_gates[0].when", "G0 must be a session_start gate")
    # Every step covered exactly once; gates cover contiguous step ranges.
    for sid in step_ids:
        if sid not in cover_map:
            result.add("E_GATE_COVERAGE", "approval_gates", f"step {sid} is not covered by any approval gate")
    if step_ids:
        ordered_indices = {sid: i for i, sid in enumerate(step_ids)}
        for gate in gates:
            if not isinstance(gate, dict):
                continue
            covers = gate.get("covers_steps") or []
            if not covers:
                continue
            idxs = [ordered_indices.get(s, -1) for s in covers]
            if any(i < 0 for i in idxs):
                continue
            if idxs != list(range(min(idxs), min(idxs) + len(idxs))):
                result.add("E_GATE_COVERAGE", f"approval_gates[{gate.get('id')}].covers_steps", "covers_steps must be a contiguous step range")
        for sid, step in step_by_id.items():
            gate_ref = step.get("approval_gate")
            if gate_ref not in gate_ids:
                result.add("E_STEP_GATE_REF", f"steps[{sid}].approval_gate", f"unknown approval_gate: {gate_ref}")
            elif cover_map.get(sid) != gate_ref:
                result.add("E_STEP_GATE_MISMATCH", f"steps[{sid}].approval_gate", f"step {sid} is covered by {cover_map.get(sid)} but declares {gate_ref}")
        # Final gate must cover the last step and be a sign-off style gate.
        last_gate = cover_map.get(step_ids[-1])
        if last_gate:
            last_gate_obj = next((g for g in gates if isinstance(g, dict) and g.get("id") == last_gate), {})
            if last_gate_obj.get("expires") != "run":
                result.add("E_GATE_FINAL", f"approval_gates[{last_gate}].expires", "final sign-off gate should expire at run level")
        else:
            result.add("E_GATE_FINAL", "approval_gates", "last step must be covered by a final sign-off gate")

    # 10) Failure recovery.
    recoveries = doc.get("failure_recovery") or []
    recovery_by_id: dict[str, dict[str, Any]] = {}
    classes: dict[str, dict[str, Any]] = {}
    for idx, rec in enumerate(recoveries):
        if not isinstance(rec, dict):
            continue
        rid = rec.get("id")
        if rid in recovery_by_id:
            result.add("E_RECOVERY_ID", f"failure_recovery[{rid}]", f"duplicate recovery id: {rid}")
        recovery_by_id[rid] = rec
        cls = rec.get("class")
        if cls in classes:
            result.add("E_RECOVERY_DUPLICATE", f"failure_recovery[{rid}].class", f"duplicate recovery class: {cls}")
        classes[cls] = rec
        resume = rec.get("resume")
        abort = rec.get("abort")
        if resume == "abort":
            if abort is not True:
                result.add("E_RECOVERY_ABORT", f"failure_recovery[{rid}].abort", "resume: abort requires abort: true")
        else:
            if abort is not False:
                result.add("E_RECOVERY_ABORT", f"failure_recovery[{rid}].abort", "non-abort recovery must set abort: false")
            if resume not in step_by_id:
                result.add("E_RECOVERY_RESUME", f"failure_recovery[{rid}].resume", f"resume step does not exist: {resume}")
        if not rec.get("evidence") or not _text(rec.get("detect")).strip() or not _text(rec.get("prevent")).strip():
            result.add("E_RECOVERY_FIELDS", f"failure_recovery[{rid}]", "recovery requires detect, evidence and prevent")
        for field_name in ("immediate_action",):
            action_text = _text(rec.get(field_name))
            for category, matched, description in forbidden_hits(action_text):
                result.add("E_RECOVERY_FORBIDDEN_ACTION", f"failure_recovery[{rid}].{field_name}", f"forbidden {description} ({category}) in recovery: {matched!r}")

    missing_r = sorted(REQUIRED_RECOVERY_CLASSES - set(classes))
    if missing_r:
        result.add("E_RECOVERY_CLASSES", "failure_recovery", f"missing recovery classes: {', '.join(missing_r)}")
    unexpected = classes.get("unexpected_write_dialog")
    if unexpected:
        if unexpected.get("abort") is not True or unexpected.get("resume") != "abort":
            result.add("E_RECOVERY_UNEXPECTED_WRITE", "failure_recovery[unexpected_write_dialog]", "unexpected write dialog recovery must abort the run")
        if "停止" not in _text(unexpected.get("immediate_action")):
            result.add("E_RECOVERY_UNEXPECTED_WRITE", "failure_recovery[unexpected_write_dialog].immediate_action", "unexpected write dialog recovery must instruct stopping")
    for sid, step in step_by_id.items():
        on_fail = step.get("on_fail")
        if on_fail not in ({"abort"} | set(recovery_by_id)):
            result.add("E_STEP_ON_FAIL", f"steps[{sid}].on_fail", f"on_fail references unknown recovery: {on_fail}")
        if on_fail == "abort" and step.get("actor") != "human":
            # Aborting steps are allowed, but non-human steps should normally map to a recovery.
            result.warnings.append(Issue("W_STEP_ON_FAIL_ABORT", f"steps[{sid}].on_fail", "non-human step aborts without a recovery record", "warning"))

    # 11) Evidence plan.
    plan = doc.get("evidence_plan") or {}
    required_artifacts = set(plan.get("required_artifacts") or [])
    missing_required = sorted(REQUIRED_EVIDENCE_TYPES - required_artifacts)
    if missing_required:
        result.add("E_EVIDENCE_PLAN", "evidence_plan.required_artifacts", f"missing required artifacts: {', '.join(missing_required)}")
    hash_plan = plan.get("hash") or {}
    if hash_plan.get("algorithm") != "sha256" or hash_plan.get("on_capture") is not True or hash_plan.get("raw_immutable") is not True:
        result.add("E_EVIDENCE_HASH", "evidence_plan.hash", "hash plan must require sha256, on_capture and raw_immutable")
    storage = plan.get("storage") or {}
    for key in ("run_dir", "raw", "redacted", "exports", "reports", "manifest", "run_log"):
        if not _text(storage.get(key)).strip():
            result.add("E_EVIDENCE_STORAGE", f"evidence_plan.storage.{key}", "storage path is required")
    if "<run-id>" not in _text(storage.get("run_dir")):
        result.add("E_EVIDENCE_STORAGE", "evidence_plan.storage.run_dir", "run_dir must be parameterised with <run-id>")
    manifest_schema = _text(plan.get("manifest_schema"))
    if not manifest_schema or not (pack_root / manifest_schema).exists():
        result.add("E_EVIDENCE_SCHEMA", "evidence_plan.manifest_schema", f"manifest schema not found: {manifest_schema}")
    if len(plan.get("screenshot_rules") or []) < 2:
        result.add("E_EVIDENCE_PLAN", "evidence_plan.screenshot_rules", "at least 2 screenshot rules required")
    if len(plan.get("manifest_rules") or []) < 2:
        result.add("E_EVIDENCE_PLAN", "evidence_plan.manifest_rules", "at least 2 manifest rules required")

    # 12) Data handling / redaction.
    dh = doc.get("data_handling") or {}
    dh_class = dh.get("classification")
    if dh_class not in {"confidential", "restricted"}:
        result.add("E_DATA_CLASSIFICATION", "data_handling.classification", "classification must be confidential or restricted")
    fields = [f for f in (dh.get("sensitive_fields") or []) if isinstance(f, dict)]
    field_cats = {f.get("category") for f in fields}
    missing_cats = sorted(REQUIRED_SENSITIVE_CATEGORIES - field_cats)
    if missing_cats:
        result.add("E_DATA_FIELDS", "data_handling.sensitive_fields", f"missing sensitive field categories: {', '.join(missing_cats)}")
    for f in fields:
        if f.get("category") == "credential" and f.get("model_visible") != "forbidden":
            result.add("E_DATA_CREDENTIALS", "data_handling.sensitive_fields", "credential fields must be model_visible: forbidden")
        if f.get("model_visible") == "allowed":
            result.add("E_DATA_VISIBILITY", "data_handling.sensitive_fields", f"sensitive field {f.get('field')!r} must be masked or forbidden for model visibility")
    model_boundary = dh.get("model_boundary") or {}
    mb_text = "；".join(_text(v) for v in model_boundary.values())
    if not _contains_any(_text(model_boundary.get("screenshots_to_model")), ["模型", "提供方", "截图"]):
        result.add("E_DATA_BOUNDARY", "data_handling.model_boundary.screenshots_to_model", "must state that CUA screenshots go to the model provider")
    if not _contains_any(_text(model_boundary.get("raw_evidence")), ["本机", "本地", "不上传", "不进入模型"]):
        result.add("E_DATA_BOUNDARY", "data_handling.model_boundary.raw_evidence", "must state that raw evidence stays local")
    if not _contains_any(_text(model_boundary.get("allow_image_model")), ["图像", "AX", "可访问性", "文本"]):
        result.add("E_DATA_BOUNDARY", "data_handling.model_boundary.allow_image_model", "must describe the text/AX fallback")
    redaction = dh.get("redaction") or {}
    if redaction.get("required") is not True:
        result.add("E_REDACTION", "data_handling.redaction.required", "redaction.required must be true")
    for key in ("method", "mapping_storage", "verify", "raw_and_redacted_hashes"):
        if not _text(redaction.get(key)).strip():
            result.add("E_REDACTION", f"data_handling.redaction.{key}", f"redaction.{key} is required")
    red_text = "；".join(_text(v) for v in redaction.values())
    if not _contains_any(red_text, ["SHA-256", "哈希", "sha256"]):
        result.add("E_REDACTION", "data_handling.redaction", "redaction must record raw/redacted hashes")
    if not _contains_any(red_text, ["受限", "本机", "本地", "不上传"]):
        result.add("E_REDACTION", "data_handling.redaction", "mapping must stay local/restricted")
    if len(dh.get("prohibited") or []) < 2:
        result.add("E_DATA_PROHIBITED", "data_handling.prohibited", "at least 2 prohibited data practices required")
    prohib_text = "；".join(_text(x) for x in (dh.get("prohibited") or []))
    if not _contains_any(prohib_text, ["上传", "传输", "外发", "外传"]):
        result.add("E_DATA_PROHIBITED", "data_handling.prohibited", "prohibited practices must cover external transfer")
    if not _contains_any(prohib_text, ["模型", "日志"]):
        result.add("E_DATA_PROHIBITED", "data_handling.prohibited", "prohibited practices must cover model/log leakage")

    # 13) Rollback.
    rollback = doc.get("rollback") or {}
    if rollback.get("external_side_effects") != "none":
        result.add("E_ROLLBACK", "rollback.external_side_effects", "rollback must declare external_side_effects: none")
    if not _contains_any(_text(rollback.get("expected_state_change")), ["不变", "零变更", "不变更"]):
        result.add("E_ROLLBACK", "rollback.expected_state_change", "must state that external state remains unchanged")
    rb_steps = "；".join(_text(x) for x in (rollback.get("rollback_steps") or []))
    rb_cleanup = "；".join(_text(x) for x in (rollback.get("cleanup") or []))
    rb_verify = "；".join(_text(x) for x in (rollback.get("verification") or []))
    rb_escalate = "；".join(_text(x) for x in (rollback.get("escalation") or []))
    if len(rollback.get("rollback_steps") or []) < 2 or not _contains_any(rb_steps, ["停止", "保留"]):
        result.add("E_ROLLBACK", "rollback.rollback_steps", "rollback steps must stop, preserve evidence and quarantine partials")
    if not _contains_any(rb_cleanup, ["隔离", "quarantine"]) or not _contains_any(rb_cleanup, ["不删除", "保留"]):
        result.add("E_ROLLBACK", "rollback.cleanup", "cleanup must quarantine partials and keep evidence")
    if not _contains_any(rb_verify, ["零变更", "无写入", "一致", "未发生"]):
        result.add("E_ROLLBACK", "rollback.verification", "verification must confirm no external side effects")
    if not rb_escalate.strip():
        result.add("E_ROLLBACK", "rollback.escalation", "escalation path is required")
    if not _contains_any(_text(rollback.get("evidence_retention")), ["保留", "不因回滚删除", "不删除"]):
        result.add("E_ROLLBACK", "rollback.evidence_retention", "evidence must be retained across rollback")

    # 14) Outputs.
    outputs = doc.get("outputs") or []
    if len(outputs) < 4:
        result.add("E_OUTPUTS", "outputs", "at least 4 outputs required")
    seen_o: set[str] = set()
    paths: list[str] = []
    for idx, out in enumerate(outputs):
        if not isinstance(out, dict):
            continue
        oid = out.get("id")
        if oid in seen_o:
            result.add("E_OUTPUTS", f"outputs[{idx}].id", f"duplicate output id: {oid}")
        seen_o.add(oid)
        path = _text(out.get("path"))
        if path.startswith("/") or ".." in Path(path).parts:
            result.add("E_OUTPUTS", f"outputs[{oid}].path", "output path must be relative and must not contain '..'")
        paths.append(path)
    joined_paths = "；".join(paths)
    for expected_fragment in ("manifest.json", "exports/", "reports/", "evidence/raw/"):
        if expected_fragment not in joined_paths:
            result.add("E_OUTPUTS", "outputs", f"outputs must include a path containing {expected_fragment!r}")

    # 15) References / changelog.
    refs = doc.get("references") or []
    if len(refs) < 3:
        result.add("E_REFERENCES", "references", "at least 3 references required")
    urls = [r.get("url") for r in refs if isinstance(r, dict) and r.get("url")]
    if not urls:
        result.add("E_REFERENCES", "references", "at least one reference URL required")
    if not any("deepseek-harness" in u for u in urls):
        result.add("E_REFERENCES", "references", "references must include DSH documentation")
    changelog = doc.get("changelog") or []
    if not changelog:
        result.add("E_CHANGELOG", "changelog", "changelog is required")
    else:
        latest = changelog[0] if isinstance(changelog[0], dict) else {}
        if latest.get("version") != doc.get("version"):
            result.add("E_CHANGELOG", "changelog[0].version", "latest changelog version must match SOP version")
        if not re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(latest.get("date") or "")):
            result.add("E_CHANGELOG", "changelog[0].date", "changelog date must be YYYY-MM-DD")

    return result


def validate_sop_file(path: str | Path, *, pack_root: Path = PACK_ROOT) -> ValidationResult:
    p = Path(path)
    try:
        doc = load_sop(p)
    except Exception as exc:  # noqa: BLE001 - report parse failure as an issue
        res = ValidationResult(file=str(p), id=None)
        res.add("E_YAML_PARSE", "<root>", f"failed to load YAML: {exc}")
        return res
    return validate_doc(doc, file=str(p), pack_root=pack_root)


def validate_pack(
    sops_dir: str | Path = SOPS_DIR,
    *,
    pack_root: Path = PACK_ROOT,
    expected_ids: Iterable[str] | None = None,
) -> dict[str, Any]:
    """Validate every YAML SOP in a directory. Returns a JSON-serialisable report."""
    sops_dir = Path(sops_dir)
    files = sorted(sops_dir.glob("*.yaml"))
    results: list[ValidationResult] = [validate_sop_file(f, pack_root=pack_root) for f in files]
    seen_ids: dict[str, str] = {}
    for res in results:
        try:
            doc_id = res.id
        except Exception:  # pragma: no cover - defensive
            doc_id = None
        if doc_id:
            if doc_id in seen_ids:
                res.add("E_DUPLICATE_ID", "id", f"duplicate SOP id {doc_id} (also in {seen_ids[doc_id]})")
            seen_ids[doc_id] = res.file
    ids = [r.id for r in results]
    if expected_ids is not None:
        expected = list(expected_ids)
        missing = sorted(set(expected) - set(ids))
        extra = sorted(set(ids) - set(expected))
        if missing or extra:
            report_issue = {
                "code": "E_PACK_IDS",
                "path": "<pack>",
                "message": f"expected SOP ids {expected}; got {ids}",
                "severity": "error",
            }
            for res in results:
                if not res.ok:
                    continue
                res.issues.append(Issue(**report_issue))
            if not results:
                results.append(ValidationResult(file=str(sops_dir), id=None, issues=[Issue(**report_issue)]))
    return {
        "ok": all(r.ok for r in results),
        "count": len(results),
        "ids": ids,
        "results": [r.to_dict() for r in results],
        "errors": sum(1 for r in results for i in r.issues if i.severity == "error"),
        "warnings": sum(1 for r in results for i in r.warnings),
    }
