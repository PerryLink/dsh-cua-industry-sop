"""CLI entry point for the SOP + evidence-manifest validator."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from . import PACK_ROOT
from .manifest import validate_manifest
from .sop import validate_pack

EXPECTED_IDS = [
    "bank-statement-export",
    "invoice-reconciliation-export",
    "legacy-erp-report-export",
]


def _discover_manifests(pack_root: Path) -> list[Path]:
    dry_root = pack_root / "examples" / "dry-run"
    if not dry_root.is_dir():
        return []
    return sorted(dry_root.glob("*/manifest.json"))


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="validate.py",
        description="Validate DSH industry CUA SOP YAML files and dry-run evidence manifests.",
    )
    parser.add_argument("--pack-root", default=str(PACK_ROOT), help="Path to the SOP pack root (default: repository package).")
    parser.add_argument("--sops-dir", default=None, help="SOP directory to validate (default: <pack-root>/sops).")
    parser.add_argument("--manifest", action="append", default=[], help="Evidence manifest JSON to validate (repeatable).")
    parser.add_argument("--all", action="store_true", help="Validate SOPs and every dry-run manifest under examples/dry-run.")
    parser.add_argument("--sops-only", action="store_true", help="Validate SOP YAMLs only, skip dry-run manifests.")
    parser.add_argument("--expected-ids", default="", help="Comma-separated SOP ids expected in the pack (optional).")
    parser.add_argument("--json", action="store_true", help="Emit machine-readable JSON.")
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    pack_root = Path(args.pack_root).resolve()
    sops_dir = Path(args.sops_dir).resolve() if args.sops_dir else (pack_root / "sops")
    if not sops_dir.is_dir():
        print(f"error: SOP directory not found: {sops_dir}", file=sys.stderr)
        return 2

    expected_ids: list[str] | None = None
    if args.expected_ids:
        expected_ids = [x.strip() for x in args.expected_ids.split(",") if x.strip()]

    sop_report = validate_pack(sops_dir, pack_root=pack_root, expected_ids=expected_ids)

    manifest_paths: list[Path] = []
    if args.manifest:
        manifest_paths.extend(Path(p).resolve() for p in args.manifest)
    if args.all or (not args.manifest and not args.sops_only):
        manifest_paths.extend(_discover_manifests(pack_root))
    # de-duplicate while preserving order
    seen: set[Path] = set()
    unique_manifest_paths: list[Path] = []
    for p in manifest_paths:
        if p not in seen:
            seen.add(p)
            unique_manifest_paths.append(p)

    manifest_results: list[dict[str, Any]] = []
    for mp in unique_manifest_paths:
        res = validate_manifest(mp, pack_root=pack_root)
        manifest_results.append({**res.to_dict(), "run_id": res.id})

    sops_ok = bool(sop_report["ok"])
    manifests_ok = all(r["ok"] for r in manifest_results)
    ok = sops_ok and manifests_ok

    output = {
        "ok": ok,
        "pack_root": str(pack_root),
        "sops": sop_report,
        "manifests": manifest_results,
        "summary": {
            "sops_validated": sop_report["count"],
            "sop_errors": sop_report["errors"],
            "sop_warnings": sop_report["warnings"],
            "manifests_validated": len(manifest_results),
            "manifest_errors": sum(len(r["issues"]) for r in manifest_results),
            "ok": ok,
        },
    }

    if args.json:
        print(json.dumps(output, ensure_ascii=False, indent=2))
    else:
        if not args.manifest:
            print(f"SOP directory: {sops_dir}")
            for res in sop_report["results"]:
                status = "PASS" if res["ok"] else "FAIL"
                print(f"  [{status}] {res['id'] or '<unknown>'} ({res['file']})")
                for issue in res["issues"]:
                    print(f"      ERROR {issue['code']} @ {issue['path']}: {issue['message']}")
                for warning in res["warnings"]:
                    print(f"      WARN  {warning['code']} @ {warning['path']}: {warning['message']}")
            print(f"  -> {sop_report['count']} SOP(s), {sop_report['errors']} error(s), {sop_report['warnings']} warning(s)")
        for res in manifest_results:
            status = "PASS" if res["ok"] else "FAIL"
            print(f"Manifest: {res['file']}")
            print(f"  [{status}] run_id={res['run_id']}")
            for issue in res["issues"]:
                print(f"      ERROR {issue['code']} @ {issue['path']}: {issue['message']}")
            for warning in res["warnings"]:
                print(f"      WARN  {warning['code']} @ {warning['path']}: {warning['message']}")
        print("RESULT:", "PASS" if ok else "FAIL")

    return 0 if ok else 1


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
