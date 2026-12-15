#!/usr/bin/env python3
"""Convenience wrapper: validate SOPs and dry-run manifests.

Usage:
    python3 validate.py
    python3 validate.py --all
    python3 validate.py --manifest examples/dry-run/bank-statement-export/manifest.json
    python3 validate.py --json
"""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from validator.cli import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
