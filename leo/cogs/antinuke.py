"""Anti-nuke: audit-log based mass-action detection and punishment."""
import time
from collections import defaultdict, deque

import discord
from discord.ext import commands

from ..helpers import admin_only, cfg, embed, is_exempt, send_log

ACTION_KEYS = {
    discord.AuditLogAction.channel_delete: "channel_delete",
    discord.AuditLogAction.channel_create: "channel_create",
    discord.AuditLogAction.role_delete: "role_delete",
    discord.AuditLogAction.role_create: "role_create",
    discord.AuditLogAction.ban: "ban",
    discord.AuditLogAction.kick: "kick",
    discord.AuditLogAction.webhook_create: "webhook",
    discord.AuditLogAction.webhook_delete: "webhook",
    discord.AuditLogAction.bot_add: "bot_add",
}


class AntiNuke(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.events = defaultdict(deque)  # (guild_id, user_id, key) -> times

    def _record(self, guild_id, user_id, key, window):
        now = time.time()
        bucket = self.events[(guild_id, user_id, key)]
        bucket.append(now)
        while bucket and bucket[0] < now - window:
            bucket.popleft()
        return len(bucket)

    async def _punish(self, guild, member, reason, config):
        action = config["punishment"]
        try:
            if action == "ban":
                await guild.ban(member, reason=reason)
                return "banned"
            if action == "kick":
                await guild.kick(member, reason=reason)
                return "kicked"
            roles = [r for r in member.roles
                     if r != guild.default_role and not r.managed
                     and r < guild.me.top_role]
            if roles:
                await member.remove_roles(*roles, reason=reason)
            return "roles stripped"
        except discord.HTTPException:
            return "punishment failed (role hierarchy?)"

    @commands.Cog.listener()
    async def on_audit_log_entry_create(self, entry):
        guild = entry.guild
        key = ACTION_KEYS.get(entry.action)
        if key is None or entry.user is None:
            return
        config = cfg(self.bot, guild.id)["antinuke"]
        if not config["enabled"]:
            return
        if entry.user.id == self.bot.user.id:
            return
        if is_exempt(self.bot, guild, entry.user.id, config["whitelist"]):
            return
        # Delegates bypass punishment for role actions only; still logged.
        if key in ("role_create", "role_delete"):
            from .delegation import is_delegate
            if is_delegate(self.bot, entry.user.id):
                await send_log(
                    self.bot, guild, config["threat_log_channel"],
                    "👑 Delegate Role Action (anti-nuke exempt)",
                    f"{entry.user.mention} · {key} · guild {guild.name}")
                return
        count = self._record(guild.id, entry.user.id, key,
                              config["window_seconds"])
        threshold = config["thresholds"].get(key, 3)
        if count < threshold:
            return
        self.events[(guild.id, entry.user.id, key)].clear()
        member = guild.get_member(entry.user.id)
        reason = f"Leo anti-nuke: {count} x {key} in {config['window_seconds']}s"
        result = await self._punish(guild, member, reason, config) if member else "left guild"
        await send_log(
            self.bot, guild, config["threat_log_channel"],
            "🦁 Anti-Nuke Triggered",
            f"**User:** {entry.user.mention} (`{entry.user.id}`)\n"
            f"**Action:** {key} x{count} in {config['window_seconds']}s\n"
            f"**Result:** {result}", colour=0xE74C3C)

    @commands.command(name="antinuke", aliases=["an"])
    @admin_only()
    async def antinuke_cmd(self, ctx, state: str = None):
        """$antinuke on/off — toggle anti-nuke."""
        config = cfg(self.bot, ctx.guild.id)["antinuke"]
        if state in ("on", "off"):
            config["enabled"] = state == "on"
            await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=embed(
            "Anti-Nuke",
            f"Enabled: **{config['enabled']}** · Punishment: **{config['punishment']}**\n"
            f"Thresholds: `{config['thresholds']}`\n"
            f"Whitelist: {len(config['whitelist'])} users"))

    @commands.command(name="whitelist")
    @admin_only()
    async def whitelist_cmd(self, ctx, action: str, user: discord.User):
        """$whitelist add/remove @user"""
        config = cfg(self.bot, ctx.guild.id)["antinuke"]
        if action == "add" and user.id not in config["whitelist"]:
            config["whitelist"].append(user.id)
        elif action == "remove" and user.id in config["whitelist"]:
            config["whitelist"].remove(user.id)
        else:
            return await ctx.send("Usage: `$whitelist add/remove @user`")
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(f"✅ {user.mention} {action}ed {'to' if action == 'add' else 'from'} the anti-nuke whitelist.")


async def setup(bot):
    await bot.add_cog(AntiNuke(bot))
