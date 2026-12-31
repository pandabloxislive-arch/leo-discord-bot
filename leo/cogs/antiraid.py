"""Anti-raid + Nuke-Guard-style message checker.

Message checker (ported from Nuke Guard 007): invite spam strikes, mass
mentions counting every repeat, mention bursts across messages, message
flooding, duplicate spam, safe-haven channels. Punishment: timeout (mute)
plus clearing the offender's recent messages.
"""
import re
import time
from collections import defaultdict, deque
from datetime import datetime, timedelta, timezone

import discord
from discord.ext import commands

from ..helpers import admin_only, cfg, embed, is_exempt, send_log

INVITE_RE = re.compile(
    r"(?:discord\.gg|discord\.com/invite|discordapp\.com/invite)/([\w-]+)", re.I)
LINK_RE = re.compile(r"https?://\S+", re.I)
MENTION_RE = re.compile(r"<@[!&]?\d+>")
CLEAR_HISTORY_SECONDS = 120


def pings_protected(content, protected_ids):
    """True if content directly @mentions any protected user id."""
    found = {int(i) for i in re.findall(r"<@!?(\d+)>", content or "")}
    return bool(found & set(protected_ids))


def count_mentions(content, mention_limit=5):
    """Every mention counts, even repeats of the same user (discord.py
    de-duplicates). @everyone/@here each count as a full mass mention."""
    content = content or ""
    everyone = len(re.findall(r"@(everyone|here)\b", content))
    return len(MENTION_RE.findall(content)) + everyone * mention_limit


def spam_reason(content, history, now, config, mention_burst=0, safe=False):
    """history: deque[(timestamp, content)]. Returns reason or None."""
    if count_mentions(content, config["mention_limit"]) >= config["mention_limit"]:
        return "Mass mention"
    if safe:  # safe haven: only mass mentions (and invites) enforced
        return None
    if mention_burst >= config["mention_burst_limit"]:
        return "Mention spam"
    fast = sum(1 for ts, _ in history
               if ts >= now - config["spam_window_seconds"])
    if fast >= config["spam_messages"]:
        return "Message flooding"
    text = re.sub(r"\s+", "", (content or "").lower())
    if text:
        dupes = sum(
            1 for ts, old in history
            if ts >= now - config["duplicate_window"]
            and re.sub(r"\s+", "", (old or "").lower()) == text)
        if dupes >= config["duplicate_limit"]:
            return "Duplicate spam"
    return None


class AntiRaid(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.joins = defaultdict(deque)
        self.recent = defaultdict(deque)
        self.invite_hits = defaultdict(deque)
        self.mention_hits = defaultdict(deque)
        self.bot_deleted = set()

    def _is_safe_channel(self, config, channel):
        ids = set(config.get("safe_channels") or [])
        if not ids:
            return False
        check = {channel.id, getattr(channel, "category_id", None)}
        parent = getattr(channel, "parent", None)
        if parent:
            check |= {parent.id, getattr(parent, "category_id", None)}
        return bool(check & ids)

    @staticmethod
    def _prune(bucket, window, now, key=lambda x: x):
        while bucket and key(bucket[0]) < now - window:
            bucket.popleft()

    async def _punish(self, member, reason, trigger, channel, config):
        cleared = 0
        try:
            async for msg in channel.history(limit=50):
                if msg.author.id == member.id and \
                        (datetime.now(timezone.utc) - msg.created_at).total_seconds() \
                        <= CLEAR_HISTORY_SECONDS:
                    self.bot_deleted.add(msg.id)
                    await msg.delete()
                    cleared += 1
        except discord.HTTPException:
            pass
        muted = False
        try:
            await member.timeout(timedelta(minutes=config["mute_minutes"]),
                                 reason=f"Leo message checker: {reason}")
            muted = True
        except discord.HTTPException:
            pass
        await send_log(
            self.bot, member.guild, config["log_channel"],
            f"🛡 Threat: {reason}",
            f"{member.mention} in {channel.mention}\n"
            f"Muted {config['mute_minutes']}m: **{muted}** · "
            f"cleared {cleared} message(s)\n"
            f"**Message:** {(trigger or '')[:300]}",
            colour=0xE74C3C)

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
        self._prune(bucket, config["join_window_seconds"], now)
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
        content = message.content or ""
        key = (guild.id, message.author.id)
        now = time.time()
        if config.get("ownerping", True):
            protected = {guild.owner_id, self.bot.owner_id} - {None}
            if (message.author.id not in protected
                    and not message.author.guild_permissions.administrator
                    and pings_protected(content, protected)):
                self.bot_deleted.add(message.id)
                try:
                    await message.delete()
                except discord.HTTPException:
                    pass
                hits = self.ownerping_hits[key]
                hits.append(now)
                self._prune(hits, 600, now)
                strikes = len(hits)
                limit = 2
                if strikes >= limit:
                    hits.clear()
                    muted = False
                    try:
                        await message.author.timeout(
                            timedelta(seconds=30),
                            reason="Leo: pinging the owner twice")
                        muted = True
                    except discord.HTTPException:
                        pass
                    try:
                        await message.channel.send(
                            f"{message.author.mention} 30 second timeout. "
                            f"Don't ping the owner — make a ticket instead.",
                            delete_after=15,
                            allowed_mentions=discord.AllowedMentions(
                                users=[message.author]))
                    except discord.HTTPException:
                        pass
                    await send_log(
                        self.bot, guild, config["log_channel"],
                        "🔕 Owner Ping Timeout",
                        f"{message.author.mention} in "
                        f"{message.channel.mention} · 30s timeout: "
                        f"**{muted}**\n>>> {content[:300]}",
                        colour=0xE74C3C)
                else:
                    try:
                        await message.channel.send(
                            f"{message.author.mention} don't ping the owner "
                            f"— ping staff instead. Next time: 30 second "
                            f"timeout.",
                            delete_after=8,
                            allowed_mentions=discord.AllowedMentions(
                                users=[message.author]))
                    except discord.HTTPException:
                        pass
                    await send_log(
                        self.bot, guild, config["log_channel"],
                        "🔕 Owner Ping Blocked",
                        f"{message.author.mention} in "
                        f"{message.channel.mention} · strike "
                        f"{strikes}/{limit}\n>>> {content[:300]}")
                return
        if is_exempt(self.bot, guild, message.author.id):
            return
        if message.author.guild_permissions.manage_messages:
            return
        safe = self._is_safe_channel(config, message.channel)
        history = self.recent[key]
        if not safe:
            history.append((now, content))
            self._prune(history, CLEAR_HISTORY_SECONDS, now, key=lambda x: x[0])
        if config["block_invite_links"] and INVITE_RE.search(content):
            self.bot_deleted.add(message.id)
            try:
                await message.delete()
            except discord.HTTPException:
                pass
            hits = self.invite_hits[key]
            hits.append(now)
            self._prune(hits, config["invite_window"], now)
            if len(hits) >= config["invite_limit"]:
                hits.clear()
                await self._punish(message.author, "Invite spam", content,
                                   message.channel, config)
            return
        if config["block_links"] and not safe and LINK_RE.search(content):
            self.bot_deleted.add(message.id)
            try:
                await message.delete()
            except discord.HTTPException:
                pass
            await send_log(self.bot, guild, config["log_channel"],
                           "🛡 Link Blocked",
                           f"{message.author.mention} in {message.channel.mention}")
            return
        n = count_mentions(content, config["mention_limit"])
        mh = self.mention_hits[key]
        if n and not safe:
            mh.append((now, n))
        self._prune(mh, config["mention_burst_window"], now, key=lambda x: x[0])
        burst = sum(c for _, c in mh)
        reason = spam_reason(content, history, now, config, burst, safe)
        if reason:
            mh.clear()
            if reason == "Message flooding":
                slow = config["auto_slowmode_seconds"]
                if slow and isinstance(message.channel, discord.TextChannel):
                    try:
                        await message.channel.edit(slowmode_delay=slow)
                    except discord.HTTPException:
                        pass
            await self._punish(message.author, reason, content,
                               message.channel, config)


    @commands.command(name="ownerping", aliases=["op"])
    @admin_only()
    async def ownerping_cmd(self, ctx, state: str = None):
        """$ownerping on/off — block normal members pinging the owner."""
        config = cfg(self.bot, ctx.guild.id)["antiraid"]
        if state and state.lower() in ("on", "off"):
            config["ownerping"] = state.lower() == "on"
            await self.bot.storage.save(ctx.guild.id)
        status = "ON 🔕" if config.get("ownerping", True) else "OFF"
        await ctx.send(embed=embed(
            "🔕 Owner Ping Protection",
            f"Status: **{status}**\n"
            f"Normal members pinging the server/bot owner: 1st time "
            f"deleted + warned to ping staff, 2nd time 30 second "
            f"timeout + told to make a ticket.\n"
            f"Only members with Administrator permission are exempt."))

    @commands.command(name="lockdown", aliases=["ld"])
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

    @commands.command(name="antiraid", aliases=["ar"])
    @admin_only()
    async def antiraid_cmd(self, ctx, state: str = None):
        """$antiraid on/off — toggle anti-raid + message checker."""
        config = cfg(self.bot, ctx.guild.id)["antiraid"]
        if state in ("on", "off"):
            config["enabled"] = state == "on"
            await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=embed(
            "Anti-Raid + Message Checker",
            f"Enabled: **{config['enabled']}** · Lockdown: **{config['lockdown']}**\n"
            f"Join limit: {config['join_rate_limit']}/{config['join_window_seconds']}s · "
            f"Min account age: {config['min_account_age_days']}d\n"
            f"Mentions: {config['mention_limit']}/message, "
            f"{config['mention_burst_limit']} burst · "
            f"Flood: {config['spam_messages']}/{config['spam_window_seconds']}s · "
            f"Duplicates: {config['duplicate_limit']}/{config['duplicate_window']}s\n"
            f"Invites: mute after {config['invite_limit']} · "
            f"Mute: {config['mute_minutes']}m · "
            f"Safe channels: {len(config['safe_channels'])}"))

    @commands.command(name="safechannel")
    @admin_only()
    async def safechannel_cmd(self, ctx, action: str = "list",
                              channel: discord.TextChannel = None):
        """$safechannel add/remove/list [#channel] — spam safe havens."""
        config = cfg(self.bot, ctx.guild.id)["antiraid"]
        channel = channel or ctx.channel
        if action == "add":
            if channel.id not in config["safe_channels"]:
                config["safe_channels"].append(channel.id)
            await self.bot.store.save(ctx.guild.id)
            return await ctx.send(f"🕊 {channel.mention} is now a spam safe haven.")
        if action == "remove":
            if channel.id in config["safe_channels"]:
                config["safe_channels"].remove(channel.id)
            await self.bot.store.save(ctx.guild.id)
            return await ctx.send(f"🛡 {channel.mention} is no longer a safe haven.")
        lines = [f"<#{cid}>" for cid in config["safe_channels"]] or ["None"]
        await ctx.send(embed=embed("🕊 Safe Channels", "\n".join(lines)))


async def setup(bot):
    await bot.add_cog(AntiRaid(bot))
