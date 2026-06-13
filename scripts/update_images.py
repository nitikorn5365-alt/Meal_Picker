"""Update food image URLs from Google Images.

The script uses Google Custom Search when configured, then falls back to a
search-result CDN when Google blocks automated requests. It updates both
SQLite and the seed data in database.py.

Usage:
    python -m scripts.update_images
"""
from __future__ import annotations

import asyncio
import logging
import re
from pathlib import Path

from database import Database, SEED_FOODS
from google_images_api import fetch_first_image_url
from config import load_settings


PROJECT_ROOT = Path(__file__).resolve().parents[1]
DATABASE_SOURCE = PROJECT_ROOT / "database.py"


def update_seed_source(image_urls: dict[str, str]) -> int:
    source = DATABASE_SOURCE.read_text(encoding="utf-8")
    changed = 0

    for name, image_url in image_urls.items():
        pattern = re.compile(
            rf'("name":\s*"{re.escape(name)}".*?"image_url":\s*")[^"]*(")',
            re.DOTALL,
        )
        source, replacements = pattern.subn(
            lambda match: f"{match.group(1)}{image_url}{match.group(2)}",
            source,
            count=1,
        )
        changed += replacements

    DATABASE_SOURCE.write_text(source, encoding="utf-8", newline="\n")
    return changed


async def fetch_image(name: str, semaphore: asyncio.Semaphore) -> tuple[str, str | None]:
    async with semaphore:
        try:
            return name, await fetch_first_image_url(name)
        except Exception:
            logging.exception("Google fetch failed for %s", name)
            return name, None


async def main():
    logging.basicConfig(level=logging.INFO)
    settings = load_settings()
    db = Database(settings.database_path)
    await db.connect()
    await db.initialize()

    semaphore = asyncio.Semaphore(3)
    results = await asyncio.gather(
        *(fetch_image(food["name"], semaphore) for food in SEED_FOODS)
    )
    image_urls = {name: url for name, url in results if url}
    logging.info("Image search returned images for %d/%d foods", len(image_urls), len(SEED_FOODS))

    cursor = await db.db.execute("SELECT id, name FROM foods")
    rows = await cursor.fetchall()
    updated = 0
    for row in rows:
        image_url = image_urls.get(row["name"])
        if image_url and await db.update_food(row["id"], image_url=image_url):
            updated += 1

    source_updated = update_seed_source(image_urls)
    logging.info("Finished: %d database rows and %d seed entries updated", updated, source_updated)
    await db.close()


if __name__ == "__main__":
    asyncio.run(main())
