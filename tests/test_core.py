"""Unit tests that run without Discord: storage chunking, config defaults,
command parsing helpers, invite math, presets, dashboard rendering."""
import asyncio
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from leo.defaults import default_config, invite_net, merge_defaults
from leo.presets import CHANNEL_STYLES, ROLE_PALETTES, decorate_name
from leo.storage import chunk_payload, unchunk_payload
from leo.utils import (bypasses_security, can_manage_role,
                       parse_colour, parse_duration)


class StorageTests(unittest.TestCase):
    def test_chunk_roundtrip_small(self):
        payload = json.dumps({"a": 1})
        self.assertEqual(unchunk_payload(chunk_payload(123, payload)), payload)

    def test_chunk_roundtrip_large_and_shuffled(self):
        payload = json.dumps({"data": "x" * 9000, "n": list(range(200))})
        chunks = chunk_payload(999, payload)
        self.assertGreater(len(chunks), 3)
        self.assertTrue(all(len(c) <= 2000 for c in chunks))
        self.assertEqual(unchunk_payload(list(reversed(chunks))), payload)

    def test_unchunk_rejects_incomplete(self):
        chunks = chunk_payload(1, "y" * 5000)
        self.assertIsNone(unchunk_payload(chunks[:-1]))
        self.assertIsNone(unchunk_payload(["random message"]))


class ConfigTests(unittest.TestCase):
    def test_defaults_complete(self):
        cfg = default_config()
        for section in ("antinuke", "antiraid", "tickets", "moderation",
                        "invites", "messages"):
            self.assertIn(section, cfg)
        self.assertEqual(cfg["prefix"], "$")

    def test_merge_fills_new_keys_and_keeps_stored(self):
        merged = merge_defaults({"antinuke": {"punishment": "ban"},
                                 "tickets": {"counter": 7}})
        self.assertEqual(merged["antinuke"]["punishment"], "ban")
        self.assertIn("thresholds", merged["antinuke"])
        self.assertEqual(merged["tickets"]["counter"], 7)
        self.assertIn("stats", merged["invites"])

    def test_merge_handles_garbage(self):
        self.assertEqual(merge_defaults(None)["prefix"], "$")
        self.assertEqual(merge_defaults("junk")["prefix"], "$")


class InviteMathTests(unittest.TestCase):
    def test_net_formula(self):
        self.assertEqual(invite_net({"total": 50, "fakes": 10, "left": 5}), 35)
        self.assertEqual(invite_net({}), 0)


class ParsingTests(unittest.TestCase):
    def test_durations(self):
        self.assertEqual(parse_duration("10m"), 600)
        self.assertEqual(parse_duration("2h"), 7200)
        self.assertEqual(parse_duration("7d"), 604800)
        self.assertEqual(parse_duration("90"), 90)
        self.assertIsNone(parse_duration("abc"))
        self.assertIsNone(parse_duration(None))

    def test_colours(self):
        self.assertEqual(parse_colour("#ff8800"), 0xFF8800)
        self.assertEqual(parse_colour("00e5ff"), 0x00E5FF)
        self.assertIsNone(parse_colour("red"))
        self.assertIsNone(parse_colour("#fff"))

    def test_security_bypass(self):
        self.assertTrue(bypasses_security(1, 1, 2, []))       # guild owner
        self.assertTrue(bypasses_security(2, 1, 2, []))       # bot owner
        self.assertTrue(bypasses_security(3, 1, 2, [3]))      # whitelist
        self.assertFalse(bypasses_security(4, 1, 2, [3]))     # stranger


class AuthorityTests(unittest.TestCase):
    # Bot top role at position 20, Head Admin at 15, delegate top at 5.
    def check(self, actor, actor_top, role_pos, **kw):
        return can_manage_role(actor, actor_top, role_pos, 20, 42, [7], **kw)

    def test_owner_and_delegate_below_bot_allowed(self):
        self.assertTrue(self.check(42, 1, 15)[0])   # owner, low own role
        self.assertTrue(self.check(7, 5, 15)[0])    # delegate below Head Admin
        self.assertEqual(self.check(7, 5, 15)[1], "delegate")

    def test_at_or_above_bot_blocked_for_everyone(self):
        self.assertFalse(self.check(42, 30, 20)[0])  # owner at bot ceiling
        self.assertFalse(self.check(7, 5, 25)[0])    # delegate above bot
        self.assertFalse(self.check(9, 30, 20)[0])   # regular above bot

    def test_everyone_and_managed_blocked(self):
        self.assertFalse(self.check(42, 30, 0, is_everyone=True)[0])
        self.assertFalse(self.check(7, 5, 10, is_managed=True)[0])

    def test_regular_member_hierarchy(self):
        self.assertTrue(self.check(9, 12, 10)[0])    # below own top: ok
        self.assertFalse(self.check(9, 12, 15)[0])   # above own top: blocked
        self.assertFalse(self.check(9, 12, 12)[0])   # equal: blocked


class PresetTests(unittest.TestCase):
    def test_styles_and_palettes_valid(self):
        for layout in CHANNEL_STYLES.values():
            self.assertTrue(layout)
            for category, channels in layout:
                self.assertTrue(category and channels)
        for roles in ROLE_PALETTES.values():
            for name, hex_colour in roles:
                self.assertIsNotNone(parse_colour(hex_colour), name)

    def test_decorate_name(self):
        self.assertEqual(decorate_name("aesthetic", "General Chat"),
                         "✦・general-chat")
        self.assertEqual(decorate_name("minimal", "General"), "general")


class DashboardRenderTests(unittest.TestCase):
    def test_pages_render(self):
        """Render all 4 dashboard pages with a fake bot via aiohttp test utils."""
        os.environ["DASHBOARD_SECRET"] = "test-secret"
        from aiohttp.test_utils import TestClient, TestServer
        from leo.dashboard import Dashboard

        class FakeGuild:
            id = 111
            name = "Test Guild"
            member_count = 500
            channels = [object()] * 12
            owner_id = 42

            def get_member(self, uid):
                return None

        class FakeStore:
            def __init__(self):
                self.config = default_config()
                self.config["messages"]["users"]["7"] = {
                    "total": 99, "days": {}}
                self.config["invites"]["stats"]["7"] = {
                    "total": 10, "fakes": 2, "left": 1}

            def get(self, guild_id):
                return self.config

            async def save(self, guild_id):
                pass

        class FakeBot:
            owner_id = 42
            guilds = [FakeGuild()]
            store = FakeStore()

            def is_ready(self):
                return True

        async def run():
            dash = Dashboard(FakeBot())
            client = TestClient(TestServer(dash.app()))
            await client.start_server()
            try:
                # Unauthenticated: login page.
                resp = await client.get("/")
                self.assertEqual(resp.status, 200)
                self.assertIn("Login with Discord", await resp.text())
                # Authenticated as bot owner: all 4 pages.
                cookie = {"leo_session": f"42.{dash._sign(42)}"}
                for path, marker in [("/", "Overview"),
                                     ("/moderation", "Moderation"),
                                     ("/security", "Anti-Nuke"),
                                     ("/tickets", "Tickets")]:
                    resp = await client.get(path, cookies=cookie)
                    self.assertEqual(resp.status, 200, path)
                    text = await resp.text()
                    self.assertIn(marker, text, path)
                    self.assertIn("particles", text, path)
                resp = await client.get("/help")
                self.assertEqual(resp.status, 200)
                help_text = await resp.text()
                self.assertIn("Help Centre", help_text)
                self.assertIn("$embed rules", help_text)
                self.assertIn("Search commands", help_text)
                resp = await client.get("/health")
                self.assertEqual((await resp.json())["bot"], "Leo")
                # Save round-trip through the store.
                resp = await client.post(
                    "/save/antiraid?guild=111", cookies=cookie,
                    data={"enabled": "1", "lockdown": "0",
                          "join_rate_limit": "7"}, allow_redirects=False)
                self.assertEqual(resp.status, 302)
                self.assertEqual(
                    FakeBot.store.config["antiraid"]["join_rate_limit"], 7)
            finally:
                await client.close()

        asyncio.run(run())


class EmbedBuilderTests(unittest.TestCase):
    def test_container_structure(self):
        from leo.cogs.embeds import build_container
        view = build_container("📖 RULEBOOK", "♡ • **BE KIND**\n╰ text",
                               0xF7A8C4, banner="https://x.test/b.png",
                               footer="🧸 Server 💌")
        payload = str(view.to_components())
        self.assertIn("RULEBOOK", payload)
        self.assertIn("BE KIND", payload)

    def test_parse_custom(self):
        from leo.cogs.embeds import parse_custom
        title, body, footer = parse_custom("My Title | line1\\nline2 | foot")
        self.assertEqual(title, "My Title")
        self.assertEqual(body, "line1\nline2")
        self.assertEqual(footer, "foot")

    def test_templates_have_sections(self):
        from leo.cogs.embeds import TEMPLATES, template_body
        for name, template in TEMPLATES.items():
            self.assertTrue(template["sections"], name)
            self.assertIn("Test Server", template_body(template, "Test Server"))


class MessageCheckerTests(unittest.TestCase):
    def _config(self):
        from leo.defaults import default_config
        return default_config()["antiraid"]

    def test_count_mentions_repeats_and_everyone(self):
        from leo.cogs.antiraid import count_mentions
        self.assertEqual(count_mentions("<@1><@1><@1>"), 3)
        self.assertEqual(count_mentions("@everyone hi", 5), 5)
        self.assertEqual(count_mentions("plain text"), 0)

    def test_spam_reasons(self):
        from collections import deque
        from leo.cogs.antiraid import spam_reason
        cfg = self._config()
        now = 1000.0
        self.assertEqual(
            spam_reason("<@1>" * 5, deque(), now, cfg), "Mass mention")
        flood = deque((now - i * 0.5, f"m{i}") for i in range(6))
        self.assertEqual(
            spam_reason("hello", flood, now, cfg), "Message flooding")
        dupes = deque((now - i, "buy now") for i in range(3))
        self.assertEqual(
            spam_reason("buy  now", dupes, now, cfg), "Duplicate spam")
        self.assertEqual(
            spam_reason("hi", deque(), now, cfg, mention_burst=8),
            "Mention spam")
        self.assertIsNone(spam_reason("hi", deque(), now, cfg))
        # Safe haven: flooding ignored, mass mention still caught.
        self.assertIsNone(spam_reason("hello", flood, now, cfg, safe=True))
        self.assertEqual(
            spam_reason("<@1>" * 5, deque(), now, cfg, safe=True),
            "Mass mention")


class OwnerPingTests(unittest.TestCase):
    def test_pings_protected(self):
        from leo.cogs.antiraid import pings_protected
        self.assertTrue(pings_protected("hi <@111>", {111, 222}))
        self.assertTrue(pings_protected("hi <@!222>", {111, 222}))
        self.assertFalse(pings_protected("hi <@333> <@&111>", {111, 222}))
        self.assertFalse(pings_protected("no ping", {111}))


class BackupTests(unittest.TestCase):
    def test_build_snapshot_skips_data_channel(self):
        from types import SimpleNamespace
        import discord
        from leo.cogs.backup import build_snapshot

        class FakeColour:
            value = 0xFF0000

        class FakePerms:
            value = 8

        role = SimpleNamespace(id=10, name="Admin", colour=FakeColour(),
                               hoist=True, mentionable=True,
                               permissions=FakePerms(), position=2,
                               managed=False)
        everyone = SimpleNamespace(id=99, name="@everyone",
                                   colour=FakeColour(), hoist=False,
                                   mentionable=False,
                                   permissions=FakePerms(), position=0,
                                   managed=False)
        chan = SimpleNamespace(
            id=20, name="general", type=discord.ChannelType.text,
            category_id=None, position=0, topic="chat", nsfw=False,
            slowmode_delay=0, overwrites={})
        data_chan = SimpleNamespace(
            id=21, name="leo-data-99", type=discord.ChannelType.text,
            category_id=None, position=1, topic=None, nsfw=False,
            slowmode_delay=0, overwrites={})
        guild = SimpleNamespace(id=99, roles=[everyone, role],
                                channels=[chan, data_chan])
        snap = build_snapshot(guild, 123)
        self.assertEqual([r["name"] for r in snap["roles"]], ["Admin"])
        self.assertEqual([c["name"] for c in snap["channels"]], ["general"])


class HelpMenuTests(unittest.TestCase):
    def test_help_pages_and_search(self):
        from types import SimpleNamespace
        from leo.cogs.moderation import (HelpView, help_embed,
                                         help_pages, help_search_lines)
        pages = help_pages()
        self.assertGreaterEqual(len(pages), 10)
        self.assertTrue(any("timeout" in line
                            for line in help_search_lines("mute someone")))
        self.assertTrue(any("backup" in line
                            for line in help_search_lines("backup server")))
        fake_bot = SimpleNamespace(user=None)
        home = help_embed(fake_bot, 0)
        self.assertIn("LEO // HELP", home.title)
        module = help_embed(fake_bot, 1)
        self.assertIn("MODULE 01", module.title)
        view = HelpView(fake_bot, 123, "https://example.test/help")
        labels = [getattr(c, "label", None) for c in view.children]
        for expected in ("HOME", "SEARCH", "CLOSE", "DASHBOARD"):
            self.assertIn(expected, labels)


class ShortCommandTests(unittest.TestCase):
    def test_duration_words(self):
        from leo.utils import parse_duration
        self.assertEqual(parse_duration("5min"), 300)
        self.assertEqual(parse_duration("5m"), 300)
        self.assertEqual(parse_duration("2hours"), 7200)
        self.assertEqual(parse_duration("3d"), 259200)
        self.assertEqual(parse_duration("30s"), 30)

    def test_aliases_and_futuristic_embed(self):
        import asyncio
        from leo.bot import Leo
        from leo.helpers import ok
        async def load():
            bot = Leo()
            await bot.setup_hook()
            names = {c.name: c for c in bot.commands}
            for alias, target in (("to", "timeout"), ("b", "ban"),
                                  ("p", "purge"), ("k", "kick"),
                                  ("m", "timeout")):
                self.assertIs(bot.get_command(alias), names[target], alias)
            self.assertIn("prefix", names)
            self.assertIn("timeout", names)  # big commands intact
            await bot.close()
        asyncio.run(load())
        e = ok("MUTED", "x")
        self.assertIn("◤", e.title)
        self.assertEqual(e.footer.text, "LEO // SYSTEM ONLINE")


class AdminMuteTests(unittest.TestCase):
    def test_admin_roles_only(self):
        from types import SimpleNamespace as NS
        from leo.cogs.moderation import admin_roles
        everyone = NS(permissions=NS(administrator=False), managed=False)
        admin = NS(permissions=NS(administrator=True), managed=False)
        managed_admin = NS(permissions=NS(administrator=True), managed=True)
        mod = NS(permissions=NS(administrator=False), managed=False)
        member = NS(roles=[everyone, mod, admin, managed_admin],
                    guild=NS(default_role=everyone))
        self.assertEqual(admin_roles(member), [admin])


class DesignCatalogueTests(unittest.TestCase):
    def test_thousand_plus_designs_with_hierarchy(self):
        from leo.designs import (design_count, design_from_text,
                                 design_to_text, generate_design,
                                 parse_design_id)
        self.assertGreaterEqual(design_count(), 1000)
        d = generate_design("gaming", "fire")
        self.assertEqual(len(d["roles"]), 9)
        self.assertEqual(d["roles"][0]["tier"], "administrator")
        self.assertEqual(d["roles"][-1]["tier"], "member")
        self.assertTrue(any(c["private"] for c in d["categories"]))
        self.assertEqual(parse_design_id("neon-city-fire"),
                         ("neon-city", "fire"))
        roles, channels = design_to_text(d)
        edited = design_from_text(
            d, roles.replace("Game Master", "Big Boss"), channels)
        self.assertIn("Big Boss", edited["roles"][0]["name"])
        self.assertTrue(edited["custom"])


if __name__ == "__main__":
    unittest.main()
