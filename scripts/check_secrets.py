"""Fail when a likely credential is found in deployable project files."""
from __future__ import annotations

import re
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parents[1]
EXCLUDED_DIRS = {
    ".git",
    ".venv",
    "venv",
    "__pycache__",
    "data",
}
EXCLUDED_FILES = {".env"}
TEXT_SUFFIXES = {
    "",
    ".bat",
    ".example",
    ".ini",
    ".json",
    ".md",
    ".ps1",
    ".py",
    ".service",
    ".sh",
    ".toml",
    ".txt",
    ".yaml",
    ".yml",
}
PLACEHOLDERS = {"", "changeme", "example", "replace_me", "your_token_here"}
PRIVATE_KEY_MARKER = "-----BEGIN " + "PRIVATE KEY-----"
DISCORD_TOKEN_PATTERN = re.compile(
    r"(?:mfa\.)?[A-Za-z0-9_-]{20,}\.[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{20,}"
)
SECRET_ASSIGNMENT_PATTERN = re.compile(
    r"^\s*(DISCORD_TOKEN|GOOGLE_API_KEY|GOOGLE_CX|CLIENT_SECRET|PASSWORD)\s*=\s*(.*?)\s*$",
    re.IGNORECASE,
)


def _is_placeholder(value: str) -> bool:
    clean = value.strip().strip("\"'")
    lowered = clean.lower()
    return (
        lowered in PLACEHOLDERS
        or "วาง" in clean
        or lowered.startswith("${")
        or lowered.startswith("<")
        or lowered.startswith("your_")
        or lowered.startswith("example_")
        or lowered.startswith("replace_")
        or lowered.startswith("os.getenv(")
        or lowered.startswith("os.environ")
    )


def scan_repository() -> list[tuple[Path, int, str]]:
    findings: list[tuple[Path, int, str]] = []
    for path in PROJECT_ROOT.rglob("*"):
        if not path.is_file():
            continue
        relative = path.relative_to(PROJECT_ROOT)
        if path.name in EXCLUDED_FILES or any(part in EXCLUDED_DIRS for part in relative.parts):
            continue
        if path.suffix.lower() not in TEXT_SUFFIXES and path.name not in {"Dockerfile", "Procfile"}:
            continue

        try:
            lines = path.read_text(encoding="utf-8").splitlines()
        except UnicodeDecodeError:
            continue

        for line_number, line in enumerate(lines, start=1):
            if DISCORD_TOKEN_PATTERN.search(line):
                findings.append((relative, line_number, "possible Discord token"))
                continue
            match = SECRET_ASSIGNMENT_PATTERN.match(line)
            if match and not _is_placeholder(match.group(2)):
                findings.append((relative, line_number, f"non-placeholder {match.group(1)}"))
            if PRIVATE_KEY_MARKER in line and path.name != "check_secrets.py":
                findings.append((relative, line_number, "private key"))
    return findings


def main() -> None:
    findings = scan_repository()
    if findings:
        print("Secret scan failed:")
        for path, line_number, reason in findings:
            print(f"- {path}:{line_number}: {reason}")
        raise SystemExit(1)
    print("Secret scan passed: no likely credentials found in deployable files.")


if __name__ == "__main__":
    main()
