"""Channel designer: 1140 generated server designs with role hierarchy."""
import discord
from discord.ext import commands

from ..designs import (THEMES, VIBES, design_count, generate_design,
                       parse_design_id)
from ..helpers import admin_only, cfg, embed, err, info, ok
from ..presets import CHANNEL_STYLES, decorate_name

TIER_PERMISSIONS = {
    "administrator": discord.Permissions(administrator=True),
    "manage": discord.Permissions(
        manage_channels=True, manage_roles=True, manage_messages=True,
        manage_nicknames=True, kick_members=True, ban_members=True,
        moderate_members=True, mention_everyone=True, view_channel=True,
        send_messages=True, connect=True, speak=True),
    "moderate": discord.Permissions(
        manage_messages=True, manage_nicknames=True, kick_members=True,
        moderate_members=True, view_channel=True, send_messages=True,
        connect=True, speak=True),
    "vip": discord.Permissions(
        view_channel=True, send_messages=True, embed_links=True,
        attach_files=True, add_reactions=True, connect=True, speak=True,
        stream=True, use_external_emojis=True),
    "booster": discord.Permissions(
        view_channel=True, send_messages=True, embed_links=True,
        attach_files=True, add_reactions=True, connect=True, speak=True),
    "member": discord.Permissions(
        view_channel=True, send_messages=True, embed_links=True,
        attach_files=True, add_reactions=True, connect=True, speak=True),
}


def get_design(bot, guild_id, design_id):
    """Custom dashboard edit wins over the generated design."""
    custom = cfg(bot, guild_id).get("designer", {}).get(
        "custom_designs", {})
    if design_id in custom:
        return custom[design_id]
    theme, vibe = parse_design_id(design_id)
    return generate_design(theme, vibe) if theme else None


class Designer(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def apply_design(self, guild, design, replace=False,
                           keep_ids=()):
        """replace=True deletes old channels/categories not in the design
        and not in keep_ids (the ones selected to be saved).
        leo-data-* storage channels are never deleted."""
        """Create roles (hierarchy order) + categories/channels.
        Skips anything that already exists by name. Returns report lines."""
        created, skipped = [], []
        existing_roles = {r.name for r in guild.roles}
        staff_roles = []
        # create bottom-up so hierarchy positions stack correctly
        for role in reversed(design["roles"]):
            if role["name"] in existing_roles:
                skipped.append(f"role {role['name']}")
                found = discord.utils.get(guild.roles, name=role["name"])
                if role["tier"] in ("administrator", "manage", "moderate"):
                    staff_roles.append(found)
                continue
            made = await guild.create_role(
                name=role["name"],
                colour=discord.Colour(int(role["colour"], 16)),
                permissions=TIER_PERMISSIONS.get(role["tier"],
                                                 TIER_PERMISSIONS["member"]),
                hoist=role.get("hoist", False),
                mentionable=role["tier"] in ("administrator", "manage",
                                             "moderate"),
                reason=f"Leo design {design['id']}")
            created.append(f"role {made.mention}")
            if role["tier"] in ("administrator", "manage", "moderate"):
                staff_roles.append(made)
        existing_cats = {c.name for c in guild.categories}
        existing_chans = {c.name for c in guild.channels}
        for cat in design["categories"]:
            if cat["name"] in existing_cats:
                category = discord.utils.get(guild.categories,
                                             name=cat["name"])
                skipped.append(f"category {cat['name']}")
            else:
                overwrites = {}
                if cat.get("private"):
                    overwrites[guild.default_role] = discord.PermissionOverwrite(
                        view_channel=False)
                    for r in staff_roles:
                        if r is not None:
                            overwrites[r] = discord.PermissionOverwrite(
                                view_channel=True)
                category = await guild.create_category(
                    cat["name"], overwrites=overwrites,
                    reason=f"Leo design {design['id']}")
                created.append(f"category {cat['name']}")
            for ch in cat["channels"]:
                if ch["name"] in existing_chans:
                    skipped.append(ch["name"])
                    continue
                if ch["type"] == "voice":
                    await guild.create_voice_channel(ch["name"],
                                                     category=category)
                else:
                    await guild.create_text_channel(ch["name"],
                                                    category=category)
                created.append(f"  {ch['name']}")
        if replace:
            keep_names = {ch["name"] for cat in design["categories"]
                          for ch in cat["channels"]}
            keep_cats = {cat["name"] for cat in design["categories"]}
            keep = set(keep_ids or ())
            for channel in list(guild.channels):
                if channel.id in keep or channel.name in keep_names:
                    continue
                if channel.name.startswith("leo-data-"):
                    continue
                if isinstance(channel, discord.CategoryChannel):
                    if channel.name in keep_cats:
                        continue
                try:
                    await channel.delete(
                        reason=f"Leo design {design['id']} replace")
                    created.append(f"deleted {channel.name}")
                except discord.HTTPException:
                    skipped.append(f"could not delete {channel.name}")
        return created, skipped

    async def _apply_layout(self, guild, style):
        created = []
        for category_name, channels in CHANNEL_STYLES[style]:
            category = await guild.create_category(category_name)
            created.append(category_name)
            for name in channels:
                if "voice" in category_name.lower() or name.startswith(
                        ("🔊", "🎮・lobby", "🎯", "🎧", "🏟")):
                    await guild.create_voice_channel(name, category=category)
                else:
                    await guild.create_text_channel(name, category=category)
                created.append(f"  {name}")
        return created

    @commands.command(name="designs")
    async def designs_cmd(self, ctx, theme: str = None):
        """$designs [theme] — browse the 1000+ design catalogue."""
        if theme and theme.lower() in THEMES:
            theme = theme.lower()
            emoji = THEMES[theme][0]
            lines = [f"`{theme}-{vibe}`" for vibe in VIBES]
            return await ctx.send(embed=info(
                f"{emoji} {theme.upper()} DESIGNS",
                f"**{len(VIBES)}** vibes for this theme:\n"
                + " · ".join(lines)
                + f"\n\nPreview: `$design preview {theme}-classic`"
                + f"\nApply: `$design apply {theme}-classic`"))
        lines = [f"{THEMES[t][0]} **{t}**" for t in THEMES]
        await ctx.send(embed=info(
            "🎨 SERVER DESIGNS",
            f"**{design_count():,} designs** = {len(THEMES)} themes × "
            f"{len(VIBES)} vibes. Every design has a full role hierarchy "
            f"+ channels + private staff area.\n\n"
            + " · ".join(lines)
            + "\n\nBrowse: `$designs gaming`\n"
            "Preview: `$design preview gaming-fire`\n"
            "Apply: `$design apply gaming-fire`\n"
            "Edit any design on the dashboard → Designs page."))

    @commands.command(name="design")
    @admin_only()
    async def design_cmd(self, ctx, action: str = "list",
                         style: str = None, mode: str = None,
                         keep: commands.Greedy[discord.TextChannel] = None):
        """$design list | preview <id> | apply <id or old style>"""
        if action == "list" or style is None:
            return await self.designs_cmd(ctx)
        if action == "preview":
            design = get_design(self.bot, ctx.guild.id, style)
            if not design:
                return await ctx.send(embed=err(
                    "DESIGN", f"Unknown design `{style}`. Try `$designs`."))
            roles = "\n".join(
                f"{i + 1}. {r['name']} · #{r['colour']} · {r['tier']}"
                for i, r in enumerate(design["roles"]))
            cats = "\n".join(
                f"**{c['name']}**" + (" 🔒" if c.get("private") else "")
                + ": " + ", ".join(ch["name"] for ch in c["channels"])
                for c in design["categories"])
            return await ctx.send(embed=info(
                f"{design['emoji']} DESIGN {design['id'].upper()}"
                + (" (custom edited)" if design.get("custom") else ""),
                f"**Role hierarchy (top → bottom)**\n{roles}\n\n"
                f"**Channels**\n{cats}\n\n"
                f"Apply: `$design apply {design['id']} replace #keep-this` · "
                f"Edit on dashboard → Designs"))
        if action == "apply":
            design = get_design(self.bot, ctx.guild.id, style)
            if design:
                replace = (mode or "").lower() == "replace"
                keep_ids = [c.id for c in (keep or [])]
                if ctx.channel.id not in keep_ids:
                    keep_ids.append(ctx.channel.id)
                await ctx.send(embed=info(
                    "BUILDING DESIGN",
                    f"Applying **{design['id']}** — roles + hierarchy + "
                    f"channels."
                    + (" Old channels not saved will be **deleted**."
                       if replace else " Existing names are skipped…")))
                created, skipped = await self.apply_design(
                    ctx.guild, design, replace=replace, keep_ids=keep_ids)
                report = "\n".join(created[:40]) or "Nothing new created."
                if skipped:
                    report += f"\n\nSkipped {len(skipped)} existing."
                return await ctx.send(embed=ok(
                    f"DESIGN APPLIED · {design['id'].upper()}", report))
            if style in CHANNEL_STYLES:  # old channel-only styles
                created = await self._apply_layout(ctx.guild, style)
                return await ctx.send(embed=ok("LAYOUT APPLIED",
                                               "\n".join(created)))
            return await ctx.send(embed=err(
                "DESIGN", f"Unknown design `{style}`. Try `$designs`."))
        return await ctx.send(embed=err(
            "USAGE", "`$design list` · `$design preview <id>` · "
                     "`$design apply <id>`"))

    @commands.command(name="template")
    @admin_only()
    async def template_cmd(self, ctx, style: str):
        """$template <design-id> — apply a full server design."""
        await self.design_cmd(ctx, "apply", style)

    @commands.command(name="restyle")
    @admin_only()
    async def restyle_cmd(self, ctx, style: str,
                          channel: discord.TextChannel = None):
        """$restyle <style> [#channel] — decorate a channel name."""
        channel = channel or ctx.channel
        base = channel.name.split("・")[-1]
        new_name = decorate_name(style, base)
        await channel.edit(name=new_name)
        await ctx.send(embed=ok("RESTYLED", f"Renamed to **{new_name}**."))


async def setup(bot):
    await bot.add_cog(Designer(bot))
