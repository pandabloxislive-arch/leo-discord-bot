"""Anti-raid: join floods, new accounts, spam, mentions, links, lockdown."""
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timezone

import discord
from discord.ext import commands

from ..helpers import admin_only, cfg, embed, is_exempt, send_log

INVITE_RE = re.compile(r"(discord\.gg|discord\.com/invite|discordapp\.com/invite)/\S+", re.I)
LINK_RE = re.compile(r"https?://\S+", re.I)


class AntiRaid(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.joins = defaultdict(deque)     # guild_id -> join times
        self.messages = defaultdict(deque)  # (guild_id, user_id) -> times

    @commands.Cog.listener()
    async def on_member_join(self, member):
        guild = member.guild
        config = cfg(self.bot, guild.id)["antiraid"]
        if not config["enabled"] or member.bot:
            return
        if config["lockdown"]:
            try:
                await member.kick(reason="Leo lockdown active")
            except discord.HTTPException:
                pass
            return
        min_age = config["min_account_age_days"]
        if min_age:
            age_days = (datetime.now(timezone.utc) - member.created_at).days
            if age_days < min_age:
                try:
                    await member.kick(reason=f"Leo: account younger than {min_age}d")
                except discord.HTTPException:
                    pass
                await send_log(self.bot, guild, config["log_channel"],
                               "🛡 New Account Kicked",
                               f"{member.mention} account age {age_days}d < {min_age}d")
                return
        now = time.time()
        bucket = self.joins[guild.id]
        bucket.append(now)
        while bucket and bucket[0] < now - config["join_window_seconds"]:
            bucket.popleft()
        if len(bucket) >= config["join_rate_limit"]:
            config["lockdown"] = True
            await self.bot.store.save(guild.id)
            await send_log(self.bot, guild, config["log_channel"],
                           "🚨 Raid Detected — Lockdown ON",
                           f"{len(bucket)} joins in {config['join_window_seconds']}s. "
                           "New joins will be kicked. Use `$lockdown off` to lift.",
                           colour=0xE74C3C)

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or message.guild is None:
            return
        guild = message.guild
        config = cfg(self.bot, guild.id)["antiraid"]
        if not config["enabled"]:
            return
        if is_exempt(self.bot, guild, message.author.id):
            return
        if message.author.guild_permissions.manage_messages:
            return
        content = message.content or ""
        violation = None
        if config["block_invite_links"] and INVITE_RE.search(content):
            violation = "invite link"
        elif config["block_links"] and LINK_RE.search(content):
            violation = "link"
        elif len(message.mentions) + len(message.role_mentions) > config["mention_limit"]:
            violation = "mass mentions"
        now = time.time()
        bucket = self.messages[(guild.id, message.author.id)]
        bucket.append(now)
        while bucket and bucket[0] < now - config["spam_window_seconds"]:
            bucket.popleft()
        if len(bucket) > config["spam_messages"]:
            violation = violation or "message flood"
            bucket.clear()
            slow = config["auto_slowmode_seconds"]
            if slow and isinstance(message.channel, discord.TextChannel):
                try:
                    await message.channel.edit(slowmode_delay=slow)
                except discord.HTTPException:
                    pass
        if violation:
            try:
                await message.delete()
            except discord.HTTPException:
                pass
            await send_log(self.bot, guild, config["log_channel"],
                           "🛡 Anti-Raid Action",
                           f"{message.author.mention} in {message.channel.mention}: {violation}")

    @commands.command(name="lockdown")
    @admin_only()
    async def lockdown_cmd(self, ctx, state: str):
        """$lockdown on/off — kick new joins while active."""
        config = cfg(self.bot, ctx.guild.id)["antiraid"]
        if state not in ("on", "off"):
            return await ctx.send("Usage: `$lockdown on/off`")
        config["lockdown"] = state == "on"
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=embed("Lockdown",
                                   f"Lockdown is now **{'ON — new joins kicked' if config['lockdown'] else 'OFF'}**."))

    @commands.command(name="antiraid")
    @admin_only()
    async def antiraid_cmd(self, ctx, state: str = None):
        """$antiraid on/off — toggle anti-raid."""
        config = cfg(self.bot, ctx.guild.id)["antiraid"]
        if state in ("on", "off"):
            config["enabled"] = state == "on"
            await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=embed(
            "Anti-Raid",
            f"Enabled: **{config['enabled']}** · Lockdown: **{config['lockdown']}**\n"
            f"Join limit: {config['join_rate_limit']}/{config['join_window_seconds']}s · "
            f"Min account age: {config['min_account_age_days']}d\n"
            f"Mention limit: {config['mention_limit']} · "
            f"Invite links blocked: {config['block_invite_links']}"))


async def setup(bot):
    await bot.add_cog(AntiRaid(bot))
