"""Download seed-food images for reliable Discord attachments.

Usage:
    python -m scripts.cache_food_images
"""
from __future__ import annotations

import asyncio
from hashlib import sha256
import logging
from pathlib import Path

import httpx

from database import SEED_FOODS


PROJECT_ROOT = Path(__file__).resolve().parents[1]
IMAGE_DIR = PROJECT_ROOT / "assets" / "foods"
HEADERS = {"User-Agent": "MealPickerBot/1.0"}


def _extension(content: bytes, content_type: str) -> str | None:
    if content.startswith(b"\xff\xd8\xff"):
        return ".jpg"
    if content.startswith(b"\x89PNG\r\n\x1a\n"):
        return ".png"
    if content.startswith((b"GIF87a", b"GIF89a")):
        return ".gif"
    if content.startswith(b"RIFF") and content[8:12] == b"WEBP":
        return ".webp"

    normalized = content_type.split(";", 1)[0].strip().lower()
    return {
        "image/jpeg": ".jpg",
        "image/png": ".png",
        "image/gif": ".gif",
        "image/webp": ".webp",
    }.get(normalized)


async def _download(
    client: httpx.AsyncClient,
    semaphore: asyncio.Semaphore,
    food: dict,
) -> tuple[str, bool, str]:
    name = str(food["name"])
    url = str(food.get("image_url") or "").strip()
    if not url.startswith("https://"):
        return name, False, "missing HTTPS image URL"

    async with semaphore:
        try:
            response = await client.get(url, timeout=30.0)
            response.raise_for_status()
        except Exception as exc:
            return name, False, type(exc).__name__

    extension = _extension(response.content, response.headers.get("content-type", ""))
    if extension is None:
        return name, False, "response is not a supported image"

    stem = sha256(name.encode("utf-8")).hexdigest()[:16]
    for existing in IMAGE_DIR.glob(f"{stem}.*"):
        existing.unlink()
    target = IMAGE_DIR / f"{stem}{extension}"
    target.write_bytes(response.content)
    return name, True, target.name


async def main() -> None:
    logging.basicConfig(level=logging.INFO, format="%(levelname)s: %(message)s")
    IMAGE_DIR.mkdir(parents=True, exist_ok=True)
    semaphore = asyncio.Semaphore(8)
    limits = httpx.Limits(max_connections=10, max_keepalive_connections=5)
    async with httpx.AsyncClient(headers=HEADERS, follow_redirects=True, limits=limits) as client:
        results = await asyncio.gather(
            *(_download(client, semaphore, food) for food in SEED_FOODS)
        )

    failed = [result for result in results if not result[1]]
    logging.info("Cached %d/%d food images", len(results) - len(failed), len(results))
    for name, _, reason in failed:
        logging.error("%s: %s", name, reason)

    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
