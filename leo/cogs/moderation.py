"""Moderation and utility commands, $ prefix, categorised help."""
import os
from datetime import timedelta

import discord
from discord.ext import commands

from ..helpers import cfg, embed, send_log
from ..utils import parse_colour, parse_duration

HELP_CATEGORIES = {
    "🛡 Security": ["$antinuke on/off", "$whitelist add/remove @user",
                    "$antiraid on/off", "$lockdown on/off",
                    "$safechannel add/remove/list"],
    "🔨 Moderation": ["$ban @user [reason]", "$kick @user [reason]",
                      "$timeout @user 10m [reason]", "$untimeout @user",
                      "$warn @user [reason]", "$warnings @user",
                      "$purge <amount>", "$slowmode <seconds>",
                      "$lock / $unlock", "$nick @user <name>"],
    "🎭 Roles": ["$role add/remove @user @role", "$give/$take @user @role",
                 "$rolemove @role <position>", "$rolecreate <name> [#colour]",
                 "$rolestyle list/create <palette>", "$gradient <name> <ramp>",
                 "$rolecolour @role #hex", "$bulkstyle <palette>"],
    "🎨 Designer": ["$design list", "$design apply <style>",
                    "$restyle <style> [#channel]", "$template <style>"],
    "🎀 Embeds": ["$embed list", "$embed rules/welcome/announcement [#channel] [#hex]",
                  "$embed custom [#channel] [#hex] Title | body | footer"],
    "🎫 Tickets": ["$ticketpanel", "$ticketsetup @role #category #log"],
    "📨 Invites": ["$invites [@user]", "$invitetop", "$invitereset @user"],
    "💬 Messages": ["$messages [@user]", "$msgtop", "$channelstats",
                    "$snipe [n]", "$editsnipe [n]", "$clearsnipe"],
    "💾 Backup": ["$backup create", "$backup list",
                  "$backup preview [id]", "$backup restore [id]"],
    "👑 Delegation": ["$delegate @user (bot owner)", "$undelegate @user (bot owner)",
                    "$delegates"],
    "ℹ Utility": ["$ping", "$userinfo [@user]", "$serverinfo",
                   "$avatar [@user]", "$help"],
}


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _log(self, ctx, title, description):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        await send_log(self.bot, ctx.guild, config["log_channel"], title, description)

    @commands.command(name="help")
    async def help_cmd(self, ctx):
        from .embeds import build_container
        sections = []
        for category, lines in HELP_CATEGORIES.items():
            sections.append(f"**{category}**")
            sections.extend(f"╰ `{line}`" for line in lines)
            sections.append("")
        dashboard = os.environ.get("DASHBOARD_URL", "").rstrip("/")
        footer = (f"🦁 Full help centre: {dashboard}/help" if dashboard
                  else "🦁 Leo · prefix $")
        view = build_container("🦁 LEO HELP CENTRE",
                               "\n".join(sections).strip(),
                               colour=0x00E5FF, footer=footer)
        await ctx.send(view=view)

    @commands.command(name="ping")
    async def ping_cmd(self, ctx):
        await ctx.send(f"🏓 Pong! {round(self.bot.latency * 1000)}ms")

    @commands.command(name="ban")
    @commands.has_permissions(ban_members=True)
    async def ban_cmd(self, ctx, member: discord.Member, *, reason="No reason given"):
        await member.ban(reason=f"{ctx.author}: {reason}")
        await ctx.send(f"🔨 Banned {member.mention} — {reason}")
        await self._log(ctx, "Ban", f"{member.mention} by {ctx.author.mention}: {reason}")

    @commands.command(name="kick")
    @commands.has_permissions(kick_members=True)
    async def kick_cmd(self, ctx, member: discord.Member, *, reason="No reason given"):
        await member.kick(reason=f"{ctx.author}: {reason}")
        await ctx.send(f"👢 Kicked {member.mention} — {reason}")
        await self._log(ctx, "Kick", f"{member.mention} by {ctx.author.mention}: {reason}")

    @commands.command(name="timeout", aliases=["mute"])
    @commands.has_permissions(moderate_members=True)
    async def timeout_cmd(self, ctx, member: discord.Member, duration: str,
                          *, reason="No reason given"):
        seconds = parse_duration(duration)
        if not seconds or seconds > 28 * 86400:
            return await ctx.send("Usage: `$timeout @user 10m/2h/7d [reason]` (max 28d)")
        await member.timeout(timedelta(seconds=seconds), reason=reason)
        await ctx.send(f"🔇 Timed out {member.mention} for {duration} — {reason}")
        await self._log(ctx, "Timeout", f"{member.mention} {duration} by {ctx.author.mention}: {reason}")

    @commands.command(name="untimeout", aliases=["unmute"])
    @commands.has_permissions(moderate_members=True)
    async def untimeout_cmd(self, ctx, member: discord.Member):
        await member.timeout(None)
        await ctx.send(f"🔊 Timeout removed for {member.mention}")

    @commands.command(name="warn")
    @commands.has_permissions(moderate_members=True)
    async def warn_cmd(self, ctx, member: discord.Member, *, reason="No reason given"):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        warns = config["warns"].setdefault(str(member.id), [])
        warns.append({"by": ctx.author.id, "reason": reason})
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(f"⚠️ Warned {member.mention} (#{len(warns)}) — {reason}")
        await self._log(ctx, "Warn", f"{member.mention} by {ctx.author.mention}: {reason}")

    @commands.command(name="warnings")
    @commands.has_permissions(moderate_members=True)
    async def warnings_cmd(self, ctx, member: discord.Member):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        warns = config["warns"].get(str(member.id), [])
        if not warns:
            return await ctx.send(f"{member.mention} has no warnings.")
        lines = [f"{i + 1}. {w['reason']} — by <@{w['by']}>" for i, w in enumerate(warns)]
        await ctx.send(embed=embed(f"Warnings · {member.display_name}", "\n".join(lines)))

    @commands.command(name="purge", aliases=["clear"])
    @commands.has_permissions(manage_messages=True)
    async def purge_cmd(self, ctx, amount: int):
        amount = max(1, min(amount, 500))
        deleted = await ctx.channel.purge(limit=amount + 1)
        await ctx.send(f"🧹 Deleted {len(deleted) - 1} messages.", delete_after=5)

    @commands.command(name="slowmode")
    @commands.has_permissions(manage_channels=True)
    async def slowmode_cmd(self, ctx, seconds: int):
        await ctx.channel.edit(slowmode_delay=max(0, min(seconds, 21600)))
        await ctx.send(f"🐌 Slowmode set to {seconds}s.")

    @commands.command(name="lock")
    @commands.has_permissions(manage_channels=True)
    async def lock_cmd(self, ctx, channel: discord.TextChannel = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send(f"🔒 {channel.mention} locked.")

    @commands.command(name="unlock")
    @commands.has_permissions(manage_channels=True)
    async def unlock_cmd(self, ctx, channel: discord.TextChannel = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send(f"🔓 {channel.mention} unlocked.")

    @commands.command(name="nick")
    @commands.has_permissions(manage_nicknames=True)
    async def nick_cmd(self, ctx, member: discord.Member, *, name: str = None):
        await member.edit(nick=name)
        await ctx.send(f"✏️ Nickname updated for {member.mention}.")

    @commands.command(name="role")
    async def role_cmd(self, ctx, action: str, member: discord.Member, role: discord.Role):
        # Owner/delegates bypass their own hierarchy below Leo's ceiling.
        delegation = self.bot.get_cog("Delegation")
        if action == "add":
            await delegation._assign(ctx, member, role, add=True)
        elif action == "remove":
            await delegation._assign(ctx, member, role, add=False)
        else:
            await ctx.send("Usage: `$role add/remove @user @role`")

    @commands.command(name="rolecreate")
    @commands.has_permissions(manage_roles=True)
    async def rolecreate_cmd(self, ctx, name: str, colour: str = None):
        parsed = parse_colour(colour) if colour else None
        role = await ctx.guild.create_role(
            name=name, colour=discord.Colour(parsed) if parsed else discord.Colour.default())
        await ctx.send(f"🎭 Created role {role.mention}.")

    @commands.command(name="userinfo")
    async def userinfo_cmd(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        e = embed(f"👤 {member.display_name}")
        e.set_thumbnail(url=member.display_avatar.url)
        e.add_field(name="ID", value=str(member.id))
        e.add_field(name="Joined", value=f"<t:{int(member.joined_at.timestamp())}:R>")
        e.add_field(name="Account created",
                    value=f"<t:{int(member.created_at.timestamp())}:R>")
        e.add_field(name="Roles", value=", ".join(r.mention for r in member.roles[1:]) or "None",
                    inline=False)
        await ctx.send(embed=e)

    @commands.command(name="serverinfo")
    async def serverinfo_cmd(self, ctx):
        guild = ctx.guild
        e = embed(f"🏰 {guild.name}")
        if guild.icon:
            e.set_thumbnail(url=guild.icon.url)
        e.add_field(name="Members", value=str(guild.member_count))
        e.add_field(name="Channels", value=str(len(guild.channels)))
        e.add_field(name="Roles", value=str(len(guild.roles)))
        e.add_field(name="Owner", value=f"<@{guild.owner_id}>")
        e.add_field(name="Created", value=f"<t:{int(guild.created_at.timestamp())}:R>")
        await ctx.send(embed=e)

    @commands.command(name="avatar")
    async def avatar_cmd(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        e = embed(f"🖼 {member.display_name}")
        e.set_image(url=member.display_avatar.url)
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
