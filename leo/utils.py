"""Small pure helpers (no Discord imports, unit-testable)."""
import re

_DURATION = re.compile(
    r"^(\d+)\s*(s|sec|secs|second|seconds|m|min|mins|minute|minutes|"
    r"h|hr|hrs|hour|hours|d|day|days|w|week|weeks)?$", re.I)
_UNITS = {"s": 1, "m": 60, "h": 3600, "d": 86400, "w": 604800}


def parse_duration(text):
    """'10m' -> 600, '2h' -> 7200, '90' -> 90 seconds. None if invalid."""
    if text is None:
        return None
    match = _DURATION.match(str(text).strip())
    if not match:
        return None
    return int(match.group(1)) * _UNITS[(match.group(2) or "s")[0].lower()]


def parse_colour(text):
    """'#ff8800' / 'ff8800' / '0xff8800' -> int, else None."""
    if text is None:
        return None
    cleaned = str(text).strip().lstrip("#")
    if cleaned.lower().startswith("0x"):
        cleaned = cleaned[2:]
    if not re.fullmatch(r"[0-9a-fA-F]{6}", cleaned):
        return None
    return int(cleaned, 16)


def humanise_seconds(seconds):
    seconds = int(seconds)
    if seconds < 60:
        return f"{seconds}s"
    if seconds < 3600:
        return f"{seconds // 60}m"
    if seconds < 86400:
        return f"{seconds // 3600}h {(seconds % 3600) // 60}m"
    return f"{seconds // 86400}d {(seconds % 86400) // 3600}h"


def is_bot_owner(user_id, owner_id):
    return owner_id is not None and int(user_id) == int(owner_id)


def bypasses_security(user_id, guild_owner_id, bot_owner_id, whitelist):
    """Guild owner, bot owner and whitelisted users skip anti-nuke/raid."""
    uid = int(user_id)
    if uid == int(guild_owner_id):
        return True
    if is_bot_owner(uid, bot_owner_id):
        return True
    return uid in {int(x) for x in (whitelist or [])}


def can_manage_role(actor_id, actor_top_position, role_position,
                    bot_top_position, bot_owner_id, delegate_ids,
                    is_everyone=False, is_managed=False):
    """Role-authority check. Returns (allowed, reason).

    Hard ceiling for everyone, owner and delegates included: roles at or
    above the bot's top role, @everyone, and managed/integration roles.
    Bot owner and delegates may manage roles below the bot ceiling even
    when their own top role is lower. Regular members may only manage
    roles below their own top role.
    """
    if is_everyone:
        return False, "@everyone cannot be managed."
    if is_managed:
        return False, "Managed/integration roles cannot be managed."
    if role_position >= bot_top_position:
        return False, "That role is at or above Leo's top role. Move Leo higher first."
    actor_id = int(actor_id)
    if is_bot_owner(actor_id, bot_owner_id):
        return True, "bot owner"
    if actor_id in {int(x) for x in (delegate_ids or [])}:
        return True, "delegate"
    if role_position < actor_top_position:
        return True, "below actor top role"
    return False, "That role is at or above your own top role."
