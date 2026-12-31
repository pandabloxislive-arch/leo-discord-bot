"""Embed builder: Components V2 containers (banner, divider, styled text).

Posts the cute rulebook-style layout: accent-colour container, optional
banner and divider images, separator, markdown text displays and footer.
"""
import discord
from discord.ext import commands

from ..helpers import admin_only, embed
from ..utils import parse_colour

DEFAULT_COLOUR = 0xF7A8C4  # soft pink, like the reference design

TEMPLATES = {
    "rules": {
        "title": "📖 RULEBOOK",
        "intro": "Welcome to our cozy little corner of the internet! Please read "
                 "and follow these rules to keep **{server}** safe, kind, and "
                 "welcoming for everyone.",
        "sections": [
            ("♡ • **BE RESPECTFUL**",
             "Treat everyone with kindness and care. Bullying, harassment, or "
             "stirring up unnecessary drama won't be tolerated here."),
            ("✦ • **NO DISCRIMINATION**",
             "This is a safe space for everyone. Racism, homophobia, sexism, "
             "or hate speech of any kind is strictly prohibited."),
            ("ʚ • **RESPECT BOUNDARIES**",
             "Always respect others' comfort zones. Never pressure anyone into "
             "friendships, DMs, or sharing personal details."),
            ("☆ • **RESPECT PRIVACY**",
             "Never share anyone's personal info, photos, or private DMs "
             "without their clear permission."),
            ("✦ • **KEEP IT APPROPRIATE**",
             "Keep chats clean and comfortable for everyone — no NSFW content, "
             "suggestive images, or explicit conversations."),
            ("♡ • **NO SPAMMING**",
             "Please avoid flooding chats with repeated messages, excessive "
             "pings, or walls of emojis and stickers."),
            ("✧ • **NO UNWANTED ADVERTISING**",
             "Please ask staff first before promoting other servers, social "
             "accounts, or shops — in chats or DMs."),
            ("ʚ • **USE CHANNELS CORRECTLY**",
             "Keep conversations, media, and bot commands in their designated "
             "channels so the server stays neat and organized."),
            ("☆ • **LISTEN TO STAFF**",
             "Our moderators are here to keep things running smoothly. Please "
             "respect their decisions and reach out or report if anything "
             "comes up."),
            ("✦ • **HAVE FUN!**",
             "Say hi, make new friends, join in on chats, and enjoy your time "
             "here with us! ♡"),
        ],
        "footer": "🧸 {server} 💌",
    },
    "welcome": {
        "title": "✨ WELCOME",
        "intro": "Welcome to **{server}**! We're so happy you're here. "
                 "Take a moment to settle in and say hi.",
        "sections": [
            ("♡ • **START HERE**",
             "Read the rules, pick your roles, and introduce yourself so "
             "everyone can get to know you."),
            ("✦ • **BE KIND**",
             "Treat everyone with kindness and respect — that's what makes "
             "this community special."),
            ("☆ • **HAVE FUN!**",
             "Jump into chats, join events, and enjoy your time with us! ♡"),
        ],
        "footer": "🧸 {server} 💌",
    },
    "announcement": {
        "title": "📣 ANNOUNCEMENT",
        "intro": "Hey **{server}**, we have something to share with you!",
        "sections": [
            ("✦ • **THE NEWS**",
             "Edit this text with `$embed custom` to write your own "
             "announcement here."),
        ],
        "footer": "🧸 {server} 💌",
    },
}


def build_container(title, body, colour=DEFAULT_COLOUR, banner=None,
                    divider=None, footer=None):
    """Build a Components V2 LayoutView in the rulebook style."""
    children = []
    if banner:
        children.append(discord.ui.MediaGallery(
            discord.MediaGalleryItem(banner)))
    if divider:
        children.append(discord.ui.MediaGallery(
            discord.MediaGalleryItem(divider)))
    if banner or divider:
        children.append(discord.ui.Separator())
    children.append(discord.ui.TextDisplay(f"# {title}"))
    children.append(discord.ui.TextDisplay(body))
    if footer:
        children.append(discord.ui.Separator())
        children.append(discord.ui.TextDisplay(f"-# {footer}"))
    view = discord.ui.LayoutView(timeout=None)
    view.add_item(discord.ui.Container(*children, accent_colour=colour))
    return view


def template_body(template, server_name):
    lines = [template["intro"].format(server=server_name), ""]
    for heading, text in template["sections"]:
        lines.append(heading)
        lines.append(f"╰ {text}")
    return "\n".join(lines)


def parse_custom(text):
    """Parse 'Title | body | footer' into parts; body may use \\n lines."""
    parts = [p.strip() for p in text.split("|")]
    title = parts[0] if parts and parts[0] else "✨ EMBED"
    body = parts[1].replace("\\n", "\n") if len(parts) > 1 else ""
    footer = parts[2] if len(parts) > 2 and parts[2] else None
    return title, body, footer


class Embeds(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    def _banner_from(self, ctx, url):
        if url:
            return url
        for att in ctx.message.attachments:
            if att.content_type and att.content_type.startswith("image/"):
                return att.url
        return None

    @commands.command(name="embed")
    @admin_only()
    async def embed_cmd(self, ctx, action: str = "list",
                        channel: discord.TextChannel = None,
                        colour: str = None, *, rest: str = None):
        """$embed list | $embed rules/welcome/announcement [#channel] [#hex]
        [banner_url] | $embed custom [#channel] [#hex] Title | body | footer
        Attach an image to use it as the banner."""
        action = action.lower()
        if action == "list":
            lines = [f"**{name}** — {t['title']}"
                     for name, t in TEMPLATES.items()]
            return await ctx.send(embed=embed(
                "🎀 Embed Builder",
                "\n".join(lines) +
                "\n\nPost: `$embed rules #rules #f7a8c4`"
                "\nCustom: `$embed custom #general #f7a8c4 My Title | "
                "Line one\\nLine two | footer text`"
                "\nAttach an image to the command to use it as the banner."))
        target = channel or ctx.channel
        colour_value = parse_colour(colour) if colour else DEFAULT_COLOUR
        if colour and colour_value is None:
            return await ctx.send(
                f"Bad colour `{colour}`. Use a hex like `#f7a8c4`.")
        if action in TEMPLATES:
            template = TEMPLATES[action]
            banner = self._banner_from(
                ctx, rest.strip() if rest and rest.startswith("http") else None)
            view = build_container(
                template["title"],
                template_body(template, ctx.guild.name),
                colour_value, banner=banner,
                footer=template["footer"].format(server=ctx.guild.name))
        elif action == "custom":
            if not rest:
                return await ctx.send(
                    "Usage: `$embed custom #channel #hex Title | body | footer`")
            title, body, footer = parse_custom(rest)
            if not body:
                return await ctx.send(
                    "Add a body after the title: `Title | your text here`")
            view = build_container(title, body, colour_value,
                                   banner=self._banner_from(ctx, None),
                                   footer=footer)
        else:
            return await ctx.send(
                f"Unknown template. Choose: {', '.join(TEMPLATES)}, custom, list")
        await target.send(view=view)
        if target.id != ctx.channel.id:
            await ctx.send(f"🎀 Embed posted in {target.mention}.")


async def setup(bot):
    await bot.add_cog(Embeds(bot))
