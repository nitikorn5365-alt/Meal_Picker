from __future__ import annotations

from typing import Any

import discord

from database import Database
from embeds import DANGER_COLOR, SUCCESS_COLOR, food_card_payload, menu_pages, message_embed


class OwnerOnlyView(discord.ui.View):
    def __init__(self, owner_id: int, *, timeout: float = 180) -> None:
        super().__init__(timeout=timeout)
        self.owner_id = owner_id

    async def interaction_check(self, interaction: discord.Interaction) -> bool:
        if interaction.user.id == self.owner_id:
            return True
        await interaction.response.send_message(
            "ปุ่มชุดนี้เป็นของคนที่เรียกคำสั่ง กรุณาใช้ `/สุ่มอาหาร` เพื่อเปิดการ์ดของตัวเองนะ 🍮",
            ephemeral=True,
        )
        return False


class FoodCardView(OwnerOnlyView):
    def __init__(
        self,
        *,
        database: Database,
        owner_id: int,
        food: dict[str, Any],
        filters: dict[str, Any],
    ) -> None:
        super().__init__(owner_id, timeout=300)
        self.database = database
        self.food = food
        self.filters = filters

    @discord.ui.button(label="สุ่มใหม่", emoji="🎲", style=discord.ButtonStyle.primary)
    async def reroll(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        await interaction.response.defer()
        food = await self.database.random_food(**self.filters, exclude_id=self.food["id"])
        if food is None:
            await interaction.followup.send("ไม่พบเมนูที่ตรงกับตัวกรองนี้", ephemeral=True)
            return

        self.food = food
        await self.database.record_random(interaction.user.id, food["id"])
        embed, image_file = food_card_payload(food, rerolled=True)
        attachments = [image_file] if image_file is not None else []
        await interaction.edit_original_response(
            embed=embed,
            attachments=attachments,
            view=self,
        )

    @discord.ui.button(label="บันทึกเมนูโปรด", emoji="❤️", style=discord.ButtonStyle.success)
    async def favorite(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        saved = await self.database.toggle_favorite(interaction.user.id, self.food["id"])
        if saved:
            text = f"บันทึก **{self.food['name']}** ลงรายการโปรดแล้ว ❤️"
        else:
            text = f"นำ **{self.food['name']}** ออกจากรายการโปรดแล้ว"
        await interaction.response.send_message(text, ephemeral=True)

    @discord.ui.button(label="ดูรายการโปรด", emoji="📌", style=discord.ButtonStyle.secondary)
    async def show_favorites(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        foods = await self.database.get_user_favorites(interaction.user.id)
        embeds = menu_pages(foods, title="❤️ เมนูโปรดของคุณ", per_page=5)
        await interaction.response.send_message(embed=embeds[0], ephemeral=True)


class PaginationView(OwnerOnlyView):
    def __init__(self, *, owner_id: int, pages: list[discord.Embed]) -> None:
        super().__init__(owner_id, timeout=240)
        self.pages = pages
        self.current_page = 0
        self._update_buttons()

    def _update_buttons(self) -> None:
        self.previous.disabled = self.current_page <= 0
        self.next.disabled = self.current_page >= len(self.pages) - 1

    @discord.ui.button(label="ก่อนหน้า", emoji="⬅️", style=discord.ButtonStyle.secondary)
    async def previous(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        self.current_page = max(0, self.current_page - 1)
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current_page], view=self)

    @discord.ui.button(label="ถัดไป", emoji="➡️", style=discord.ButtonStyle.secondary)
    async def next(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        self.current_page = min(len(self.pages) - 1, self.current_page + 1)
        self._update_buttons()
        await interaction.response.edit_message(embed=self.pages[self.current_page], view=self)


class DeleteConfirmView(OwnerOnlyView):
    def __init__(self, *, database: Database, owner_id: int, food: dict[str, Any]) -> None:
        super().__init__(owner_id, timeout=60)
        self.database = database
        self.food = food

    @discord.ui.button(label="ยืนยันการลบ", emoji="🗑️", style=discord.ButtonStyle.danger)
    async def confirm(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        deleted = await self.database.delete_food(self.food["id"])
        self.stop()
        for child in self.children:
            child.disabled = True
        if deleted:
            embed = message_embed(
                "✅ ลบเมนูเรียบร้อย",
                f"ลบ **#{self.food['id']} • {self.food['name']}** ออกจากฐานข้อมูลแล้ว",
                color=SUCCESS_COLOR,
            )
        else:
            embed = message_embed("ไม่พบเมนู", "เมนูอาจถูกลบไปก่อนหน้านี้แล้ว", color=DANGER_COLOR)
        await interaction.response.edit_message(embed=embed, view=self)

    @discord.ui.button(label="ยกเลิก", emoji="✖️", style=discord.ButtonStyle.secondary)
    async def cancel(self, interaction: discord.Interaction, _: discord.ui.Button) -> None:
        self.stop()
        for child in self.children:
            child.disabled = True
        await interaction.response.edit_message(
            embed=message_embed("ยกเลิกแล้ว", "ไม่มีการลบเมนูออกจากฐานข้อมูล"),
            view=self,
        )
