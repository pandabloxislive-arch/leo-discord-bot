"""Leo dashboard: futuristic 4-page aiohttp website with Discord OAuth.

Pages: (1) Overview, (2) Moderation & Commands, (3) Anti-Nuke & Anti-Raid,
(4) Tickets & Designer. Self-contained inline CSS/JS, CDN display font with
system fallback, no build step. Settings save through the data-guild store.
"""
import hashlib
import hmac
import html
import os
import secrets
from datetime import date, timedelta
from urllib.parse import urlencode

import aiohttp
from aiohttp import web

from .defaults import invite_net
from .designs import (THEMES, VIBES, design_count, design_from_text,
                      design_to_text, generate_design, parse_design_id)
from .presets import CHANNEL_STYLES, GRADIENT_RAMPS, ROLE_PALETTES

CSS = """
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@500;700;900&family=Inter:wght@400;600;800&display=swap');
*{box-sizing:border-box;margin:0;padding:0}
:root{--cyan:#00e5ff;--violet:#8b5cf6;--gold:#f5a623;--ink:#e8f4ff;--mut:#8aa3bf;
--glass:rgba(16,24,48,.55);--line:rgba(0,229,255,.25)}
html{scrollbar-color:var(--cyan) #050914}
body{font-family:Inter,system-ui,sans-serif;color:var(--ink);min-height:100vh;
background:#050914;overflow-x:hidden}
body::before{content:"";position:fixed;inset:0;z-index:-3;
background:radial-gradient(900px 500px at 15% -10%,rgba(139,92,246,.35),transparent 60%),
radial-gradient(900px 500px at 90% 110%,rgba(0,229,255,.28),transparent 60%),
linear-gradient(160deg,#050914,#0a1030 55%,#050914);
animation:drift 18s ease-in-out infinite alternate}
body::after{content:"";position:fixed;inset:0;z-index:-2;opacity:.35;
background-image:linear-gradient(rgba(0,229,255,.07) 1px,transparent 1px),
linear-gradient(90deg,rgba(0,229,255,.07) 1px,transparent 1px);
background-size:44px 44px;mask-image:radial-gradient(ellipse at 50% 40%,#000 30%,transparent 80%)}
@keyframes drift{from{filter:hue-rotate(0)}to{filter:hue-rotate(35deg)}}
#particles{position:fixed;inset:0;z-index:-1;pointer-events:none}
header{position:sticky;top:0;z-index:10;backdrop-filter:blur(16px);
background:rgba(5,9,20,.65);border-bottom:1px solid var(--line);
padding:14px 20px;display:flex;align-items:center;gap:16px;flex-wrap:wrap}
.logo{font-family:Orbitron,Inter,sans-serif;font-weight:900;font-size:26px;letter-spacing:3px;
background:linear-gradient(90deg,var(--gold),var(--cyan),var(--violet));
-webkit-background-clip:text;background-clip:text;color:transparent;
filter:drop-shadow(0 0 12px rgba(0,229,255,.45))}
nav{display:flex;gap:8px;flex-wrap:wrap;margin-left:auto}
nav a{color:var(--mut);text-decoration:none;font-weight:600;font-size:14px;
padding:9px 15px;border:1px solid transparent;border-radius:999px;transition:.25s}
nav a:hover{color:var(--ink);border-color:var(--line);transform:translateY(-1px)}
nav a.active{color:#04121c;background:linear-gradient(90deg,var(--cyan),var(--violet));
box-shadow:0 0 22px rgba(0,229,255,.5)}
main{max-width:1120px;margin:0 auto;padding:28px 18px 110px;animation:rise .5s ease both}
@keyframes rise{from{opacity:0;transform:translateY(14px)}to{opacity:1;transform:none}}
h1{font-family:Orbitron,Inter,sans-serif;font-size:clamp(24px,5vw,38px);letter-spacing:2px;
margin-bottom:6px;text-shadow:0 0 24px rgba(0,229,255,.35)}
.sub{color:var(--mut);margin-bottom:24px}
.grid{display:grid;grid-template-columns:repeat(auto-fit,minmax(210px,1fr));gap:16px}
.card{background:var(--glass);border:1px solid var(--line);border-radius:20px;
padding:20px;backdrop-filter:blur(14px);transition:.25s;position:relative;overflow:hidden}
.card::before{content:"";position:absolute;inset:0 0 auto;height:2px;
background:linear-gradient(90deg,transparent,var(--cyan),var(--violet),transparent)}
.card:hover{transform:translateY(-4px);box-shadow:0 14px 44px rgba(0,229,255,.22);
border-color:rgba(0,229,255,.55)}
.stat{font-family:Orbitron,Inter,sans-serif;font-size:34px;font-weight:900;
background:linear-gradient(90deg,#fff,var(--cyan));-webkit-background-clip:text;
background-clip:text;color:transparent}
.label{color:var(--mut);font-size:12px;letter-spacing:2px;text-transform:uppercase;margin-top:4px}
.panel{background:var(--glass);border:1px solid var(--line);border-radius:20px;
padding:22px;margin-top:18px;backdrop-filter:blur(14px)}
.panel h2{font-family:Orbitron,Inter,sans-serif;font-size:17px;letter-spacing:1.5px;margin-bottom:14px}
.row{display:flex;justify-content:space-between;gap:12px;padding:9px 0;
border-bottom:1px solid rgba(138,163,191,.14);font-size:14px}
.row:last-child{border-bottom:none}
.pill{font-size:11px;font-weight:800;padding:3px 10px;border-radius:999px}
.on{background:rgba(0,229,255,.18);color:var(--cyan);border:1px solid var(--cyan)}
.off{background:rgba(255,80,80,.14);color:#ff8a8a;border:1px solid rgba(255,80,80,.5)}
form label{display:block;font-size:13px;color:var(--mut);margin:12px 0 5px;font-weight:600}
input,select,textarea{width:100%;background:rgba(5,9,20,.7);border:1px solid var(--line);
border-radius:12px;color:var(--ink);padding:11px 13px;font-size:15px;outline:none;transition:.2s}
input:focus,select:focus{border-color:var(--cyan);box-shadow:0 0 0 3px rgba(0,229,255,.2)}
button{margin-top:18px;border:none;cursor:pointer;font-weight:800;letter-spacing:1px;
padding:13px 26px;border-radius:999px;color:#04121c;font-size:14px;
background:linear-gradient(90deg,var(--gold),var(--cyan));transition:.25s;
box-shadow:0 0 24px rgba(245,166,35,.35)}
button:hover{transform:translateY(-2px) scale(1.02);box-shadow:0 0 36px rgba(0,229,255,.55)}
.cols{display:grid;grid-template-columns:repeat(auto-fit,minmax(300px,1fr));gap:18px}
code{background:rgba(0,229,255,.1);padding:2px 7px;border-radius:7px;color:var(--cyan);font-size:13px}
.spark{width:100%;height:90px}
.login{max-width:420px;margin:12vh auto;text-align:center}
::-webkit-scrollbar{width:9px}::-webkit-scrollbar-thumb{background:linear-gradient(var(--cyan),var(--violet));border-radius:99px}
.search{position:sticky;top:76px;z-index:5;margin:18px 0}
.search input{font-size:17px;padding:16px 20px;border-radius:999px;
background:rgba(5,9,20,.85);box-shadow:0 0 30px rgba(0,229,255,.25)}
.cmd{display:flex;justify-content:space-between;gap:14px;flex-wrap:wrap;
padding:10px 0;border-bottom:1px solid rgba(138,163,191,.14);font-size:14px}
.cmd:last-child{border-bottom:none}.cmd span{color:var(--mut)}
details{padding:12px 0;border-bottom:1px solid rgba(138,163,191,.14)}
summary{cursor:pointer;font-weight:700}details p{color:var(--mut);margin-top:8px;font-size:14px;line-height:1.6}
.step{display:flex;gap:14px;padding:12px 0;border-bottom:1px solid rgba(138,163,191,.14)}
.step b{font-family:Orbitron,Inter,sans-serif;color:var(--cyan);font-size:20px}
.step p{color:var(--mut);font-size:14px;line-height:1.6}
@media(max-width:640px){nav{margin-left:0;width:100%;overflow-x:auto;flex-wrap:nowrap;
padding-bottom:4px}nav a{white-space:nowrap}.stat{font-size:27px}}
"""

JS = """
const c=document.getElementById('particles'),x=c.getContext('2d');let W,H,P=[];
function rs(){W=c.width=innerWidth;H=c.height=innerHeight}
rs();addEventListener('resize',rs);
for(let i=0;i<70;i++)P.push({x:Math.random()*innerWidth,y:Math.random()*innerHeight,
r:Math.random()*1.8+.4,s:Math.random()*.45+.12,h:Math.random()<.5?'0,229,255':'139,92,246'});
(function tick(){x.clearRect(0,0,W,H);for(const p of P){p.y-=p.s;if(p.y<-4){p.y=H+4;p.x=Math.random()*W}
x.beginPath();x.arc(p.x,p.y,p.r,0,7);x.fillStyle=`rgba(${p.h},.75)`;
x.shadowBlur=8;x.shadowColor=`rgba(${p.h},.9)`;x.fill()}requestAnimationFrame(tick)})();
"""

PAGES = [("/", "Overview"), ("/moderation", "Moderation & Commands"),
         ("/security", "Anti-Nuke & Anti-Raid"), ("/tickets", "Tickets"),
         ("/designs", "🎨 Designs"), ("/help", "Help Centre")]

HELP_COMMANDS = {
    "🛡 Security": [
        ("$antinuke on/off", "Enable or disable anti-nuke protection"),
        ("$whitelist add/remove @user", "Exempt a trusted user from anti-nuke"),
        ("$antiraid on/off", "Enable or disable anti-raid protection"),
        ("$lockdown on/off", "Lock or unlock the server during a raid"),
        ("$safechannel add/remove/list", "Spam safe-haven channels"),
        ("$ownerping on/off", "Block normal members pinging the owner"),
    ],
    "🔨 Moderation": [
        ("$ban / $b @user [reason]", "Ban a member"),
        ("$kick / $k @user [reason]", "Kick a member"),
        ("$timeout @user 10m [reason]", "Timeout a member (alias $mute)"),
        ("$untimeout @user", "Remove a timeout"),
        ("$warn @user [reason]", "Warn a member, saved to history"),
        ("$warnings @user", "View warning history"),
        ("$purge <amount>", "Bulk delete messages"),
        ("$slowmode <seconds>", "Set channel slowmode"),
        ("$lock / $unlock", "Lock or unlock a channel"),
        ("$nick @user <name>", "Change a member nickname"),
    ],
    "🎭 Roles": [
        ("$role add/remove @user @role", "Assign or remove a role"),
        ("$give/$take @user @role", "Quick role assign/remove"),
        ("$rolemove @role below @role", "Move a role in the hierarchy"),
        ("$rolecreate <name> [#colour]", "Create a role"),
        ("$rolestyle list/create <palette>", "Styled role sets"),
        ("$gradient <name> <ramp>", "Gradient-look role set"),
        ("$rolecolour @role #hex", "Recolour a role"),
        ("$bulkstyle <palette>", "Bulk recolour roles"),
    ],
    "🎨 Designer": [
        ("$designs [theme]", "Browse 1,140 server designs"),
        ("$design preview <id>", "Preview role hierarchy + channels"),
        ("$design apply <id> [replace #keep]", "Apply design, delete unsaved old channels"),
        ("$restyle <style> [#channel]", "Decorate a channel name"),
        ("$template <style>", "Apply a full server template"),
    ],
    "🎀 Embeds": [
        ("$embed list", "List embed templates"),
        ("$embed rules/welcome/announcement [#channel] [#hex]",
         "Post a cute Components V2 container; attach an image as banner"),
        ("$embed custom #channel #hex Title | body | footer",
         "Post your own styled embed"),
    ],
    "🎫 Tickets": [
        ("$ticketpanel", "Post the ticket panel"),
        ("$ticketsetup @role #category #log", "Configure tickets"),
    ],
    "📨 Invites": [
        ("$invites [@user]", "Total / Fakes / Left / Net invites"),
        ("$invitetop", "Invite leaderboard"),
        ("$invitereset @user", "Reset invite stats"),
    ],
    "💬 Messages": [
        ("$messages [@user]", "Message count"),
        ("$msgtop", "Message leaderboard"),
        ("$channelstats", "Per-channel activity"),
        ("$snipe [n]", "Show recently deleted messages (2h)"),
        ("$editsnipe [n]", "Show recently edited messages (2h)"),
        ("$clearsnipe", "Clear this channel's snipe cache"),
    ],
    "💾 Backup": [
        ("$backup create", "Snapshot roles + channels to the data server"),
        ("$backup list", "List saved snapshots (auto daily, keeps 5)"),
        ("$backup preview [id]", "Preview a snapshot before restoring"),
        ("$backup restore [id]", "Recreate missing roles/channels only"),
    ],
    "👑 Delegation": [
        ("$delegate @user", "Bot owner only: grant delegation"),
        ("$undelegate @user", "Bot owner only: revoke delegation"),
        ("$delegates", "List delegates"),
    ],
    "ℹ Utility": [
        ("$ping", "Bot latency"),
        ("$prefix [new|reset]", "Show/change Leo prefix (admin)"),
        ("$userinfo [@user]", "Member info"),
        ("$serverinfo", "Server info"),
        ("$avatar [@user]", "Avatar link"),
        ("$help", "This help centre in Discord"),
    ],
}


def esc(value):
    return html.escape(str(value))


def pill(on):
    return f'<span class="pill {"on" if on else "off"}">{"ON" if on else "OFF"}</span>'


def sparkline(values):
    if not values or max(values) == 0:
        values = [0] * 14
    peak = max(values) or 1
    points = " ".join(f"{i * 100 / max(len(values) - 1, 1):.1f},{88 - v / peak * 78:.1f}"
                      for i, v in enumerate(values))
    return (f'<svg class="spark" viewBox="0 0 100 92" preserveAspectRatio="none">'
            f'<polyline points="{points}" fill="none" stroke="#00e5ff" '
            f'stroke-width="2.2" style="filter:drop-shadow(0 0 6px #00e5ff)"/></svg>')


class Dashboard:
    def __init__(self, bot):
        self.bot = bot
        self.secret = os.environ.get("DASHBOARD_SECRET", "")
        self.base_url = os.environ.get("DASHBOARD_URL", "").rstrip("/")

    # ---------- auth ----------
    def _sign(self, user_id):
        return hmac.new(self.secret.encode(), str(user_id).encode(),
                        hashlib.sha256).hexdigest()

    def _session_user(self, request):
        raw = request.cookies.get("leo_session", "")
        if "." not in raw or not self.secret:
            return None
        user_id, sig = raw.rsplit(".", 1)
        return int(user_id) if hmac.compare_digest(sig, self._sign(user_id)) else None

    async def login(self, request):
        params = urlencode({
            "client_id": os.environ.get("DISCORD_CLIENT_ID", ""),
            "redirect_uri": f"{self.base_url}/callback",
            "response_type": "code", "scope": "identify"})
        raise web.HTTPFound(f"https://discord.com/oauth2/authorize?{params}")

    async def callback(self, request):
        code = request.query.get("code")
        if not code:
            raise web.HTTPFound("/")
        async with aiohttp.ClientSession() as session:
            token_resp = await session.post(
                "https://discord.com/api/oauth2/token",
                data={"client_id": os.environ.get("DISCORD_CLIENT_ID", ""),
                      "client_secret": os.environ.get("DISCORD_CLIENT_SECRET", ""),
                      "grant_type": "authorization_code", "code": code,
                      "redirect_uri": f"{self.base_url}/callback"})
            token = await token_resp.json()
            if "access_token" not in token:
                return web.Response(text="Login failed.", status=401)
            user_resp = await session.get(
                "https://discord.com/api/users/@me",
                headers={"Authorization": f"Bearer {token['access_token']}"})
            user = await user_resp.json()
        resp = web.HTTPFound("/")
        resp.set_cookie("leo_session", f"{user['id']}.{self._sign(user['id'])}",
                        httponly=True, max_age=7 * 86400, samesite="Lax")
        raise resp

    def _guild_for(self, request, user_id):
        """Pick a guild the user administrates (or bot owner: any)."""
        wanted = request.query.get("guild") or request.cookies.get("leo_guild")
        candidates = []
        for guild in self.bot.guilds:
            member = guild.get_member(user_id)
            if user_id == self.bot.owner_id or (
                    member and member.guild_permissions.administrator):
                candidates.append(guild)
        if not candidates:
            return None, []
        for guild in candidates:
            if wanted and str(guild.id) == str(wanted):
                return guild, candidates
        return candidates[0], candidates

    # ---------- layout ----------
    def page(self, title, active, guild, guilds, body):
        nav = "".join(
            f'<a href="{path}?guild={guild.id}" class="{"active" if path == active else ""}">{name}</a>'
            for path, name in PAGES)
        options = "".join(
            f'<option value="{g.id}" {"selected" if g.id == guild.id else ""}>{esc(g.name)}</option>'
            for g in guilds)
        return web.Response(content_type="text/html", text=f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Leo · {esc(title)}</title><style>{CSS}</style></head><body>
<canvas id="particles"></canvas>
<header><div class="logo">🦁 LEO</div>
<form method="get" style="margin:0"><select name="guild" onchange="this.form.submit()"
style="width:auto;padding:8px 12px">{options}</select></form>
<nav>{nav}</nav></header>
<main>{body}</main><script>{JS}</script></body></html>""")

    def login_page(self):
        return web.Response(content_type="text/html", text=f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Leo Dashboard</title><style>{CSS}</style></head><body>
<canvas id="particles"></canvas>
<main><div class="card login"><div class="logo" style="font-size:44px">🦁 LEO</div>
<p class="sub" style="margin:16px 0">Anti-nuke · Anti-raid · Tickets · Designer</p>
<a href="/login"><button>Login with Discord</button></a>
<p class="sub" style="margin-top:16px;font-size:13px">Server administrators only.</p>
</div></main><script>{JS}</script></body></html>""")

    async def _context(self, request):
        user_id = self._session_user(request)
        if user_id is None:
            return None
        guild, guilds = self._guild_for(request, user_id)
        if guild is None:
            return None
        return guild, guilds, self.bot.store.get(guild.id)

    # ---------- pages ----------
    async def overview(self, request):
        ctx = await self._context(request)
        if ctx is None:
            return self.login_page()
        guild, guilds, config = ctx
        msg = config["messages"]
        total_messages = sum(u["total"] for u in msg["users"].values())
        days = [(date.today() - timedelta(days=i)).isoformat()
                for i in range(13, -1, -1)]
        series = [sum(u["days"].get(d, 0) for u in msg["users"].values())
                  for d in days]
        top_inv = sorted(config["invites"]["stats"].items(),
                         key=lambda kv: invite_net(kv[1]), reverse=True)[:5]
        top_msg = sorted(msg["users"].items(),
                         key=lambda kv: kv[1]["total"], reverse=True)[:5]
        inv_rows = "".join(
            f'<div class="row"><span>&lt;@{uid}&gt;</span><b>Net {invite_net(e)}</b></div>'
            for uid, e in top_inv) or '<div class="row">No invite data yet</div>'
        msg_rows = "".join(
            f'<div class="row"><span>&lt;@{uid}&gt;</span><b>{u["total"]} msgs</b></div>'
            for uid, u in top_msg) or '<div class="row">No message data yet</div>'
        body = f"""
<h1>Overview</h1><p class="sub">{esc(guild.name)} · Leo command centre</p>
<div class="grid">
<div class="card"><div class="stat">{guild.member_count:,}</div><div class="label">Members</div></div>
<div class="card"><div class="stat">{len(guild.channels)}</div><div class="label">Channels</div></div>
<div class="card"><div class="stat">{total_messages:,}</div><div class="label">Messages tracked</div></div>
<div class="card"><div class="stat">{len(config['tickets']['open'])}</div><div class="label">Open tickets</div></div>
</div>
<div class="panel"><h2>📈 Message activity · 14 days</h2>{sparkline(series)}</div>
<div class="cols">
<div class="panel"><h2>🏆 Top inviters</h2>{inv_rows}</div>
<div class="panel"><h2>💬 Top messagers</h2>{msg_rows}</div>
</div>
<div class="panel"><h2>🛡 Systems</h2>
<div class="row"><span>Anti-Nuke</span>{pill(config['antinuke']['enabled'])}</div>
<div class="row"><span>Anti-Raid</span>{pill(config['antiraid']['enabled'])}</div>
<div class="row"><span>Lockdown</span>{pill(config['antiraid']['lockdown'])}</div>
<div class="row"><span>Tickets</span>{pill(config['tickets']['enabled'])}</div>
<div class="row"><span>Invite tracking</span>{pill(config['invites']['enabled'])}</div>
<div class="row"><span>Message tracking</span>{pill(config['messages']['enabled'])}</div>
</div>"""
        return self.page("Overview", "/", guild, guilds, body)

    async def moderation(self, request):
        ctx = await self._context(request)
        if ctx is None:
            return self.login_page()
        guild, guilds, config = ctx
        commands = ["ban", "kick", "timeout", "warn", "purge", "slowmode",
                    "lock", "unlock", "nick", "role", "userinfo", "serverinfo"]
        rows = "".join(f'<div class="row"><code>${c}</code>'
                       f'{pill(c not in config["disabled_commands"])}</div>'
                       for c in commands)
        records = self.bot.store.get(0).get("delegates", [])
        delegate_rows = "".join(
            f'<div class="row"><span>&lt;@{d["user_id"]}&gt;</span>'
            f'<span>since {esc(str(d["granted_at"])[:10])}</span></div>'
            for d in records) or '<div class="row">No delegates yet</div>'
        body = f"""
<h1>Moderation &amp; Commands</h1><p class="sub">Prefix <code>$</code> · {esc(guild.name)}</p>
<div class="cols">
<div class="panel"><h2>⚙ Settings</h2>
<form method="post" action="/save/moderation?guild={guild.id}">
<label>Moderation enabled</label>
<select name="enabled"><option value="1" {"selected" if config['moderation']['enabled'] else ""}>On</option>
<option value="0" {"selected" if not config['moderation']['enabled'] else ""}>Off</option></select>
<label>Mod log channel ID</label>
<input name="log_channel" value="{config['moderation']['log_channel'] or ''}" placeholder="Channel ID">
<label>Message log channel ID (edits/deletes)</label>
<input name="message_log_channel" value="{config['messages']['log_channel'] or ''}" placeholder="Channel ID">
<label>Invite log channel ID</label>
<input name="invite_log_channel" value="{config['invites']['log_channel'] or ''}" placeholder="Channel ID">
<button>Save settings</button></form></div>
<div class="panel"><h2>⌨ Command status</h2>{rows}</div>
<div class="panel"><h2>👑 Delegates (bot-owner managed)</h2>{delegate_rows}
<p class="sub" style="margin-top:10px;font-size:13px">View-only here. Grant or revoke in Discord with <code>$delegate</code> / <code>$undelegate</code> — bot owner only. Delegates can manage roles below Leo's top role through the bot.</p></div>
</div>"""
        return self.page("Moderation", "/moderation", guild, guilds, body)

    async def security(self, request):
        ctx = await self._context(request)
        if ctx is None:
            return self.login_page()
        guild, guilds, config = ctx
        an, ar = config["antinuke"], config["antiraid"]
        threshold_inputs = "".join(
            f'<label>{esc(k.replace("_", " ").title())} threshold</label>'
            f'<input type="number" name="th_{k}" value="{v}">'
            for k, v in an["thresholds"].items())
        body = f"""
<h1>Anti-Nuke &amp; Anti-Raid</h1><p class="sub">Audit-log defence · {esc(guild.name)}</p>
<div class="cols">
<div class="panel"><h2>🦁 Anti-Nuke</h2>
<form method="post" action="/save/antinuke?guild={guild.id}">
<label>Enabled</label><select name="enabled">
<option value="1" {"selected" if an['enabled'] else ""}>On</option>
<option value="0" {"selected" if not an['enabled'] else ""}>Off</option></select>
<label>Punishment</label><select name="punishment">
{''.join(f'<option {"selected" if an["punishment"] == p else ""}>{p}</option>' for p in ("strip", "kick", "ban"))}
</select>
<label>Window (seconds)</label><input type="number" name="window_seconds" value="{an['window_seconds']}">
{threshold_inputs}
<label>Threat log channel ID</label>
<input name="threat_log_channel" value="{an['threat_log_channel'] or ''}">
<button>Save anti-nuke</button></form></div>
<div class="panel"><h2>🛡 Anti-Raid</h2>
<form method="post" action="/save/antiraid?guild={guild.id}">
<label>Enabled</label><select name="enabled">
<option value="1" {"selected" if ar['enabled'] else ""}>On</option>
<option value="0" {"selected" if not ar['enabled'] else ""}>Off</option></select>
<label>Lockdown</label><select name="lockdown">
<option value="1" {"selected" if ar['lockdown'] else ""}>On — kick new joins</option>
<option value="0" {"selected" if not ar['lockdown'] else ""}>Off</option></select>
<label>Join rate limit</label><input type="number" name="join_rate_limit" value="{ar['join_rate_limit']}">
<label>Join window (seconds)</label><input type="number" name="join_window_seconds" value="{ar['join_window_seconds']}">
<label>Min account age (days, 0 = off)</label><input type="number" name="min_account_age_days" value="{ar['min_account_age_days']}">
<label>Mention limit</label><input type="number" name="mention_limit" value="{ar['mention_limit']}">
<label>Spam messages / window</label><input type="number" name="spam_messages" value="{ar['spam_messages']}">
<label>Block invite links</label><select name="block_invite_links">
<option value="1" {"selected" if ar['block_invite_links'] else ""}>On</option>
<option value="0" {"selected" if not ar['block_invite_links'] else ""}>Off</option></select>
<label>Auto slowmode (seconds, 0 = off)</label><input type="number" name="auto_slowmode_seconds" value="{ar['auto_slowmode_seconds']}">
<label>Log channel ID</label><input name="log_channel" value="{ar['log_channel'] or ''}">
<button>Save anti-raid</button></form></div>
</div>"""
        return self.page("Security", "/security", guild, guilds, body)

    async def tickets(self, request):
        ctx = await self._context(request)
        if ctx is None:
            return self.login_page()
        guild, guilds, config = ctx
        t = config["tickets"]
        styles = "".join(f'<div class="row"><span>🎨 {esc(name)}</span>'
                         f'<code>$design apply {esc(name)}</code></div>'
                         for name in CHANNEL_STYLES)
        palettes = "".join(f'<div class="row"><span>🎭 {esc(name)}</span>'
                           f'<code>$rolestyle create {esc(name)}</code></div>'
                           for name in ROLE_PALETTES)
        ramps = "".join(f'<div class="row"><span>🌈 {esc(name)}</span>'
                        f'<code>$gradient Name {esc(name)}</code></div>'
                        for name in GRADIENT_RAMPS)
        body = f"""
<h1>Tickets &amp; Designer</h1><p class="sub">{esc(guild.name)}</p>
<div class="grid">
<div class="card"><div class="stat">{len(t['open'])}</div><div class="label">Open tickets</div></div>
<div class="card"><div class="stat">{t['counter']}</div><div class="label">Tickets created</div></div>
<div class="card"><div class="stat">{len(CHANNEL_STYLES)}</div><div class="label">Channel styles</div></div>
<div class="card"><div class="stat">{len(ROLE_PALETTES)}</div><div class="label">Role palettes</div></div>
</div>
<div class="cols">
<div class="panel"><h2>🎫 Ticket settings</h2>
<form method="post" action="/save/tickets?guild={guild.id}">
<label>Enabled</label><select name="enabled">
<option value="1" {"selected" if t['enabled'] else ""}>On</option>
<option value="0" {"selected" if not t['enabled'] else ""}>Off</option></select>
<label>Support role ID</label><input name="support_role_id" value="{t['support_role_id'] or ''}">
<label>Ticket category ID</label><input name="category_id" value="{t['category_id'] or ''}">
<label>Transcript log channel ID</label><input name="log_channel" value="{t['log_channel'] or ''}">
<label>Categories (comma separated)</label>
<input name="categories" value="{esc(', '.join(t['categories']))}">
<button>Save tickets</button></form></div>
<div class="panel"><h2>🎨 Channel designer</h2>{styles}</div>
<div class="panel"><h2>🎭 Role styles</h2>{palettes}{ramps}</div>
</div>"""
        return self.page("Tickets & Designer", "/tickets", guild, guilds, body)

    # ---------- saves ----------
    async def save(self, request):
        ctx = await self._context(request)
        if ctx is None:
            raise web.HTTPFound("/")
        guild, guilds, config = ctx
        section = request.match_info["section"]
        form = await request.post()

        def as_int(name, default=0):
            try:
                return int(form.get(name, default))
            except (TypeError, ValueError):
                return default

        def as_id(name):
            value = str(form.get(name, "")).strip()
            return int(value) if value.isdigit() else None

        if section == "moderation":
            config["moderation"]["enabled"] = form.get("enabled") == "1"
            config["moderation"]["log_channel"] = as_id("log_channel")
            config["messages"]["log_channel"] = as_id("message_log_channel")
            config["invites"]["log_channel"] = as_id("invite_log_channel")
            back = "/moderation"
        elif section == "antinuke":
            an = config["antinuke"]
            an["enabled"] = form.get("enabled") == "1"
            if form.get("punishment") in ("strip", "kick", "ban"):
                an["punishment"] = form["punishment"]
            an["window_seconds"] = max(5, as_int("window_seconds", 60))
            for key in an["thresholds"]:
                an["thresholds"][key] = max(1, as_int(f"th_{key}", an["thresholds"][key]))
            an["threat_log_channel"] = as_id("threat_log_channel")
            back = "/security"
        elif section == "antiraid":
            ar = config["antiraid"]
            ar["enabled"] = form.get("enabled") == "1"
            ar["lockdown"] = form.get("lockdown") == "1"
            ar["block_invite_links"] = form.get("block_invite_links") == "1"
            for key in ("join_rate_limit", "join_window_seconds",
                        "min_account_age_days", "mention_limit",
                        "spam_messages", "auto_slowmode_seconds"):
                ar[key] = max(0, as_int(key, ar[key]))
            ar["log_channel"] = as_id("log_channel")
            back = "/security"
        elif section == "tickets":
            t = config["tickets"]
            t["enabled"] = form.get("enabled") == "1"
            t["support_role_id"] = as_id("support_role_id")
            t["category_id"] = as_id("category_id")
            t["log_channel"] = as_id("log_channel")
            cats = [c.strip() for c in str(form.get("categories", "")).split(",")
                    if c.strip()]
            if cats:
                t["categories"] = cats[:25]
            back = "/tickets"
        else:
            raise web.HTTPNotFound()
        await self.bot.store.save(guild.id)
        raise web.HTTPFound(f"{back}?guild={guild.id}")


    def _design_for(self, config, design_id):
        custom = config.get("designer", {}).get("custom_designs", {})
        if design_id in custom:
            return custom[design_id]
        theme, vibe = parse_design_id(design_id)
        return generate_design(theme, vibe) if theme else None

    async def designs(self, request):
        ctx = await self._context(request)
        if ctx is None:
            return self.login_page()
        guild, guilds, config = ctx
        q = request.query.get("q", "").strip().lower()
        selected_id = request.query.get("id", "gaming-classic")
        design = self._design_for(config, selected_id) or \
            generate_design("gaming", "classic")
        custom = config.get("designer", {}).get("custom_designs", {})
        cards, shown = [], 0
        for theme, (emoji, palette, _t, _e) in THEMES.items():
            for vibe in VIBES:
                did = f"{theme}-{vibe}"
                if q and q not in did:
                    continue
                if shown >= 60:
                    break
                shown += 1
                dots = "".join(
                    f'<span style="display:inline-block;width:12px;height:12px;'
                    f'border-radius:50%;background:#{c};margin-right:3px"></span>'
                    for c in palette)
                tag = " ✏️custom" if did in custom else ""
                cards.append(
                    f'<a class="card" style="text-decoration:none;color:inherit" '
                    f'href="/designs?guild={guild.id}&id={did}">'
                    f'<div style="font-size:26px">{emoji}</div>'
                    f'<b>{esc(did)}</b>{tag}<div style="margin-top:8px">{dots}</div>'
                    f'<div class="sub" style="margin:6px 0 0;font-size:12px">'
                    f'9 roles · 24 channels · staff area</div></a>')
            if shown >= 60:
                break
        roles_text, channels_text = design_to_text(design)
        role_rows = "".join(
            f'<div class="row"><span>{i + 1}. '
            f'<span style="color:#{r["colour"]}">⬤</span> {esc(r["name"])}</span>'
            f'<code>{esc(r["tier"])}</code></div>'
            for i, r in enumerate(design["roles"]))
        msg = request.query.get("msg", "")
        body = f"""
<h1>🎨 Server Designs</h1>
<p class="sub">{design_count():,} designs · {len(THEMES)} themes × {len(VIBES)} vibes ·
every design = role hierarchy + channels + private staff area · {esc(guild.name)}</p>
{f'<div class="panel"><b>{esc(msg)}</b></div>' if msg else ''}
<form method="get" style="display:flex;gap:10px;margin-bottom:18px">
<input type="hidden" name="guild" value="{guild.id}">
<input name="q" value="{esc(q)}" placeholder="Search designs… e.g. anime, royal, fire, hyderabadi">
<button style="margin:0">Search</button></form>
<div class="grid">{''.join(cards) or '<div class="card">No designs match.</div>'}</div>
<p class="sub" style="margin-top:12px">Showing {shown} — search to narrow down.</p>
<div class="panel" style="margin-top:22px"><h2>{design['emoji']} Editing: {esc(design['id'])}
{' (custom)' if design.get('custom') else ''}</h2>
<div class="cols"><div>{role_rows}</div>
<div><form method="post" action="/designs/save?guild={guild.id}&id={esc(design['id'])}">
<label>Roles — one per line: Name | #hex | tier
(administrator/manage/moderate/vip/booster/member), top = highest</label>
<textarea name="roles" rows="10">{esc(roles_text)}</textarea>
<label>Channels — # Category, [private] staff-only, [voice] voice channel</label>
<textarea name="channels" rows="16">{esc(channels_text)}</textarea>
<button>💾 Save my edited design</button></form>
<form method="post" action="/designs/apply?guild={guild.id}&id={esc(design['id'])}">
<label>Channels to SAVE (everything else old gets deleted on replace)</label>
<div style="max-height:180px;overflow:auto;border:1px solid var(--line);
border-radius:12px;padding:10px">{
''.join(f'<label style="display:block;margin:4px 0"><input type="checkbox" '
        f'name="keep" value="{c.id}" style="width:auto"> #{esc(c.name)}</label>'
        for c in guild.text_channels if not c.name.startswith("leo-data-"))
}</div>
<label><input type="checkbox" name="replace" value="1" checked style="width:auto">
 Replace mode — delete old channels not selected above</label>
<button>🏗 Apply this design to {esc(guild.name)}</button></form>
<form method="post" action="/designs/reset?guild={guild.id}&id={esc(design['id'])}">
<button>↩ Reset to original</button></form>
<p class="sub" style="margin-top:10px;font-size:13px">Applying creates missing roles
(in hierarchy order) and channels. In replace mode, old channels/categories not in
the design and not ticked to save are deleted (leo-data storage is never touched).
Leo's role should sit above the design roles for correct hierarchy.</p>
</div></div></div>"""
        return self.page("Designs", "/designs", guild, guilds, body)

    async def designs_action(self, request):
        ctx = await self._context(request)
        if ctx is None:
            raise web.HTTPFound("/")
        guild, guilds, config = ctx
        action = request.match_info["action"]
        design_id = request.query.get("id", "")
        design = self._design_for(config, design_id)
        if design is None:
            raise web.HTTPFound(f"/designs?guild={guild.id}&msg=Unknown+design")
        designer_cfg = config.setdefault("designer", {})
        custom = designer_cfg.setdefault("custom_designs", {})
        if action == "save":
            form = await request.post()
            edited = design_from_text(design, form.get("roles", ""),
                                      form.get("channels", ""))
            if edited is None:
                msg = "Invalid edit — need at least one role and category"
            else:
                custom[design_id] = edited
                designer_cfg["selected"] = design_id
                await self.bot.store.save(guild.id)
                msg = f"Saved custom design {design_id}"
        elif action == "reset":
            custom.pop(design_id, None)
            await self.bot.store.save(guild.id)
            msg = f"Reset {design_id} to original"
        elif action == "apply":
            form = await request.post()
            replace = form.get("replace") == "1"
            keep_ids = [int(v) for v in form.getall("keep", [])
                        if str(v).isdigit()]
            cog = self.bot.get_cog("Designer")
            created, skipped = await cog.apply_design(
                guild, design, replace=replace, keep_ids=keep_ids)
            designer_cfg["selected"] = design_id
            await self.bot.store.save(guild.id)
            msg = (f"Applied {design_id}: {len(created)} created, "
                   f"{len(skipped)} skipped (already existed)")
        else:
            raise web.HTTPNotFound()
        raise web.HTTPFound(
            f"/designs?guild={guild.id}&id={design_id}&msg="
            + msg.replace(" ", "+"))

    async def help_centre(self, request):
        cards = ""
        total = 0
        for category, commands in HELP_COMMANDS.items():
            total += len(commands)
            rows = "".join(
                f'<div class="cmd" data-search="{esc((cmd + " " + desc).lower())}">'
                f'<code>{esc(cmd)}</code><span>{esc(desc)}</span></div>'
                for cmd, desc in commands)
            cards += (f'<div class="panel help-cat"><h2>{esc(category)}</h2>'
                      f'{rows}</div>')
        body = f"""
<h1>🦁 Leo Help Centre</h1>
<p class="sub">Every command, setup guide and answer — prefix <code>$</code></p>
<div class="grid">
<div class="card"><div class="stat">{total}</div><div class="label">Commands listed</div></div>
<div class="card"><div class="stat">{len(HELP_COMMANDS)}</div><div class="label">Categories</div></div>
<div class="card"><div class="stat">24/7</div><div class="label">Anti-nuke + anti-raid</div></div>
</div>
<div class="search"><input id="q" type="search" placeholder="🔍 Search commands… try: ban, embed, invites"></div>
<div id="results">{cards}</div>
<div class="panel"><h2>🚀 Quick start</h2>
<div class="step"><b>1</b><p>Invite Leo and drag Leo's role <b>above</b> every role it must punish, restyle or move.</p></div>
<div class="step"><b>2</b><p>Run <code>$antinuke on</code> and <code>$antiraid on</code>. Whitelist only people you fully trust with <code>$whitelist add @user</code>.</p></div>
<div class="step"><b>3</b><p>Set up tickets with <code>$ticketsetup @support #category #log</code>, then post <code>$ticketpanel</code>.</p></div>
<div class="step"><b>4</b><p>Design your server with <code>$design list</code>, post a rulebook with <code>$embed rules</code>, and configure everything else on this dashboard.</p></div>
</div>
<div class="panel"><h2>❓ FAQ</h2>
<details><summary>Why can't Leo punish or move a role?</summary><p>Discord hierarchy: Leo can only act on roles below Leo's own top role. Move Leo higher in Server Settings → Roles. The bot owner and delegates can manage roles below Leo even if their own role is lower.</p></details>
<details><summary>What counts as fake invites?</summary><p>Rejoins, bot accounts and detected alts are <b>Fakes</b>. Real members who joined then left are <b>Left</b>. Net = Total − Fakes − Left.</p></details>
<details><summary>How do I make the cute rulebook embed?</summary><p>Run <code>$embed rules #rules #f7a8c4</code> and attach a banner image to the command. Use <code>$embed custom</code> for your own title, body and footer.</p></details>
<details><summary>Who can use this dashboard?</summary><p>Server administrators and the bot owner. Log in with Discord from the home page.</p></details>
<details><summary>Leo went offline — what happened?</summary><p>Free hosting sleeps when idle. Ping the <code>/health</code> page every 5 minutes with an uptime monitor to keep Leo awake.</p></details>
</div>
<script>
const q=document.getElementById('q');
q.addEventListener('input',()=>{{const v=q.value.toLowerCase().trim();
document.querySelectorAll('.cmd').forEach(el=>{{
el.style.display=!v||el.dataset.search.includes(v)?'':'none'}});
document.querySelectorAll('.help-cat').forEach(cat=>{{
const any=[...cat.querySelectorAll('.cmd')].some(el=>el.style.display!=='none');
cat.style.display=any?'':'none'}});}});
</script>"""
        ctx = await self._context(request)
        if ctx is not None:
            guild, guilds, _config = ctx
            return self.page("Help Centre", "/help", guild, guilds, body)
        return web.Response(content_type="text/html", text=f"""<!doctype html>
<html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Leo · Help Centre</title><style>{CSS}</style></head><body>
<canvas id="particles"></canvas>
<header><div class="logo">🦁 LEO</div><nav>
<a href="/">Dashboard</a><a href="/help" class="active">Help Centre</a>
</nav></header>
<main>{body}</main><script>{JS}</script></body></html>""")

    async def health(self, request):
        return web.json_response({"ok": True, "bot": "Leo",
                                  "guilds": len(self.bot.guilds),
                                  "ready": self.bot.is_ready()})

    def app(self):
        app = web.Application()
        app.router.add_get("/", self.overview)
        app.router.add_get("/moderation", self.moderation)
        app.router.add_get("/security", self.security)
        app.router.add_get("/tickets", self.tickets)
        app.router.add_get("/designs", self.designs)
        app.router.add_post("/designs/{action}", self.designs_action)
        app.router.add_get("/login", self.login)
        app.router.add_get("/callback", self.callback)
        app.router.add_post("/save/{section}", self.save)
        app.router.add_get("/help", self.help_centre)
        app.router.add_get("/health", self.health)
        return app

    async def start(self, port):
        runner = web.AppRunner(self.app())
        await runner.setup()
        await web.TCPSite(runner, "0.0.0.0", port).start()
        return runner
