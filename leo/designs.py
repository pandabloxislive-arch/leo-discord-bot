"""1000+ generated server designs: themes x vibes.

Each design = role hierarchy (top to bottom, colours + permission tiers)
+ channel categories. Generated deterministically, so the catalogue is
huge but the code stays small. Dashboard edits are stored per-guild as
custom overrides on top of a generated design.
"""

# theme: (emoji, [5 palette hex], [9 role titles top->bottom], [extra channels])
THEMES = {
    "gaming": ("🎮", ["00e5ff", "7c4dff", "ff10f0", "39ff14", "ffea00"],
               ["Game Master", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "VIP Player", "Booster", "Player"],
               ["clips", "lfg", "tournaments", "patch-notes"]),
    "anime": ("🌸", ["ffb3c6", "ff8fab", "cdb4db", "a2d2ff", "ffc8dd"],
              ["Sensei", "Co-Owner", "Head Admin", "Admin", "Moderator",
               "Helper", "Otaku VIP", "Booster", "Member"],
              ["fan-art", "anime-talk", "manga", "cosplay"]),
    "royal": ("👑", ["ffd700", "b8860b", "6a0572", "9d4edd", "f5f0e6"],
              ["Sovereign", "Crown Prince", "Grand Vizier", "Duke", "Knight",
               "Squire", "Noble", "Booster", "Citizen"],
              ["decrees", "honours", "gallery", "banquet"]),
    "cyberpunk": ("🤖", ["00e5ff", "ff10f0", "7c4dff", "39ff14", "0d0d1a"],
                  ["Netrunner", "Co-Owner", "SysAdmin", "Admin", "Moderator",
                   "Helper", "Chrome VIP", "Booster", "Runner"],
                  ["net-talk", "hacks", "street-cred", "black-market"]),
    "aesthetic": ("✦", ["f7a8c4", "cdb4db", "a2d2ff", "bde0fe", "ffc8dd"],
                  ["Owner", "Co-Owner", "Head Admin", "Admin", "Moderator",
                   "Helper", "Angel", "Booster", "Member"],
                  ["selfies", "moodboard", "music", "journal"]),
    "minimal": ("◽", ["ffffff", "c0c0c0", "808080", "36454f", "111111"],
                ["Owner", "Co-Owner", "Admin", "Moderator", "Helper",
                 "Trusted", "VIP", "Booster", "Member"],
                ["general", "media", "links", "off-topic"]),
    "horror": ("💀", ["8b0000", "dc143c", "2b2b2b", "4a0404", "c0c0c0"],
               ["Reaper", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Survivor VIP", "Booster", "Soul"],
               ["creepypasta", "scary-media", "graveyard", "confessions"]),
    "space": ("🚀", ["0b3d91", "fc3d21", "00b4d8", "caf0f8", "ffd60a"],
              ["Commander", "Co-Owner", "Flight Director", "Admin", "Moderator",
               "Helper", "Astronaut VIP", "Booster", "Cadet"],
              ["mission-control", "astronomy", "sci-fi", "launches"]),
    "ocean": ("🌊", ["023e8a", "0077b6", "48cae4", "80ed99", "e9c46a"],
              ["Captain", "Co-Owner", "First Mate", "Admin", "Moderator",
               "Helper", "Sailor VIP", "Booster", "Crew"],
              ["beach", "sea-life", "sailing", "treasure"]),
    "forest": ("🌲", ["1b4332", "2d6a4f", "52b788", "95d5b2", "d8f3dc"],
               ["Elder", "Co-Owner", "Head Ranger", "Admin", "Moderator",
                "Helper", "Druid VIP", "Booster", "Wanderer"],
               ["nature", "camping", "wildlife", "garden"]),
    "desert": ("🏜", ["e76f51", "f4a261", "e9c46a", "bc6c25", "606c38"],
               ["Sheikh", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Nomad VIP", "Booster", "Traveller"],
               ["oasis", "caravan", "sunset", "stories"]),
    "arctic": ("❄", ["caf0f8", "90e0ef", "00b4d8", "0077b6", "03045e"],
               ["Frost King", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Ice VIP", "Booster", "Explorer"],
               ["snowfall", "aurora", "igloo", "expeditions"]),
    "volcano": ("🌋", ["9d0208", "e4572e", "ff8c42", "ffcf56", "370617"],
                ["Magma Lord", "Co-Owner", "Head Admin", "Admin", "Moderator",
                 "Helper", "Ember VIP", "Booster", "Miner"],
                ["eruption", "lava-lounge", "forge", "obsidian"]),
    "galaxy": ("🌌", ["5a189a", "9d4edd", "c77dff", "e0aaff", "10002b"],
               ["Star Lord", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Nova VIP", "Booster", "Stargazer"],
               ["nebula", "constellations", "cosmos", "void"]),
    "neon-city": ("🌃", ["ff10f0", "00e5ff", "ffea00", "39ff14", "120458"],
                  ["Mayor", "Co-Owner", "Head Admin", "Admin", "Moderator",
                   "Helper", "VIP Resident", "Booster", "Citizen"],
                  ["downtown", "nightlife", "street-art", "arcade"]),
    "medieval": ("🏰", ["7f4f24", "936639", "a68a64", "656d4a", "414833"],
                 ["King", "Prince", "Lord", "Knight Commander", "Knight",
                  "Squire", "Noble", "Booster", "Peasant"],
                 ["tavern", "quests", "armoury", "market"]),
    "pirate": ("🏴‍☠️", ["000000", "d00000", "ffba08", "3f88c5", "032b43"],
               ["Captain", "First Mate", "Quartermaster", "Admin", "Moderator",
                "Helper", "Buccaneer VIP", "Booster", "Sailor"],
               ["treasure-map", "rum-lounge", "sea-shanties", "plunder"]),
    "viking": ("🪓", ["606c38", "283618", "dda15e", "bc6c25", "fefae0"],
               ["Jarl", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Berserker VIP", "Booster", "Warrior"],
               ["longhouse", "raids", "sagas", "forge"]),
    "samurai": ("⚔", ["bc002d", "ffffff", "2b2d42", "8d99ae", "edf2f4"],
                ["Shogun", "Daimyo", "Head Admin", "Admin", "Moderator",
                 "Helper", "Ronin VIP", "Booster", "Ashigaru"],
                ["dojo", "bushido", "tea-house", "duels"]),
    "mafia": ("🕴", ["111111", "d4af37", "800020", "36454f", "f5f5f5"],
              ["Don", "Underboss", "Consigliere", "Capo", "Moderator",
               "Helper", "Made Man", "Booster", "Associate"],
              ["family-business", "speakeasy", "deals", "vault"]),
    "superhero": ("🦸", ["d00000", "3f88c5", "ffba08", "ffffff", "032b43"],
                  ["Supreme Hero", "Co-Owner", "Head Admin", "Admin", "Moderator",
                   "Helper", "Hero VIP", "Booster", "Citizen"],
                  ["hero-hq", "missions", "comics", "fan-theories"]),
    "villain": ("😈", ["370617", "9d0208", "6a040f", "dc2f02", "faa307"],
                ["Dark Lord", "Co-Owner", "Head Admin", "Admin", "Moderator",
                 "Helper", "Minion VIP", "Booster", "Henchman"],
                ["evil-plans", "lair", "chaos", "doom"]),
    "music": ("🎵", ["7209b7", "f72585", "4cc9f0", "4361ee", "b5179e"],
              ["Maestro", "Co-Owner", "Head Admin", "Admin", "Moderator",
               "Helper", "Artist VIP", "Booster", "Listener"],
              ["now-playing", "requests", "production", "concerts"]),
    "sports": ("🏆", ["2a9d8f", "e9c46a", "f4a261", "e76f51", "264653"],
               ["Champion", "Co-Owner", "Head Coach", "Admin", "Moderator",
                "Helper", "MVP", "Booster", "Fan"],
               ["matchday", "highlights", "transfers", "fantasy"]),
    "study": ("📚", ["4361ee", "4cc9f0", "7209b7", "f72585", "e0e1dd"],
              ["Principal", "Co-Owner", "Head Admin", "Admin", "Moderator",
               "Helper", "Scholar VIP", "Booster", "Student"],
              ["homework-help", "resources", "exam-prep", "focus-room"]),
    "business": ("💼", ["0d1b2a", "1b263b", "415a77", "778da9", "e0e1dd"],
                 ["CEO", "COO", "Director", "Manager", "Moderator",
                  "Helper", "Partner", "Booster", "Member"],
                 ["announcements", "networking", "deals", "resources"]),
    "tech": ("💻", ["00e5ff", "39ff14", "7c4dff", "ffea00", "0d1117"],
             ["Root Admin", "Co-Owner", "Head Admin", "Admin", "Moderator",
              "Helper", "Dev VIP", "Booster", "User"],
             ["coding-help", "showcase", "hardware", "ai-talk"]),
    "crypto": ("₿", ["f7931a", "ffd60a", "00b4d8", "39ff14", "111111"],
               ["Whale", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Diamond VIP", "Booster", "Trader"],
               ["charts", "signals", "news", "memecoins"]),
    "cars": ("🏎", ["d00000", "ffba08", "3f88c5", "111111", "ffffff"],
             ["Team Principal", "Co-Owner", "Head Admin", "Admin", "Moderator",
              "Helper", "Racer VIP", "Booster", "Driver"],
             ["garage", "races", "mods", "spotted"]),
    "food": ("🍔", ["e76f51", "f4a261", "e9c46a", "2a9d8f", "264653"],
             ["Head Chef", "Co-Owner", "Head Admin", "Admin", "Moderator",
              "Helper", "Foodie VIP", "Booster", "Guest"],
             ["recipes", "food-pics", "restaurants", "cooking-tips"]),
    "fashion": ("👗", ["ff8fab", "ffc2d1", "ffe5ec", "cdb4db", "a2d2ff"],
                ["Creative Director", "Co-Owner", "Head Admin", "Admin", "Moderator",
                 "Helper", "Model VIP", "Booster", "Member"],
                ["outfits", "trends", "haul", "beauty"]),
    "cute": ("🧸", ["ffc8dd", "ffafcc", "bde0fe", "a2d2ff", "cdb4db"],
             ["Owner", "Co-Owner", "Head Admin", "Admin", "Moderator",
              "Helper", "Sweetheart", "Booster", "Cutie"],
             ["selfies", "pets", "art", "diary"]),
    "dark": ("🌑", ["000000", "1a1a2e", "16213e", "0f3460", "e94560"],
             ["Shadow Lord", "Co-Owner", "Head Admin", "Admin", "Moderator",
              "Helper", "Night VIP", "Booster", "Shadow"],
             ["midnight", "confessions", "dark-art", "void"]),
    "pastel": ("🎀", ["ffb3c6", "ffcdb2", "fdffb6", "a2d2ff", "cdb4db"],
               ["Owner", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Angel VIP", "Booster", "Member"],
               ["diary", "art", "music", "selfies"]),
    "luxury": ("💎", ["d4af37", "111111", "f5f5f5", "800020", "36454f"],
               ["Chairman", "Co-Owner", "Head Admin", "Admin", "Moderator",
                "Helper", "Elite VIP", "Booster", "Guest"],
               ["lounge", "showcase", "events", "concierge"]),
    "military": ("🎖", ["606c38", "283618", "dda15e", "bc6c25", "fefae0"],
                 ["General", "Colonel", "Major", "Captain", "Sergeant",
                  "Corporal", "Specialist", "Booster", "Private"],
                 ["briefing", "operations", "barracks", "history"]),
    "school": ("🏫", ["4361ee", "4cc9f0", "f72585", "ffea00", "ffffff"],
               ["Principal", "Vice Principal", "Head Admin", "Admin", "Moderator",
                "Helper", "Prefect", "Booster", "Student"],
               ["class-chat", "homework", "events", "clubs"]),
    "hyderabadi": ("🦁", ["f5a623", "d00000", "2a9d8f", "ffba08", "111111"],
                   ["Sheru Bhai", "Co-Owner", "Head Admin", "Admin", "Moderator",
                    "Helper", "Sher VIP", "Booster", "Hyderabadi"],
                   ["biryani-talk", "old-city", "chai-adda", "reels"]),
}

# vibe: (decorator template, case) — case: lower/upper/title
VIBES = {
    "classic": ("{emoji}・{name}", "lower"),
    "royal-dots": ("⚜・{name}", "upper"),
    "sparkle": ("✦・{name}", "lower"),
    "stars": ("★・{name}", "title"),
    "hearts": ("♡・{name}", "lower"),
    "brackets": ("『{name}』", "lower"),
    "arrows": ("➤ {name}", "title"),
    "diamonds": ("◆・{name}", "upper"),
    "waves": ("〜・{name}", "lower"),
    "crown": ("♛・{name}", "upper"),
    "bolt": ("⚡・{name}", "lower"),
    "moon": ("☾・{name}", "lower"),
    "sun": ("☀・{name}", "title"),
    "cross": ("✚・{name}", "lower"),
    "anchor": ("⚓・{name}", "upper"),
    "sword": ("⚔・{name}", "title"),
    "shield": ("🛡・{name}", "lower"),
    "gem": ("💎・{name}", "title"),
    "fire": ("🔥・{name}", "upper"),
    "ice": ("❄・{name}", "lower"),
    "leaf": ("🍃・{name}", "lower"),
    "rose": ("🌹・{name}", "title"),
    "cat": ("🐾・{name}", "lower"),
    "skull": ("💀・{name}", "upper"),
    "angel": ("🪽・{name}", "lower"),
    "devil": ("😈・{name}", "lower"),
    "robot": ("🤖・{name}", "upper"),
    "alien": ("👽・{name}", "lower"),
    "plain": ("{name}", "lower"),
    "caps": ("{name}", "upper"),
}

# permission tier per hierarchy level (top -> bottom)
TIERS = ["administrator", "administrator", "manage", "manage",
         "moderate", "moderate", "vip", "booster", "member"]


def design_count():
    return len(THEMES) * len(VIBES)


def _case(name, case):
    if case == "upper":
        return name.upper()
    if case == "title":
        return name.title()
    return name.lower()


def generate_design(theme, vibe):
    """Full design dict for one theme+vibe, or None if unknown."""
    if theme not in THEMES or vibe not in VIBES:
        return None
    emoji, palette, titles, extra = THEMES[theme]
    template, case = VIBES[vibe]

    def deco(name):
        return template.format(emoji=emoji, name=_case(name, case))

    roles = []
    for i, title in enumerate(titles):
        roles.append({
            "name": f"{emoji} {title}",
            "colour": palette[i % len(palette)],
            "tier": TIERS[i],
            "hoist": i < 7,
        })
    categories = [
        {"name": deco("welcome"), "private": False, "channels": [
            {"name": deco("welcome"), "type": "text"},
            {"name": deco("rules"), "type": "text"},
            {"name": deco("announcements"), "type": "text"},
            {"name": deco("introductions"), "type": "text"}]},
        {"name": deco("community"), "private": False, "channels": [
            {"name": deco("general"), "type": "text"},
            {"name": deco("media"), "type": "text"},
            {"name": deco("memes"), "type": "text"},
            {"name": deco("bot-commands"), "type": "text"}]},
        {"name": deco(theme), "private": False, "channels": [
            {"name": deco(c), "type": "text"} for c in extra]},
        {"name": deco("voice"), "private": False, "channels": [
            {"name": deco("lounge"), "type": "voice"},
            {"name": deco("gaming"), "type": "voice"},
            {"name": deco("music"), "type": "voice"},
            {"name": deco("events"), "type": "voice"}]},
        {"name": deco("staff"), "private": True, "channels": [
            {"name": deco("staff-announcements"), "type": "text"},
            {"name": deco("staff-chat"), "type": "text"},
            {"name": deco("ticket-logs"), "type": "text"},
            {"name": deco("mod-logs"), "type": "text"},
            {"name": deco("threat-feed"), "type": "text"},
            {"name": deco("reports"), "type": "text"},
            {"name": deco("applications"), "type": "text"},
            {"name": deco("staff-voice"), "type": "voice"}]},
    ]
    return {"id": f"{theme}-{vibe}", "theme": theme, "vibe": vibe,
            "emoji": emoji, "roles": roles, "categories": categories}


def parse_design_id(design_id):
    """'neon-city-fire' -> (theme, vibe) or (None, None)."""
    design_id = (design_id or "").strip().lower()
    for theme in sorted(THEMES, key=len, reverse=True):
        if design_id.startswith(theme + "-"):
            vibe = design_id[len(theme) + 1:]
            if vibe in VIBES:
                return theme, vibe
    return None, None


def design_to_text(design):
    """Editable text form for the dashboard."""
    roles = "\n".join(f"{r['name']} | #{r['colour']} | {r['tier']}"
                      for r in design["roles"])
    cats = []
    for cat in design["categories"]:
        mark = " [private]" if cat.get("private") else ""
        cats.append(f"# {cat['name']}{mark}")
        for ch in cat["channels"]:
            cats.append(f"{ch['name']}" + (" [voice]" if ch["type"] == "voice" else ""))
    return roles, "\n".join(cats)


def design_from_text(base, roles_text, channels_text):
    """Parse dashboard edits back into a design dict (keeps base id)."""
    roles = []
    for line in (roles_text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        parts = [p.strip() for p in line.split("|")]
        name = parts[0][:100]
        colour = parts[1].lstrip("#") if len(parts) > 1 else "99aab5"
        if len(colour) != 6 or any(c not in "0123456789abcdefABCDEF"
                                   for c in colour):
            colour = "99aab5"
        tier = parts[2].lower() if len(parts) > 2 else "member"
        if tier not in TIERS:
            tier = "member"
        roles.append({"name": name, "colour": colour.lower(),
                      "tier": tier, "hoist": tier in
                      ("administrator", "manage", "moderate", "vip")})
    categories, current = [], None
    for line in (channels_text or "").splitlines():
        line = line.strip()
        if not line:
            continue
        if line.startswith("#"):
            name = line[1:].strip()
            private = name.endswith("[private]")
            name = name.replace("[private]", "").strip()[:100]
            current = {"name": name, "private": private, "channels": []}
            categories.append(current)
        elif current is not None:
            voice = line.endswith("[voice]")
            name = line.replace("[voice]", "").strip()[:100]
            current["channels"].append(
                {"name": name, "type": "voice" if voice else "text"})
    if not roles or not categories:
        return None
    edited = dict(base)
    edited["roles"] = roles[:25]
    edited["categories"] = categories[:15]
    edited["custom"] = True
    return edited
