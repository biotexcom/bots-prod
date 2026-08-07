# System — tg_rooms MCP

Technical twin of the owner-invoked room-estate tool: one MTProto userbot behind a unix socket, an MCP server in front of it, and the guardrails that keep prod from being touched by accident. Source of truth: `tooling/mcp/tg_rooms/` code.
Cross-links: `system/libs/rooms.md`, `system/apps/lab/general-board.md`, `system/tooling/selfheal.md`.

Everything a BOT is not allowed to do lives here: creating a supergroup, turning it into a forum, promoting the bot with its seven rights, writing the room's sixteen permission switches, pinning General, enumerating members, and watching for deletions. Nothing else in the tree imports pyrogram.

## Screens ↔ files

| Concern | File · symbol |
|---|---|
| The MCP server + its tools | `tooling/mcp/tg_rooms/server.py` |
| Which environment, and its secrets | `tooling/mcp/tg_rooms/profiles.py::load_profile` |
| The prod guardrails | `tooling/mcp/tg_rooms/guard.py` |
| The prod remote runner | `tooling/mcp/tg_rooms/ops_prod.py` |
| Daemon entrypoint (socket · heartbeat · signals) | `tooling/mcp/tg_rooms/daemon/main.py` |
| The daemon's profile from the environment | `tooling/mcp/tg_rooms/daemon/config.py` |
| The command protocol (one JSON line each way) | `tooling/mcp/tg_rooms/daemon/protocol.py` |
| The verb dispatch | `tooling/mcp/tg_rooms/daemon/commands.py` |
| The concrete MTProto client | `tooling/mcp/tg_rooms/daemon/userbot.py::PyrogramUserbot` |
| The deletion observer | `tooling/mcp/tg_rooms/daemon/observer.py` |
| Its feed, over the real tables | `tooling/mcp/tg_rooms/daemon/deletion_feed.py` |
| The dev unit | `tooling/mcp/tg_rooms/systemd/tg-rooms-daemon.service` |
| The permission constants (drift-locked) | `libs/telegram/room_permissions.py` |

## The two processes

**The daemon** runs OUTSIDE the bot, one per environment, holding exactly one Telegram account. It listens on a unix socket (`asyncio.start_unix_server`), answers newline-delimited JSON commands, beats a heartbeat every 60 s and pages `room_daemon_silent` at ERROR the moment its client is not connected — a userbot that silently lost its connection looks exactly like a quiet day. It attaches `setup_telegram_error_handler` to its OWN aiogram `Bot`, because nothing else would forward its failures to the error topic.

**The MCP server** is what the owner's session talks to. It never touches Telegram itself: every privileged act is a command down the socket. Its tools are `bootstrap_lab`, `add_manager`, `deactivate_manager`, `add_lab_operator`, `remove_lab_operator`, `sync_group_members`, `rename_room`, `set_room_photo`.

**The daemon's verbs** are `ping`, `create_room_pair`, `set_permissions`, `promote_bot`, `pin_general`, `rename_room`, `set_room_photo`, `list_members`. The eighth exists because the Bot API cannot enumerate a supergroup's members at all, so `sync_group_members` has no other way to compare a real chat against the roster.

## Configuration and secrets

`daemon/config.py` reads EVERYTHING from the environment and fails LOUD at startup on a half profile — a daemon that boots incomplete would fail later, on a live bootstrap, in front of the owner. Required: `TG_ROOMS_PROFILE`, `TG_ROOMS_API_ID`, `TG_ROOMS_API_HASH`, `TG_ROOMS_SESSION_DIR`, `TG_ROOMS_SOCKET_PATH`, `TG_ROOMS_DSN`. Optional: `TG_ROOMS_BOT_TOKEN` + `TG_ROOMS_ERROR_GROUP_ID` / `TG_ROOMS_ERROR_TOPIC_ID` for the error handler.

The account file lives OUTSIDE the tree (dev: `/root/.tg_rooms/dev/tg_rooms_dev.session`, chmod 600). Its basename is FIXED at `tg_rooms_<profile>` — one daemon per environment holds exactly one account — and the path is never rendered into any output or log line.

## The prod guardrails

`guard.py::ensure_bot_call_allowed` refuses `logOut` / `close` / `setWebhook` / `getUpdates` on the prod profile IN CODE (queue §15 c1): those four can take the production bot off Telegram, and a tool that can do it by accident is a tool that eventually will. `record_prod_call` journals every prod-profile invocation. `ops_prod.py` runs the prod half through a CONFIGURED remote command (`TG_ROOMS_PROD_REMOTE_CMD`) rather than a container name this repo cannot verify.

## Permissions (T15)

`libs/telegram/room_permissions.py` holds the sixteen `ChatPermissions` switches and the seven `ChatAdministratorRights` the bot takes, with drift-locks that go RED when Telegram grows a seventeenth. `daemon/userbot.py` reads them field-by-field into pyrogram's identically-named models — it restates no policy, so the aiogram constants stay the one source of truth.

**A live defect the offline tests could not see (T20).** `setChatPermissions` returned success and `getChat` then read photos/videos/documents/audios/voices/round-videos back as `False`. pyrogram writes MTProto's LEGACY umbrella `send_media` from `can_send_media_messages`, which aiogram DROPPED when Bot API split media into six kinds — so it arrived as `None`, and «unknown» writes as «banned», overriding the six granular flags sent beside it. A room that cannot carry a photo is a room the lab surface cannot use at all. Fixed by deriving the umbrella; `tests/tooling/mcp/tg_rooms/test_permission_translation.py` holds it offline now.

**`promote_bot` cannot take a bot ID.** `PEER_ID_INVALID`: a fresh MTProto session holds no access hash for a user it has never seen, and a non-member cannot be promoted. It takes a `@username`, adds the bot, then promotes.

## The deletion observer (C5, T37)

A bot cannot see a human delete a message; the userbot can, and it holds the creator rights that let it remove the twin. `PyrogramUserbot.watch_deletions` registers an `on_raw_update` handler and acts on `raw.types.UpdateDeleteChannelMessages(channel_id, messages)` — a documented field set, deliberately NOT the high-level `on_deleted_messages` whose supergroup shape is unverified.

`observer.py::mirror_deletion` marks each id in the feed and deletes its twin. Three rules:
- A message the feed does not know is a quiet no-op — a room holds plenty of lines that were never mirrored.
- Deletion is BEST-EFFORT by design: the mark is written FIRST and stays written whatever Telegram says next, because the feed's job is to record what happened and a twin that could not be removed does not un-happen it. A twin already gone is success.
- A refusal pages `room_deletion_twin_failed` at ERROR and the loop carries on — this runs inside the userbot's raw-update stream, where one room's refusal must not take the observer down for every other room.

`deletion_feed.py::PostgresDeletionFeed` answers the observer's three questions straight from `call_bot.rooms` and `call_bot.room_messages` over the daemon's own small pool (1–2 connections from `TG_ROOMS_DSN`): importing `libs.rooms` here would drag the whole aiogram/dishka graph into a process with no use for it. Its twin lookup searches BOTH directions of the pair.

## Runbook

1. Bring the daemon up: `systemctl --user start tg-rooms-daemon` (dev unit in `systemd/`), or run `python -m tooling.mcp.tg_rooms.daemon.main` with the environment above.
2. Register the MCP server at LOCAL scope in the session that needs it — it is owner-invoked, never wired into the bot process.
3. `bootstrap_lab` creates the PAIR, writes both `call_bot.rooms` rows and returns the two join-request links. **The lab surface routes NOTHING until those rows exist** — a lab with no rooms is absent from the registry by design (queue §11 (10): the lab is undeployed), but it will look like «the lab broke» to anyone who starts the bot without it.
4. Hand the links out. The bot approves against the roster and tags each arrival.

## Not done / live-fire state

- T20 ran six probes against real Telegram on the dev account. Probe 5 (join-by-link) is BLOCKED: the dev userbot is the room's creator and cannot request to join its own group — it needs a second human account. Probe 6 (reaction mirroring) was deferred at the time and is unblocked as of T36.
- The PROD half is blocked on the owner: the prod number and its api pair are deliberately not issued yet.
- Login lesson for prod's turn: a login code FORWARDED or TYPED inside any Telegram chat is voided instantly by Telegram (two codes died that way). The working shape is a wait-mode script that holds one connection while the owner types the code into a terminal.

## Files

- `tooling/mcp/tg_rooms/` — `server.py` · `profiles.py` · `guard.py` · `ops_prod.py` · `daemon/`
- `libs/telegram/room_permissions.py`
- Tests: `tests/tooling/mcp/tg_rooms/`
- Cross-links: `system/libs/rooms.md` · `system/apps/lab/general-board.md`
