from __future__ import annotations

import asyncio
from pathlib import Path

from config import load_settings
from database import Database


async def reset_database() -> None:
    settings = load_settings()
    path: Path = settings.database_path
    if path.exists():
        path.unlink()
        print(f"ลบฐานข้อมูลเดิมแล้ว: {path}")

    database = Database(path)
    await database.connect()
    try:
        await database.initialize()
        stats = await database.stats()
        print(f"สร้างฐานข้อมูลใหม่สำเร็จ มีเมนูตัวอย่าง {stats['foods']} รายการ")
    finally:
        await database.close()


if __name__ == "__main__":
    asyncio.run(reset_database())
