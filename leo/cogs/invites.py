"""Invite tracking with Sir's categories:
Total, Fakes (rejoins, bots, detected alts), Left, Net = Total - Fakes - Left.
Needs Manage Server permission to read invites.
"""
import discord
from discord.ext import commands

from ..defaults import invite_net
from ..helpers import admin_only, cfg, embed, send_log


class Invites(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.cache = {}  # guild_id -> {code: uses}

    async def _snapshot(self, guild):
        try:
            invites = await guild.invites()
        except discord.HTTPException:
            return {}
        return {inv.code: (inv.uses or 0, inv.inviter.id if inv.inviter else None)
                for inv in invites}

    @commands.Cog.listener()
    async def on_ready(self):
        for guild in self.bot.guilds:
            self.cache[guild.id] = await self._snapshot(guild)

    @commands.Cog.listener()
    async def on_guild_join(self, guild):
        self.cache[guild.id] = await self._snapshot(guild)

    @commands.Cog.listener()
    async def on_invite_create(self, invite):
        if invite.guild:
            self.cache.setdefault(invite.guild.id, {})[invite.code] = (
                invite.uses or 0, invite.inviter.id if invite.inviter else None)

    @commands.Cog.listener()
    async def on_invite_delete(self, invite):
        if invite.guild and invite.guild.id in self.cache:
            self.cache[invite.guild.id].pop(invite.code, None)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        guild = member.guild
        config = cfg(self.bot, guild.id)["invites"]
        if not config["enabled"]:
            return
        before = self.cache.get(guild.id, {})
        after = await self._snapshot(guild)
        self.cache[guild.id] = after
        inviter_id = None
        for code, (uses, inviter) in after.items():
            if uses > before.get(code, (0, None))[0]:
                inviter_id = inviter
                break
        seen = config["seen_members"]
        is_rejoin = member.id in seen
        if not is_rejoin:
            seen.append(member.id)
        # Detected alt heuristic: brand-new account joining via an invite.
        age_days = (member.joined_at - member.created_at).days if member.joined_at else 999
        is_fake = is_rejoin or member.bot or age_days < 1
        if inviter_id:
            entry = config["stats"].setdefault(
                str(inviter_id), {"total": 0, "fakes": 0, "left": 0})
            entry["total"] += 1
            if is_fake:
                entry["fakes"] += 1
            config["joined_via"][str(member.id)] = inviter_id
            self.bot.store.mark_dirty(guild.id)
        await send_log(
            self.bot, guild, config["log_channel"], "📨 Member Joined",
            f"{member.mention} joined"
            + (f" via <@{inviter_id}>'s invite" if inviter_id else " (invite unknown)")
            + (" · counted as **fake**" if is_fake and inviter_id else ""))

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        guild = member.guild
        config = cfg(self.bot, guild.id)["invites"]
        if not config["enabled"] or member.bot:
            return
        inviter_id = config["joined_via"].pop(str(member.id), None)
        if inviter_id:
            entry = config["stats"].setdefault(
                str(inviter_id), {"total": 0, "fakes": 0, "left": 0})
            entry["left"] += 1
            self.bot.store.mark_dirty(guild.id)
        await send_log(self.bot, guild, config["log_channel"], "📤 Member Left",
                       f"{member.mention} left"
                       + (f" (invited by <@{inviter_id}>)" if inviter_id else ""))

    @commands.command(name="invites", aliases=["inv"])
    async def invites_cmd(self, ctx, member: discord.Member = None):
        """$invites [@user] — Total / Fakes / Left / Net."""
        member = member or ctx.author
        config = cfg(self.bot, ctx.guild.id)["invites"]
        entry = config["stats"].get(str(member.id),
                                    {"total": 0, "fakes": 0, "left": 0})
        e = embed(f"📨 Invites · {member.display_name}")
        e.add_field(name="Total", value=str(entry["total"]))
        e.add_field(name="Fakes", value=str(entry["fakes"]))
        e.add_field(name="Left", value=str(entry["left"]))
        e.add_field(name="Net", value=str(invite_net(entry)))
        await ctx.send(embed=e)

    @commands.command(name="invitetop", aliases=["inviteleaderboard"])
    async def invitetop_cmd(self, ctx):
        config = cfg(self.bot, ctx.guild.id)["invites"]
        ranked = sorted(config["stats"].items(),
                        key=lambda kv: invite_net(kv[1]), reverse=True)[:10]
        if not ranked:
            return await ctx.send("No invite data yet.")
        lines = [f"**{i}.** <@{uid}> — Net **{invite_net(e)}** "
                 f"(Total {e['total']} · Fakes {e['fakes']} · Left {e['left']})"
                 for i, (uid, e) in enumerate(ranked, 1)]
        await ctx.send(embed=embed("🏆 Invite Leaderboard", "\n".join(lines)))

    @commands.command(name="invitereset")
    @admin_only()
    async def invitereset_cmd(self, ctx, member: discord.Member):
        config = cfg(self.bot, ctx.guild.id)["invites"]
        config["stats"].pop(str(member.id), None)
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(f"🧹 Invite stats reset for {member.mention}.")

    @commands.command(name="invitelog")
    @admin_only()
    async def invitelog_cmd(self, ctx, channel: discord.TextChannel):
        config = cfg(self.bot, ctx.guild.id)["invites"]
        config["log_channel"] = channel.id
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(f"📨 Invite log set to {channel.mention}.")


async def setup(bot):
    await bot.add_cog(Invites(bot))
