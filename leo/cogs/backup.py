"""Server backup/restore of structure, ported from Nuke Guard 007.

Snapshots roles + channels (with overwrites) into the data-guild store.
Restore is conservative: it only recreates what is missing, never deletes
or edits existing structure. Auto-snapshot daily when enabled.
"""
import asyncio
from datetime import datetime, timezone

import discord
from discord.ext import commands, tasks

from ..helpers import admin_only, cfg, embed, send_log

MAX_SNAPSHOTS = 5


def build_snapshot(guild, created_by):
    roles = [
        {"id": str(r.id), "name": r.name, "color": r.colour.value,
         "hoist": r.hoist, "mentionable": r.mentionable,
         "permissions": str(r.permissions.value), "position": r.position}
        for r in guild.roles if r.id != guild.id and not r.managed
    ]
    channels = []
    for c in guild.channels:
        if c.name.startswith("leo-data-"):
            continue  # never snapshot the private data channel
        channels.append({
            "id": str(c.id), "name": c.name, "type": c.type.value,
            "parentId": str(c.category_id) if c.category_id else None,
            "position": c.position,
            "topic": getattr(c, "topic", None),
            "nsfw": getattr(c, "nsfw", False),
            "rateLimitPerUser": getattr(c, "slowmode_delay", 0),
            "bitrate": getattr(c, "bitrate", None),
            "userLimit": getattr(c, "user_limit", None),
            "permissionOverwrites": [
                {"id": str(target.id),
                 "type": 0 if isinstance(target, discord.Role) else 1,
                 "allow": str(ow.pair()[0].value),
                 "deny": str(ow.pair()[1].value)}
                for target, ow in c.overwrites.items()],
        })
    return {"guildId": str(guild.id),
            "createdAt": datetime.now(timezone.utc).isoformat(),
            "created_by": str(created_by),
            "roles": roles, "channels": channels}


async def restore_missing_structure(guild, snapshot):
    """Recreate missing roles, categories, text/voice/news channels."""
    report = []
    role_map = {}
    reason = "Leo backup restore"
    for saved in snapshot.get("roles", []):
        existing = discord.utils.get(guild.roles, name=saved["name"])
        if existing:
            role_map[saved["id"]] = existing.id
            continue
        try:
            created = await guild.create_role(
                name=saved["name"], colour=discord.Colour(saved["color"]),
                hoist=saved["hoist"], mentionable=saved["mentionable"],
                permissions=discord.Permissions(int(saved["permissions"])),
                reason=reason)
            role_map[saved["id"]] = created.id
            report.append(f"Restored role: {saved['name']}")
        except discord.HTTPException as exc:
            report.append(f"FAILED role {saved['name']}: {exc}")
    cat_type = discord.ChannelType.category.value
    category_map = {}
    for saved in [c for c in snapshot.get("channels", [])
                  if c["type"] == cat_type]:
        existing = discord.utils.get(guild.categories, name=saved["name"])
        if existing:
            category_map[saved["id"]] = existing
            continue
        try:
            category_map[saved["id"]] = await guild.create_category(
                saved["name"], reason=reason)
            report.append(f"Restored category: {saved['name']}")
        except discord.HTTPException as exc:
            report.append(f"FAILED category {saved['name']}: {exc}")
    text_t = discord.ChannelType.text.value
    voice_t = discord.ChannelType.voice.value
    news_t = discord.ChannelType.news.value
    for saved in snapshot.get("channels", []):
        ctype = saved["type"]
        if ctype not in (text_t, voice_t, news_t):
            continue
        if any(c.name == saved["name"] and c.type.value == ctype
               for c in guild.channels):
            continue
        overwrites = {}
        for o in saved.get("permissionOverwrites", []):
            oid = role_map.get(o["id"], int(o["id"]))
            target = guild.get_role(oid) if o["type"] == 0 \
                else guild.get_member(oid)
            if target is None:
                continue
            overwrites[target] = discord.PermissionOverwrite.from_pair(
                discord.Permissions(int(o["allow"])),
                discord.Permissions(int(o["deny"])))
        category = category_map.get(saved["parentId"]) \
            if saved.get("parentId") else None
        try:
            if ctype == voice_t:
                created = await guild.create_voice_channel(
                    saved["name"], category=category, overwrites=overwrites,
                    user_limit=saved.get("userLimit") or 0, reason=reason)
            else:
                created = await guild.create_text_channel(
                    saved["name"], category=category, overwrites=overwrites,
                    topic=saved.get("topic"), nsfw=saved.get("nsfw", False),
                    slowmode_delay=saved.get("rateLimitPerUser") or 0,
                    news=(ctype == news_t), reason=reason)
            report.append(f"Restored channel: #{created.name}")
        except discord.HTTPException as exc:
            report.append(f"FAILED channel {saved['name']}: {exc}")
    return report


class Backup(commands.Cog):
    def __init__(self, bot):
        self.bot = bot
        self.auto_backup.start()

    def cog_unload(self):
        self.auto_backup.cancel()

    async def _save_snapshot(self, guild, created_by):
        config = cfg(self.bot, guild.id)["backup"]
        snapshot = build_snapshot(guild, created_by)
        snapshot["id"] = str(config["next_id"])
        config["next_id"] += 1
        config["snapshots"].append(snapshot)
        config["snapshots"] = config["snapshots"][-MAX_SNAPSHOTS:]
        await self.bot.store.save(guild.id)
        return snapshot

    @tasks.loop(hours=24)
    async def auto_backup(self):
        for guild in list(self.bot.guilds):
            try:
                if cfg(self.bot, guild.id)["backup"]["enabled"]:
                    await self._save_snapshot(guild, self.bot.user.id)
            except Exception:
                pass

    @auto_backup.before_loop
    async def _before_auto(self):
        await self.bot.wait_until_ready()
        await asyncio.sleep(60)  # let storage finish loading first

    @commands.command(name="backup", aliases=["bk"])
    @admin_only()
    async def backup_cmd(self, ctx, action: str = "list",
                         snapshot_id: str = None):
        """$backup create/list/preview/restore [id] — server structure backup."""
        config = cfg(self.bot, ctx.guild.id)["backup"]
        if action == "create":
            snap = await self._save_snapshot(ctx.guild, ctx.author.id)
            return await ctx.send(embed=embed(
                "💾 Backup Created",
                f"Snapshot **#{snap['id']}** · {len(snap['roles'])} roles · "
                f"{len(snap['channels'])} channels\n"
                f"Stored in the data server. Restore with "
                f"`$backup restore {snap['id']}`."))
        if action in ("preview", "restore"):
            snaps = config["snapshots"]
            if not snaps:
                return await ctx.send("No backups yet. Run `$backup create`.")
            snap = next((s for s in snaps if s["id"] == snapshot_id),
                        snaps[-1]) if snapshot_id else snaps[-1]
            if action == "preview":
                return await ctx.send(embed=embed(
                    f"💾 Backup #{snap['id']}",
                    f"Created: {snap['createdAt'][:16].replace('T', ' ')} UTC\n"
                    f"Roles: {len(snap['roles'])} · "
                    f"Channels: {len(snap['channels'])}\n"
                    f"Restore recreates only what is missing — nothing "
                    f"existing is deleted or changed."))
            await ctx.send(f"♻️ Restoring missing structure from backup "
                           f"**#{snap['id']}**…")
            report = await restore_missing_structure(ctx.guild, snap)
            text = "\n".join(report) if report else \
                "Nothing missing — server structure already matches."
            await ctx.send(embed=embed("♻️ Restore Complete", text[:3900]))
            await send_log(self.bot, ctx.guild,
                           cfg(self.bot, ctx.guild.id)["antiraid"]["log_channel"],
                           "♻️ Backup Restored",
                           f"By {ctx.author.mention} from snapshot #{snap['id']}")
            return
        lines = [f"**#{s['id']}** · {s['createdAt'][:16].replace('T', ' ')} UTC · "
                 f"{len(s['roles'])} roles · {len(s['channels'])} channels"
                 for s in reversed(config["snapshots"])] or ["No backups yet."]
        await ctx.send(embed=embed(
            "💾 Server Backups",
            "\n".join(lines) +
            f"\n\nAuto daily backup: **{config['enabled']}** · "
            f"keeps last {MAX_SNAPSHOTS}\n"
            "`$backup create` · `$backup preview [id]` · `$backup restore [id]`"))


async def setup(bot):
    await bot.add_cog(Backup(bot))
