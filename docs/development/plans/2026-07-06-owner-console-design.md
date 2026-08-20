# owner-console — design (Phase 1 of owner-bridge)

## 1. Problem

**Context.** The owner wants to do his daily work with Claude Code from Telegram — new designs,
running sessions, switching models and subscriptions — with the exact same workspace he uses from
the terminal (same LAB server, same `/root/clinic-bot`, same `~/.claude` config/memory/session
store). Telegram is *one more door into the same room*, and the owner explicitly rejected any
second app (Claude mobile app / Remote Control): **one place = Telegram**.

**Research & spike (2026-07-06).** Three research angles were run (codebase reuse map · official
headless facts via docs · prior art). Anthropic's official **Channels** Telegram plugin was spiked
LIVE on LAB: plugin installed, bot **@lab_console_bot** created, owner paired (allowlist locked to
owner id **8788019226**). Findings:

| Spike check | Official plugin result |
|---|---|
| Answers about the repo | ✅ works |
| Permission relay as chat buttons | ✅ works (strong point) |
| Formatting (bold/links/code) | ❌ plain text only |
| Permission asked even to *reply* | ⚠️ bureaucratic friction |
| Live progress while working | ❌ typing indicator only (manual `edit_message` tool exists) |
| Cancel a running task | ❌ absent (no documented mechanism) |
| Draft streaming, colored buttons, topic management | ❌ impossible (plugin owns rendering) |

The owner then specified a concrete UX (draft-streamed output with a moving ⏹ Stop button, colored
session buttons, topic-per-session, English UI) — **none of which the plugin can deliver**. The
plugin stays as an *interim tool* until the console ships; it is NOT the base.

**Decision drivers.** (a) Maximum reuse of battle-tested machinery — write as little new code as
possible (owner directive); (b) owner UX spec is fixed (collected verbatim this session, §4);
(c) LAB-only — must never ship to prod; (d) never-silent — every owner message gets an instant
receipt; (e) all state survives restarts (project rule: state in Redis); (f) the console process
must survive dev-bot restarts (it supervises the sessions that edit the dev bot).

**Success criteria.** Owner runs a full working session from Telegram: creates it from «Main»,
watches the work stream live, stops it with ⏹, renames/closes topics, switches model and
subscription by command, continues yesterday's session after a server reboot, and can open the
same session in the terminal via `claude --resume <id>`.

**Out of scope.** Report hub (weekly/daily reports → Telegram → discussion) — cut by owner
(«строим просто каркас»); prod-bot decision requests (brain escalations) — future phase; Claude
mobile app / Remote Control; official Channels plugin as a base; multi-user access; manager-facing
anything (owner-only surface).

## 2. Decision

**Build a custom console bot** — a separate process in the monorepo — **on our own engine**
(variant B): the `ClaudeProcessManager` / Agent-SDK headless resume chain that already powers the
QA assistant and the lab dialog in production.

Options considered:

| Option | Verdict |
|---|---|
| **(1) Official Channels plugin as console** | Rejected — cannot deliver the owner's UX (table in §1); stays as interim tool. |
| **(2) Custom bot, tmux-interactive engine (ccbot-style)** — live `claude` TUI in a tmux window, input via send-keys, output via tailing session JSONL | Rejected by owner (variant A). Brittle: send-keys fights TUI popups (observed live during spike pairing), JSONL format is officially unstable, no structured stream events, cancel = faked Esc keystroke. |
| **(3) Custom bot, our headless engine (variant B)** — every owner message continues the session by id (`resume`), structured `StreamEvent` streaming, native cancel, per-turn model override | **CHOSEN** (owner approved). Reuses `ClaudeProcessManager`, `RedisSessionStore`, pools, `claude_runner`, banners nearly wholesale. Terminal door stays: `claude --resume <session_id>` picks the same conversation up between turns (mid-turn live terminal attach impossible — accepted trade-off). |

tmux is thereby demoted to internal plumbing (not part of session mechanics). No weighted matrix:
option 3 dominates on every driver (reuse, robustness, cancel, streaming) — the only counter-point
(mid-turn terminal attach) was accepted by the owner explicitly.

**Architecture style** (per `python-layered-architecture`: simple bot → Layered): thin aiogram
handlers → services (session registry, stream renderer, engine facade) → engine/external clients
behind narrow Protocols. Placement decisions (owner-approved):

```
/root/clinic-bot/
├── console/                  ← NEW top-level package = the console (own process)
│   ├── main.py               ← entrypoint, own bot token, webhook-free (polling)
│   ├── features/             ← aiogram handlers per flow
│   │   ├── menu/             ← slash commands wiring
│   │   ├── sessions/         ← create / list / close / rename
│   │   └── stream/           ← receipt, draft stream, ⏹ Stop, mid-run steering
│   ├── services/             ← SessionRegistry, ConsoleEngine facade, reconcile
│   ├── providers/            ← Dishka providers (own container)
│   └── templates/            ← package (menu.py, stream.py, errors.py …), ENGLISH
├── libs/telegram/draft_stream.py   ← NEW shared renderer (see §4.6)
└── tests/console/            ← mirrors console/ (NOT tests/apps/ — console is not an apps/* app)
```

- Separate **process** (own systemd unit on LAB), same **repo** — so `libs/` is imported directly;
  a standalone repo would kill reuse. Precedent: `optimizer/`.
- `.dockerignore` gets line `console` (next to existing `optimizer`, line 64) → the folder never
  reaches the prod image; prod compose never runs it. LAB-only by construction.
- Console-reusable code lives in the **shared** `libs/` (no console-local libs/); tests in the
  common tree, run by the same pytest command.

## 3. Changes — overview

| № | Change | Files (new unless noted) |
|---|---|---|
| 1 | `console/` package skeleton: entrypoint (polling, own token), Dishka container, feature auto-discovery reuse | `console/main.py`, `console/providers/*` |
| 2 | Settings: `console_bot_token`, `console_owner_ids` (=frozenset{8788019226}), `console_workspace_default`, `console_workspace_roots` | `libs/core/config.py` (edit) |
| 3 | Session registry in Redis: `{id, name, workspace, claude_session_id, topic_id, model, status(working/idle/queued), created_at}` | `console/services/session_registry.py` |
| 4 | Topics UX: private-chat topics (Bot API 9.4); General renamed «Main»; icons ⚡️ working / ☕️ idle (live-verified custom-emoji ids); names ≤40 chars (TG limit 128, ~30 visible) | `console/services/topic_manager.py` (wraps `libs/topics/TopicService` patterns) |
| 5 | Slash menu (native Menu button): `/new /sessions /close /rename /model /account /status /help` — English UI, full unabbreviated texts | `console/features/menu/*`, `console/templates/*` |
| 6 | Session list: numbered body («№. name» only), number-only buttons colored natively (`style="success"` green = working / `"danger"` red = idle), ≤5 per row, ephemeral (deleted after use) | `console/features/sessions/list.py` |
| 7 | Create flow: order in «Main» (via `/new` or plain words) → topic created → task text becomes the topic's FIRST message → order+ack cleaned from «Main» | `console/features/sessions/create.py` |
| 8 | Close flow: pick session → FULL confirmation («stop Claude, delete this topic») → stop run + delete topic; the session transcript on disk SURVIVES → `/resume` can reopen it into a fresh topic | `console/features/sessions/close.py` |
| 9 | Rename flow: `/rename` INSIDE a topic; bot-FSM (input NOT forwarded to Claude); validation reply + bad input auto-delete after 3 s (reuse prod transient-reply middleware + `schedule_delete`) | `console/features/sessions/rename.py` |
| 10 | Engine: `ConsoleProcessManager(ClaudeProcessManager)` + `ConsolePool(3)` + Redis session store keyed by console-session id; per-turn `--model` override | `console/providers/engine.py`, `libs/llm/engine/redis_session_store.py` (edit: `"console"` surface Literal) |
| 11 | Stream renderer (SHARED): `sendMessageDraft` streaming — instant-ack «⏳ Working on it…» (reuse `claude_runner` walking-dots animation), draft grows in place, rollover to a new message at ~4000 chars, ⏹ Stop button ONLY on the live message, md→Telegram-HTML on finalize (reuse `md_to_telegram_html` + `send_llm_text` splitting) | `libs/telegram/draft_stream.py`, `console/features/stream/*` |
| 12 | Run control: ⏹ Stop → `cancel_pending`-style cancel; message during a run → queued as next turn (steering); ⏹ + new message = abort & redirect | `console/features/stream/control.py` |
| 13 | `/model` (Opus ⟷ Fable per session, applied on next turn) and `/account` (wraps `scripts/claude-account/claude-account.sh switch`, warns it is LAB-global) | `console/features/menu/model_account.py` |
| 14 | `/status`: session · model · account · current activity · weekly-limit % (best effort) | `console/features/menu/status.py` |
| 15 | Restart resilience: systemd unit; on start reconcile registry vs reality → interrupted sessions marked ☕️ + one-line notice in «Main» («Server restarted, "X" was interrupted — message it to continue») | `console/services/reconcile.py`, `deployment/lab/console.service` |
| 16 | Logging + never-silent: structlog events per flow (`*_started`/`*_completed`, `module=console`), error banners via `ClaudeBannerTemplates.classify_error` (+ `/account` hint on credit/rate limit), errors → error topic | across console/*, `libs/core/logging_config.py` (edit: module mapping) |
| 17 | Tests: `tests/console/` mirror — unit + handler-integration via `MockTelegramBot` + one E2E happy path & one failure path; drift-locks (FSM content rules, mock parity for new methods: `createForumTopic`/`editForumTopic`/`deleteForumTopic`/`sendMessageDraft` in mock server) | `tests/console/*`, `tests/mock_server/methods/*` (edit) |
| 18 | Ops bits: `.dockerignore` +`console`; BotFather one-time topic-mode enable for @lab_console_bot (owner action, documented in README section of console) | `.dockerignore` (edit), `console/README.md` |

Console self-editing rule (no code): a console session may edit `console/` source; changes take
effect only on an explicit owner-approved console restart.

### 3.1 Build phases (owner rule: each phase = own Plan→Execute, ≤15 small TDD tasks)

| Phase | Delivers (usable at the end) | §3 changes | ~tasks |
|---|---|---|---|
| **K1 — skeleton** | Bot process live: «Main» menu (create/list/close/rename), topics with ⚡️/☕️ icons, session registry, turns answer NON-streamed (QA-assistant style placeholder → full answer) | 1–9 (partial 10: engine without event extension), 16 (base), 17 (base), 18 | ~14 |
| **K2 — live stream** | Spike probes (draft-in-topic, grill §5.1) → `libs/telegram/draft_stream.py` → work+answer streaming, moving ⏹ Stop, mid-run steering | 10 (event extension), 11, 12, 17 (mock `sendMessageDraft`) | ~11 |
| **K3 — controls & ops** | `/model`, `/account`, `/status`, foreign workspaces, systemd unit, reboot reconcile notice, README/BotFather doc | 13, 14, 15, rest of 2 (workspace allowlist), polish | ~9 |

Ordering rationale: K1 yields a usable console immediately; K2 upgrades UX to the owner's spec;
K3 adds levers and resilience. Phases reference THIS design; the design file survives until the
last phase's Post-work (multi-phase rule).

## 4. Detail

### 4.1 Process & wiring (№1–2)
`console/main.py` — plain aiogram polling app (no webhook: single owner, zero latency concerns;
polling avoids Caddy/domain coupling and cannot collide with the clinic bot's webhook). Own Dishka
container from `get_libs_providers()` + console providers. Owner gate = simplest filter on
`from_user.id in settings.console_owner_ids` on message+callback at router root (no DB round-trip
— this bot has exactly one legitimate user; `ManagerAccessMiddleware` is deliberately NOT reused:
it is DB-backed and manager-oriented). All other updates are silently dropped + logged.

### 4.2 Session registry (№3)
Redis hash per console session, key `console:sess:{id}`; index set `console:sessions`. Fields as
in §3. `status` transitions: `idle → working` (turn started) → `idle` (turn finished/cancelled/
failed), `queued` while waiting for a pool slot. Topic icon follows status (⚡️/☕️) via
`editForumTopic`. `workspace` defaults to `/root/clinic-bot`; any other value must match the
allowlist prefix (`/root/`) and exist on disk — else a full English validation reply (transient,
3 s cleanup). The registry is the source of truth for `/sessions`, `/close`, reconcile, and the
`claude --resume` hint shown by `/status`.

### 4.3 Topics (№4)
Private-chat topics with the bot (Bot API 9.3/9.4, aiogram 3.29 ✓): the owner enables topic mode
for @lab_console_bot once via BotFather (documented); `User.has_topics_enabled` is checked at
`/start` and the bot explains the step if missing. **Fallback (grill §5.2):** if private-chat
topics prove unavailable on the owner's client, the SAME code runs against a tiny private forum
supergroup (owner + bot) — `TopicService` machinery already targets supergroups; the topic-manager
service isolates this behind one interface. General topic: renamed «Main» via
`editGeneralForumTopic` (name only — General cannot carry a custom icon; owner caught this).
Session topics: created with `createForumTopic(name≤40, icon ⚡️)`; icons flipped via
`editForumTopic(icon_custom_emoji_id)` — ⚡️ `5312016608254762256` / ☕️ `5350392020785437399`
(both verified live via `getForumTopicIconStickers`, set of 112). Names trimmed at word boundary
+ «…»; rename validation identical.

### 4.4 «Main» = control desk only (№5–8)
Exactly three functions + slash commands. No reports, no work-done duplicates (native per-topic
unread badges + pushes cover completion — owner decision). Flows:
- **Create**: `/new` (or plain «new session: …» text) → if task text absent, ask «What should the
  new session work on? (default folder: /root/clinic-bot — or name another one)» → create registry
  row + topic → repost task as topic's first message → `schedule_delete` the order+ack in Main →
  first turn starts immediately.
- **List** (`/sessions`): body lines «1. button bug», «2. console design»; buttons `[1][2]` green
  (`style="success"`, working) / red (`"danger"`, idle); ≤5 per row; tapping opens… Telegram
  cannot deep-link a topic from a callback reliably → the tap replies with a `t.me` topic link
  message (self-deleting) — detail for Plan to verify; the list message is deleted after any tap
  or after 60 s.
- **Close** (`/close`): pick buttons → «Are you sure you want to close "X"? This will stop Claude
  and delete this topic. The conversation file stays on the server and can be reopened with
  /resume.» `[✅ Yes] [↩️ Cancel]` → cancel any running turn, delete topic, mark registry row
  `closed` (kept for /resume listing).
- **`/resume`**: lists closed/old conversations (from registry + `~/.claude/projects/<workspace>`
  scan) → tap → fresh topic opens, session continues with full context.

### 4.5 Rename (№9)
`/rename` valid only inside a session topic. Bot-FSM `waiting_rename` keyed per topic
(`FSMStrategy.CHAT_TOPIC` — prod pattern since ф5а; the design originally said `USER_IN_TOPIC`,
which prod has since abandoned. In DM topics the key is identical under either strategy — chat ==
user in a private chat — and in the supergroup FALLBACK `CHAT_TOPIC` keeps the prod-proven
topic-shared keying; the console is owner-gated, so non-owner input never reaches the FSM
anyway). While active, input in THAT topic goes to the bot,
never to Claude; `[↩️ Cancel]` button clears state. Validation errors are full English sentences
(«That name is 212 characters long. The maximum is 40 characters. Please send a shorter name.»)
and follow the prod transient-reply rule: error + offending message deleted after 3 s, the
«New name?» prompt stays. On success: `editForumTopic(name)`, registry updated, service messages
cleaned.

### 4.6 Engine & streaming (№10–12) — the core
**Engine.** `ConsoleProcessManager` subclasses `ClaudeProcessManager` (DI rule §15: new surface =
new subclass + provider file, zero edits elsewhere): `cwd=<session.workspace>`, `tools="default"`
(full Claude Code toolset — this is a real dev console, unlike the deny-listed normalizers),
`permission_mode` per session (default bypass — owner decision; per-session tightening is a later
option), `model` from the session row (per-turn override on resume — verified official docs),
`session_store` = Redis store keyed by console session id (new `"console"` surface Literal). Pool:
`ConsolePool(3)` — 4th concurrent turn waits with honest «queued» status (owner approved max 3).
**Streaming.** New shared `libs/telegram/draft_stream.py`: consumes an async event stream and
renders it via `sendMessageDraft` (Bot API 9.5, aiogram 3.29 ✓) — instant placeholder «⏳ Working
on it…» posted by BOT CODE <1 s (reuse `claude_runner` walking-dots animator until first content),
draft text grows in place (native animation, no flood limits — drafts are exempt), finalize +
fresh draft at ~4000 chars (soft cap, split on line boundary; `md_to_telegram_html` at finalize —
raw text while streaming, parse mode only on finalize per the partial-HTML gotcha), reply_markup
⏹ Stop rides ONLY the live draft. Work progress lines (tool activity) stream first as a compact
«⚙️ …» block; the reply text streams after — two-level detail, full trace stays in the session
transcript. **Requires engine event surface extension:** `ClaudeProcessManager.send()` today
yields only `retry/compacting/error/end`; add `text_delta` (assistant text chunks) and
`tool_activity` (tool name + short arg summary) events — additive, existing consumers unaffected.
**Run control.** ⏹ → cancel the in-flight runner task (existing `cancel_pending` machinery);
message during a run → queued and sent as the next turn when the current one ends («дописать на
ходу»); ⏹ then message = abort & redirect. Failures render as full banners via
`classify_error().banner_or(...)` with a `/account` hint on credit/rate-limit categories; silence
is impossible (three layers: instant receipt → living stream → error banner).

### 4.7 Model / account / status (№13–14)
`/model` — buttons Opus 4.8 / Fable 5 → stored in registry → next turn runs with it (mid-session
switch confirmed by docs). `/account` — one button per stored subscription profile → runs
`claude-account.sh switch <p>` (subprocess) → full English confirmation incl. the LAB-global
warning («this switches the subscription for every session on this server»). `/status` — one
card: active sessions + statuses, current model per session, active subscription (from
`claude-account.sh status`), running-turn info.

### 4.8 Restart & reconcile (№15)
systemd unit `console.service` (Restart=always, WorkingDirectory=/root/clinic-bot, EnvironmentFile
carries the token). On boot: for each registry row `working` → no live turn exists → set `idle`
(☕️) + one line to «Main»: «Server restarted, "tests" was interrupted — message it to continue.»
Conversations always survive (transcripts on disk; registry in Redis with no TTL).

### 4.9 Logging & tests (№16–17)
Structlog: `module=console` mapping added; events `console_session_created/closed/renamed`,
`console_turn_started/completed/cancelled`, `console_stream_finalized`, `console_account_switched`
— all carrying `session_id` + `flow_run_id`; behavioural capture: the console reuses the
dispatcher-level `BehaviourLogMiddleware` pattern for inbound (button/message) capture. Tests
mirror prod patterns (`MockTelegramBot`, `TestProvider`, mocked `ConsoleProcessManager` — never a
real subprocess, testing.md §25). **Mock parity (MANDATORY, testing.md):** mock server gains
`createForumTopic`, `editForumTopic`, `deleteForumTopic`, `editGeneralForumTopic`,
`sendMessageDraft` + validators (name ≤128, draft_id required) + mock-feature tests + `/mock-sync`.
Drift-locks: every `waiting_*` console state registered in content rules; source-grep lock that
stream messages carry the ⏹ markup only on live drafts is impractical — covered by unit tests
instead.

### 4.10 Interim state (spike artifacts)
Until the console ships, the official plugin stays usable: @lab_console_bot token in
`~/.claude/channels/telegram/.env`, channel session in tmux `console-spike`
(`--dangerously-skip-permissions`, restart command documented in hand-off), allowlist locked.
The console later REUSES the same bot token (the plugin session must be stopped when the console
starts — same getUpdates conflict as any two pollers; documented in hand-off).

## 5. Grill results (pre-mortem / red-team)

1. **`sendMessageDraft` in private-chat topics unproven end-to-end** (docs say 9.5 works in all
   chat types; our combination draft+topic+buttons is unverified). → Plan gets a RED-FIXTURE spike
   task first: throwaway probe under `others/` sending a draft with markup into a private topic of
   @lab_console_bot. Fallback ready: throttled `editMessageText` streaming (~1/s, machinery
   exists in `claude_runner`) behind the same renderer interface.
2. **Private-chat topics need owner-side opt-in** (BotFather Mini App; `has_topics_enabled`), and
   client support may vary. → checked at `/start` with instructions; hard fallback: tiny private
   forum supergroup, same code path via topic-manager interface (§4.3).
3. **Weekly limit dies mid-task** → banner with `/account` hint (§4.6); `/status` shows usage.
4. **Console session edits console's own code** → running process unaffected; restart only on
   explicit owner approval (rule in §3).
5. **Registry (Redis) lost** → transcripts survive on disk; `/resume` rebuilds from the projects
   dir scan; accepted residual risk (LAB Redis is persistent).
6. **Flood limits** — drafts exempt (docs); finalize messages ≈1 per 4000 chars — far under
   limits. Topic-icon flips are rare (status changes only).
7. **Engine event extension breaks existing surfaces** — additive events only; existing consumers
   pattern-match known kinds and ignore unknown ones; unit tests on both consumers guard it.
8. **Parallel sessions starve the machine/subscription** → ConsolePool(3) + honest «queued».
9. **Bot token duality** (plugin vs console both polling @lab_console_bot) → documented hand-over:
   stop `console-spike` tmux before first console start; 409 conflict is loud, not silent.
10. **Inversion check** («what would guarantee failure?»): building rendering inside the plugin —
    avoided; parsing CLI TUI output — avoided (variant B); UI in Russian with RU/UZ i18n overhead
    for a single English-practicing owner — avoided (English-only templates, i18n `_t` deliberately
    NOT used — recorded as a conscious exception to the bilingual rule: this surface has exactly
    one user, the owner, and he requested English).

## 6. Self-review

Doc self-reviewed: numbering coherent; §3 table ↔ §4 sections aligned; every owner decision from
the design dialog is present (checked against the concept memory file); no contradiction found
between §2 engine choice and §4.6; scope contains no report-hub leakage. Duplication check: draft
renderer placed once in `libs/telegram/` (single writer). Bottleneck check: ConsolePool caps
subprocess fan-out; Redis registry is single-writer per session (handler-serialized via
`events_isolation`). Unproven assumptions carried explicitly: grill items 1–2 (spike tasks in
Plan).

## 7. Out of scope

- Report hub (scheduled reports → Telegram → discussion) — future phase 2 of owner-bridge.
- Prod-bot decision requests (potential-brain escalations, doctor gates, watchman) — future phase 3.
- Claude mobile app / Remote Control — rejected by owner (one place = Telegram).
- Official Channels plugin as the base (stays as interim tool only).
- Multi-user / manager access, RU/UZ i18n of the console, prod deployment of `console/`.
- English-practice rendering *rules* (they live in `~/.claude/CLAUDE.md` and apply to console
  sessions automatically; the console only renders markdown → HTML faithfully).
