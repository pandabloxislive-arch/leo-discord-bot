"""Moderation and utility commands, $ prefix, categorised help."""
import os
import re
from datetime import timedelta

import discord
from discord.ext import commands

from ..helpers import cfg, embed, send_log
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

# ---------------- futuristic $help menu (Nuke Guard style) ----------------
HELP_COLORS = [0x00E5FF, 0x38BDF8, 0xFF4D7A, 0xFFC24A, 0xB44CFF, 0x39FFA0,
               0xFF8A3D, 0x2DD4BF, 0x818CF8, 0xF472B6, 0x4ADE80, 0xFB7185]
HELP_STOP = {"how", "do", "i", "to", "a", "an", "the", "someone", "me",
             "can", "you", "my", "is", "of", "on"}


def help_pages():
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


def _help_line(usage, desc):
    return f"▸ `${usage}` ⟶ {desc}"


def _hbar(n, total, width=14):
    k = max(1, round(width * (n + 1) / total)) if total else width
    return "▰" * k + "▱" * (width - k)


def help_embed(bot, idx):
    pages = help_pages()
    emoji, title, rows = pages[idx]
    total = sum(len(r) for _, _, r in pages)
    color = discord.Color(HELP_COLORS[idx % len(HELP_COLORS)])
    if idx == 0:
        e = discord.Embed(
            title="◤ LEO // HELP ◢", color=color,
            description=f"Prefix `$` · **{len(pages) - 1}** modules · "
                        f"**{total}** commands\n"
                        "Tap a module below, or press **SEARCH**.\n"
                        "`$help mute someone` also works.")
        if bot.user:
            e.set_thumbnail(url=bot.user.display_avatar.url)
    else:
        e = discord.Embed(
            title=f"{emoji} MODULE {idx:02d} // {title.upper()}",
            description="\n".join(_help_line(u, d) for u, d in rows),
            color=color)
    e.set_footer(text=f"{_hbar(idx, len(pages))}  {idx:02d}/{len(pages) - 1:02d} "
                      f"· {len(rows)} COMMANDS")
    return e


def help_search_lines(query):
    q = query.strip().lstrip("$")
    terms = [t for t in re.findall(r"\w+", q.lower()) if t not in HELP_STOP]
    scored = []
    for _emoji, title, rows in help_pages():
        for usage, desc in rows:
            hay = f"{usage} {desc} {title}".lower()
            score = sum(1 for t in terms
                        if t in hay or (len(t) > 3 and t[:4] in hay))
            if score:
                scored.append((score, _help_line(usage, desc)))
    scored.sort(key=lambda x: -x[0])
    return [line for _, line in scored[:8]]


def help_search_embed(query):
    lines = help_search_lines(query)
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
            embed=help_search_embed(str(self.query)), view=self.hv)


class HelpView(discord.ui.View):
    """Module buttons (4 per row) + HOME / SEARCH / CLOSE / DASHBOARD.
    One message, edited in place, so the channel never floods."""

    def __init__(self, bot, author_id, dash_url=None):
        super().__init__(timeout=240)
        self.bot, self.author_id = bot, author_id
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
            embed=help_embed(self.bot, idx), view=self)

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


class Moderation(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _log(self, ctx, title, description):
        config = cfg(self.bot, ctx.guild.id)["moderation"]
        await send_log(self.bot, ctx.guild, config["log_channel"], title, description)

    @commands.command(name="help")
    async def help_cmd(self, ctx, *, query: str = None):
        """$help [words] — futuristic help menu, or search commands."""
        if query:
            return await ctx.send(embed=help_search_embed(query))
        dashboard = os.environ.get("DASHBOARD_URL", "").rstrip("/")
        dash_url = f"{dashboard}/help" if dashboard else None
        view = HelpView(self.bot, ctx.author.id, dash_url)
        view.message = await ctx.send(embed=help_embed(self.bot, 0), view=view)

    @commands.command(name="dashboard")
    async def dashboard_cmd(self, ctx):
        """$dashboard — web dashboard + help centre link."""
        dashboard = os.environ.get("DASHBOARD_URL", "").rstrip("/")
        if not dashboard:
            return await ctx.send("Dashboard URL is not configured.")
        await ctx.send(embed=embed(
            "🛰 Leo Dashboard",
            f"**Dashboard:** {dashboard}\n**Help Centre:** {dashboard}/help"))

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
