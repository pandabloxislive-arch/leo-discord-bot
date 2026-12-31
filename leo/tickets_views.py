"""Register persistent ticket views so buttons survive restarts."""
from .cogs.tickets import TicketControls, TicketPanel
from .defaults import DEFAULT_CONFIG


def register_persistent_views(bot):
    bot.add_view(TicketControls(bot))
    bot.add_view(TicketPanel(bot, DEFAULT_CONFIG["tickets"]["categories"]))
