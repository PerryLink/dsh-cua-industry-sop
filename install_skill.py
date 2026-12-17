#!/usr/bin/env python3
"""Install the cua-industry-sop skill into a DSH skills directory.

This is the minimal install wrapper for the skill shipped in
``skill/cua-industry-sop``. DSH discovers project skills under
``<project>/.dsh/skills/<name>/`` and user skills under
``$DSH_HOME/skills/<name>/`` (DSH 0.3.0-rc.3). See docs/subsystems/skills.zh.md
in the DSH checkout for discovery ranks.

Safety defaults:
- project-level target only; the project root defaults to the nearest git root
  of the current directory (or the current directory). Run from the project
  you want to use the skill in, or pass ``--project-root``.
- ``--dry-run`` prints the plan and writes nothing.
- an existing install is never overwritten unless ``--force`` is given; with
  ``--force`` the old directory is renamed to ``<name>.backup-<timestamp>``,
  never deleted.
- a user-level target (``--target user``) requires an explicit ``--dsh-home``;
  the script never guesses or touches the real ``~/.dsh`` implicitly.

Installing the skill only copies files. It does not enable CUA, grant app
permissions, validate real bank/tax/ERP systems, or run CUA. On Linux/WSL the
skill can be installed and the validator/dry-run can be used, but real CUA
needs macOS 14+ or Windows 11 x64, a real desktop session and real accounts.
"""
from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
import time
from pathlib import Path

SKILL_NAME = "cua-industry-sop"
REPO_ROOT = Path(__file__).resolve().parent
SKILL_SRC = REPO_ROOT / "skill" / SKILL_NAME


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _project_root(start: Path) -> Path:
    current = start.resolve()
    for candidate in (current, *current.parents):
        if (candidate / ".git").exists():
            return candidate
    return current


def _skill_files(src: Path) -> list[Path]:
    files = sorted(p for p in src.rglob("*") if p.is_file())
    if not files:
        raise SystemExit(f"error: no skill files found under {src}")
    return files


def _target(args: argparse.Namespace) -> Path:
    if args.target == "project":
        root = Path(args.project_root).resolve() if args.project_root else _project_root(Path.cwd())
        return root / ".dsh" / "skills" / SKILL_NAME
    if not args.dsh_home:
        raise SystemExit(
            "error: --target user requires an explicit --dsh-home <dir>; "
            "refusing to guess the real DSH home"
        )
    return Path(args.dsh_home).resolve() / "skills" / SKILL_NAME


def _backup_path(target: Path) -> Path:
    stamp = time.strftime("%Y%m%d-%H%M%S")
    candidate = target.with_name(f"{target.name}.backup-{stamp}")
    counter = 1
    while candidate.exists():
        candidate = target.with_name(f"{target.name}.backup-{stamp}-{counter}")
        counter += 1
    return candidate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Install the cua-industry-sop DSH skill (copies skill files only).",
    )
    parser.add_argument(
        "--target",
        choices=("project", "user"),
        default="project",
        help="project-level .dsh/skills (default, safest) or explicit DSH home skills",
    )
    parser.add_argument(
        "--project-root",
        help="project directory whose .dsh/skills receives the skill (default: git root of cwd)",
    )
    parser.add_argument(
        "--dsh-home",
        help="DSH_HOME directory for --target user (required; no implicit real home)",
    )
    parser.add_argument("--dry-run", action="store_true", help="print the plan without writing")
    parser.add_argument(
        "--force",
        action="store_true",
        help="replace an existing install after backing it up (never deletes)",
    )
    parser.add_argument("--json", action="store_true", help="print a machine-readable result")
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.project_root and args.target != "project":
        raise SystemExit("error: --project-root only applies to --target project")
    if args.dsh_home and args.target != "user":
        raise SystemExit("error: --dsh-home only applies to --target user")
    if not SKILL_SRC.is_dir():
        raise SystemExit(f"error: skill source not found: {SKILL_SRC}")

    files = _skill_files(SKILL_SRC)
    target = _target(args)
    planned_backup: Path | None = None
    existing = target.exists()
    if existing and not args.force:
        raise SystemExit(
            f"error: {target} already exists; refusing to overwrite without --force "
            "(existing skill files were not modified)"
        )
    if existing and args.force:
        planned_backup = _backup_path(target)

    result = {
        "skill": SKILL_NAME,
        "source": str(SKILL_SRC),
        "target": str(target),
        "file_count": len(files),
        "dry_run": args.dry_run,
        "backup": str(planned_backup) if planned_backup else None,
        "installed": False,
    }

    if args.dry_run:
        result["would_copy"] = [str(p.relative_to(SKILL_SRC)) for p in files]
        _emit(result, args)
        return 0

    if existing and planned_backup is not None:
        target.rename(planned_backup)
    target.mkdir(parents=True, exist_ok=True)
    for source in files:
        relative = source.relative_to(SKILL_SRC)
        destination = target / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        shutil.copy2(source, destination)
        if _sha256(destination) != _sha256(source):
            raise SystemExit(f"error: hash mismatch after copying {relative}")
    result["installed"] = True
    _emit(result, args)
    return 0


def _emit(result: dict, args: argparse.Namespace) -> None:
    if args.json:
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return
    mode = "would install" if result["dry_run"] else "installed"
    print(f"{mode} skill {result['skill']}: {result['file_count']} files")
    print(f"  source: {result['source']}")
    print(f"  target: {result['target']}")
    if result["backup"]:
        print(f"  backup: {result['backup']}")
    print(
        "  note: skill files only. CUA itself still requires macOS 14+ or Windows 11 x64, "
        "app authorization and a Standard agent preset (chat only exposes web_search/web_fetch)."
    )


if __name__ == "__main__":
    sys.exit(main())
