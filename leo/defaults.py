"""Default per-guild configuration and merge helpers (no Discord imports)."""
import copy

DEFAULT_CONFIG = {
    "prefix": "$",
    "antinuke": {
        "enabled": True,
        "punishment": "strip",  # strip | kick | ban
        "window_seconds": 60,
        "thresholds": {
            "channel_delete": 3, "channel_create": 5,
            "role_delete": 3, "role_create": 5,
            "ban": 3, "kick": 5, "webhook": 3, "bot_add": 1,
        },
        "whitelist": [],          # user ids
        "threat_log_channel": None,
    },
    "antiraid": {
        "enabled": True,
        "join_rate_limit": 10,        # joins per window
        "join_window_seconds": 30,
        "min_account_age_days": 0,    # 0 = off
        "mention_limit": 5,           # mentions in ONE message
        "mention_burst_limit": 8,     # mentions across messages in window
        "mention_burst_window": 10,
        "spam_messages": 6,           # messages per spam window (flooding)
        "spam_window_seconds": 5,
        "duplicate_limit": 3,         # identical messages in window
        "duplicate_window": 10,
        "invite_limit": 2,            # invite messages before mute
        "invite_window": 60,
        "mute_minutes": 10,           # timeout length for spam punishment
        "safe_channels": [],          # spam safe-haven channel/category ids
        "ownerping": True,            # block normal members pinging owner
        "ownerping_strikes": 2,       # 1st warn, 2nd = 30s timeout
        "block_invite_links": True,
        "block_links": False,
        "lockdown": False,
        "auto_slowmode_seconds": 0,   # 0 = off; applied to raided channel
        "log_channel": None,
    },
    "tickets": {
        "enabled": True,
        "category_id": None,
        "support_role_id": None,
        "log_channel": None,
        "categories": ["General Support", "Report", "Appeal"],
        "counter": 0,
        "open": {},                   # channel_id -> {user_id, category, claimed_by}
    },
    "moderation": {"enabled": True, "log_channel": None, "warns": {},
                   "pending_role_restores": [], "role_restore": {}},
    "designer": {"enabled": True, "custom_designs": {}, "selected": None},
    "roles": {"enabled": True},
    "invites": {
        "enabled": True,
        "log_channel": None,
        # user_id -> {"total": int, "fakes": int, "left": int}
        "stats": {},
        # member_id -> inviter_id, to charge Left to the right inviter
        "joined_via": {},
        # member ids that have joined before (rejoin = fake)
        "seen_members": [],
    },
    "messages": {
        "enabled": True,
        "log_channel": None,
        "users": {},      # user_id -> {"total": int, "days": {"YYYY-MM-DD": int}}
        "channels": {},   # channel_id -> int
    },
    "backup": {
        "enabled": True,              # auto daily snapshot
        "snapshots": [],              # [{id, created_by, created_at, roles, channels}]
        "next_id": 1,
    },
    "disabled_commands": [],
    # Global delegation records (stored under guild id 0):
    # [{"user_id": int, "granted_by": int, "granted_at": iso}]
    "delegates": [],
}


def default_config():
    return copy.deepcopy(DEFAULT_CONFIG)


def merge_defaults(stored):
    """Deep-merge stored config over defaults so new keys always exist."""
    cfg = default_config()
    if not isinstance(stored, dict):
        return cfg

    def merge(base, over):
        for key, value in over.items():
            if isinstance(value, dict) and isinstance(base.get(key), dict):
                merge(base[key], value)
            else:
                base[key] = value
        return base

    return merge(cfg, stored)


def invite_net(entry):
    """Net = Total - Fakes - Left (Sir's exact categories)."""
    return entry.get("total", 0) - entry.get("fakes", 0) - entry.get("left", 0)
