"""Delegation: bot-owner-granted role authority.

Only the bot owner (BOT_OWNER_ID) grants/revokes. Delegates cannot
delegate or revoke anyone. The list is global, stored in the data-guild
storage layer under guild id 0. Owner and delegates can assign/remove and
reposition roles below Leo's top role even when their own top role is
lower; roles at/above Leo, @everyone and managed roles are hard-blocked.
Every bypass action is logged to the threat log channel where configured.
"""
from datetime import datetime, timezone

import discord
from discord.ext import commands

from ..helpers import cfg, embed, err, ok, send_log
from ..utils import can_manage_role


def delegate_ids(bot):
    return [d["user_id"] for d in bot.store.get(0).get("delegates", [])]


def is_delegate(bot, user_id):
    return int(user_id) in delegate_ids(bot)


def check_role_authority(bot, ctx, role):
    return can_manage_role(
        ctx.author.id, ctx.author.top_role.position, role.position,
        ctx.guild.me.top_role.position, bot.owner_id, delegate_ids(bot),
        is_everyone=role.is_default(), is_managed=role.managed)


async def log_bypass(bot, guild, actor, action, detail):
    config = cfg(bot, guild.id)["antinuke"]
    await send_log(bot, guild, config["threat_log_channel"],
                   "👑 Delegated Role Action",
                   f"**Who:** {actor.mention} (`{actor.id}`)\n"
                   f"**Action:** {action}\n**Detail:** {detail}\n"
                   f"**Guild:** {guild.name} (`{guild.id}`)")


class Delegation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _owner_only(self, ctx):
        return ctx.author.id == self.bot.owner_id

    @commands.command(name="delegate", aliases=["del"])
    async def delegate_cmd(self, ctx, user: discord.User):
        """$delegate @user — bot owner only."""
        if not self._owner_only(ctx):
            return await ctx.send("⛔ Only the bot owner can grant delegation.")
        records = self.bot.store.get(0).setdefault("delegates", [])
        if any(d["user_id"] == user.id for d in records):
            return await ctx.send(f"{user.mention} is already a delegate.")
        records.append({
            "user_id": user.id, "granted_by": ctx.author.id,
            "granted_at": datetime.now(timezone.utc).isoformat()})
        await self.bot.store.save(0)
        await ctx.send(f"👑 {user.mention} is now a Leo delegate. They can "
                       "manage roles below Leo's top role through the bot.")
        await log_bypass(self.bot, ctx.guild, ctx.author, "delegation granted",
                         f"Delegate: {user.mention} (`{user.id}`)")

    @commands.command(name="undelegate")
    async def undelegate_cmd(self, ctx, user: discord.User):
        """$undelegate @user — bot owner only."""
        if not self._owner_only(ctx):
            return await ctx.send("⛔ Only the bot owner can revoke delegation.")
        records = self.bot.store.get(0).setdefault("delegates", [])
        before = len(records)
        records[:] = [d for d in records if d["user_id"] != user.id]
        if len(records) == before:
            return await ctx.send(f"{user.mention} is not a delegate.")
        await self.bot.store.save(0)
        await ctx.send(f"🚫 Delegation revoked for {user.mention}.")
        await log_bypass(self.bot, ctx.guild, ctx.author, "delegation revoked",
                         f"Former delegate: {user.mention} (`{user.id}`)")

    @commands.command(name="delegates")
    async def delegates_cmd(self, ctx):
        """$delegates — list current delegates."""
        records = self.bot.store.get(0).get("delegates", [])
        if not records:
            return await ctx.send("No delegates. Bot owner can add with `$delegate @user`.")
        lines = [f"<@{d['user_id']}> — granted by <@{d['granted_by']}> "
                 f"on {d['granted_at'][:10]}" for d in records]
        await ctx.send(embed=embed("👑 Leo Delegates", "\n".join(lines)))

    async def _assign(self, ctx, member, role, add):
        allowed, reason = check_role_authority(self.bot, ctx, role)
        if not allowed:
            return await ctx.send(f"⛔ {reason}")
        # Regular members still need Manage Roles; owner/delegates bypass
        # only the hierarchy, through the bot.
        if reason == "below actor top role" and \
                not ctx.author.guild_permissions.manage_roles:
            return await ctx.send("⛔ You need the Manage Roles permission.")
        try:
            if add:
                await member.add_roles(role, reason=f"Leo: {ctx.author} ({reason})")
            else:
                await member.remove_roles(role, reason=f"Leo: {ctx.author} ({reason})")
        except discord.HTTPException as exc:
            return await ctx.send(f"⛔ Discord refused: {exc}")
        verb = "Gave" if add else "Removed"
        await ctx.send(f"✅ {verb} {role.mention} "
                       f"{'to' if add else 'from'} {member.mention}.")
        if reason in ("bot owner", "delegate"):
            await log_bypass(
                self.bot, ctx.guild, ctx.author,
                f"role {'assign' if add else 'remove'} via {reason} authority",
                f"Role: {role.mention} (position {role.position}) · "
                f"Target: {member.mention}")

    @commands.command(name="give")
    async def give_cmd(self, ctx, member: discord.Member, role: discord.Role):
        """$give @user @role — owner/delegates bypass own hierarchy."""
        await self._assign(ctx, member, role, add=True)

    @commands.command(name="take")
    async def take_cmd(self, ctx, member: discord.Member, role: discord.Role):
        """$take @user @role"""
        await self._assign(ctx, member, role, add=False)

    @commands.command(name="rolemove", aliases=["move"])
    async def rolemove_cmd(self, ctx, role: discord.Role, direction: str,
                           target: discord.Role):
        """$rolemove @role below @role — that's it. (above works too)"""
        direction = direction.lower()
        if direction not in ("below", "above"):
            return await ctx.send(embed=err(
                "USAGE", "`$rolemove @role below @role`"))
        if role == target:
            return await ctx.send(embed=err(
                "ROLEMOVE", "A role can't move relative to itself."))
        allowed, reason = check_role_authority(self.bot, ctx, role)
        if not allowed:
            return await ctx.send(embed=err("ACCESS DENIED", reason))
        if reason == "below actor top role" and \
                not ctx.author.guild_permissions.manage_roles:
            return await ctx.send(embed=err(
                "ACCESS DENIED", "You need the Manage Roles permission."))
        ceiling = ctx.guild.me.top_role.position
        # Desired slot: just under/over the target, never at/above Leo.
        if direction == "below":
            position = target.position - 1
            if role.position < target.position:
                position = target.position - 1
        else:
            position = target.position + 1
            if role.position > target.position:
                position = target.position
        position = max(1, min(position, ceiling - 1))
        try:
            await role.edit(position=position,
                            reason=f"Leo: {ctx.author} ({reason})")
        except discord.HTTPException as exc:
            return await ctx.send(embed=err("DISCORD REFUSED", str(exc)))
        await ctx.send(embed=ok(
            "ROLE MOVED",
            f"{role.mention} is now **{direction}** {target.mention} "
            f"(position {role.position})."))
        if reason in ("bot owner", "delegate"):
            await log_bypass(
                self.bot, ctx.guild, ctx.author,
                f"role move via {reason} authority",
                f"Role: {role.mention} {direction} {target.mention}")


async def setup(bot):
    await bot.add_cog(Delegation(bot))
