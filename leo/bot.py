"""Leo bot core: intents, cog loading, storage, dashboard, login backoff."""
import asyncio
import os

import discord
from discord.ext import commands

from .dashboard import Dashboard
from .storage import ConfigStore
from .tickets_views import register_persistent_views

COGS = ["antinuke", "antiraid", "tickets", "moderation",
        "designer", "roles", "invites", "messages", "delegation", "embeds", "backup"]


def _prefix_for(bot, message):
    """Per-server prefix (default $), mention always works too."""
    prefix = "$"
    if message.guild is not None:
        try:
            prefix = bot.store.get(message.guild.id).get("prefix") or "$"
        except Exception:
            prefix = "$"
    return commands.when_mentioned_or(prefix)(bot, message)


class Leo(commands.Bot):
    def __init__(self):
        intents = discord.Intents.default()
        intents.members = True          # joins, invites, anti-raid
        intents.message_content = True  # $ commands, spam/link filters
        intents.moderation = True       # audit log entries for anti-nuke
        super().__init__(command_prefix=_prefix_for, intents=intents,
                         help_command=None)
        self.owner_id = int(os.environ["BOT_OWNER_ID"]) \
            if os.environ.get("BOT_OWNER_ID") else None
        data_guild = os.environ.get("DATA_GUILD_ID")
        self.store = ConfigStore(
            self, data_guild_id=int(data_guild) if data_guild else None)
        self.dashboard = Dashboard(self)
        self._dashboard_started = False

    async def setup_hook(self):
        for cog in COGS:
            await self.load_extension(f"leo.cogs.{cog}")
        register_persistent_views(self)

    async def on_ready(self):
        mode = await self.store.load_all()
        self.store.start_periodic_flush(interval=120)
        print(f"🦁 Leo online as {self.user} · {len(self.guilds)} guilds · "
              f"storage: {mode}")
        if not self._dashboard_started:
            port = int(os.environ.get("PORT", "10000"))
            await self.dashboard.start(port)
            self._dashboard_started = True
            print(f"🌐 Dashboard on port {port}")

    async def on_command_error(self, ctx, error):
        from .helpers import err
        if isinstance(error, commands.CommandNotFound):
            return
        if isinstance(error, commands.MissingPermissions):
            msg = "You don't have permission for that command."
        elif isinstance(error, commands.MissingRequiredArgument):
            msg = f"Missing `{error.param.name}`. Check `$help {ctx.command}`."
        elif isinstance(error, commands.BadArgument):
            msg = "That argument doesn't look right. Check `$help`."
        elif isinstance(error, commands.CheckFailure):
            msg = "That command is restricted."
        else:
            msg = "Something broke running that. Try again."
            print(f"command error: {error!r}")
        try:
            await ctx.send(embed=err("ACCESS DENIED" if isinstance(
                error, (commands.MissingPermissions, commands.CheckFailure))
                else "ERROR", msg), delete_after=10)
        except discord.HTTPException:
            pass

    async def close(self):
        try:
            await self.store.shutdown()
        finally:
            await super().close()


async def run():
    token = os.environ.get("DISCORD_TOKEN")
    if not token:
        raise SystemExit("DISCORD_TOKEN env var is not set.")
    delay = 10
    while True:
        bot = Leo()
        try:
            await bot.start(token)
            return
        except discord.HTTPException as exc:
            # 429 at login = shared-host IP rate limit. Back off inside the
            # process instead of crash-restarting into a longer block.
            if exc.status != 429:
                raise
            print(f"⚠️ Discord login rate-limited (429). Waiting {delay}s…")
            await asyncio.sleep(delay)
            delay = min(delay * 2, 600)
        except discord.LoginFailure:
            raise SystemExit("Invalid DISCORD_TOKEN. Check the env var value.")
