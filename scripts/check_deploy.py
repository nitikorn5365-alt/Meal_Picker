"""Run local checks before uploading or deploying the bot."""
from __future__ import annotations

import py_compile
from pathlib import Path

from database import SEED_FOODS
from scripts.check_secrets import PROJECT_ROOT, scan_repository


REQUIRED_FILES = {
    ".dockerignore",
    ".env.example",
    ".gitignore",
    "Dockerfile",
    "Procfile",
    "bot.py",
    "docker-compose.yml",
    "myserver.py",
    "render.yaml",
    "requirements.txt",
}


def main() -> None:
    missing = sorted(name for name in REQUIRED_FILES if not (PROJECT_ROOT / name).exists())
    if missing:
        raise SystemExit(f"Missing deploy files: {', '.join(missing)}")

    findings = scan_repository()
    if findings:
        details = ", ".join(f"{path}:{line}" for path, line, _ in findings)
        raise SystemExit(f"Secret scan failed: {details}")

    for path in PROJECT_ROOT.rglob("*.py"):
        if any(part in {".venv", "venv", "__pycache__"} for part in path.parts):
            continue
        py_compile.compile(str(path), doraise=True)

    names = [str(food["name"]) for food in SEED_FOODS]
    if len(names) != len(set(names)):
        raise SystemExit("Seed food names are not unique")

    image_count = len(list((PROJECT_ROOT / "assets" / "foods").glob("*")))
    if image_count < len(SEED_FOODS):
        raise SystemExit(
            f"Food image cache is incomplete: {image_count}/{len(SEED_FOODS)}"
        )

    gitignore = (PROJECT_ROOT / ".gitignore").read_text(encoding="utf-8")
    dockerignore = (PROJECT_ROOT / ".dockerignore").read_text(encoding="utf-8")
    if ".env" not in gitignore or ".env" not in dockerignore:
        raise SystemExit(".env must be excluded by Git and Docker")

    print(
        f"Deploy check passed: {len(SEED_FOODS)} unique foods, "
        f"{image_count} cached images, no likely secrets."
    )


if __name__ == "__main__":
    main()
