from __future__ import annotations

import sqlite3

import discord
from discord import app_commands
from discord.ext import commands

from embeds import DANGER_COLOR, SUCCESS_COLOR, menu_pages, message_embed
from ui import DeleteConfirmView, PaginationView

MEAL_CHOICES = [
    app_commands.Choice(name="ทุกมื้อ", value="ทุกมื้อ"),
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


class AdminCog(commands.Cog):
    admin = app_commands.Group(name="แอดมิน", description="จัดการรายการอาหารสำหรับผู้ดูแลเซิร์ฟเวอร์")

    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    async def food_autocomplete(
        self,
        _: discord.Interaction,
        current: str,
    ) -> list[app_commands.Choice[int]]:
        foods = await self.bot.database.list_foods(active_only=False)  # type: ignore[attr-defined]
        current_lower = current.lower()
        matches = [
            food for food in foods
            if current_lower in str(food["id"]) or current_lower in food["name"].lower()
        ]
        return [
            app_commands.Choice(name=f"#{food['id']} • {food['name']}", value=food["id"])
            for food in matches[:25]
        ]

    @admin.command(name="เพิ่มเมนู", description="เพิ่มอาหารใหม่ลงในฐานข้อมูล")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(
        name="ชื่อเมนูอาหาร",
        category="หมวดหมู่ เช่น อาหารตามสั่ง",
        meal_period="มื้ออาหารที่เหมาะสม",
        price="ราคาโดยประมาณ",
        calories="พลังงานโดยประมาณ",
        spicy_level="ระดับความเผ็ด",
        description="รายละเอียดสั้น ๆ ของอาหาร",
        image_url="ลิงก์รูปภาพที่ขึ้นต้นด้วย https://",
        vegetarian="เป็นอาหารมังสวิรัติหรือไม่",
    )
    @app_commands.rename(
        name="ชื่อเมนู",
        category="หมวดหมู่",
        meal_period="มื้ออาหาร",
        price="ราคา",
        calories="แคลอรี",
        spicy_level="ความเผ็ด",
        description="รายละเอียด",
        image_url="ลิงก์รูป",
        vegetarian="มังสวิรัติ",
    )
    @app_commands.choices(meal_period=MEAL_CHOICES, spicy_level=SPICY_CHOICES)
    async def add_food(
        self,
        interaction: discord.Interaction,
        name: str,
        category: str,
        meal_period: app_commands.Choice[str],
        price: app_commands.Range[int, 0, 10000],
        calories: app_commands.Range[int, 0, 10000],
        spicy_level: app_commands.Choice[str],
        description: str,
        image_url: str = "",
        vegetarian: bool = False,
    ) -> None:
        if image_url and not image_url.startswith(("https://", "http://")):
            await interaction.response.send_message("ลิงก์รูปต้องขึ้นต้นด้วย `https://` หรือ `http://`", ephemeral=True)
            return
        try:
            await self.bot.database.add_food(  # type: ignore[attr-defined]
                name=name,
                category=category,
                meal_period=meal_period.value,
                price=price,
                calories=calories,
                spicy_level=spicy_level.value,
                description=description,
                image_url=image_url,
                is_vegetarian=vegetarian,
            )
        except sqlite3.IntegrityError:
            await interaction.response.send_message(f"มีเมนูชื่อ **{name}** อยู่แล้ว", ephemeral=True)
            return

        await interaction.response.send_message(
            embed=message_embed("✅ เพิ่มเมนูเรียบร้อย", f"เพิ่ม **{name}** ลงในฐานข้อมูลแล้ว", color=SUCCESS_COLOR),
            ephemeral=False,
        )

    @admin.command(name="แก้ไขเมนู", description="แก้ไขข้อมูลบางส่วนของเมนูเดิม")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(food_id="เลือกเมนูที่ต้องการแก้ไข กรอกชื่อหรือ ID เพื่อค้นหา")
    @app_commands.rename(
        food_id="เมนู",
        name="ชื่อใหม่",
        category="หมวดหมู่ใหม่",
        meal_period="มื้ออาหารใหม่",
        price="ราคาใหม่",
        calories="แคลอรีใหม่",
        spicy_level="ความเผ็ดใหม่",
        description="รายละเอียดใหม่",
        image_url="ลิงก์รูปใหม่",
        vegetarian="มังสวิรัติ",
    )
    @app_commands.choices(meal_period=MEAL_CHOICES, spicy_level=SPICY_CHOICES)
    async def edit_food(
        self,
        interaction: discord.Interaction,
        food_id: int,
        name: str | None = None,
        category: str | None = None,
        meal_period: app_commands.Choice[str] | None = None,
        price: app_commands.Range[int, 0, 10000] | None = None,
        calories: app_commands.Range[int, 0, 10000] | None = None,
        spicy_level: app_commands.Choice[str] | None = None,
        description: str | None = None,
        image_url: str | None = None,
        vegetarian: bool | None = None,
    ) -> None:
        if image_url and not image_url.startswith(("https://", "http://")):
            await interaction.response.send_message("ลิงก์รูปต้องขึ้นต้นด้วย `https://` หรือ `http://`", ephemeral=True)
            return

        food = await self.bot.database.get_food(food_id)  # type: ignore[attr-defined]
        if food is None:
            await interaction.response.send_message("ไม่พบเมนูนี้", ephemeral=True)
            return

        try:
            updated = await self.bot.database.update_food(  # type: ignore[attr-defined]
                food_id,
                name=name,
                category=category,
                meal_period=meal_period.value if meal_period else None,
                price=price,
                calories=calories,
                spicy_level=spicy_level.value if spicy_level else None,
                description=description,
                image_url=image_url,
                is_vegetarian=vegetarian,
            )
        except sqlite3.IntegrityError:
            await interaction.response.send_message("ชื่อเมนูใหม่นี้ซ้ำกับเมนูที่มีอยู่แล้ว", ephemeral=True)
            return

        if not updated:
            await interaction.response.send_message("คุณยังไม่ได้ระบุข้อมูลใหม่สำหรับแก้ไข", ephemeral=True)
            return
        await interaction.response.send_message(
            embed=message_embed("✅ แก้ไขเมนูเรียบร้อย", f"อัปเดตข้อมูลของ **#{food_id} • {food['name']}** แล้ว", color=SUCCESS_COLOR),
            ephemeral=True,
        )

    @edit_food.autocomplete("food_id")
    async def edit_food_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[int]]:
        return await self.food_autocomplete(interaction, current)

    @admin.command(name="ลบเมนู", description="ลบเมนูออกจากฐานข้อมูล พร้อมปุ่มยืนยันก่อนลบจริง")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(food_id="เลือกเมนูที่ต้องการลบ")
    @app_commands.rename(food_id="เมนู")
    async def delete_food(self, interaction: discord.Interaction, food_id: int) -> None:
        food = await self.bot.database.get_food(food_id)  # type: ignore[attr-defined]
        if food is None:
            await interaction.response.send_message("ไม่พบเมนูนี้", ephemeral=True)
            return
        view = DeleteConfirmView(database=self.bot.database, owner_id=interaction.user.id, food=food)  # type: ignore[attr-defined]
        embed = message_embed(
            "⚠️ ยืนยันการลบเมนู",
            f"คุณกำลังจะลบ **#{food['id']} • {food['name']}**\nรายการโปรดและประวัติที่เกี่ยวข้องจะถูกลบด้วย",
            color=DANGER_COLOR,
        )
        await interaction.response.send_message(embed=embed, view=view, ephemeral=False)

    @delete_food.autocomplete("food_id")
    async def delete_food_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[int]]:
        return await self.food_autocomplete(interaction, current)

    @admin.command(name="เปิดปิดเมนู", description="เปิดหรือปิดเมนูชั่วคราวโดยไม่ลบออกจากฐานข้อมูล")
    @app_commands.checks.has_permissions(manage_guild=True)
    @app_commands.describe(food_id="เลือกเมนูที่ต้องการเปิดหรือปิด")
    @app_commands.rename(food_id="เมนู")
    async def toggle_food(self, interaction: discord.Interaction, food_id: int) -> None:
        food = await self.bot.database.toggle_food_active(food_id)  # type: ignore[attr-defined]
        if food is None:
            await interaction.response.send_message("ไม่พบเมนูนี้", ephemeral=True)
            return
        status = "เปิดให้สุ่มแล้ว ✅" if food["is_active"] else "ปิดไม่ให้สุ่มชั่วคราวแล้ว ⛔"
        await interaction.response.send_message(
            embed=message_embed("อัปเดตสถานะเมนู", f"**#{food['id']} • {food['name']}**\n{status}", color=SUCCESS_COLOR),
            ephemeral=True,
        )

    @toggle_food.autocomplete("food_id")
    async def toggle_food_autocomplete(self, interaction: discord.Interaction, current: str) -> list[app_commands.Choice[int]]:
        return await self.food_autocomplete(interaction, current)

    @admin.command(name="เมนูทั้งหมด", description="ดูเมนูทั้งหมด รวมรายการที่ถูกปิดชั่วคราว")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def list_all_foods(self, interaction: discord.Interaction) -> None:
        foods = await self.bot.database.list_foods(active_only=False)  # type: ignore[attr-defined]
        pages = menu_pages(foods, title="🛠️ เมนูทั้งหมดสำหรับผู้ดูแล", show_status=True, per_page=6)
        view = PaginationView(owner_id=interaction.user.id, pages=pages) if len(pages) > 1 else None
        await interaction.response.send_message(embed=pages[0], view=view, ephemeral=True)

    @admin.command(name="เติมเมนูตัวอย่าง", description="เติมรายการตัวอย่างที่ขาดหายกลับเข้าฐานข้อมูล")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def seed_foods(self, interaction: discord.Interaction) -> None:
        added = await self.bot.database.seed_missing_foods()  # type: ignore[attr-defined]
        await interaction.response.send_message(
            embed=message_embed("🌱 เติมเมนูตัวอย่างเรียบร้อย", f"เพิ่มเมนูที่ขาดหายจำนวน **{added}** รายการ", color=SUCCESS_COLOR),
            ephemeral=True,
        )

    @admin.command(name="สถิติ", description="ดูภาพรวมข้อมูลของบอท")
    @app_commands.checks.has_permissions(manage_guild=True)
    async def stats(self, interaction: discord.Interaction) -> None:
        stats = await self.bot.database.stats()  # type: ignore[attr-defined]
        embed = message_embed("📊 สถิติบอทสุ่มอาหาร", "ภาพรวมข้อมูลที่บันทึกไว้ใน SQLite")
        embed.add_field(name="เมนูทั้งหมด", value=f"{stats['foods']:,}", inline=True)
        embed.add_field(name="เมนูที่เปิดใช้", value=f"{stats['active_foods']:,}", inline=True)
        embed.add_field(name="จำนวนการสุ่ม", value=f"{stats['randoms']:,}", inline=True)
        embed.add_field(name="รายการโปรด", value=f"{stats['favorites']:,}", inline=True)
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(AdminCog(bot))
