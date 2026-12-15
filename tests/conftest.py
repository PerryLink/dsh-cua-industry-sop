"""Shared fixtures and helpers for the CUA SOP test-suite."""
from __future__ import annotations

import copy
import csv
import json
import sys
from pathlib import Path
from typing import Any, Callable

import pytest
import yaml

PACK_ROOT = Path(__file__).resolve().parent.parent
if str(PACK_ROOT) not in sys.path:
    sys.path.insert(0, str(PACK_ROOT))

from validator.sop import (  # noqa: E402
    REQUIRED_EVIDENCE_TYPES,
    REQUIRED_FORBIDDEN_CATEGORIES,
    REQUIRED_RECOVERY_CLASSES,
    REQUIRED_SENSITIVE_CATEGORIES,
    ValidationResult,
    forbidden_hits,
    load_sop,
    strip_negated_clauses,
    validate_doc,
    validate_pack,
    validate_sop_file,
)

EXPECTED_IDS = [
    "bank-statement-export",
    "invoice-reconciliation-export",
    "legacy-erp-report-export",
]
SOP_FILES = [f"{sid}.yaml" for sid in EXPECTED_IDS]


@pytest.fixture(scope="session")
def pack_root() -> Path:
    return PACK_ROOT


@pytest.fixture(scope="session")
def sop_docs() -> dict[str, dict[str, Any]]:
    return {sid: load_sop(PACK_ROOT / "sops" / f"{sid}.yaml") for sid in EXPECTED_IDS}


@pytest.fixture
def bank_doc(sop_docs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return copy.deepcopy(sop_docs["bank-statement-export"])


@pytest.fixture
def invoice_doc(sop_docs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return copy.deepcopy(sop_docs["invoice-reconciliation-export"])


@pytest.fixture
def erp_doc(sop_docs: dict[str, dict[str, Any]]) -> dict[str, Any]:
    return copy.deepcopy(sop_docs["legacy-erp-report-export"])


def mutate(doc: dict[str, Any], fn: Callable[[dict[str, Any]], None]) -> dict[str, Any]:
    out = copy.deepcopy(doc)
    fn(out)
    return out


def error_codes(result: ValidationResult) -> set[str]:
    return {i.code for i in result.issues if i.severity == "error"}


def validate_mutated(doc: dict[str, Any], fn: Callable[[dict[str, Any]], None]) -> tuple[ValidationResult, set[str]]:
    mutated = mutate(doc, fn)
    result = validate_doc(mutated, file="<mutated>")
    return result, error_codes(result)


def raw_values_for(sop_id: str) -> list[str]:
    """Reconstruct the synthetic raw values used by the dry-run fixtures."""
    if sop_id == "bank-statement-export":
        base = PACK_ROOT / "examples/mock-data/bank"
        account = json.loads((base / "account.json").read_text(encoding="utf-8"))
        rows = list(csv.DictReader((base / "statement-2026-11.csv").open(encoding="utf-8")))
        values = [account["account_name"], account["account_no"]]
        for r in rows:
            values += [r["transaction_ref"], r["counterparty_name"], r["counterparty_account"], r["counterparty_tax_id"]]
        return sorted(set(values))
    if sop_id == "invoice-reconciliation-export":
        base = PACK_ROOT / "examples/mock-data/invoice"
        entity = json.loads((base / "entity.json").read_text(encoding="utf-8"))
        invoices = list(csv.DictReader((base / "invoices-2026-11.csv").open(encoding="utf-8")))
        ledger = list(csv.DictReader((base / "ledger-2026-11.csv").open(encoding="utf-8")))
        values = [entity["entity_name"], entity["tax_id"]]
        for r in invoices:
            values += [r["invoice_code"], r["invoice_no"], r["buyer_name"], r["seller_name"], r["buyer_tax_id"], r["seller_tax_id"], r["source_ref"]]
        for r in ledger:
            values += [r["ledger_ref"], r["invoice_code"], r["invoice_no"], r["buyer_name"], r["buyer_tax_id"]]
        return sorted(set(v for v in values if v))
    if sop_id == "legacy-erp-report-export":
        base = PACK_ROOT / "examples/mock-data/erp"
        query = json.loads((base / "query.json").read_text(encoding="utf-8"))
        text = (base / "report-2026-11.csv").read_bytes().decode("gb18030")
        rows = list(csv.DictReader(text.splitlines()))
        values = [query["company_name"], query["tax_id"]]
        for r in rows:
            values += [r["counterparty_code"], r["counterparty_name"], r["voucher_no"]]
        return sorted(set(v for v in values if v))
    raise AssertionError(sop_id)
