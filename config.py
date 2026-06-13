from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

load_dotenv()


def _to_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "y", "on"}


@dataclass(frozen=True, slots=True)
class Settings:
    token: str
    guild_id: int | None
    sync_global: bool
    bot_status: str
    database_path: Path


def load_settings() -> Settings:
    token = os.getenv("DISCORD_TOKEN", "").strip()
    if not token or token == "วางโทเคนบอทตรงนี้":
        raise RuntimeError("ยังไม่ได้ตั้งค่า environment variable DISCORD_TOKEN")

    raw_guild_id = os.getenv("GUILD_ID", "").strip()
    guild_id: int | None = None
    if raw_guild_id and "วาง" not in raw_guild_id:
        try:
            guild_id = int(raw_guild_id)
        except ValueError as exc:
            raise RuntimeError("GUILD_ID ต้องเป็นตัวเลข Server ID เท่านั้น") from exc

    database_path = Path(os.getenv("DATABASE_PATH", "data/food_bot.db"))
    database_path.parent.mkdir(parents=True, exist_ok=True)

    return Settings(
        token=token,
        guild_id=guild_id,
        sync_global=_to_bool(os.getenv("SYNC_GLOBAL"), default=False),
        bot_status=os.getenv("BOT_STATUS", "สุ่มเมนูอร่อย ๆ 🍮").strip(),
        database_path=database_path,
    )
