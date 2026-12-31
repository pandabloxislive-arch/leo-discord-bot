"""Role styles: palettes, gradient-look sets, restyle, bulk apply."""
import discord
from discord.ext import commands

from ..helpers import admin_only, embed
from ..presets import GRADIENT_RAMPS, ROLE_PALETTES
from ..utils import parse_colour


class RoleStyles(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    @commands.command(name="rolestyle")
    @admin_only()
    async def rolestyle_cmd(self, ctx, action: str = "list", palette: str = None):
        """$rolestyle list | $rolestyle create <palette>"""
        if action == "list" or palette is None:
            lines = [f"**{name}** — " + ", ".join(r for r, _ in roles)
                     for name, roles in ROLE_PALETTES.items()]
            lines += ["", "**Gradient ramps:** " + ", ".join(GRADIENT_RAMPS)]
            return await ctx.send(embed=embed("🎭 Role Style Palettes", "\n".join(lines)))
        if palette not in ROLE_PALETTES:
            return await ctx.send(f"Unknown palette. Choose: {', '.join(ROLE_PALETTES)}")
        created = []
        for name, hex_colour in ROLE_PALETTES[palette]:
            role = await ctx.guild.create_role(
                name=name, colour=discord.Colour(parse_colour(hex_colour)),
                hoist=True, mentionable=True)
            created.append(role.mention)
        await ctx.send(embed=embed(f"🎭 {palette.title()} Roles Created",
                                   " ".join(created)))

    @commands.command(name="gradient")
    @admin_only()
    async def gradient_cmd(self, ctx, name: str, ramp: str = "violet"):
        """$gradient <name> <ramp> — gradient-look role set."""
        if ramp not in GRADIENT_RAMPS:
            return await ctx.send(f"Unknown ramp. Choose: {', '.join(GRADIENT_RAMPS)}")
        created = []
        for i, hex_colour in enumerate(GRADIENT_RAMPS[ramp], 1):
            role = await ctx.guild.create_role(
                name=f"{name} {i}", colour=discord.Colour(parse_colour(hex_colour)),
                hoist=True)
            created.append(role.mention)
        await ctx.send(embed=embed(f"🌈 Gradient: {name}", " ".join(created)))

    @commands.command(name="rolecolour", aliases=["rolecolor"])
    @commands.has_permissions(manage_roles=True)
    async def rolecolour_cmd(self, ctx, role: discord.Role, colour: str):
        """$rolecolour @role #hex"""
        parsed = parse_colour(colour)
        if parsed is None:
            return await ctx.send("Usage: `$rolecolour @role #ff8800`")
        await role.edit(colour=discord.Colour(parsed))
        await ctx.send(f"🎨 {role.mention} recoloured.")

    @commands.command(name="rolerename")
    @commands.has_permissions(manage_roles=True)
    async def rolerename_cmd(self, ctx, role: discord.Role, *, name: str):
        await role.edit(name=name)
        await ctx.send(f"✏️ Role renamed to **{name}**.")

    @commands.command(name="bulkstyle")
    @admin_only()
    async def bulkstyle_cmd(self, ctx, palette: str):
        """$bulkstyle <palette> — recolour existing roles through a palette."""
        if palette not in ROLE_PALETTES:
            return await ctx.send(f"Unknown palette. Choose: {', '.join(ROLE_PALETTES)}")
        colours = [parse_colour(c) for _, c in ROLE_PALETTES[palette]]
        roles = [r for r in ctx.guild.roles
                 if r != ctx.guild.default_role and not r.managed
                 and r < ctx.guild.me.top_role]
        changed = 0
        for i, role in enumerate(roles):
            try:
                await role.edit(colour=discord.Colour(colours[i % len(colours)]))
                changed += 1
            except discord.HTTPException:
                pass
        await ctx.send(f"🎨 Restyled {changed} roles with the **{palette}** palette.")


async def setup(bot):
    await bot.add_cog(RoleStyles(bot))
