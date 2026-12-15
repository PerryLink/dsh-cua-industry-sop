"""Unit tests for hashing/redaction helpers and redaction of dry-run outputs."""
from __future__ import annotations

import csv
import json
from pathlib import Path

import pytest

from conftest import EXPECTED_IDS, PACK_ROOT, raw_values_for
from validator.redaction import (
    assert_no_credentials,
    choose_masker,
    find_raw_values,
    mask_account,
    mask_amount,
    mask_email,
    mask_id_number,
    mask_name,
    mask_phone,
    mask_reference,
    mask_tax_id,
    mask_value,
    redact_row,
    redact_rows,
    scan_sensitive_patterns,
    sha256_bytes,
    sha256_file,
    sha256_text,
)


def test_mask_primitives():
    assert mask_account("6222021234567890123") == "****0123"
    assert mask_account("12-34 5678") == "****5678"
    assert mask_account("1234") == "****"
    assert mask_account("") == "****"
    assert mask_name("张三") == "张*"
    assert mask_name("上海示例贸易有限公司") == "上海***"
    assert mask_name("A") == "*"
    assert mask_name("") == "***"
    tax = mask_tax_id("91310000MA1SYN001X")
    assert tax.startswith("9131") and tax.endswith("001X") and "*" in tax and len(tax) == 18
    ident = mask_id_number("110101199001011234")
    assert ident.startswith("110") and ident.endswith("1234") and len(ident) == 18
    assert mask_phone("13800001234") == "138****1234"
    assert mask_email("alice@example.com") == "a***@example.com"
    assert mask_amount("123.45") == "***"
    assert mask_amount("") == ""
    ref = mask_reference("TXN202611010001")
    assert ref.startswith("****0001#") and len(ref) == len("****0001#") + 12
    assert mask_reference("TXN202611010001") == ref  # deterministic


def test_choose_masker_explicit_category_precedence():
    assert choose_masker("counterparty_tax_id") == "tax_id"
    assert choose_masker("buyer_tax_id", "identifier") == "tax_id"
    assert choose_masker("invoice_no", "reference") == "reference"
    assert choose_masker("account_no", "account_number") == "account"
    assert choose_masker("buyer_name", "name") == "name"
    assert choose_masker("cost_center_name", "name") == "name"
    assert choose_masker("quantity", "amount") == "amount"
    assert choose_masker("summary") == "generic"
    with pytest.raises(ValueError):
        choose_masker("password")
    with pytest.raises(ValueError):
        choose_masker("any_field", "credential")
    with pytest.raises(ValueError):
        mask_value("密码", "secret", "credential")


def test_redact_row_and_rows():
    row = {
        "account_no": "6222021234567890123",
        "counterparty_name": "杭州示例科技有限公司",
        "tax_id": "91330100MA1SYN003Z",
        "amount": "11300.00",
        "invoice_date": "2026-11-02",
        "note": "",
    }
    red, masked, strategies = redact_row(
        row,
        {"invoice_date": "keep", "account_no": "account_number", "counterparty_name": "name", "tax_id": "identifier", "amount": "amount"},
    )
    assert red["invoice_date"] == "2026-11-02"
    assert red["account_no"] == "****0123"
    assert red["counterparty_name"] == "杭州***"
    assert red["tax_id"].startswith("9133") and red["tax_id"].endswith("003Z")
    assert red["amount"] == "***"
    assert red["note"] == ""  # empty values stay empty, not placeholder
    assert "invoice_date" not in masked and "note" not in masked
    assert set(masked) == {"account_no", "counterparty_name", "tax_id", "amount"}
    assert strategies["account_no"] == "account"
    rows, all_masked, all_strat = redact_rows([row, {**row, "account_no": "6217001234567890001"}], {"invoice_date": "keep"})
    assert len(rows) == 2
    assert rows[1]["account_no"] == "****0001"
    assert "account_no" in all_masked and "tax_id" in all_strat


def test_hashing(tmp_path):
    assert sha256_bytes(b"abc") == "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad"
    assert sha256_text("abc") == sha256_bytes(b"abc")
    p = tmp_path / "x.bin"
    p.write_bytes(b"abc")
    assert sha256_file(p) == sha256_bytes(b"abc")


def test_sensitive_patterns_and_credentials():
    assert scan_sensitive_patterns("contact alice@example.com") == [("email", "alice@example.com")]
    assert scan_sensitive_patterns("call 13800001234") == [("phone_cn", "13800001234")]
    hits = scan_sensitive_patterns("acct 6222021234567890123")
    assert any(k == "long_account" for k, _ in hits)
    assert any(k == "uscc" for k, _ in scan_sensitive_patterns("91310000MA1SYN001X"))
    # Masked values and hashes should not trigger the second-line patterns.
    safe = "acct ****0123 tax 9131**********001X email a***@example.com phone 138****1234"
    assert scan_sensitive_patterns(safe) == []
    hash_text = "sha256 " + sha256_text("abc")
    assert scan_sensitive_patterns(hash_text) == []
    assert assert_no_credentials("password=abc") == ["credential_assignment"]
    assert assert_no_credentials("密码：abc") == ["credential_assignment_cn"]
    assert assert_no_credentials("no credentials were entered by the agent") == []
    assert find_raw_values("hello 世界", ["世界", "absent"]) == ["世界"]


def _raw_values(sop_id: str) -> list[str]:
    return raw_values_for(sop_id)


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_dry_run_model_visible_files_are_clean(sop_id):
    run_dir = PACK_ROOT / "examples" / "dry-run" / sop_id
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    raw_values = _raw_values(sop_id)
    assert raw_values
    report = json.loads((run_dir / "reports" / "redaction-report.json").read_text(encoding="utf-8"))
    assert report["violations"] == []
    assert report["applied"] is True and report["synthetic"] is True
    assert report["checks"]["raw_values_found_in_redacted"] == 0
    assert report["checks"]["pattern_hits_in_redacted"] == 0
    for rel in manifest["redaction"]["model_visible_paths"]:
        assert not rel.startswith("evidence/raw/")
        text = (run_dir / rel).read_text(encoding="utf-8")
        assert find_raw_values(text, raw_values) == [], f"{sop_id}: raw value leaked in {rel}"
        assert scan_sensitive_patterns(text) == [], f"{sop_id}: sensitive pattern leaked in {rel}"
        assert assert_no_credentials(text) == [], f"{sop_id}: credential material leaked in {rel}"


@pytest.mark.parametrize("sop_id", EXPECTED_IDS)
def test_raw_evidence_actually_contains_sensitive_values(sop_id):
    run_dir = PACK_ROOT / "examples" / "dry-run" / sop_id
    manifest = json.loads((run_dir / "manifest.json").read_text(encoding="utf-8"))
    raw_values = _raw_values(sop_id)
    raw_files = sorted({a["raw_path"] for a in manifest["artifacts"]})
    assert raw_files
    found = 0
    for rel in raw_files:
        assert rel.startswith("evidence/raw/")
        raw = (run_dir / rel).read_bytes()
        try:
            text = raw.decode("utf-8")
        except UnicodeDecodeError:
            text = raw.decode("gb18030")
        hits = find_raw_values(text, raw_values)
        found += len(hits)
        # raw local-only evidence is expected to contain full sensitive values
    assert found > 0, f"{sop_id}: raw evidence unexpectedly contains no sensitive values"


def test_bank_redacted_detail_and_screens():
    run_dir = PACK_ROOT / "examples" / "dry-run" / "bank-statement-export"
    rows = list(csv.DictReader((run_dir / "exports" / "bank_inventory.csv").open(encoding="utf-8")))
    assert len(rows) == 8
    assert rows[0]["counterparty_name"] == "深圳***"
    assert rows[0]["counterparty_account"] == "****0001"
    assert rows[0]["counterparty_tax_id"].startswith("9144") and rows[0]["counterparty_tax_id"].endswith("005B")
    assert rows[0]["amount"] == "***" and rows[0]["balance"] == "***" and rows[0]["summary"] == "***"
    assert rows[0]["transaction_ref"].startswith("****0001#")
    assert rows[0]["value_date"] == "2026-11-01"
    raw_screen = (run_dir / "evidence/raw/screens/S02-baseline.svg").read_text(encoding="utf-8")
    red_screen = (run_dir / "evidence/redacted/screens/S02-baseline.svg").read_text(encoding="utf-8")
    assert "6222021234567890123" in raw_screen and "上海示例贸易有限公司" in raw_screen
    assert "6222021234567890123" not in red_screen and "上海示例贸易有限公司" not in red_screen
    assert "****0123" in red_screen and "上海***" in red_screen
    assert "SYNTHETIC MOCK SCREEN" in raw_screen and "SYNTHETIC MOCK SCREEN" in red_screen


def test_invoice_redacted_detail_and_ledger():
    run_dir = PACK_ROOT / "examples" / "dry-run" / "invoice-reconciliation-export"
    rows = list(csv.DictReader((run_dir / "exports" / "invoice_inventory.csv").open(encoding="utf-8")))
    assert len(rows) == 10
    first = rows[0]
    assert first["buyer_name"] == "杭州***"
    assert first["buyer_tax_id"].startswith("9133") and first["buyer_tax_id"].endswith("003Z")
    assert first["invoice_code"].startswith("****0111#") and first["invoice_no"].startswith("****0001#")
    assert first["amount_excl_tax"] == "***" and first["total_amount"] == "***"
    assert first["invoice_date"] == "2026-11-02" and first["status"] == "正常"
    # Raw ledger copy is local-only and kept byte-identical to the fixture.
    raw_ledger = run_dir / "evidence/raw/ledger/ledger-2026-11.csv"
    fixture_ledger = PACK_ROOT / "examples/mock-data/invoice/ledger-2026-11.csv"
    assert raw_ledger.read_bytes() == fixture_ledger.read_bytes()


def test_erp_redacted_detail_and_gbk():
    run_dir = PACK_ROOT / "examples" / "dry-run" / "legacy-erp-report-export"
    rows = list(csv.DictReader((run_dir / "exports" / "erp_report_normalized.csv").open(encoding="utf-8")))
    assert len(rows) == 8
    first = rows[0]
    assert first["row_no"] == "1" and first["period"] == "2026-11" and first["currency"] == "CNY"
    assert first["cost_center_code"].startswith("****CC01#")
    assert first["cost_center_name"] == "华东***"
    assert first["account_name"] in {"应收***", "主营***", "应交***"} or first["account_name"].endswith("***")
    assert first["counterparty_name"] == "杭州***"
    assert first["voucher_no"].startswith("****0001#")
    assert first["counterparty_code"].startswith("****T001#")
    assert first["summary"] == "***"
    assert first["debit_amount"] == "***"
    raw = (run_dir / "evidence/raw/exports/report-2026-11.csv").read_bytes()
    with pytest.raises(UnicodeDecodeError):
        raw.decode("utf-8")
    decoded = raw.decode("gb18030")
    assert "华东销售部" in decoded and "杭州示例科技有限公司" in decoded
