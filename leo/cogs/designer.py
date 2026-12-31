"""Channel designer: styled layouts, restyle, full server templates."""
import discord
from discord.ext import commands

from ..helpers import admin_only, embed
from ..presets import CHANNEL_STYLES, decorate_name


class Designer(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def _apply_layout(self, guild, style):
        created = []
        for category_name, channels in CHANNEL_STYLES[style]:
            category = await guild.create_category(category_name)
            created.append(category_name)
            for name in channels:
                if "voice" in category_name.lower() or name.startswith(("🔊", "🎮・lobby", "🎯", "🎧", "🏟")):
                    await guild.create_voice_channel(name, category=category)
                else:
                    await guild.create_text_channel(name, category=category)
                created.append(f"  {name}")
        return created

    @commands.command(name="design")
    @admin_only()
    async def design_cmd(self, ctx, action: str = "list", style: str = None):
        """$design list | $design apply <style>"""
        if action == "list" or style is None:
            lines = [f"**{name}** — {sum(len(c) for _, c in layout)} channels"
                     for name, layout in CHANNEL_STYLES.items()]
            return await ctx.send(embed=embed(
                "🎨 Channel Designer Styles",
                "\n".join(lines) + "\n\nApply: `$design apply <style>`"))
        if style not in CHANNEL_STYLES:
            return await ctx.send(f"Unknown style. Choose: {', '.join(CHANNEL_STYLES)}")
        await ctx.send(f"🎨 Building **{style}** layout…")
        created = await self._apply_layout(ctx.guild, style)
        await ctx.send(embed=embed("🎨 Layout Applied", "\n".join(created)))

    @commands.command(name="template")
    @admin_only()
    async def template_cmd(self, ctx, style: str):
        """$template <style> — apply a full server template preset."""
        if style not in CHANNEL_STYLES:
            return await ctx.send(f"Unknown style. Choose: {', '.join(CHANNEL_STYLES)}")
        await ctx.send(f"🏗 Applying **{style}** server template…")
        created = await self._apply_layout(ctx.guild, style)
        await ctx.send(embed=embed("🏗 Template Applied", "\n".join(created)))

    @commands.command(name="restyle")
    @admin_only()
    async def restyle_cmd(self, ctx, style: str, channel: discord.TextChannel = None):
        """$restyle <style> [#channel] — decorate a channel name."""
        channel = channel or ctx.channel
        base = channel.name.split("・")[-1]
        new_name = decorate_name(style, base)
        await channel.edit(name=new_name)
        await ctx.send(f"✨ Renamed to **{new_name}**.")


async def setup(bot):
    await bot.add_cog(Designer(bot))
