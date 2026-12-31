"""Channel-designer layouts and role-style presets (pure data)."""

# style -> list of (category name, [channel names])
CHANNEL_STYLES = {
    "aesthetic": [
        ("✦・welcome", ["🌸・welcome", "📜・rules", "🎀・roles", "💌・introductions"]),
        ("✦・chat", ["💬・general", "🖼・media", "🎵・music", "🤖・bot-commands"]),
        ("✦・voice", ["🔊・lounge", "🎮・gaming", "🎧・chill"]),
    ],
    "gaming": [
        ("🎮・START HERE", ["📜・rules", "👋・welcome", "📢・announcements"]),
        ("💬・COMMUNITY", ["💬・general", "🏆・clips", "😂・memes", "🤖・bot-commands"]),
        ("🔊・VOICE", ["🔊・lobby", "🎯・squad-1", "🎯・squad-2", "🏟・events"]),
    ],
    "minimal": [
        ("welcome", ["welcome", "rules", "announcements"]),
        ("community", ["general", "media", "bot-commands"]),
        ("voice", ["lounge", "gaming"]),
    ],
    "royal": [
        ("👑・THE COURT", ["📜・decrees", "👋・arrivals", "🏅・honours"]),
        ("⚜・THE HALL", ["💬・general", "🖼・gallery", "🤖・commands"]),
        ("🔱・CHAMBERS", ["🔊・throne-room", "🎧・music-chamber"]),
    ],
    "anime": [
        ("🌸・はじめに", ["🌸・welcome", "📜・rules", "🎌・announcements"]),
        ("🍥・コミュニティ", ["💬・general", "🎨・fan-art", "📺・anime-talk", "🤖・bot-commands"]),
        ("🎧・ボイス", ["🔊・lounge", "🎵・ost-room"]),
    ],
}

# Decorators applied when restyling an existing channel name.
NAME_DECORATORS = {
    "aesthetic": "✦・{name}",
    "gaming": "🎮・{name}",
    "royal": "⚜・{name}",
    "anime": "🌸・{name}",
    "minimal": "{name}",
}

# palette name -> list of (role name, hex colour)
ROLE_PALETTES = {
    "sunset": [("Ember", "ff6b35"), ("Coral", "ff8c69"), ("Gold", "f7c548"),
               ("Rose", "ef476f"), ("Plum", "7b2d8b")],
    "ocean": [("Abyss", "023e8a"), ("Wave", "0077b6"), ("Foam", "48cae4"),
              ("Mint", "80ed99"), ("Sand", "e9c46a")],
    "royal": [("Sovereign", "ffd700"), ("Crown", "b8860b"), ("Velvet", "6a0572"),
              ("Ivory", "f5f0e6"), ("Onyx", "1a1a2e")],
    "pastel": [("Blush", "ffb3c6"), ("Peach", "ffcdb2"), ("Butter", "fdffb6"),
               ("Sky", "a2d2ff"), ("Lilac", "cdb4db")],
    "neon": [("Volt", "39ff14"), ("Pulse", "ff10f0"), ("Laser", "00e5ff"),
             ("Flare", "ffea00"), ("Ultra", "7c4dff")],
    "mono": [("White", "ffffff"), ("Silver", "c0c0c0"), ("Grey", "808080"),
             ("Charcoal", "36454f"), ("Black", "111111")],
}

# Gradient-look naming: same base name stepped through a colour ramp.
GRADIENT_RAMPS = {
    "fire": ["fff3b0", "ffcf56", "ff8c42", "e4572e", "9d0208"],
    "ice": ["e0fbfc", "98c1d9", "3d5a80", "293241", "141b26"],
    "violet": ["e0aaff", "c77dff", "9d4edd", "7b2cbf", "5a189a"],
    "forest": ["d8f3dc", "95d5b2", "52b788", "2d6a4f", "1b4332"],
}


def decorate_name(style, name):
    template = NAME_DECORATORS.get(style, "{name}")
    clean = name.strip().lower().replace(" ", "-")
    return template.format(name=clean)
