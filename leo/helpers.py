"""Shared Discord-side helpers for cogs."""
import discord
from discord.ext import commands

from .utils import bypasses_security

LEO_COLOUR = 0x00E5FF  # futuristic cyan


def cfg(bot, guild_id):
    return bot.store.get(guild_id)


def embed(title, description="", colour=LEO_COLOUR):
    """Futuristic Leo embed: bracketed title, system footer."""
    clean = title.strip()
    if not clean.startswith("◤"):
        clean = f"◤ {clean} ◢"
    e = discord.Embed(title=clean, description=description, colour=colour)
    e.set_footer(text="LEO // SYSTEM ONLINE")
    return e


def ok(title, description=""):
    return embed(f"✅ {title}", description, colour=0x39FFA0)


def err(title, description=""):
    return embed(f"⛔ {title}", description, colour=0xFF4D7A)


def info(title, description=""):
    return embed(f"◈ {title}", description, colour=LEO_COLOUR)


async def send_log(bot, guild, channel_id, title, description, colour=LEO_COLOUR):
    if not channel_id:
        return
    channel = guild.get_channel(int(channel_id))
    if channel is not None:
        try:
            await channel.send(embed=embed(title, description, colour))
        except discord.HTTPException:
            pass


def is_exempt(bot, guild, user_id, whitelist=()):
    return bypasses_security(user_id, guild.owner_id, bot.owner_id, whitelist)


def admin_only():
    async def predicate(ctx):
        if ctx.author.id == ctx.bot.owner_id:
            return True
        return ctx.author.guild_permissions.administrator
    return commands.check(predicate)
