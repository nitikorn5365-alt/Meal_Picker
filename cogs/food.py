from __future__ import annotations

import discord
from discord import app_commands
from discord.ext import commands

from embeds import food_card_payload, history_embed, leaderboard_embed, menu_pages, message_embed
from ui import FoodCardView, PaginationView

MEAL_CHOICES = [
    app_commands.Choice(name="เช้า", value="เช้า"),
    app_commands.Choice(name="กลางวัน", value="กลางวัน"),
    app_commands.Choice(name="เย็น", value="เย็น"),
    app_commands.Choice(name="ของว่าง", value="ของว่าง"),
]

SPICY_CHOICES = [
    app_commands.Choice(name="ไม่เผ็ด", value="ไม่เผ็ด"),
    app_commands.Choice(name="น้อย", value="น้อย"),
    app_commands.Choice(name="ปานกลาง", value="ปานกลาง"),
    app_commands.Choice(name="เผ็ด", value="เผ็ด"),
    app_commands.Choice(name="เลือกได้", value="เลือกได้"),
]


class FoodCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def category_autocomplete(
        self,
        _: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        categories = await self.bot.database.get_categories()  # type: ignore[attr-defined]
        current_lower = current.lower()
        return [
            app_commands.Choice(name=category, value=category)
            for category in categories
            if current_lower in category.lower()
        ][:25]

    @app_commands.command(name="สุ่มอาหาร", description="สุ่มเมนูอาหารพร้อมรูป รายละเอียด และปุ่มสุ่มใหม่")
    @app_commands.describe(
        category="เลือกหมวดหมู่ เช่น อาหารตามสั่ง หรือ ของหวาน",
        meal_period="เลือกมื้ออาหาร",
        max_price="กำหนดงบประมาณสูงสุด",
        vegetarian="เลือกเฉพาะเมนูมังสวิรัติหรือเมนูทั่วไป",
        spicy_level="เลือกระดับความเผ็ด",
    )
    @app_commands.rename(
        category="หมวดหมู่",
        meal_period="มื้ออาหาร",
        max_price="งบไม่เกิน",
        vegetarian="มังสวิรัติ",
        spicy_level="ความเผ็ด",
    )
    @app_commands.choices(meal_period=MEAL_CHOICES, spicy_level=SPICY_CHOICES)
    async def random_food(
        self,
        interaction: discord.Interaction,
        category: str | None = None,
        meal_period: app_commands.Choice[str] | None = None,
        max_price: app_commands.Range[int, 0, 10000] | None = None,
        vegetarian: bool | None = None,
        spicy_level: app_commands.Choice[str] | None = None,
    ) -> None:
        filters = {
            "category": category,
            "meal_period": meal_period.value if meal_period else None,
            "max_price": max_price,
            "vegetarian": vegetarian,
            "spicy_level": spicy_level.value if spicy_level else None,
        }
        food = await self.bot.database.random_food(**filters)  # type: ignore[attr-defined]
        if food is None:
            await interaction.response.send_message(
                "ไม่พบเมนูที่ตรงกับตัวกรอง ลองลดเงื่อนไขลงเล็กน้อยนะ 🍮",
                ephemeral=True,
            )
            return

        await self.bot.database.record_random(interaction.user.id, food["id"])  # type: ignore[attr-defined]
        view = FoodCardView(
            database=self.bot.database,  # type: ignore[attr-defined]
            owner_id=interaction.user.id,
            food=food,
            filters=filters,
        )
        embed, image_file = food_card_payload(food)
        if image_file is not None:
            await interaction.response.send_message(
                embed=embed,
                file=image_file,
                view=view,
                ephemeral=True,
            )
        else:
            await interaction.response.send_message(
                embed=embed,
                view=view,
                ephemeral=True,
            )

    @random_food.autocomplete("category")
    async def random_food_category_autocomplete(
        self,
        interaction: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[str]]:
        return await self.category_autocomplete(interaction, current)

    @app_commands.command(name="ค้นหาอาหาร", description="ค้นหาเมนูจากชื่อ หมวดหมู่ หรือรายละเอียด")
    @app_commands.describe(keyword="คำค้นหา เช่น กะเพรา ญี่ปุ่น หรือ มังสวิรัติ")
    @app_commands.rename(keyword="คำค้นหา")
    async def search_food(self, interaction: discord.Interaction, keyword: str) -> None:
        foods = await self.bot.database.search_foods(keyword)  # type: ignore[attr-defined]
        pages = menu_pages(foods, title=f"🔎 ผลการค้นหา: {keyword}", per_page=6)
        view = PaginationView(owner_id=interaction.user.id, pages=pages) if len(pages) > 1 else None
        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)

    @app_commands.command(name="เมนูทั้งหมด", description="ดูรายการอาหารที่เปิดให้สุ่มทั้งหมด")
    async def all_foods(self, interaction: discord.Interaction) -> None:
        foods = await self.bot.database.list_foods()  # type: ignore[attr-defined]
        pages = menu_pages(foods, title="📖 เมนูอาหารทั้งหมด", per_page=6)
        view = PaginationView(owner_id=interaction.user.id, pages=pages) if len(pages) > 1 else None
        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)

    @app_commands.command(name="เมนูโปรด", description="ดูเมนูที่คุณกดบันทึกไว้")
    async def favorites(self, interaction: discord.Interaction) -> None:
        foods = await self.bot.database.get_user_favorites(interaction.user.id)  # type: ignore[attr-defined]
        pages = menu_pages(foods, title="❤️ เมนูโปรดของคุณ", per_page=6)
        view = PaginationView(owner_id=interaction.user.id, pages=pages) if len(pages) > 1 else None
        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)

    @app_commands.command(name="ประวัติการสุ่ม", description="ดู 10 เมนูล่าสุดที่คุณเคยสุ่มได้")
    async def history(self, interaction: discord.Interaction) -> None:
        foods = await self.bot.database.get_user_history(interaction.user.id, limit=10)  # type: ignore[attr-defined]
        await interaction.response.send_message(embed=history_embed(foods), ephemeral=True)

    @app_commands.command(name="อันดับอาหาร", description="ดูเมนูที่สมาชิกในเซิร์ฟเวอร์สุ่มเจอบ่อยที่สุด")
    async def leaderboard(self, interaction: discord.Interaction) -> None:
        foods = await self.bot.database.top_foods(limit=10)  # type: ignore[attr-defined]
        await interaction.response.send_message(embed=leaderboard_embed(foods), ephemeral=True)

    @app_commands.command(name="หมวดหมู่อาหาร", description="ดูหมวดหมู่อาหารที่มีในระบบ")
    async def categories(self, interaction: discord.Interaction) -> None:
        categories = await self.bot.database.get_categories()  # type: ignore[attr-defined]
        if not categories:
            description = "ยังไม่มีหมวดหมู่อาหาร"
        else:
            description = " • ".join(f"`{category}`" for category in categories)
        await interaction.response.send_message(
            embed=message_embed("📂 หมวดหมู่อาหาร", description),
            ephemeral=True,
        )


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(FoodCog(bot))
