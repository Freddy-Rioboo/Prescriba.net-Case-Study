"""Automated Zero-Leak & Code Quality Gate executed before push and in GitHub Actions CI."""
from __future__ import annotations

from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent

FORBIDDEN_FILENAMES = {
    ".env",
    "proeba.py",
    "Proctfile",
    "perinatologia-percentiles-core.source.js",
    "paypal_client.py",
    "pricing.py",
}

FORBIDDEN_CONTENT_PATTERNS = [
    (re.compile(r"r2\.cloudflarestorage\.com", re.I), "Real Cloudflare R2 endpoint detected"),
    (re.compile(r"\b(?:binance|zelle|paypal_client)\b", re.I), "Proprietary payment integration term detected"),
    (re.compile(r"except\s+Exception\s*:\s*pass"), "Silent `except Exception: pass` anti-pattern detected"),
]

SKIP_DIRS = {".git", "venv", ".venv", "__pycache__", ".pytest_cache", "instance"}


def main() -> int:
    violations: list[str] = []

    for path in ROOT.rglob("*"):
        if any(part in SKIP_DIRS for part in path.parts):
            continue
        if path.is_dir():
            continue

        rel = path.relative_to(ROOT).as_posix()

        if path.name in FORBIDDEN_FILENAMES:
            violations.append(f"[FORBIDDEN FILE] {rel}")
        if path.suffix.lower() == ".pdf":
            violations.append(f"[FORBIDDEN BINARY PDF] {rel}")
        if path.suffix.lower() in {".db", ".sqlite", ".sqlite3"}:
            violations.append(f"[FORBIDDEN DB FILE] {rel}")

        if path.suffix in {".py", ".html", ".yml", ".yaml"} and rel != "scripts/verify_zero_leak.py":
            text = path.read_text(encoding="utf-8", errors="ignore")
            for pattern, msg in FORBIDDEN_CONTENT_PATTERNS:
                if pattern.search(text):
                    violations.append(f"[{msg}] {rel}")
            if path.suffix == ".py" and rel.startswith("app/"):
                if re.search(r"^\s*print\s*\(", text, re.MULTILINE):
                    violations.append(f"[DEBUG print() IN app/] {rel}")

    if violations:
        print("ZERO-LEAK AUDIT FAILED:")
        for v in violations:
            print(f"  - {v}")
        return 1

    print("ZERO-LEAK AUDIT PASSED: 0 secrets, 0 proprietary leaks, 0 PDFs, 0 silent excepts, 0 app/ print().")
    return 0


if __name__ == "__main__":
    sys.exit(main())
