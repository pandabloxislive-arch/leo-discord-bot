"""Moderation and utility commands, $ prefix, categorised help."""
import asyncio
import os
import re
import time
from datetime import timedelta

import discord
from discord.ext import commands, tasks

from ..helpers import admin_only, cfg, embed, err, info, ok, send_log
from ..utils import parse_colour, parse_duration

HELP_CATEGORIES = {
    "🛡 Security": ["$antinuke on/off", "$whitelist add/remove @user",
                    "$antiraid on/off", "$lockdown on/off",
                    "$safechannel add/remove/list", "$ownerping on/off"],
    "🔨 Moderation": ["$ban @user [reason]", "$kick @user [reason]",
                      "$timeout @user 10m [reason]", "$untimeout @user",
                      "$warn @user [reason]", "$warnings @user",
                      "$purge <amount>", "$slowmode <seconds>",
                      "$lock / $unlock", "$nick @user <name>"],
    "🎭 Roles": ["$role add/remove @user @role", "$give/$take @user @role",
                 "$rolemove @role below @role", "$rolecreate <name> [#colour]",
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

# ---------------- futuristic $help menu (Nuke Guard style) ----------------
HELP_COLORS = [0x00E5FF, 0x38BDF8, 0xFF4D7A, 0xFFC24A, 0xB44CFF, 0x39FFA0,
               0xFF8A3D, 0x2DD4BF, 0x818CF8, 0xF472B6, 0x4ADE80, 0xFB7185]
HELP_STOP = {"how", "do", "i", "to", "a", "an", "the", "someone", "me",
             "can", "you", "my", "is", "of", "on"}


def help_pages(prefix="$"):
    from ..dashboard import HELP_COMMANDS
    pages = [("🏠", "Home", [
        ("help [command|words]", "this menu · search, e.g. help mute someone"),
        ("ping", "bot latency"),
        ("dashboard", "web dashboard + help centre link"),
    ])]
    for category, rows in HELP_COMMANDS.items():
        emoji, _, title = category.partition(" ")
        pages.append((emoji, title,
                      [(cmd.lstrip("$"), desc) for cmd, desc in rows]))
    return pages


def _help_line(usage, desc, prefix="$"):
    return f"▸ `{prefix}{usage}` ⟶ {desc}"


def _hbar(n, total, width=14):
    k = max(1, round(width * (n + 1) / total)) if total else width
    return "▰" * k + "▱" * (width - k)


def help_embed(bot, idx, prefix="$"):
    pages = help_pages(prefix)
    emoji, title, rows = pages[idx]
    total = sum(len(r) for _, _, r in pages)
    color = discord.Color(HELP_COLORS[idx % len(HELP_COLORS)])
    if idx == 0:
        e = discord.Embed(
            title="◤ LEO // HELP ◢", color=color,
            description=f"Prefix `{prefix}` · **{len(pages) - 1}** modules · "
                        f"**{total}** commands\n"
                        "Tap a module below, or press **SEARCH**.\n"
                        f"`{prefix}help mute someone` also works.")
        if bot.user:
            e.set_thumbnail(url=bot.user.display_avatar.url)
    else:
        e = discord.Embed(
            title=f"{emoji} MODULE {idx:02d} // {title.upper()}",
            description="\n".join(_help_line(u, d, prefix) for u, d in rows),
            color=color)
    e.set_footer(text=f"{_hbar(idx, len(pages))}  {idx:02d}/{len(pages) - 1:02d} "
                      f"· {len(rows)} COMMANDS")
    return e


def help_search_lines(query, prefix="$"):
    q = query.strip().lstrip(prefix).lstrip("$")
    terms = [t for t in re.findall(r"\w+", q.lower()) if t not in HELP_STOP]
    scored = []
    for _emoji, title, rows in help_pages():
        for usage, desc in rows:
            hay = f"{usage} {desc} {title}".lower()
            score = sum(1 for t in terms
                        if t in hay or (len(t) > 3 and t[:4] in hay))
            if score:
                scored.append((score, _help_line(usage, desc, prefix)))
    scored.sort(key=lambda x: -x[0])
    return [line for _, line in scored[:8]]


def help_search_embed(query, prefix="$"):
    lines = help_search_lines(query, prefix)
    if not lines:
        return discord.Embed(
            title=f"◈ NO SIGNAL // \u201c{query[:60]}\u201d", color=0xFFC24A,
            description="Nothing matched. Try other words, or press **HOME** "
                        "to browse every module.")
    return discord.Embed(title=f"◈ SCAN RESULTS // \u201c{query[:60]}\u201d",
                         description="\n".join(lines), color=0x39FFA0)


class HelpSearchModal(discord.ui.Modal, title="⟡ SCAN THE COMMAND DATABASE"):
    query = discord.ui.TextInput(
        label="What do you want to do?",
        placeholder="mute someone, lock a channel, backup…", max_length=60)

    def __init__(self, view):
        super().__init__()
        self.hv = view

    async def on_submit(self, interaction):
        await interaction.response.edit_message(
            embed=help_search_embed(str(self.query), self.hv.prefix), view=self.hv)


class HelpView(discord.ui.View):
    """Module buttons (4 per row) + HOME / SEARCH / CLOSE / DASHBOARD.
    One message, edited in place, so the channel never floods."""

    def __init__(self, bot, author_id, dash_url=None, prefix="$"):
        super().__init__(timeout=240)
        self.bot, self.author_id, self.prefix = bot, author_id, prefix
        self.idx, self.message = 0, None
        self.mods = {}
        for k, (emoji, title, _rows) in enumerate(help_pages()):
            if k == 0:
                continue
            b = discord.ui.Button(label=title[:80], emoji=emoji,
                                  style=discord.ButtonStyle.secondary,
                                  row=(k - 1) // 4)
            b.callback = self._mk(k)
            self.mods[k] = b
            self.add_item(b)
        self.add_item(self._nav("HOME", "🏠",
                                discord.ButtonStyle.primary, self._home))
        self.add_item(self._nav("SEARCH", "🔍",
                                discord.ButtonStyle.success, self._search))
        self.add_item(self._nav("CLOSE", "✖️",
                                discord.ButtonStyle.danger, self._close))
        if dash_url:
            self.add_item(discord.ui.Button(label="DASHBOARD", emoji="🛰️",
                                            url=dash_url, row=4))

    def _nav(self, label, emoji, style, cb):
        b = discord.ui.Button(label=label, emoji=emoji, style=style, row=4)
        b.callback = cb
        return b

    def _mk(self, k):
        async def cb(interaction):
            await self._go(interaction, k)
        return cb

    async def interaction_check(self, interaction):
        if interaction.user.id != self.author_id:
            await interaction.response.send_message(
                "That menu isn't yours. Run `$help` yourself.", ephemeral=True)
            return False
        return True

    async def _go(self, interaction, idx):
        self.idx = idx
        for k, b in self.mods.items():
            b.style = discord.ButtonStyle.primary if k == idx \
                else discord.ButtonStyle.secondary
        await interaction.response.edit_message(
            embed=help_embed(self.bot, idx, self.prefix), view=self)

    async def _home(self, interaction):
        await self._go(interaction, 0)

    async def _search(self, interaction):
        await interaction.response.send_modal(HelpSearchModal(self))

    async def _close(self, interaction):
        self.stop()
        await interaction.response.defer()
        try:
            await interaction.delete_original_response()
        except discord.HTTPException:
            try:
                await interaction.message.delete()
            except discord.HTTPException:
                pass

    async def on_timeout(self):
        for item in self.children:
            if not isinstance(item, discord.ui.Button) or item.url is None:
                item.disabled = True
        if self.message:
            try:
                await self.message.edit(view=self)
            except discord.HTTPException:
                pass


def admin_roles(member):
    """Roles granting Administrator (the ones Discord timeout can't touch)."""
    return [r for r in member.roles
            if r.permissions.administrator and not r.managed
            and r != member.guild.default_role]


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.restore_loop.start()

    def cog_unload(self):
        self.restore_loop.cancel()

    async def _punish_owner_attempt(self, ctx, action):
        """Trying to ban/kick/mute the bot owner via Leo = roles stripped."""
        ceiling = ctx.guild.me.top_role.position
        roles = [r for r in ctx.author.roles
                 if r != ctx.guild.default_role and not r.managed
                 and r.position < ceiling]
        stripped = []
        if roles:
            try:
                await ctx.author.remove_roles(
                    *roles, reason=f"Leo: tried to {action} the bot owner")
                stripped = roles
            except discord.HTTPException:
                pass
        await ctx.send(embed=err(
            "ACCESS DENIED",
            f"Leo will never {action} the bot owner."
            + (f"\n👑 {ctx.author.mention} tried it — **{len(stripped)} "
               f"role(s) stripped**: "
               + ", ".join(r.name for r in stripped) if stripped else
               f"\n👑 {ctx.author.mention} tried it — no roles below "
               "Leo to strip.")))
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        await send_log(
            self.bot, ctx.guild, config.get("log_channel"),
            "👑 Owner Attack Blocked",
            f"{ctx.author.mention} tried to {action} the bot owner via Leo."
            + (f" Stripped: {', '.join(r.name for r in stripped)}"
               if stripped else ""),
            colour=0xE74C3C)

    @commands.Cog.listener()
    async def on_member_remove(self, member):
        """Snapshot roles so a kick/leave + rejoin restores them."""
        if member.bot:
            return
        role_ids = [r.id for r in member.roles
                    if r != member.guild.default_role and not r.managed]
        if not role_ids:
            return
        config = cfg(self.bot, member.guild.id)
        config["moderation"].setdefault("role_restore", {})[
            str(member.id)] = role_ids
        await self.bot.store.save(member.guild.id)

    @commands.Cog.listener()
    async def on_member_join(self, member):
        """Rejoin: give back the roles they had when they left/were kicked."""
        if member.bot:
            return
        config = cfg(self.bot, member.guild.id)
        saved = config["moderation"].get("role_restore", {}).pop(
            str(member.id), None)
        if not saved:
            return
        await self.bot.store.save(member.guild.id)
        ceiling = member.guild.me.top_role.position
        roles = [member.guild.get_role(rid) for rid in saved]
        roles = [r for r in roles if r is not None and not r.managed
                 and r.position < ceiling]
        if not roles:
            return
        try:
            await member.add_roles(
                *roles, reason="Leo: auto role restore on rejoin")
        except discord.HTTPException:
            return
        await send_log(
            self.bot, member.guild,
            config["moderation"].get("log_channel"),
            "♻️ Roles Restored on Rejoin",
            f"{member.mention} rejoined — restored "
            + ", ".join(r.name for r in roles),
            colour=0x2ECC71)

    @commands.Cog.listener()
    async def on_member_ban(self, guild, user):
        """Bot owner banned anywhere Leo is: auto-unban + strip banner."""
        if user.id != self.bot.owner_id:
            return
        try:
            await guild.unban(user, reason="Leo: bot owner auto-unban")
        except discord.HTTPException:
            return
        banner = None
        try:
            async for entry in guild.audit_logs(
                    limit=5, action=discord.AuditLogAction.ban):
                if entry.target and entry.target.id == user.id:
                    banner = entry.user
                    break
        except discord.HTTPException:
            pass
        stripped = []
        if banner is not None and banner.id != self.bot.user.id:
            member = guild.get_member(banner.id)
            if member is not None:
                ceiling = guild.me.top_role.position
                roles = [r for r in member.roles
                         if r != guild.default_role and not r.managed
                         and r.position < ceiling]
                if roles:
                    try:
                        await member.remove_roles(
                            *roles,
                            reason="Leo: banned the bot owner, roles stripped")
                        stripped = roles
                    except discord.HTTPException:
                        pass
        config = cfg(self.bot, guild.id)["moderation"]
        await send_log(
            self.bot, guild, config.get("log_channel"),
            "👑 Owner Auto-Unbanned",
            f"<@{user.id}> was banned"
            + (f" by {banner.mention}" if banner else "")
            + " — unbanned instantly."
            + (f" Stripped {len(stripped)} role(s) from the banner: "
               + ", ".join(r.name for r in stripped) if stripped else ""),
            colour=0xE74C3C)

    @tasks.loop(seconds=15)
    async def restore_loop(self):
        """Give stripped Administrator roles back when the mute ends."""
        for guild in list(self.bot.guilds):
            try:
                config = cfg(self.bot, guild.id)["moderation"]
                pending = config.get("pending_role_restores") or []
                due = [x for x in pending if x["restore_at"] <= time.time()]
                if not due:
                    continue
                changed = False
                for item in due:
                    member = guild.get_member(item["user_id"])
                    if member is None:
                        try:
                            member = await guild.fetch_member(item["user_id"])
                        except discord.HTTPException:
                            member = None
                    if member is None:
                        continue  # keep pending, retry next loop
                    roles = [guild.get_role(rid) for rid in item["role_ids"]]
                    roles = [r for r in roles if r is not None
                             and r not in member.roles]
                    try:
                        if roles:
                            await member.add_roles(
                                *roles,
                                reason="Leo: mute over, admin restored")
                    except discord.HTTPException as exc:
                        print(f"role restore failed {guild.id} "
                              f"{item['user_id']}: {exc}")
                        continue  # keep pending, retry next loop
                    pending.remove(item)
                    changed = True
                    await send_log(
                        self.bot, guild, config.get("log_channel"),
                        "♻️ Admin Role Restored",
                        f"{member.mention} ⟶ "
                        f"{', '.join(r.mention for r in roles) or 'already back'}")
                if changed:
                    config["pending_role_restores"] = pending
                    await self.bot.store.save(guild.id)
            except Exception as exc:  # never let the loop die
                print(f"restore_loop error: {exc!r}")

    @restore_loop.before_loop
    async def _before_restore(self):
        await self.bot.wait_until_ready()

    async def _log(self, ctx, title, description):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        await send_log(self.bot, ctx.guild, config["log_channel"], title, description)

    @commands.command(name="help", aliases=["h"])
    async def help_cmd(self, ctx, *, query: str = None):
        """$help [words] — futuristic help menu, or search commands."""
        prefix = cfg(self.bot, ctx.guild.id).get("prefix") or "$" \
            if ctx.guild else "$"
        if query:
            return await ctx.send(embed=help_search_embed(query, prefix))
        dashboard = os.environ.get("DASHBOARD_URL", "").rstrip("/")
        dash_url = f"{dashboard}/help" if dashboard else None
        view = HelpView(self.bot, ctx.author.id, dash_url, prefix)
        view.message = await ctx.send(embed=help_embed(self.bot, 0, prefix), view=view)

    @commands.command(name="dashboard", aliases=["dash"])
    async def dashboard_cmd(self, ctx):
        """$dashboard — web dashboard + help centre link."""
        dashboard = os.environ.get("DASHBOARD_URL", "").rstrip("/")
        if not dashboard:
            return await ctx.send(embed=err("DASHBOARD", "Dashboard URL is not configured."))
        await ctx.send(embed=embed(
            "🛰 Leo Dashboard",
            f"**Dashboard:** {dashboard}\n**Help Centre:** {dashboard}/help"))

    @commands.command(name="ping", aliases=["latency"])
    async def ping_cmd(self, ctx):
        await ctx.send(embed=info("PONG", f"Latency **{round(self.bot.latency * 1000)}ms**"))

    @commands.command(name="prefix")
    @admin_only()
    async def prefix_cmd(self, ctx, new: str = None):
        """$prefix [new|reset] — show or change Leo's prefix here."""
        config = cfg(self.bot, ctx.guild.id)
        current = config.get("prefix") or "$"
        if new is None:
            return await ctx.send(embed=info(
                "PREFIX", f"Current prefix: `{current}`\n"
                f"Change: `{current}prefix !` · reset: `{current}prefix reset`"))
        if new.lower() == "reset":
            config["prefix"] = "$"
            await self.bot.store.save(ctx.guild.id)
            return await ctx.send(embed=ok("PREFIX RESET", "Prefix is now `$`"))
        if len(new) > 3 or any(c in new for c in " @#"):
            return await ctx.send(embed=err(
                "PREFIX", "Prefix must be 1-3 characters, no spaces/@/#."))
        config["prefix"] = new
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=ok(
            "PREFIX UPDATED", f"Prefix is now `{new}` — try `{new}help`"))

    @commands.command(name="ban", aliases=["b"])
    @commands.has_permissions(ban_members=True)
    async def ban_cmd(self, ctx, member: discord.Member, *, reason="No reason given"):
        if member.id == self.bot.owner_id:
            return await self._punish_owner_attempt(ctx, "ban")
        await member.ban(reason=f"{ctx.author}: {reason}")
        await ctx.send(embed=ok("BANNED", f"{member.mention} ⟶ {reason}"))
        await self._log(ctx, "Ban", f"{member.mention} by {ctx.author.mention}: {reason}")

    @commands.command(name="kick", aliases=["k"])
    @commands.has_permissions(kick_members=True)
    async def kick_cmd(self, ctx, member: discord.Member, *, reason="No reason given"):
        if member.id == self.bot.owner_id:
            return await self._punish_owner_attempt(ctx, "kick")
        await member.kick(reason=f"{ctx.author}: {reason}")
        await ctx.send(embed=ok("KICKED", f"{member.mention} ⟶ {reason}"))
        await self._log(ctx, "Kick", f"{member.mention} by {ctx.author.mention}: {reason}")

    @commands.command(name="timeout", aliases=["mute", "to", "m"])
    @commands.has_permissions(moderate_members=True)
    async def timeout_cmd(self, ctx, member: discord.Member, duration: str,
                          *, reason="No reason given"):
        if member.id == self.bot.owner_id:
            return await self._punish_owner_attempt(ctx, "mute")
        seconds = parse_duration(duration)
        if not seconds or seconds > 28 * 86400:
            return await ctx.send(embed=err("USAGE", "`$to @user 5min/2h/7d [reason]` · max 28d"))
        stripped = []
        if member.guild_permissions.administrator:
            # Discord can't timeout an Administrator: a higher-role mod
            # strips the admin roles, mutes, Leo restores them after.
            higher = (ctx.author.id in (ctx.guild.owner_id, self.bot.owner_id)
                      or ctx.author.top_role > member.top_role)
            if not higher:
                return await ctx.send(embed=err(
                    "ACCESS DENIED",
                    f"{member.mention} has Administrator and your role "
                    f"isn't higher than theirs."))
            if ctx.guild.me.top_role <= member.top_role:
                return await ctx.send(embed=err(
                    "ROLE TOO LOW",
                    f"Drag Leo's role above {member.mention}'s top role "
                    f"so I can strip and restore their admin roles."))
            stripped = admin_roles(member)
            if stripped:
                await member.remove_roles(
                    *stripped, reason=f"Leo: admin stripped for mute by {ctx.author}")
        await member.timeout(timedelta(seconds=seconds), reason=reason)
        note = ""
        if stripped:
            config = cfg(self.bot, ctx.guild.id)["moderation"]
            pending = config.setdefault("pending_role_restores", [])
            pending[:] = [x for x in pending if x["user_id"] != member.id]
            pending.append({"user_id": member.id,
                            "role_ids": [r.id for r in stripped],
                            "restore_at": time.time() + seconds})
            await self.bot.store.save(ctx.guild.id)
            note = (f"\nAdmin role(s) stripped: "
                    f"{', '.join(r.mention for r in stripped)} — "
                    f"auto-restored when the mute ends.")
        await ctx.send(embed=ok("MUTED", f"{member.mention} ⟶ **{duration}** · {reason}{note}"))
        await self._log(ctx, "Timeout", f"{member.mention} {duration} by {ctx.author.mention}: {reason}{note}")

    @commands.command(name="untimeout", aliases=["unmute", "uto", "um"])
    @commands.has_permissions(moderate_members=True)
    async def untimeout_cmd(self, ctx, member: discord.Member):
        await member.timeout(None)
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        pending = config.get("pending_role_restores") or []
        mine = [x for x in pending if x["user_id"] == member.id]
        note = ""
        if mine:
            roles = [ctx.guild.get_role(rid) for x in mine
                     for rid in x["role_ids"]]
            roles = [r for r in roles if r is not None]
            if roles:
                await member.add_roles(*roles, reason="Leo: unmuted early, admin restored")
                note = f" Admin role(s) restored: {', '.join(r.mention for r in roles)}."
            config["pending_role_restores"] = [
                x for x in pending if x["user_id"] != member.id]
            await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=ok("UNMUTED", f"{member.mention} can speak again.{note}"))

    @commands.command(name="warn", aliases=["w"])
    @commands.has_permissions(moderate_members=True)
    async def warn_cmd(self, ctx, member: discord.Member, *, reason="No reason given"):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        warns = config["warns"].setdefault(str(member.id), [])
        warns.append({"by": ctx.author.id, "reason": reason})
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=ok("WARNED", f"{member.mention} · warning **#{len(warns)}** ⟶ {reason}"))
        await self._log(ctx, "Warn", f"{member.mention} by {ctx.author.mention}: {reason}")

    @commands.command(name="warnings", aliases=["warns"])
    @commands.has_permissions(moderate_members=True)
    async def warnings_cmd(self, ctx, member: discord.Member):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        warns = config["warns"].get(str(member.id), [])
        if not warns:
            return await ctx.send(embed=info("WARNINGS", f"{member.mention} has no warnings."))
        lines = [f"{i + 1}. {w['reason']} — by <@{w['by']}>" for i, w in enumerate(warns)]
        await ctx.send(embed=embed(f"Warnings · {member.display_name}", "\n".join(lines)))

    @commands.command(name="purge", aliases=["clear", "p"])
    @commands.has_permissions(manage_messages=True)
    async def purge_cmd(self, ctx, amount: int):
        amount = max(1, min(amount, 500))
        deleted = await ctx.channel.purge(limit=amount + 1)
        await ctx.send(embed=ok("PURGED", f"Deleted **{len(deleted) - 1}** messages."), delete_after=5)

    @commands.command(name="slowmode", aliases=["sm"])
    @commands.has_permissions(manage_channels=True)
    async def slowmode_cmd(self, ctx, seconds: int):
        await ctx.channel.edit(slowmode_delay=max(0, min(seconds, 21600)))
        await ctx.send(embed=ok("SLOWMODE", f"Set to **{seconds}s**."))

    @commands.command(name="lock", aliases=["l"])
    @commands.has_permissions(manage_channels=True)
    async def lock_cmd(self, ctx, channel: discord.TextChannel = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=False)
        await ctx.send(embed=ok("LOCKED", f"{channel.mention} is locked."))

    @commands.command(name="unlock", aliases=["ul"])
    @commands.has_permissions(manage_channels=True)
    async def unlock_cmd(self, ctx, channel: discord.TextChannel = None):
        channel = channel or ctx.channel
        await channel.set_permissions(ctx.guild.default_role, send_messages=None)
        await ctx.send(embed=ok("UNLOCKED", f"{channel.mention} is unlocked."))

    @commands.command(name="nick", aliases=["n"])
    @commands.has_permissions(manage_nicknames=True)
    async def nick_cmd(self, ctx, member: discord.Member, *, name: str = None):
        await member.edit(nick=name)
        await ctx.send(embed=ok("NICKNAME", f"Updated for {member.mention}."))

    @commands.command(name="role")
    async def role_cmd(self, ctx, action: str, member: discord.Member, role: discord.Role):
        # Owner/delegates bypass their own hierarchy below Leo's ceiling.
        delegation = self.bot.get_cog("Delegation")
        if action == "add":
            await delegation._assign(ctx, member, role, add=True)
        elif action == "remove":
            await delegation._assign(ctx, member, role, add=False)
        else:
            await ctx.send(embed=err("USAGE", "`$role add/remove @user @role`"))

    @commands.command(name="rolecreate", aliases=["rc"])
    @commands.has_permissions(manage_roles=True)
    async def rolecreate_cmd(self, ctx, name: str, colour: str = None):
        parsed = parse_colour(colour) if colour else None
        role = await ctx.guild.create_role(
            name=name, colour=discord.Colour(parsed) if parsed else discord.Colour.default())
        await ctx.send(embed=ok("ROLE CREATED", f"{role.mention}"))

    @commands.command(name="userinfo", aliases=["ui"])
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

    @commands.command(name="serverinfo", aliases=["si"])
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

    @commands.command(name="avatar", aliases=["av"])
    async def avatar_cmd(self, ctx, member: discord.Member = None):
        member = member or ctx.author
        e = embed(f"🖼 {member.display_name}")
        e.set_image(url=member.display_avatar.url)
        await ctx.send(embed=e)


async def setup(bot):
    await bot.add_cog(Moderation(bot))
