"""Tickets: panel, button open, claim, close with transcript."""
import io

import discord
from discord.ext import commands

from ..helpers import admin_only, cfg, embed


class TicketControls(discord.ui.View):
    def __init__(self, bot):
        super().__init__(timeout=None)
        self.bot = bot

    @discord.ui.button(label="Claim", style=discord.ButtonStyle.primary,
                       custom_id="leo:ticket:claim", emoji="🙋")
    async def claim(self, interaction, button):
        cog = self.bot.get_cog("Tickets")
        await cog.claim_ticket(interaction)

    @discord.ui.button(label="Close", style=discord.ButtonStyle.danger,
                       custom_id="leo:ticket:close", emoji="🔒")
    async def close(self, interaction, button):
        cog = self.bot.get_cog("Tickets")
        await cog.close_ticket(interaction)


class TicketPanel(discord.ui.View):
    def __init__(self, bot, categories):
        super().__init__(timeout=None)
        self.bot = bot
        options = [discord.SelectOption(label=c, value=c) for c in categories[:25]]
        select = discord.ui.Select(placeholder="Choose a ticket category…",
                                   options=options, custom_id="leo:ticket:open")
        select.callback = self._open
        self.add_item(select)

    async def _open(self, interaction):
        cog = self.bot.get_cog("Tickets")
        await cog.open_ticket(interaction, interaction.data["values"][0])


class Tickets(commands.Cog):
    def __init__(self, bot):
        self.bot = bot

    async def open_ticket(self, interaction, category_name):
        guild = interaction.guild
        config = cfg(self.bot, guild.id)["tickets"]
        if not config["enabled"]:
            return await interaction.response.send_message("Tickets are disabled.", ephemeral=True)
        for info in config["open"].values():
            if info["user_id"] == interaction.user.id:
                return await interaction.response.send_message(
                    "You already have an open ticket.", ephemeral=True)
        config["counter"] += 1
        overwrites = {
            guild.default_role: discord.PermissionOverwrite(view_channel=False),
            interaction.user: discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True),
            guild.me: discord.PermissionOverwrite(view_channel=True, send_messages=True),
        }
        support = guild.get_role(config["support_role_id"]) if config["support_role_id"] else None
        if support:
            overwrites[support] = discord.PermissionOverwrite(
                view_channel=True, send_messages=True, read_message_history=True)
        category = guild.get_channel(config["category_id"]) if config["category_id"] else None
        channel = await guild.create_text_channel(
            f"ticket-{config['counter']:04d}", category=category,
            overwrites=overwrites,
            topic=f"Leo ticket · {category_name} · {interaction.user.id}")
        config["open"][str(channel.id)] = {
            "user_id": interaction.user.id, "category": category_name,
            "claimed_by": None}
        await self.bot.store.save(guild.id)
        await channel.send(
            f"{interaction.user.mention} {support.mention if support else ''}",
            embed=embed("🎫 Ticket Opened",
                        f"Category: **{category_name}**\nDescribe your issue. "
                        "Staff can claim this ticket; close saves a transcript."),
            view=TicketControls(self.bot))
        await interaction.response.send_message(
            f"Ticket created: {channel.mention}", ephemeral=True)

    def _ticket_info(self, interaction):
        config = cfg(self.bot, interaction.guild.id)["tickets"]
        return config, config["open"].get(str(interaction.channel.id))

    async def claim_ticket(self, interaction):
        config, info = self._ticket_info(interaction)
        if info is None:
            return await interaction.response.send_message("Not a ticket channel.", ephemeral=True)
        info["claimed_by"] = interaction.user.id
        await self.bot.store.save(interaction.guild.id)
        await interaction.response.send_message(
            f"🙋 {interaction.user.mention} claimed this ticket.")

    async def close_ticket(self, interaction):
        guild = interaction.guild
        config, info = self._ticket_info(interaction)
        if info is None:
            return await interaction.response.send_message("Not a ticket channel.", ephemeral=True)
        await interaction.response.send_message("Closing… saving transcript.")
        lines = [f"Ticket transcript · {interaction.channel.name} · {info['category']}"]
        async for msg in interaction.channel.history(limit=1000, oldest_first=True):
            lines.append(f"[{msg.created_at:%Y-%m-%d %H:%M}] {msg.author}: {msg.content}")
        transcript = io.BytesIO("\n".join(lines).encode("utf-8"))
        log = guild.get_channel(config["log_channel"]) if config["log_channel"] else None
        if log:
            await log.send(
                embed=embed("🎫 Ticket Closed",
                            f"Channel: {interaction.channel.name}\n"
                            f"Opened by: <@{info['user_id']}>\n"
                            f"Claimed by: <@{info['claimed_by']}>" if info["claimed_by"] else
                            f"Channel: {interaction.channel.name}\nOpened by: <@{info['user_id']}>"),
                file=discord.File(transcript, filename=f"{interaction.channel.name}.txt"))
        config["open"].pop(str(interaction.channel.id), None)
        await self.bot.store.save(guild.id)
        await interaction.channel.delete(reason="Leo ticket closed")

    @commands.command(name="ticketpanel")
    @admin_only()
    async def panel_cmd(self, ctx):
        """$ticketpanel — post the ticket panel in this channel."""
        config = cfg(self.bot, ctx.guild.id)["tickets"]
        await ctx.send(embed=embed("🎫 Support Tickets",
                                   "Pick a category below to open a private ticket."),
                       view=TicketPanel(self.bot, config["categories"]))

    @commands.command(name="ticketsetup")
    @admin_only()
    async def setup_cmd(self, ctx, support_role: discord.Role = None,
                        category: discord.CategoryChannel = None,
                        log_channel: discord.TextChannel = None):
        """$ticketsetup @SupportRole #Category #log-channel"""
        config = cfg(self.bot, ctx.guild.id)["tickets"]
        if support_role:
            config["support_role_id"] = support_role.id
        if category:
            config["category_id"] = category.id
        if log_channel:
            config["log_channel"] = log_channel.id
        await self.bot.store.save(ctx.guild.id)
        await ctx.send(embed=embed("Ticket Config",
                                   f"Support role: <@&{config['support_role_id']}>\n"
                                   f"Category: <#{config['category_id']}>\n"
                                   f"Log: <#{config['log_channel']}>\n"
                                   f"Categories: {', '.join(config['categories'])}"))


async def setup(bot):
    await bot.add_cog(Tickets(bot))
