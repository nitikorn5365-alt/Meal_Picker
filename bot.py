from __future__ import annotations

import logging
import time

import discord
from discord import app_commands
from discord.ext import commands

from config import load_settings
from database import Database
from myserver import HealthServer

EXTENSIONS = ("cogs.food", "cogs.admin", "cogs.general")


class FoodBot(commands.Bot):
    def __init__(self) -> None:
        self.settings = load_settings()
        intents = discord.Intents.default()
        super().__init__(command_prefix="!", intents=intents, help_command=None)
        self.database = Database(self.settings.database_path)
        self.health_server = HealthServer()
        self.started_at = time.time()

    async def setup_hook(self) -> None:
        await self.database.connect()
        await self.database.initialize()
        await self.health_server.start()

        for extension in EXTENSIONS:
            await self.load_extension(extension)

        if self.settings.guild_id is not None and not self.settings.sync_global:
            guild = discord.Object(id=self.settings.guild_id)
            self.tree.copy_global_to(guild=guild)
            synced = await self.tree.sync(guild=guild)
            logging.info("Synced %s guild commands to guild %s", len(synced), self.settings.guild_id)
        else:
            synced = await self.tree.sync()
            logging.info("Synced %s global commands", len(synced))

    async def close(self) -> None:
        await self.health_server.close()
        await self.database.close()
        await super().close()


bot = FoodBot()


@bot.event
async def on_ready() -> None:
    if bot.user is None:
        return
    await bot.change_presence(
        activity=discord.Game(name=bot.settings.bot_status),
        status=discord.Status.online,
    )
    logging.info("Logged in as %s (%s)", bot.user, bot.user.id)


@bot.tree.error
async def on_app_command_error(
    interaction: discord.Interaction,
    error: app_commands.AppCommandError,
) -> None:
    if isinstance(error, app_commands.MissingPermissions):
        message = "คำสั่งนี้ใช้ได้เฉพาะผู้ที่มีสิทธิ์ **Manage Server** เท่านั้น"
    elif isinstance(error, app_commands.CommandOnCooldown):
        message = f"กรุณารออีก {error.retry_after:.1f} วินาที แล้วลองใหม่"
    else:
        logging.exception("Unhandled application command error", exc_info=error)
        message = "เกิดข้อผิดพลาดระหว่างทำงาน กรุณาลองใหม่อีกครั้ง"

    if interaction.response.is_done():
        await interaction.followup.send(message, ephemeral=True)
    else:
        await interaction.response.send_message(message, ephemeral=True)


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
    )
    bot.run(bot.settings.token, log_handler=None)


if __name__ == "__main__":
    main()
