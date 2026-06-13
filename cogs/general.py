from __future__ import annotations

import time

import discord
from discord import app_commands
from discord.ext import commands

from embeds import BRAND_COLOR, message_embed


class GeneralCog(commands.Cog):
    def __init__(self, bot: commands.Bot) -> None:
        self.bot = bot

    @app_commands.command(name="ช่วยเหลือ", description="ดูคำสั่งทั้งหมดของน้องเชฟพุดดิ้ง")
    async def help_command(self, interaction: discord.Interaction) -> None:
        embed = discord.Embed(
            title="🍮 คู่มือใช้งานน้องเชฟพุดดิ้ง",
            description=(
                "ช่วยคิดว่า **วันนี้กินอะไรดี** จากเมนู 100 รายการ พร้อมรูป ราคา "
                "แคลอรี และข้อมูลประกอบ\nคำตอบจะแสดงเฉพาะคุณ จึงใช้งานได้โดยไม่รบกวนห้องแชต"
            ),
            color=BRAND_COLOR,
        )
        embed.add_field(
            name="🚀 เริ่มใช้งานใน 3 ขั้นตอน",
            value=(
                "**1.** พิมพ์ `/สุ่มอาหาร` แล้วกดส่งเพื่อสุ่มจากทุกเมนู\n"
                "**2.** หากมีเงื่อนไข ให้เลือกหมวดหมู่ มื้ออาหาร งบประมาณ "
                "มังสวิรัติ หรือระดับความเผ็ดก่อนส่ง\n"
                "**3.** เมื่อได้เมนูแล้ว กดปุ่มใต้การ์ดเพื่อสุ่มใหม่หรือบันทึกไว้"
            ),
            inline=False,
        )
        embed.add_field(
            name="🎛️ วิธีใช้ตัวกรอง",
            value=(
                "ตัวกรองทุกข้อเป็นตัวเลือกและใช้ร่วมกันได้ เช่น "
                "`หมวดหมู่: อาหารใต้` + `งบไม่เกิน: 100`\n"
                "หากไม่พบเมนู แสดงว่าเงื่อนไขแคบเกินไป ให้ลองเพิ่มงบ "
                "หรือลดจำนวนตัวกรอง"
            ),
            inline=False,
        )
        embed.add_field(
            name="🖱️ ปุ่มใต้การ์ดอาหาร",
            value=(
                "`สุ่มใหม่` เปลี่ยนเมนูโดยใช้ตัวกรองเดิม\n"
                "`บันทึกเมนูโปรด` เพิ่มเมนูลงรายการโปรด "
                "และกดซ้ำเพื่อนำออก\n"
                "`ดูรายการโปรด` เปิดรายการที่คุณบันทึกไว้"
            ),
            inline=False,
        )
        embed.add_field(
            name="📚 คำสั่งอื่นที่ใช้งานได้",
            value=(
                "`/ค้นหาอาหาร` ค้นจากชื่อ หมวดหมู่ หรือคำในรายละเอียด\n"
                "`/เมนูทั้งหมด` ดูเมนูที่เปิดให้สุ่มทั้งหมด\n"
                "`/หมวดหมู่อาหาร` ดูหมวดหมู่ที่มีในระบบ\n"
                "`/เมนูโปรด` ดูรายการโปรดของคุณ\n"
                "`/ประวัติการสุ่ม` ดู 10 เมนูล่าสุดที่คุณสุ่มได้\n"
                "`/อันดับอาหาร` ดู 10 เมนูที่ถูกสุ่มเจอบ่อยที่สุด\n"
                "`/สถานะบอท` ตรวจสอบการทำงานและเวลาตอบสนอง"
            ),
            inline=False,
        )
        embed.add_field(
            name="🛠️ สำหรับผู้ดูแลเซิร์ฟเวอร์",
            value=(
                "ใช้กลุ่มคำสั่ง `/แอดมิน` เพื่อเพิ่ม แก้ไข ลบ เปิดหรือปิดเมนู "
                "ดูรายการทั้งหมด และดูสถิติ ผู้ใช้ต้องมีสิทธิ์ **Manage Server**"
            ),
            inline=False,
        )
        embed.set_footer(text="คำแนะนำ: เริ่มจาก /สุ่มอาหาร โดยไม่ใส่ตัวกรองก่อน")
        await interaction.response.send_message(embed=embed, ephemeral=True)

    @app_commands.command(name="สถานะบอท", description="ตรวจสอบสถานะการทำงานของบอท")
    async def status(self, interaction: discord.Interaction) -> None:
        latency_ms = round(self.bot.latency * 1000)
        uptime_seconds = max(0, int(time.time() - self.bot.started_at))  # type: ignore[attr-defined]
        hours, remainder = divmod(uptime_seconds, 3600)
        minutes, seconds = divmod(remainder, 60)
        embed = message_embed(
            "✅ น้องเชฟพุดดิ้งออนไลน์อยู่",
            f"🏓 Latency: **{latency_ms} ms**\n⏱️ เปิดทำงานมาแล้ว: **{hours} ชั่วโมง {minutes} นาที {seconds} วินาที**",
        )
        await interaction.response.send_message(embed=embed, ephemeral=True)


async def setup(bot: commands.Bot) -> None:
    await bot.add_cog(GeneralCog(bot))
