#!/usr/bin/env python3
"""Return a bounded health summary for the installed project-health skill."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path
from typing import Any


sys.dont_write_bytecode = True


def _read_version(path: Path) -> str | None:
    if not path.is_file():
        return None
    text = path.read_text(encoding="utf-8", errors="replace")
    match = re.search(r"(?m)^\s+version:\s*(\d+\.\d+\.\d+)\s*$", text)
    return match.group(1) if match else None


def _run_verifier(root: Path, temp_root: Path) -> tuple[bool, str]:
    target = temp_root / "package"
    shutil.copytree(
        root,
        target,
        ignore=shutil.ignore_patterns(
            ".git",
            "__pycache__",
            "PITFALLS.local.md",
            "STRUCTURE.local.md",
        ),
    )
    verifier = target / "scripts" / "verify_package.py"
    if not verifier.is_file():
        return False, "scripts/verify_package.py is missing"

    env = os.environ.copy()
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    completed = subprocess.run(
        [sys.executable, "-B", str(verifier), "--path", str(target)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        env=env,
        check=False,
    )
    output = (completed.stdout + completed.stderr).strip()
    summary = "\n".join(output.splitlines()[-4:])
    return completed.returncode == 0, summary


def build_status(root: Path, temp_root: Path) -> dict[str, Any]:
    zh_version = _read_version(root / "SKILL.md")
    en_version = _read_version(root / "SKILL.en.md")
    protocol = root / "references" / "minimax-audit-protocol.en.md"
    verifier_passed, verifier_summary = _run_verifier(root, temp_root)

    warnings: list[str] = []
    if zh_version is None:
        warnings.append("SKILL.md version missing")
    if en_version is None:
        warnings.append("SKILL.en.md version missing")
    if zh_version != en_version:
        warnings.append("SKILL.md and SKILL.en.md versions differ")
    if not protocol.is_file():
        warnings.append("MiniMax audit protocol is missing")

    passed = verifier_passed and not warnings
    return {
        "schema": 1,
        "status": "pass" if passed else "fail",
        "root": str(root),
        "source": "user-observed: OpenCode + MiniMax-M3.1-Flash, 2026-12-07",
        "version_zh": zh_version,
        "version_en": en_version,
        "minimax_protocol": protocol.is_file(),
        "verifier": {
            "status": "pass" if verifier_passed else "fail",
            "summary": verifier_summary,
        },
        "warnings": warnings,
    }


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path",
        type=Path,
        default=Path(__file__).resolve().parent.parent,
        help="project-health package root",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    root = args.path.resolve()
    if not root.is_dir():
        print(json.dumps({"status": "error", "error": f"not a directory: {root}"}))
        return 2

    try:
        with tempfile.TemporaryDirectory(prefix="project-health-minimax-") as temp:
            result = build_status(root, Path(temp))
    except Exception as exc:  # noqa: BLE001 - return a structured failure
        print(json.dumps({"status": "error", "error": str(exc)}))
        return 2

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0 if result["status"] == "pass" else 1


if __name__ == "__main__":
    raise SystemExit(main())
