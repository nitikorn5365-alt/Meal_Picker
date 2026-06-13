from __future__ import annotations

from collections.abc import Iterable
from hashlib import sha256
from pathlib import Path
from typing import Any

import discord

from database import _image_url_for_food_name

BRAND_COLOR = 0xF6A623
SUCCESS_COLOR = 0x57F287
DANGER_COLOR = 0xED4245
INFO_COLOR = 0x5865F2
PROJECT_ROOT = Path(__file__).resolve().parent
FOOD_IMAGE_DIR = PROJECT_ROOT / "assets" / "foods"
DEFAULT_IMAGE_PATH = PROJECT_ROOT / "assets" / "branding" / "banner.png"


def _is_valid_image_url(url: str) -> bool:
    return url.startswith("https://") and len(url) > len("https://")


def _local_food_image(name: str) -> Path | None:
    stem = sha256(name.encode("utf-8")).hexdigest()[:16]
    matches = sorted(FOOD_IMAGE_DIR.glob(f"{stem}.*"))
    if matches:
        return matches[0]
    return None


def food_card_payload(
    food: dict[str, Any],
    *,
    rerolled: bool = False,
) -> tuple[discord.Embed, discord.File | None]:
    local_image = _local_food_image(str(food["name"]))
    if local_image is not None:
        image_file = discord.File(local_image, filename=local_image.name)
        return (
            food_card(
                food,
                rerolled=rerolled,
                image_url=f"attachment://{local_image.name}",
            ),
            image_file,
        )

    image_url = str(food.get("image_url") or "").strip()
    if image_url and _is_valid_image_url(image_url):
        return food_card(food, rerolled=rerolled, image_url=image_url), None

    if DEFAULT_IMAGE_PATH.exists():
        image_file = discord.File(DEFAULT_IMAGE_PATH, filename="meal-picker-banner.png")
        return (
            food_card(
                food,
                rerolled=rerolled,
                image_url="attachment://meal-picker-banner.png",
            ),
            image_file,
        )

    return food_card(food, rerolled=rerolled), None


def food_card(
    food: dict[str, Any],
    *,
    rerolled: bool = False,
    image_url: str | None = None,
) -> discord.Embed:
    prefix = "🎲 สุ่มใหม่ได้" if rerolled else "🍽️ เมนูที่สุ่มได้"
    description = food.get("description") or "ยังไม่มีรายละเอียดของเมนูนี้"

    embed = discord.Embed(
        title=f"{prefix}: {food['name']}",
        description=description,
        color=BRAND_COLOR,
    )
    embed.add_field(
        name="📌 คำอธิบาย",
        value=description,
        inline=False,
    )
    embed.add_field(
        name="📂 ข้อมูลเมนู",
        value=(
            f"• หมวดหมู่: {food['category']}\n"
            f"• เหมาะกับมื้อ: {food['meal_period']}\n"
            f"• ราคา: {food['price']:,} บาท"
        ),
        inline=False,
    )
    embed.add_field(
        name="🌿 สถานะอาหาร",
        value=(
            f"• ความเผ็ด: {food['spicy_level']}\n"
            f"• พลังงาน: {food['calories']:,} kcal\n"
            f"• มังสวิรัติ: {'ใช่' if food['is_vegetarian'] else 'ไม่ใช่'}"
        ),
        inline=False,
    )

    if image_url is None:
        image_url = str(food.get("image_url") or "").strip()
        if not image_url or not _is_valid_image_url(image_url):
            image_url = _image_url_for_food_name(food["name"])

    if image_url and (image_url.startswith("attachment://") or _is_valid_image_url(image_url)):
        embed.set_image(url=image_url)

    embed.set_footer(text=f"น้องเชฟพุดดิ้ง.Menu ID: {food['id']} • กดปุ่มด้านล่างเพื่อสุ่มใหม่หรือบันทึกเมนูโปรด")
    return embed


def message_embed(title: str, description: str, *, color: int = INFO_COLOR) -> discord.Embed:
    return discord.Embed(title=title, description=description, color=color)


def menu_pages(
    foods: Iterable[dict[str, Any]],
    *,
    title: str,
    subtitle: str = "",
    show_status: bool = False,
    per_page: int = 6,
) -> list[discord.Embed]:
    food_list = list(foods)
    if not food_list:
        return [message_embed(title, "ไม่พบรายการอาหาร")]

    chunks = [food_list[index:index + per_page] for index in range(0, len(food_list), per_page)]
    pages: list[discord.Embed] = []
    for page_number, chunk in enumerate(chunks, start=1):
        embed = discord.Embed(title=title, description=subtitle or None, color=BRAND_COLOR)
        for food in chunk:
            status = " • ✅ เปิดใช้" if food.get("is_active") else " • ⛔ ปิดใช้"
            vegetarian = " • 🥬" if food.get("is_vegetarian") else ""
            embed.add_field(
                name=f"#{food['id']} • {food['name']}{status if show_status else ''}",
                value=(
                    f"📂 {food['category']} • 🕒 {food['meal_period']} • 💰 {food['price']:,} บาท"
                    f" • 🌶️ {food['spicy_level']}{vegetarian}"
                ),
                inline=False,
            )
        embed.set_footer(text=f"หน้า {page_number}/{len(chunks)} • ทั้งหมด {len(food_list)} เมนู")
        pages.append(embed)
    return pages


def history_embed(history: list[dict[str, Any]]) -> discord.Embed:
    embed = discord.Embed(title="🕘 ประวัติการสุ่มอาหารของคุณ", color=BRAND_COLOR)
    if not history:
        embed.description = "คุณยังไม่เคยสุ่มอาหาร ลองใช้คำสั่ง `/สุ่มอาหาร` ก่อนนะ"
        return embed

    lines = []
    for index, food in enumerate(history, start=1):
        lines.append(f"**{index}. {food['name']}** • {food['category']} • {food['price']:,} บาท")
    embed.description = "\n".join(lines)
    embed.set_footer(text="แสดงรายการล่าสุดก่อน")
    return embed


def leaderboard_embed(foods: list[dict[str, Any]]) -> discord.Embed:
    embed = discord.Embed(title="🏆 อันดับเมนูที่ถูกสุ่มบ่อยที่สุด", color=BRAND_COLOR)
    if not foods:
        embed.description = "ยังไม่มีข้อมูลการสุ่ม"
        return embed

    medals = ["🥇", "🥈", "🥉"]
    lines = []
    for index, food in enumerate(foods, start=1):
        icon = medals[index - 1] if index <= 3 else f"**{index}.**"
        lines.append(f"{icon} **{food['name']}** — {food['random_count']:,} ครั้ง")
    embed.description = "\n".join(lines)
    return embed
