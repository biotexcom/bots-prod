# Hand-off — owner-console-K1 (skeleton)

**Backlog row:** `docs/development/backlog.md` → infra → "owner-console-K1".
**Design:** `docs/development/plans/2026-07-06-owner-console-design.md` (READ FIRST — the full spec; §3.1 defines K1's slice).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `3fa71420`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
K1 = the console skeleton: a NEW top-level `console/` package — a separate aiogram polling process
(own bot @lab_console_bot, sole allowed user = owner id **8788019226**) giving the owner a Telegram
console over Claude Code sessions on LAB. Deliverable: «Main» control desk (create / list / close /
rename sessions), one private-chat topic per session with live status icons (⚡️ working / ☕️ idle),
Redis session registry, turns running on our existing engine (`ClaudeProcessManager` subclass) with
the QA-assistant-style NON-streamed reply (animated placeholder → full answer). Live streaming is
K2; `/model`/`/account`/`/status`/workspaces/systemd are K3.

## LOCKED decisions (owner — never re-litigate)
- ONE place = Telegram. Claude mobile app / Remote Control OUT; official Channels plugin = interim tool only, NOT the base.
- Engine = variant B: headless resume chain via `ClaudeProcessManager` subclass (Agent SDK). tmux is NOT part of session mechanics (internal plumbing only). Terminal door = `claude --resume <id>` between turns.
- Placement: top-level `console/` in THIS monorepo (own process; imports shared `libs/`); tests in `tests/console/` (NOT tests/apps/); templates as a package `console/templates/`; `.dockerignore` gets line `console` (next to `optimizer`, line ~64) — never ships to prod.
- Topics UX: private-chat topics (Bot API 9.4); General renamed «Main» (name ONLY — General cannot carry a custom icon); one topic = one session; icons flipped via `editForumTopic`: ⚡️ `5312016608254762256` / ☕️ `5350392020785437399` (verified live from the 112-icon `getForumTopicIconStickers` set); topic name = session name ≤40 chars (TG hard limit 128, ~30 visible), word-boundary trim + «…».
- «Main» v1 = EXACTLY 3 functions (list / create / close) + slash commands. NO reports (cut: «строим просто каркас»), NO work-done notifications (native per-topic unread badges/pushes suffice — owner's catch). Terminology: a session's WORK finishes; the session stays alive.
- Session list: body = «№. name» ONLY (no status text/durations); buttons = number only, NATIVE color (`style="success"` green = working / `"danger"` red = idle), ≤5 per row; list message is ephemeral (deleted after use).
- Create flow: order in «Main» → topic created → task text becomes topic's FIRST message → order+ack deleted from «Main» (desk stays clean).
- Close flow: ALWAYS full confirmation; deletes topic + stops run; transcript on disk SURVIVES → `/resume` reopens into a fresh topic.
- Rename: `/rename` INSIDE the topic (bot-FSM, `CHAT_TOPIC` — prod switched from `USER_IN_TOPIC` in ф5а, 2026-07; in DM topics the FSM key is identical either way since chat == user in a private chat, and the surface is owner-gated regardless); input NOT forwarded to Claude; validation = full English sentences; error + offending message auto-delete after 3 s (prod transient-reply pattern), prompt stays.
- UI language = ENGLISH, full unabbreviated texts. `_t(ru,uz)` deliberately NOT used — conscious, owner-approved exception (single-user surface); recorded in design §5.10.
- Management (menu/FSM/confirms) is handled by the BOT and never forwarded to Claude; only plain text in a topic's normal mode goes to the session.
- ConsolePool max 3 concurrent working sessions; 4th = honest «queued».
- Console may edit its own source via a session; changes take effect ONLY on explicit owner-approved console restart.
- Instant-ack rule: bot CODE posts «⏳ Working on it…» <1 s after every owner message (reuse `claude_runner` walking-dots animator); failure → full error banner (`classify_error().banner_or`, `/account` hint on limits); silence impossible.
- Each phase's plan ≤15 SMALL TDD tasks (owner rule).

## SCOPE of next step (Plan for K1 only)
Write the zero-context TDD plan for design §3 changes **1–9 + partial 10 (engine subclass + pool + registry-keyed session store, WITHOUT the `text_delta`/`tool_activity` event extension) + 16 (logging base) + 17 (tests/mocks for what K1 uses) + 18 (.dockerignore, BotFather doc)**. First plan task MUST be the topic-mode probe (grill §5.2): live `others/` script against @lab_console_bot — enable topic mode via BotFather, then create/edit/delete a topic in the owner's DM; fallback if unavailable = tiny private forum supergroup behind the same topic-manager interface. Mock parity tasks: `createForumTopic`/`editForumTopic`/`deleteForumTopic`/`editGeneralForumTopic` in `tests/mock_server/` + validators + `/mock-sync`. New Settings keys (`console_bot_token`, `console_owner_ids`, `console_workspace_default`) — workspace ALLOWLIST enforcement is K3; K1 hardcodes default `/root/clinic-bot`.

## READ-FIRST
1. `docs/development/plans/2026-07-06-owner-console-design.md` — the whole spec; §3.1 K1 row scopes this phase; §4.1–4.5 + 4.9 are K1's detail.
2. `apps/qa/features/qa_assistant/handlers/handler.py` + `apps/qa/providers/qa_provider.py` — the closest working template (Telegram msg → Claude session → rendered answer; placeholder animation via `libs/llm/engine/claude_runner.py::run_once`).
3. `libs/llm/engine/claude_process_manager.py` (esp. `_build_options`, `send()`, DI rule §15) + `libs/llm/engine/redis_session_store.py` (K1 adds a `"console"` surface Literal; pointer must key by CONSOLE SESSION id, not telegram_id — one owner, many sessions!).
4. `libs/topics/topic_service.py` + `apps/lab/features/dialog/` — topic machinery + topic-scoped routing patterns (`message_thread_id`, `FSMStrategy.CHAT_TOPIC` — the global strategy since ф5а).
5. `.claude/skills/building-telegram-bots/bot-forum-topics.md` (private-chat topics 9.3/9.4 specifics, General methods) + `bot-keyboards.md` (button `style` colors 9.4).
6. `libs/telegram/llm_message.py::send_llm_text` (final-answer rendering, HTML + 4096 split) and `libs/templates/claude_banners.py` (error banners).
7. Memory file `/root/.claude/projects/-root-clinic-bot/memory/project_owner_bridge_concept.md` — full owner-decision trail if any wording needs re-checking.

## GOTCHAS
- **Spike artifacts are LIVE:** the official plugin session polls @lab_console_bot in tmux `console-spike` (`claude --channels plugin:telegram@claude-plugins-official --dangerously-skip-permissions`, cwd /root/clinic-bot). The console REUSES this bot token → **stop the tmux session before the console's first start** (two getUpdates pollers = loud 409). Token lives in `~/.claude/channels/telegram/.env` (chmod 600). Keep the plugin usable for the owner until K1 ships.
- Owner telegram id = **8788019226** (captured during pairing; also wanted for RETRO_TG_CHAT_ID elsewhere).
- Private-chat topics need a ONE-TIME owner action (BotFather Mini App topic-mode enable); check `User.has_topics_enabled` at `/start` and instruct if missing. This is K1 plan task 1's probe.
- `editForumTopic` CANNOT change `icon_color` — only name + `icon_custom_emoji_id`; status flips must use the custom-emoji ids above. General topic: `editGeneralForumTopic(name)` only, no icon.
- `deleteForumTopic` is irreversible for the Telegram view AND deletes its messages — that's fine (transcript survives on disk), but the confirm text must say it.
- `ManagerAccessMiddleware` deliberately NOT reused (DB-backed, manager-oriented); owner gate = plain id filter on message+callback at router root, silent drop + log for everyone else.
- aiogram 3.29.1 in the repo — supports everything needed (topics 3.25+, button `style` 3.25+, `sendMessageDraft` 3.26+ for K2).
- Engine deny-lists: console must pass `tools="default"` (full toolset) — the OPPOSITE of normalizer's `DENY_ALL_FS`; don't copy-paste the deny constants.
- `RedisSessionStore` today keys pointers by `telegram_id` — K1's registry must map console-session-id → claude session; do NOT key by owner id (one owner, N parallel sessions).
- Callback-tap on a session list button cannot deep-link a topic reliably — design §4.4 proposes a self-deleting `t.me` topic-link message; verify at Plan (small probe or accept the link-message).
- The clinic dev bot is untouched — console is a SEPARATE process; do not wire anything into `main.py`/`apps/*`.
- Plugin's own menu (/start /help /status on @lab_console_bot) is the PLUGIN's — the console will register its own commands via `set_my_commands` when it takes over the token.
- Design §4.6 event extension (`text_delta`/`tool_activity`) is K2 — K1 uses the CURRENT `send()` event surface as-is.

## NOT DONE / residual (mandatory)
- System spec `docs/system/apps/console/` NOT drafted as a separate file — design §4 carries the behavioural draft; per knowledge-sync gate, re-review at Plan and finalize at Execute. Manager skill N/A (owner-only surface, no manager exposure). No LLM-surface brain needed (console sessions are plain Claude Code sessions on the repo's own CLAUDE.md).
- Two load-bearing external bets NOT proven yet, by design: (a) topic-mode in owner's DM client (K1 plan task 1 probe, fallback = private forum supergroup); (b) `sendMessageDraft` + markup inside a private-chat topic (K2 plan task 1 probe, fallback = throttled edit-streaming). Both have specified fallbacks (design §5.1–5.2).
- Channels plugin spike left RUNNING deliberately (interim tool for the owner) — see first GOTCHA for the hand-over rule.
- `/sessions`-button → topic navigation mechanism unverified (see GOTCHAS) — resolve at Plan.
- process-observations appended this session: **0** (honest zero — no process-rule friction observed; the session was Design-stage dialog + spikes).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/2026-07-06-owner-console-k1-plan.md` (≤15 small TDD tasks; task 1 = topic-mode probe).

## OUT of scope
- K2 (draft streaming, ⏹ Stop, steering, engine event extension) and K3 (`/model`, `/account`, `/status`, foreign workspaces, systemd, reconcile) — separate phases, same design.
- Report hub, prod-bot decision requests, Claude app/Remote Control, multi-user, RU/UZ i18n of the console, any prod deployment.
- The clinic bot (`apps/*`, `main.py`) — zero changes.
