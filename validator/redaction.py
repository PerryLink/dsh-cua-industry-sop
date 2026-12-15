"""Local-only redaction, hashing and sensitive-value scanning helpers.

No network access. These helpers are used by the dry-run harness and tests, and
are referenced by the SOP data-handling sections. They are intentionally
deterministic so evidence hashes can be reproduced.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path
from typing import Iterable, Mapping

# Fields whose full values must never appear in model-visible output.
CREDENTIAL_FIELD_HINTS = ("password", "passwd", "secret", "otp", "pin", "验证码", "密码", "口令", "凭据")


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return sha256_bytes(text.encode("utf-8"))


def sha256_file(path: str | Path) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as fh:
        for chunk in iter(lambda: fh.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def _alnum(value: object) -> str:
    return re.sub(r"[^0-9A-Za-z]", "", str(value or ""))


def mask_account(value: object) -> str:
    digits = _alnum(value)
    if not digits:
        return "****"
    if len(digits) <= 4:
        return "*" * len(digits)
    return "****" + digits[-4:]


def mask_name(value: object) -> str:
    text = str(value or "").strip()
    if not text:
        return "***"
    if len(text) == 1:
        return "*"
    if len(text) == 2:
        return text[0] + "*"
    return text[:2] + "***"


def mask_tax_id(value: object) -> str:
    text = _alnum(value).upper()
    if len(text) <= 8:
        return "*" * min(max(len(text), 4), 12)
    return text[:4] + "*" * (len(text) - 8) + text[-4:]


def mask_id_number(value: object) -> str:
    text = _alnum(value).upper()
    if len(text) <= 7:
        return "*" * max(len(text), 4)
    return text[:3] + "*" * (len(text) - 7) + text[-4:]


def mask_phone(value: object) -> str:
    digits = _alnum(value)
    if len(digits) < 7:
        return "***"
    return digits[:3] + "****" + digits[-4:]


def mask_email(value: object) -> str:
    text = str(value or "").strip()
    if "@" not in text:
        return "***"
    local, domain = text.split("@", 1)
    return (local[:1] if local else "") + "***@" + domain


def mask_reference(value: object) -> str:
    """Keep last 4 chars plus a short deterministic fingerprint for matching."""
    text = str(value or "").strip()
    if not text:
        return "****#000000000000"
    tail = re.sub(r"[^0-9A-Za-z]", "", text)[-4:] or "----"
    return f"****{tail}#{sha256_text(text)[:12]}"


def mask_amount(value: object) -> str:
    """Individual amounts are masked in model-visible detail rows.

    Aggregate control totals are reported separately and explicitly (see the
    SOP data_handling section); this function is for row-level values.
    """
    return "***" if str(value or "").strip() != "" else ""


def mask_generic(value: object) -> str:
    return "***" if str(value or "").strip() != "" else ""


def choose_masker(field: str, category: str | None = None) -> str:
    """Return the masking strategy name for a field.

    An explicit category from the scenario/SOP takes precedence over field-name
    heuristics, so the same field name can be masked as a name, reference, etc.
    with an explicit rule.
    """
    f = field.lower()
    c = (category or "").lower()
    if any(h in f for h in CREDENTIAL_FIELD_HINTS) or c == "credential":
        raise ValueError(f"credential field must never be collected or masked: {field}")
    if c == "account_number":
        return "account"
    if c == "contact":
        if any(k in f for k in ("phone", "mobile", "手机", "tel")):
            return "phone"
        if any(k in f for k in ("email", "邮箱", "mail")):
            return "email"
        return "generic"
    if c == "name":
        return "name"
    if c == "amount":
        return "amount"
    if c == "reference":
        return "reference"
    if c == "identifier":
        if "tax" in f or "税号" in f or "信用代码" in f or "uscc" in f or "credit_code" in f:
            return "tax_id"
        if any(k in f for k in ("id_number", "idcard", "证件", "身份证", "identity")):
            return "id_number"
        return "reference"
    # Field-name heuristics when no explicit category is given.
    if any(k in f for k in ("account", "账号", "卡号", "bank_acct")):
        return "account"
    if any(k in f for k in ("account_name", "账户名称", "户名", "counterparty_name", "buyer_name", "seller_name")):
        return "name"
    if "tax" in f or "税号" in f or "信用代码" in f or "uscc" in f or "credit_code" in f:
        return "tax_id"
    if any(k in f for k in ("id_number", "idcard", "证件", "身份证", "identity")):
        return "id_number"
    if any(k in f for k in ("手机", "phone", "mobile")):
        return "phone"
    if any(k in f for k in ("邮箱", "email", "mail")):
        return "email"
    if any(k in f for k in ("invoice", "发票", "单据", "凭证", "流水", "参考", "voucher", "reference", "ref", "doc_no", "bill_no")):
        return "reference"
    if any(k in f for k in ("amount", "金额", "税额", "余额", "balance", "合计", "total", "cost", "成本", "qty", "数量", "price", "单价")):
        return "amount"
    if any(k in f for k in ("name", "名称", "户名", "counterparty", "customer", "supplier", "buyer", "seller", "employee", "staff", "客户", "供应商", "员工")):
        return "name"
    return "generic"

_MASKERS = {
    "account": mask_account,
    "name": mask_name,
    "tax_id": mask_tax_id,
    "id_number": mask_id_number,
    "phone": mask_phone,
    "email": mask_email,
    "reference": mask_reference,
    "amount": mask_amount,
    "generic": mask_generic,
}


def mask_value(field: str, value: object, category: str | None = None) -> tuple[str, str]:
    """Mask one value. Returns (masked_value, strategy)."""
    strategy = choose_masker(field, category)
    return _MASKERS[strategy](value), strategy


def redact_row(row: Mapping[str, object], category_overrides: Mapping[str, str] | None = None) -> tuple[dict[str, str], list[str], dict[str, str]]:
    """Return (redacted_row, masked_fields, field->strategy mapping)."""
    overrides = category_overrides or {}
    out: dict[str, str] = {}
    masked: list[str] = []
    strategies: dict[str, str] = {}
    for key, value in row.items():
        category = overrides.get(key)
        if category == "keep":
            out[key] = "" if value is None else str(value)
            continue
        if value is None or str(value).strip() == "":
            out[key] = ""
            continue
        masked_value, strategy = mask_value(key, value, category)
        out[key] = masked_value
        masked.append(key)
        strategies[key] = strategy
    return out, masked, strategies


def redact_rows(rows: Iterable[Mapping[str, object]], category_overrides: Mapping[str, str] | None = None) -> tuple[list[dict[str, str]], list[str], dict[str, str]]:
    out: list[dict[str, str]] = []
    all_masked: set[str] = set()
    all_strategies: dict[str, str] = {}
    for row in rows:
        red, masked, strategies = redact_row(row, category_overrides)
        out.append(red)
        all_masked.update(masked)
        all_strategies.update(strategies)
    return out, sorted(all_masked), all_strategies


# Generic detectors used only as a second-line scan of model-visible files.
# They intentionally avoid matching hex digests, dates, or short numbers.
_SENSITIVE_PATTERNS: list[tuple[str, re.Pattern[str]]] = [
    ("email", re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")),
    ("phone_cn", re.compile(r"(?<!\d)1[3-9]\d{9}(?!\d)")),
    ("long_account", re.compile(r"(?<!\d)\d(?:[ -]?\d){15,18}(?!\d)")),
    ("uscc", re.compile(r"(?<![0-9A-Z])9[1-3][0-9A-Z]{16}(?![0-9A-Z])")),
]


def scan_sensitive_patterns(text: str) -> list[tuple[str, str]]:
    """Return generic sensitive-pattern hits in text (best-effort second line)."""
    hits: list[tuple[str, str]] = []
    for kind, pattern in _SENSITIVE_PATTERNS:
        for match in pattern.finditer(text):
            hits.append((kind, match.group(0)))
    return hits


def find_raw_values(text: str, raw_values: Iterable[str]) -> list[str]:
    """Return raw sensitive values that appear verbatim in text."""
    return [v for v in raw_values if v and v in text]


def assert_no_sensitive(text: str, raw_values: Iterable[str]) -> list[str]:
    """Return a list of violations (raw values present or generic patterns)."""
    violations = [f"raw_value_present:{v}" for v in find_raw_values(text, raw_values)]
    violations.extend(f"pattern:{kind}:{val}" for kind, val in scan_sensitive_patterns(text))
    return violations


def assert_no_credentials(text: str) -> list[str]:
    """Best-effort check that evidence/log text does not carry credential material."""
    problems: list[str] = []
    if re.search(r"(?i)(password|passwd|pwd|otp|pin)\s*[:=]\s*\S+", text):
        problems.append("credential_assignment")
    if re.search(r"(?:密码|验证码|口令|PIN)\s*[:：=]\s*\S+", text):
        problems.append("credential_assignment_cn")
    return problems
