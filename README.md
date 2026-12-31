# 🦁 Leo — Discord Bot

Anti-nuke, anti-raid, tickets, moderation, channel designer, role styles,
invite tracking and message tracking — with a futuristic 4-page web
dashboard. Prefix: `$`.

## Features

- **Anti-Nuke** — audit-log detection of mass channel/role delete+create,
  mass ban/kick, webhook abuse and bot adds. Per-guild thresholds,
  punishment options (strip roles / kick / ban), whitelist,
  guild-owner + bot-owner bypass, threat log channel.
- **Anti-Raid + Message Checker** (Nuke Guard style) — join-rate raid
  detection with auto-lockdown, new-account filter, and a full message
  checker: invite-spam strikes (delete + mute after limit), mass mentions
  counting every repeat (`@everyone` counts fully), mention bursts across
  messages, message flooding, duplicate spam, link filter, safe-haven
  channels (`$safechannel`). Punishment is a timeout plus clearing the
  offender's recent messages. Lockdown mode (`$lockdown on/off`) and
  auto-slowmode included.
- **Server Backup** — `$backup create/list/preview/restore` snapshots roles
  and channels (with permission overwrites) into the data server, auto
  daily, keeps the last 5. Restore is conservative: it only recreates
  missing roles/categories/channels, never deletes or edits existing
  structure.
- **Tickets** — `$ticketpanel` with category select, private channel per
  ticket, claim button, close button saving a transcript to the log channel,
  support role + category config (`$ticketsetup`).
- **Moderation & commands (`$`)** — ban, kick, timeout/mute, unmute, warn +
  warning history, purge, slowmode, lock/unlock, role add/remove/create,
  nick, userinfo, serverinfo, avatar, ping, categorised `$help`.
- **Channel Designer** — `$design list/apply <style>` builds styled
  category + channel layouts (aesthetic, gaming, minimal, royal, anime),
  `$restyle <style>` decorates an existing channel, `$template <style>`
  applies a full server template preset.
- **Role Styles** — `$rolestyle create <palette>` (sunset, ocean, royal,
  pastel, neon, mono), `$gradient <name> <ramp>` gradient-look role sets,
  `$rolecolour`, `$rolerename`, `$bulkstyle <palette>` bulk recolour.
- **Invite Tracking** — caches invites, attributes joins to inviters, and
  tracks **Total / Fakes** (rejoins, bots, detected alts) **/ Left /
  Net = Total − Fakes − Left**. `$invites`, `$invitetop`, `$invitereset`,
  `$invitelog #channel`. **Requires the Manage Server permission** to read
  guild invites.
- **Message Tracking** — per-user and per-channel counts, daily/weekly
  activity, edit/delete logging with before/after content, plus
  `$snipe`/`$editsnipe`/`$clearsnipe` (2-hour cache, checker-deleted
  messages excluded). `$messages`, `$msgtop`, `$channelstats`. Counters batch in memory and flush
  periodically, so the data guild is never spammed per message.
- **Delegation & Role Authority** — only the bot owner grants/revokes
  delegates (`$delegate`, `$undelegate`, `$delegates`); delegates cannot
  delegate or revoke anyone. The list is global, stored in the data guild.
  Owner and delegates can assign/remove (`$give`/`$take`, `$role add/remove`)
  and reposition (`$rolemove`) roles **below Leo's top role** even when
  their own top role is lower. Hard limits nobody crosses through Leo:
  roles at/above Leo's top role, @everyone, managed/integration roles.
  Regular members keep normal Discord hierarchy. Every bypass action is
  logged; anti-nuke exempts delegates for role actions but still logs them.
  Delegate list is view-only on the dashboard Moderation page.
- **Embed Builder** — `$embed rules/welcome/announcement [#channel] [#hex]`
  posts cute Components V2 containers (accent colour, banner/divider
  images, separator, styled markdown text, footer) like designer rulebooks.
  `$embed custom #channel #hex Title | body | footer` for your own text;
  attach an image to the command to use it as the banner. Admin only.
- **Help Centre** — futuristic searchable command centre at `/help`
  (public, no login) with every command, quick-start guide and FAQ;
  `$help` in Discord posts the same categories as a styled container
  linking back to it.
- **Dashboard** — futuristic dark-glass website (Overview,
  Moderation & Commands, Anti-Nuke & Anti-Raid, Tickets & Designer,
  Help Centre) with
  Discord OAuth login, animated particle/grid background, glowing stat
  cards, activity sparkline, top inviters/messagers, and settings forms
  that save through the storage layer. Fully responsive for phone use.

## Storage: database in a server (like Nuke Guard 007)

Primary storage is a **private data guild**. Each server's config JSON is
stored in a marker channel (`leo-data-<guild_id>`) inside that guild,
chunked across messages, and rediscovered by marker name/topic on restart —
so settings survive hosts with no persistent disk. If `DATA_GUILD_ID` is
not set, Leo falls back to a local `data/config.json` file.

Setup: create a private Discord server only you and Leo are in, invite Leo
with **Manage Channels + Send Messages + Read Message History** there, and
put that server's ID in `DATA_GUILD_ID`.

## Setup

1. Create an application at https://discord.com/developers/applications,
   add a Bot, and copy the token.
2. Enable privileged intents on the Bot page: **Server Members Intent**
   and **Message Content Intent**.
3. Under OAuth2, add the redirect URI `<DASHBOARD_URL>/callback`
   (for example `https://leo-discord-bot.onrender.com/callback`).
4. Invite Leo with permissions: Administrator (simplest), or at minimum
   Manage Channels, Manage Roles, Manage Messages, Kick/Ban Members,
   Moderate Members, Manage Server (invite tracking), View Audit Log
   (anti-nuke), Send Messages, Embed Links, Read Message History.
   Leo's role must sit **above** roles it should punish or restyle.
5. Deploy on Render as a Web Service:
   - Build command: `pip install -r requirements.txt`
   - Start command: `python main.py`
   - Or use the included `render.yaml` blueprint.
6. Set environment variables **in the Render dashboard, by your own hand**
   (never paste secrets into chat or code):

   | Variable | Value |
   |---|---|
   | `DISCORD_TOKEN` | Bot token from the developer portal |
   | `BOT_OWNER_ID` | Your Discord user ID |
   | `DATA_GUILD_ID` | Private data server ID |
   | `DASHBOARD_URL` | Public URL, no trailing slash |
   | `DASHBOARD_SECRET` | Any long random string you invent |
   | `DISCORD_CLIENT_ID` | Application ID |
   | `DISCORD_CLIENT_SECRET` | OAuth2 client secret |

7. Open the dashboard URL, log in with Discord, pick your server, and
   configure. In Discord, run `$help`, `$ticketpanel`, `$design list`.

Notes: free Render services sleep when idle, which pauses the bot; an
uptime pinger hitting `/health` or a paid instance keeps it awake. If
Discord rate-limits login (429) on a shared host IP, Leo backs off and
retries inside the process — do not spam redeploys.

## Development

```bash
pip install -r requirements.txt
python -m unittest discover -s tests -v
python main.py   # needs env vars set
```
