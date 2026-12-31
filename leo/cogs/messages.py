"""Message tracking: counts, daily/weekly activity, edit/delete logging.
Counters accumulate in memory and flush through the batched storage layer.
"""
import time
from collections import deque
from datetime import date, timedelta

import discord
from discord.ext import commands

from ..helpers import cfg, embed, send_log


def _today():
    return date.today().isoformat()


def _week_total(days):
    cutoff = (date.today() - timedelta(days=6)).isoformat()
    return sum(count for day, count in days.items() if day >= cutoff)


SNIPE_TTL = 7200  # keep deleted/edited messages for 2 hours
SNIPE_MAX = 20


class Messages(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.sniped = {}        # channel_id -> deque[dict]
        self.edit_sniped = {}   # channel_id -> deque[dict]

    def _cache(self, store, channel_id):
        return store.setdefault(channel_id, deque(maxlen=SNIPE_MAX))

    @staticmethod
    def _fresh(items):
        cutoff = time.time() - SNIPE_TTL
        return [i for i in items if i["ts"] >= cutoff]

    @commands.Cog.listener()
    async def on_message(self, message):
        if message.author.bot or message.guild is None:
            return
        config = cfg(self.bot, message.guild.id)["messages"]
        if not config["enabled"]:
            return
        user = config["users"].setdefault(
            str(message.author.id), {"total": 0, "days": {}})
        user["total"] += 1
        user["days"][_today()] = user["days"].get(_today(), 0) + 1
        # Prune day buckets older than 30 days to keep config small.
        cutoff = (date.today() - timedelta(days=30)).isoformat()
        user["days"] = {d: c for d, c in user["days"].items() if d >= cutoff}
        channel_key = str(message.channel.id)
        config["channels"][channel_key] = config["channels"].get(channel_key, 0) + 1
        self.bot.store.mark_dirty(message.guild.id)  # batched flush, no spam

    @commands.Cog.listener()
    async def on_message_edit(self, before, after):
        if before.author.bot or before.guild is None:
            return
        if before.content == after.content:
            return
        self._cache(self.edit_sniped, before.channel.id).append({
            "ts": time.time(), "author": str(before.author),
            "author_id": before.author.id,
            "before": before.content, "after": after.content})
        config = cfg(self.bot, before.guild.id)["messages"]
        await send_log(
            self.bot, before.guild, config["log_channel"], "✏️ Message Edited",
            f"{before.author.mention} in {before.channel.mention}\n"
            f"**Before:** {before.content[:500]}\n**After:** {after.content[:500]}")

    @commands.Cog.listener()
    async def on_message_delete(self, message):
        if message.author.bot or message.guild is None:
            return
        antiraid = self.bot.get_cog("AntiRaid")
        if antiraid is None or message.id not in antiraid.bot_deleted:
            self._cache(self.sniped, message.channel.id).append({
                "ts": time.time(), "author": str(message.author),
                "author_id": message.author.id,
                "content": message.content or "(no text / embed)",
                "attachments": [a.url for a in message.attachments]})
        config = cfg(self.bot, message.guild.id)["messages"]
        await send_log(
            self.bot, message.guild, config["log_channel"], "🗑 Message Deleted",
            f"{message.author.mention} in {message.channel.mention}\n"
            f"{(message.content or '(no text / embed)')[:800]}")

    @commands.command(name="messages", aliases=["msgs"])
    async def messages_cmd(self, ctx, member: discord.Member = None):
        """$messages [@user] — total, today, this week."""
        member = member or ctx.author
        config = cfg(self.bot, ctx.guild.id)["messages"]
        user = config["users"].get(str(member.id), {"total": 0, "days": {}})
        e = embed(f"💬 Messages · {member.display_name}")
        e.add_field(name="Total", value=str(user["total"]))
        e.add_field(name="Today", value=str(user["days"].get(_today(), 0)))
        e.add_field(name="This week", value=str(_week_total(user["days"])))
        await ctx.send(embed=e)

    @commands.command(name="msgtop", aliases=["messageleaderboard"])
    async def msgtop_cmd(self, ctx):
        config = cfg(self.bot, ctx.guild.id)["messages"]
        ranked = sorted(config["users"].items(),
                        key=lambda kv: kv[1]["total"], reverse=True)[:10]
        if not ranked:
            return await ctx.send("No message data yet.")
        lines = [f"**{i}.** <@{uid}> — **{u['total']}** messages "
                 f"({_week_total(u['days'])} this week)"
                 for i, (uid, u) in enumerate(ranked, 1)]
        await ctx.send(embed=embed("🏆 Message Leaderboard", "\n".join(lines)))

    @commands.command(name="channelstats")
    async def channelstats_cmd(self, ctx):
        config = cfg(self.bot, ctx.guild.id)["messages"]
        ranked = sorted(config["channels"].items(),
                        key=lambda kv: kv[1], reverse=True)[:10]
        if not ranked:
            return await ctx.send("No channel data yet.")
        lines = [f"**{i}.** <#{cid}> — **{count}** messages"
                 for i, (cid, count) in enumerate(ranked, 1)]
        await ctx.send(embed=embed("📊 Channel Stats", "\n".join(lines)))


    @commands.command(name="snipe", aliases=["s"])
    async def snipe_cmd(self, ctx, n: int = 1):
        """$snipe [n] — recently deleted messages (last 2 hours)."""
        items = self._fresh(self.sniped.get(ctx.channel.id, []))
        if not items or not 1 <= n <= len(items):
            return await ctx.send("Nothing to snipe here.")
        item = items[-n]
        e = embed(f"🗑 Deleted · {n}/{len(items)}",
                  f"<@{item['author_id']}>: {item['content'][:1500]}")
        if item["attachments"]:
            e.set_image(url=item["attachments"][0])
        await ctx.send(embed=e, allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="editsnipe", aliases=["es"])
    async def editsnipe_cmd(self, ctx, n: int = 1):
        """$editsnipe [n] — recently edited messages (last 2 hours)."""
        items = self._fresh(self.edit_sniped.get(ctx.channel.id, []))
        if not items or not 1 <= n <= len(items):
            return await ctx.send("No edited messages cached here.")
        item = items[-n]
        await ctx.send(embed=embed(
            f"✏️ Edited · {n}/{len(items)}",
            f"<@{item['author_id']}>\n**Before:** {item['before'][:700]}\n"
            f"**After:** {item['after'][:700]}"),
            allowed_mentions=discord.AllowedMentions.none())

    @commands.command(name="clearsnipe", aliases=["cs"])
    async def clearsnipe_cmd(self, ctx):
        """$clearsnipe — clear this channel's snipe cache."""
        self.sniped.pop(ctx.channel.id, None)
        self.edit_sniped.pop(ctx.channel.id, None)
        await ctx.send("🧹 Snipe cache cleared for this channel.")


async def setup(bot):
    await bot.add_cog(Messages(bot))
