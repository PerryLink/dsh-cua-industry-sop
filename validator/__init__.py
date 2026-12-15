"""Validator package for the DSH industry CUA SOP pack."""
from pathlib import Path

PACK_ROOT = Path(__file__).resolve().parent.parent
SCHEMA_PATH = PACK_ROOT / "schema" / "sop.schema.json"
EVIDENCE_SCHEMA_PATH = PACK_ROOT / "schema" / "evidence.schema.json"
SOPS_DIR = PACK_ROOT / "sops"
