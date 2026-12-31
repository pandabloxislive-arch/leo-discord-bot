"""Shared Discord-side helpers for cogs."""
import discord
from discord.ext import commands

from .utils import bypasses_security

LEO_COLOUR = 0xF5A623


def cfg(bot, guild_id):
    return bot.store.get(guild_id)


def embed(title, description="", colour=LEO_COLOUR):
    return discord.Embed(title=title, description=description, colour=colour)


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
