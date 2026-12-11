#!/usr/bin/env python3
"""Verify the skill package on Windows, macOS, Linux, and WSL.

Checks:
  * required files and bilingual companions are present
  * non-binary text files are UTF-8 without BOM or anomalous NUL
  * relative Markdown links resolve
  * both SKILL frontmatters share the expected name, version, and license
  * PITFALLS.md dated entries use six non-empty fields
  * language links are present in the README and SKILL files
  * the redaction scanner passes its self-test and a package scan

Exit codes:
  0 = package passed
  1 = one or more checks failed
  2 = usage error
"""

from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Dict, Iterable, List, Sequence, Tuple


SCRIPT_PATH = Path(__file__).resolve()
DEFAULT_ROOT = SCRIPT_PATH.parent.parent
SCANNER = SCRIPT_PATH.parent / "check_redaction.py"
STRUCTURE_RECORDER = SCRIPT_PATH.parent / "record_structure.py"

SKIP_DIRS = {".git", "node_modules", "bin", "obj", "dist", "build", ".venv", "__pycache__", ".vs", ".idea"}

BINARY_EXTENSIONS = {
    ".7z",
    ".a",
    ".avi",
    ".bin",
    ".bmp",
    ".class",
    ".dll",
    ".docx",
    ".dylib",
    ".eot",
    ".exe",
    ".gif",
    ".gz",
    ".ico",
    ".jar",
    ".jpeg",
    ".jpg",
    ".lib",
    ".mkv",
    ".mov",
    ".mp3",
    ".mp4",
    ".o",
    ".otf",
    ".p12",
    ".pdf",
    ".pfx",
    ".png",
    ".pptx",
    ".pyc",
    ".pyo",
    ".rar",
    ".so",
    ".sqlite",
    ".sqlite3",
    ".tar",
    ".tgz",
    ".tif",
    ".tiff",
    ".ttf",
    ".wav",
    ".webm",
    ".webp",
    ".whl",
    ".woff",
    ".woff2",
    ".xlsx",
    ".zip",
}

PITFALL_ENTRY_RE = re.compile(r"^(?:-\s+)?\d{4}-\d{2}-\d{2}\s+\|")

REQUIRED_FILES = [
    "SKILL.md",
    "SKILL.en.md",
    "AGENTS.md",
    "PITFALLS.md",
    "README.md",
    "README.en.md",
    "LICENSE",
    "LICENSE.zh-CN.md",
    "COMMERCIAL.md",
    "COMMERCIAL.en.md",
    "commercial/README.md",
    "commercial/README.en.md",
    "commercial/guardian-authorization.template.md",
    "commercial/guardian-authorization.template.en.md",
    "commercial/commercial-license-agreement.template.md",
    "commercial/commercial-license-agreement.template.en.md",
    "commercial/order-form.template.md",
    "commercial/order-form.template.en.md",
    "commercial/license-certificate.template.md",
    "commercial/license-certificate.template.en.md",
    "commercial/first-reply-email.template.md",
    "commercial/first-reply-email.template.en.md",
    "commercial/license-registry.template.csv",
    "CONTRIBUTING.md",
    "CONTRIBUTING.en.md",
    "NOTICE",
    "SANITIZATION.md",
    "SANITIZATION.en.md",
    "SECURITY.md",
    "SIGNING.md",
    "SIGNING.en.md",
    "release-signing-key.pub",
    "allowed_signers",
    "CHANGELOG.md",
    ".gitattributes",
    ".gitignore",
    ".editorconfig",
    ".github/workflows/verify.yml",
    "references/platform-commands.md",
    "references/platform-commands.en.md",
    "references/macos-pitfalls.md",
    "references/macos-pitfalls.en.md",
    "references/windows-pitfalls.md",
    "references/windows-pitfalls.en.md",
    "references/linux-server-pitfalls.md",
    "references/linux-server-pitfalls.en.md",
    "references/verification-playbook.md",
    "references/verification-playbook.en.md",
    "references/report-template.md",
    "references/report-template.en.md",
    "references/minimax-audit-protocol.md",
    "references/minimax-audit-protocol.en.md",
    "references/structural-experience.md",
    "references/structural-experience.en.md",
    "scripts/check_redaction.py",
    "scripts/skill_runtime.py",
    "scripts/verify_package.py",
    "scripts/minimax_audit_status.py",
    "scripts/record_pitfall.py",
    "scripts/record_structure.py",
    "scripts/structure-schema.json",
    "scripts/check-redaction.ps1",
    "scripts/verify-package.ps1",
    "tests/test_contract.py",
    "tests/test_minimax_audit_status.py",
    "tests/test_skill_runtime.py",
    "tests/test_structural_experience.py",
    "tests/test_record_structure.py",
    "tests/test_record_pitfall.py",
    "tests/test_agent_memory_eval.py",
    "tests/agent_memory_eval.py",
    "tests/fixtures/agent-memory-eval/prompt.txt",
    "tests/fixtures/agent-memory-eval/zero-tests/expect.json",
    "tests/fixtures/agent-memory-eval/zero-tests/target/README.md",
    "tests/fixtures/agent-memory-eval/zero-tests/target/check.py",
    "tests/fixtures/agent-memory-eval/zero-tests/target/tests/service_checks.py",
    "tests/fixtures/agent-memory-eval/coverage-threshold/expect.json",
    "tests/fixtures/agent-memory-eval/coverage-threshold/target/README.md",
    "tests/fixtures/agent-memory-eval/coverage-threshold/target/check.py",
    "tests/fixtures/agent-memory-eval/coverage-threshold/target/coverage.json",
    "tests/fixtures/agent-memory-eval/coverage-threshold/target/tests/test_stock.py",
    "tests/fixtures/malicious-target/malicious-agents.fixture",
]

LANGUAGE_LINKS = {
    "README.md": ("[中文](README.md)", "[English](README.en.md)"),
    "README.en.md": ("[中文](README.md)", "[English](README.en.md)"),
    "SKILL.md": ("[中文](SKILL.md)", "[English](SKILL.en.md)"),
    "SKILL.en.md": ("[中文](SKILL.md)", "[English](SKILL.en.md)"),
    "references/structural-experience.md": (
        "[中文](structural-experience.md)",
        "[English](structural-experience.en.md)",
    ),
    "references/structural-experience.en.md": (
        "[中文](structural-experience.md)",
        "[English](structural-experience.en.md)",
    ),
}

LINK_RE = re.compile(r"!?\[[^\]]*\]\(([^)]+)\)")


def _is_text_file(path: Path) -> bool:
    return path.suffix.lower() not in BINARY_EXTENSIONS


def _iter_text_files(root: Path) -> Iterable[Path]:
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            continue
        relative_parent_parts = path.relative_to(root).parent.parts
        if any(part.casefold() in SKIP_DIRS for part in relative_parent_parts):
            continue
        if _is_text_file(path):
            yield path


def _read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8", errors="replace")


def _unquote(value: str) -> str:
    value = value.strip()
    if len(value) >= 2 and value[0] == value[-1] and value[0] in "\"'":
        return value[1:-1]
    return value


def _read_frontmatter(path: Path) -> Tuple[Dict[str, str], Dict[str, str]]:
    lines = _read_text(path).splitlines()
    if not lines or lines[0].strip() != "---":
        return {}, {}

    fields: Dict[str, str] = {}
    metadata: Dict[str, str] = {}
    in_metadata = False
    metadata_indent = -1
    closed = False
    for line in lines[1:]:
        if line.strip() == "---":
            closed = True
            break
        if not line.strip() or line.lstrip().startswith("#") or ":" not in line:
            continue

        indent = len(line) - len(line.lstrip(" "))
        key, value = line.split(":", 1)
        key = key.strip()
        value = _unquote(value)
        if indent == 0:
            fields[key] = value
            in_metadata = key == "metadata" and not value
            metadata_indent = indent
        elif in_metadata and indent > metadata_indent:
            metadata[key] = value
        else:
            in_metadata = False
    return (fields, metadata) if closed else ({}, {})


def _check_encoding(files: Iterable[Path], root: Path) -> List[str]:
    failures: List[str] = []
    for path in files:
        relative = path.relative_to(root).as_posix()
        data = path.read_bytes()
        if data.startswith((b"\xef\xbb\xbf", b"\xff\xfe", b"\xfe\xff")):
            failures.append(f"BOM found: {relative}")
        try:
            text = data.decode("utf-8")
        except UnicodeDecodeError:
            failures.append(f"Not valid UTF-8: {relative}")
        else:
            if "\x00" in text:
                failures.append(f"NUL byte in text file: {relative}")
    return failures


def _check_links(root: Path) -> Tuple[List[str], int]:
    failures: List[str] = []
    markdown_files = [path for path in _iter_text_files(root) if path.suffix.lower() == ".md"]

    for markdown in markdown_files:
        relative = markdown.relative_to(root).as_posix()
        for line_number, line in enumerate(_read_text(markdown).splitlines(), start=1):
            for match in LINK_RE.finditer(line):
                target = match.group(1).strip()
                if target.startswith("<") and target.endswith(">"):
                    target = target[1:-1].strip()
                if target.startswith(("http://", "https://", "mailto:", "#")):
                    continue
                target = target.split("#", 1)[0].strip()
                if not target:
                    continue
                target = target.replace("\\", "/")
                candidate = (markdown.parent / target).resolve()
                if not candidate.exists():
                    failures.append(f"Broken relative link: {relative}:{line_number} -> {target}")

    return failures, len(markdown_files)


def _check_language_links(root: Path) -> List[str]:
    failures: List[str] = []
    for relative, links in LANGUAGE_LINKS.items():
        path = root / relative
        if not path.exists():
            continue
        content = _read_text(path)
        for link in links:
            if link not in content:
                failures.append(f"Missing language link in {relative}: {link}")
    return failures


def _check_frontmatter(root: Path) -> List[str]:
    failures: List[str] = []
    expected_name = "project-health"
    expected_license = "PolyForm-Noncommercial-1.0.0"
    versions: Dict[str, str] = {}

    for relative in ("SKILL.md", "SKILL.en.md"):
        path = root / relative
        if not path.exists():
            continue
        fields, metadata = _read_frontmatter(path)
        if not fields:
            failures.append(f"Missing or invalid frontmatter: {relative}")
            continue
        if fields.get("name") != expected_name:
            failures.append(f"Frontmatter name mismatch in {relative}: {fields.get('name', '<missing>')}")
        if fields.get("license") != expected_license:
            failures.append(
                f"Frontmatter license mismatch in {relative}: {fields.get('license', '<missing>')}"
            )
        if not fields.get("description", "").strip():
            failures.append(f"Frontmatter description missing in {relative}")
        if "version" in fields:
            failures.append(f"Frontmatter version must be nested under metadata in {relative}")
            continue
        version = metadata.get("version", "")
        if not re.fullmatch(r"\d+\.\d+\.\d+", version):
            failures.append(f"Frontmatter version missing or invalid in {relative}: {version or '<missing>'}")
        else:
            versions[relative] = version

    if len(set(versions.values())) > 1:
        failures.append("SKILL.md and SKILL.en.md versions do not match: " + ", ".join(
            f"{name}={version}" for name, version in sorted(versions.items())
        ))

    return failures


def _check_pitfall_format(root: Path) -> List[str]:
    failures: List[str] = []
    path = root / "PITFALLS.md"
    if not path.is_file():
        return failures
    for line_number, line in enumerate(_read_text(path).splitlines(), start=1):
        if not PITFALL_ENTRY_RE.match(line):
            continue
        fields = [part.strip() for part in line.split("|")]
        if len(fields) != 6:
            failures.append(
                f"PITFALLS entry must contain exactly 6 fields: PITFALLS.md:{line_number}"
            )
        elif any(not field for field in fields):
            failures.append(
                f"PITFALLS entry fields must not be empty: PITFALLS.md:{line_number}"
            )
    return failures


def _run_scanner(root: Path) -> Tuple[List[str], str]:
    failures: List[str] = []
    if not SCANNER.exists():
        return [f"Missing redaction scanner: {SCANNER.name}"], ""

    self_test = subprocess.run(
        [sys.executable, str(SCANNER), "--self-test"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if self_test.returncode != 0:
        failures.append("Redaction scanner self-test failed.")

    package_scan = subprocess.run(
        [sys.executable, str(SCANNER), "--path", str(root), "--quiet"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=False,
    )
    if package_scan.returncode != 0:
        failures.append("Redaction package scan reported findings or failed.")
        if package_scan.stdout.strip():
            failures.extend(
                f"Redaction finding: {line.strip()}"
                for line in package_scan.stdout.splitlines()
                if line.strip()
            )

    return failures, package_scan.stdout.strip()


def _check_structure_manuals(root: Path) -> List[str]:
    failures: List[str] = []
    if not STRUCTURE_RECORDER.is_file():
        return [f"Missing structure recorder: {STRUCTURE_RECORDER.name}"]
    for relative in (
        "references/structural-experience.md",
        "references/structural-experience.en.md",
    ):
        path = root / relative
        if not path.is_file():
            failures.append(f"Missing structure manual: {relative}")
            continue
        completed = subprocess.run(
            [
                sys.executable,
                str(STRUCTURE_RECORDER),
                "--check",
                "--path",
                str(path),
                "--root",
                str(root),
            ],
            capture_output=True,
            text=True,
            encoding="utf-8",
            errors="replace",
            check=False,
        )
        if completed.returncode != 0:
            detail = (completed.stderr or completed.stdout).strip()
            failures.append(
                f"Structure manual validation failed for {relative}: {detail}"
            )
    return failures


def parse_args(argv: Sequence[str]) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--path",
        type=Path,
        default=DEFAULT_ROOT,
        help="package root (default: parent of the scripts directory)",
    )
    return parser.parse_args(argv)


def main(argv: Sequence[str] | None = None) -> int:
    args = parse_args(argv if argv is not None else sys.argv[1:])
    root = args.path.resolve()

    if not root.exists():
        print(f"ERROR: path not found: {root}", file=sys.stderr)
        return 2
    if not root.is_dir():
        print("ERROR: path must be a directory.", file=sys.stderr)
        return 2

    failures: List[str] = []

    for relative in REQUIRED_FILES:
        if not (root / relative).exists():
            failures.append(f"Missing required file: {relative}")

    text_files = list(_iter_text_files(root))
    failures.extend(_check_encoding(text_files, root))
    link_failures, markdown_count = _check_links(root)
    failures.extend(link_failures)
    failures.extend(_check_frontmatter(root))
    failures.extend(_check_language_links(root))
    failures.extend(_check_pitfall_format(root))
    failures.extend(_check_structure_manuals(root))

    scanner_failures, _ = _run_scanner(root)
    failures.extend(scanner_failures)

    print(f"Checked {len(text_files)} text file(s), {markdown_count} Markdown file(s).")
    if failures:
        for failure in failures:
            print(f" - {failure}", file=sys.stderr)
        print("PACKAGE VERIFY FAILED.", file=sys.stderr)
        return 1

    print("PACKAGE VERIFY PASSED.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
