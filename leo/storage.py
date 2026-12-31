"""Data-guild storage, same pattern as Nuke Guard 007.

Primary storage: a private data guild (DATA_GUILD_ID). Each guild's config
JSON lives in a marker channel named ``leo-data-<guild_id>`` whose topic
carries the marker ``LEO-DATA v1 guild=<id>``. The JSON is split into
message-sized chunks prefixed ``LEO1 <guild_id> <index>/<total>`` so it
survives restarts on hosts with no persistent disk. On startup the bot
rediscovers marker channels by name/topic.

Fallback: local JSON file (data/config.json) when no data guild is set or
reachable. The bot must be a member of the data guild with Manage Channels
and Send Messages / Read Message History permissions there.
"""
import asyncio
import json
import os

from .defaults import merge_defaults

CHUNK_SIZE = 1800  # chars per message, safely under Discord's 2000 limit
MARKER = "LEO-DATA v1"


def chunk_payload(guild_id, payload, size=CHUNK_SIZE):
    """Split a JSON string into prefixed message chunks."""
    parts = [payload[i:i + size] for i in range(0, len(payload), size)] or [""]
    total = len(parts)
    return [f"LEO1 {guild_id} {i + 1}/{total}\n{part}"
            for i, part in enumerate(parts)]


def unchunk_payload(messages):
    """Reassemble chunk messages (any order) back into the JSON string."""
    parsed = {}
    total = None
    for msg in messages:
        header, _, body = msg.partition("\n")
        bits = header.split()
        if len(bits) != 3 or bits[0] != "LEO1":
            continue
        try:
            index, total = (int(x) for x in bits[2].split("/"))
        except ValueError:
            continue
        parsed[index] = body
    if total is None or len(parsed) != total:
        return None
    return "".join(parsed[i] for i in range(1, total + 1))


class ConfigStore:
    """Per-guild config cache backed by the data guild or a local file."""

    def __init__(self, bot, data_guild_id=None, local_path="data/config.json"):
        self.bot = bot
        self.data_guild_id = data_guild_id
        self.local_path = local_path
        self.cache = {}            # guild_id -> config dict
        self._channels = {}        # guild_id -> marker channel
        self._dirty = set()
        self._lock = asyncio.Lock()
        self._flush_task = None

    # ---------- local fallback ----------
    def _load_local(self):
        try:
            with open(self.local_path, encoding="utf-8") as fh:
                return {int(k): merge_defaults(v) for k, v in json.load(fh).items()}
        except (OSError, ValueError):
            return {}

    def _save_local(self):
        os.makedirs(os.path.dirname(self.local_path) or ".", exist_ok=True)
        tmp = self.local_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as fh:
            json.dump({str(k): v for k, v in self.cache.items()}, fh)
        os.replace(tmp, self.local_path)

    # ---------- data guild ----------
    def _data_guild(self):
        if not self.data_guild_id:
            return None
        return self.bot.get_guild(self.data_guild_id)

    async def load_all(self):
        """Discover marker channels and load every guild config."""
        guild = self._data_guild()
        if guild is None:
            self.cache = self._load_local()
            return "local"
        for channel in guild.text_channels:
            topic = channel.topic or ""
            if not channel.name.startswith("leo-data-") and MARKER not in topic:
                continue
            try:
                guild_id = int(channel.name.rsplit("-", 1)[-1])
            except ValueError:
                continue
            messages = [m.content async for m in channel.history(limit=200)
                        if m.author.id == self.bot.user.id]
            payload = unchunk_payload(messages)
            if payload:
                try:
                    self.cache[guild_id] = merge_defaults(json.loads(payload))
                    self._channels[guild_id] = channel
                except ValueError:
                    continue
        return "data-guild"

    async def _marker_channel(self, guild_id):
        if guild_id in self._channels:
            return self._channels[guild_id]
        guild = self._data_guild()
        if guild is None:
            return None
        channel = await guild.create_text_channel(
            f"leo-data-{guild_id}", topic=f"{MARKER} guild={guild_id}")
        self._channels[guild_id] = channel
        return channel

    async def _save_guild(self, guild_id):
        channel = await self._marker_channel(guild_id)
        if channel is None:
            self._save_local()
            return
        payload = json.dumps(self.cache[guild_id], separators=(",", ":"))
        # Remove the previous chunk set, then write the new one.
        async for msg in channel.history(limit=200):
            if msg.author.id == self.bot.user.id and msg.content.startswith("LEO1 "):
                try:
                    await msg.delete()
                except Exception:
                    pass
        for chunk in chunk_payload(guild_id, payload):
            await channel.send(chunk)

    # ---------- public API ----------
    def get(self, guild_id):
        if guild_id not in self.cache:
            self.cache[guild_id] = merge_defaults(None)
        return self.cache[guild_id]

    def mark_dirty(self, guild_id):
        self._dirty.add(guild_id)

    async def save(self, guild_id):
        async with self._lock:
            await self._save_guild(guild_id)
            self._dirty.discard(guild_id)

    async def flush_dirty(self):
        for guild_id in list(self._dirty):
            try:
                await self.save(guild_id)
            except Exception:
                pass  # keep dirty; next flush retries

    def start_periodic_flush(self, interval=120):
        """Batch writes: counters accumulate in memory, flush every interval."""
        async def loop():
            while True:
                await asyncio.sleep(interval)
                await self.flush_dirty()
        self._flush_task = asyncio.create_task(loop())
        return self._flush_task

    async def shutdown(self):
        if self._flush_task:
            self._flush_task.cancel()
        await self.flush_dirty()
