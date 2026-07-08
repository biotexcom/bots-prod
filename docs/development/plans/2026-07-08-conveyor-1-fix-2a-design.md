# conveyor-1-fix-2a — design

> Round-2 of the Конвейер-1 live-acceptance fixes. Round-1 already SHIPPED as
> `lab-fix1` + `lab-fix2` (commits `4f8aab87`→`cd8281ec`) — so every "fix-2 §…"
> comment in the code today points at the *round-1* doc
> (`2026-07-06-conveyor-1-fix-design.md`), NOT this one. This doc builds on that
> shipped code.
>
> Source WIP (owner's field-notes accumulator, all 16 items):
> `2026-07-07-conveyor-1-fix-2-design.md`. This doc finalizes the **fix-2a** slice
> of it; the fix-2b slice (items 7/8/9 — model swap, vision routing, anti-fraud)
> is listed in §7 and gets its own Design session.
>
> Foundation: `2026-07-02-conduit-0-foundation-design.md`.
> Producer brain: `ai/surfaces/potential-normalizer/.claude/rules/8-producer.md`
> + shared voice `ai/common/rules/dialog-output.md`.

## 1. Problem

Live acceptance of the potential → 🧪 analyses producer dialog (2026-07-07, girl
id 26 SHERMAMATOVA UMIDA, `program_type=NULL`) confirmed the core flow works
end-to-end. The owner then field-tested and collected rough edges — in HOW the
buttonless producer brain talks, and in the lab board's render / topic / intake
UX. This phase (fix-2a) closes the **conversation + board-polish** slice; the
engine/anti-fraud slice is deferred to fix-2b.

**Decision drivers**
- The producer brain must talk like a colleague — plain, principle-driven, no
  system artefacts (`+`, enum tokens) leaking into speech; gaps asked cleanly,
  in a sensible priority order.
- The lab board must render consistently and feel instant: the topic button
  live the moment the girl is sent; the girl-topic title carrying real state;
  progress that talks instead of going silent; group file-drops handled in
  order, not as a racing pile.
- One main topic, one manager identity; girl-less questions fold into the main
  «Анализы» topic (no separate «❓ Общие вопросы»).
- No new infrastructure where shipped machinery already covers the need
  (formatting helpers, topic sweep, terminal-delete).

**Success criteria**
- On a program-less girl the brain asks the program in plain words, each gap on
  its own line, in priority order (program → date → note); the lab note is
  OFFERED, never demanded.
- The card's `📂` button is a live green jump-link the instant the girl is sent
  (no press-and-wait, no 404), and the eager topic leaves no orphans.
- The girl-topic title glyph reads status **and** completeness (⏳ / 🔵 / 🟢 / ❌).
- The girl-topic card opens with its analyses list **collapsed**.
- File intake talks while it works (lively per-stage acks); a group drop is
  processed in arrival order behind ONE batch ack; verdicts are unchanged.
- The lab group runs one main «Анализы» topic that holds both the board and the
  girl-less general questions, one bold manager pseudonym on the card, and a 12 h
  idle-topic TTL.

**Out of scope (this phase)** — items 7 (Sonnet 5), 8 (per-category vision), 9
(cross-contact duplicate guard) → **fix-2b** (§7). Also out: the identity ladder,
vision reading, dispatch mechanics, lab intake correctness (all verified working
in round-1).

## 2. Decision — approach

Two-phase split (owner-approved 2026-07-07): **fix-2a = voice + board polish**
(this doc), **fix-2b = engine & anti-fraud** (§7). fix-2a first.

Principle-first brain edits (per `dev-ai-brain`: brains are "boundaries, not
examples" — English, high-signal, say-what-to-do). Voice-level principles shared
by every operator surface live in `ai/common/rules/dialog-output.md`;
producer-specific ordering + the note policy live in `8-producer.md`. The
non-brain items are lab render / topic-lifecycle / intake-UX changes that REUSE
the shipped round-1 machinery wherever possible:

- **Formatting** — the bot's global `parse_mode` is already **HTML**
  (`libs/providers/infra.py`); the lab card *explicitly overrides* it to
  `parse_mode=None`. Item 14 (bold pseudonym) = drop that override on the card +
  escape embedded fields via the existing `md_to_telegram_html`
  (`libs/telegram/markdown_html.py`). No new formatting infra. (Item 5 needs NO
  HTML — it is only a default-collapsed flag.)
- **Eager topic + cleanup (item 6)** — createForumTopic is fast; the heavy
  passport-card post + pin is deferred to a supervised background task. Cleanup
  REUSES the two shipped paths (terminal-delete + 12 h idle-sweep) unchanged —
  an eager topic that nobody opens self-heals to the lazy rebuild-on-press.
- **Progress acks (item 11)** — reword the shipped ladder stages
  (`received/waiting/reading/crosscheck`) with deterministic rotating pools; the
  verdict replies and card headers stay byte-for-byte the same.

No new package, no new service, no migration in fix-2a. New abstractions: none —
every change lands in an existing module (`.claude` rule files, `apps/lab/**`,
`libs/topics`).

## 3. Changes — overview (fix-2a; original WIP item numbers kept for traceability)

| № | What changes | Where |
|---|---|---|
| 1 | Name programs/options in plain colleague words — NO system symbols (`+`, `/`, enum tokens) | brain — `dialog-output.md` (Voice) + `6-pipeline-knowledge.md:5` (`+` source) |
| 2 | Several missing gaps → a clean vertical list, one question per line (not a comma-run) | brain — `dialog-output.md` (question markers) |
| 3 | Gap priority order: program → appointment date → lab note | brain — `8-producer.md` (target set) |
| 4 | Lab note = an OFFERED optional `💬` (last), never a blocking ritual (revises current rule) | brain — `8-producer.md` (The lab note) |
| 5 | Girl-topic card opens with the analyses list **collapsed** (default `expanded=False`); `[📋]` button unchanged | `apps/lab/services/board_service.py::open_topic` (+ the deferred body helper) |
| 6 | Card `📂` button live the instant the girl is sent — **eager topic** at `create_send` + reused cleanup (no orphans) | `send_service.py::create_send` · `render.py` (ANNOUNCED keyboard gains Mavzu) · `board_service.py` (extract deferred-body helper) |
| 10 | Girl-topic title glyph reads **status + completeness**: ⏳ announced · 🔵 arrived+incomplete · 🟢 arrived+complete · ❌ no-show/cancelled | `render.py::STATUS_GLYPH` + `topic_title` (thread `snapshot`) · `send_service.py` / `board_service.py` rename sites |
| 11 | Lively PROGRESS acks — reword shipped ladder stages with rotating pools (icon+words), deterministic by file index; verdicts/headers UNCHANGED | `templates.py::BoardTemplates` (pools) · `ladder_stage` caller path |
| 12 | Group/batch file drops — process **sequentially in arrival order** + coalesce a burst into ONE batch ack | `apps/lab/features/board/handlers.py::on_premature_file` (per-send lock + `media_group_id`/debounce) |
| 13 | CONSOLIDATE to one main topic: Telegram **General → «Анализы»** (`editGeneralForumTopic`) hosts the board (pinned); the separate `board_topic_id` topic retired | `libs/topics/topic_service.py` · `board_service.py` · `send_service.py` · `apps/lab/config.py` (`board_topic_id` → `general_topic_id` for the board) |
| 14 | Manager shown as ONLY `managers.pseudonym`, rendered **bold on the board CARD** (topic TITLE stays plain — Telegram titles have no HTML) | `render.py` / `intake_render.py` (card caption → HTML) · seed `others/acceptance/seed_lab.py` |
| 15 | REROUTE the girl-less "general lab question" INTO the General «Анализы» topic (§4.13) — the feature STAYS, only its destination changes; the separate «❓ Общие вопросы» topic + `_ensure_general_topic` are retired | `board_service.py` (general delivery → General thread; drop `_ensure_general_topic`) · `apps/lab/features/dialog/handlers.py` (general handling → General thread) · `8-producer.md` (wording if it names a separate topic) · `apps/potential/mcp_producer_tools.py` (`general=true` kept, target changes) |
| 16 | Lab topic idle-delete after **12 h**, not 24 | `apps/lab/services/topic_sweep_source.py::_IDLE_HOURS` (24→12) + the `topic_service.py:121` comment |

> ⚠️ Items 13 + 15 CONVERGE on one topic — don't confuse the mechanisms:
> - **item 13** = Telegram's built-in **General forum topic** (`editGeneralForumTopic`) → renamed «Анализы», hosts the board.
> - **item 15** = girl-less general questions **REROUTE into that same General «Анализы» topic**; the old separate **«❓ Общие вопросы»** topic (`general_topic_id` / key `lab_general:*`) + `_ensure_general_topic` are retired. The FEATURE stays — only its destination changes.

## 4. Detail

### 4.1 Program & option naming — plain words, no symbols (Voice principle)
`dialog-output.md` Voice already forbids "enum values, system identifiers, field
names" in speech. ADD one line: never a system **symbol** in speech either
(`+`, `/`, `&`). The three programs read as «суррогатное материнство»,
«донорство», «суррогатное материнство и донорство» (short «сурмама», «донор»,
«сурмама и донор» equally fine) — never «сурмама + донор». Source of the `+`:
`6-pipeline-knowledge.md:5` ("Surrogate + donor (age ≤ 31)") and its later
"Surrogate + donor" — reword to "Surrogate and donor" so the reasoning text
never seeds the symbol. (`8-producer.md:9` already tags the enum tokens as
"never speech" — leave as the tool-identifier reference.)

### 4.2 Several gaps → a vertical list (Voice principle)
`dialog-output.md` "The question markers" already says "Collect every gap into
ONE message (conductor step 3)". ADD: when more than one thing is missing, lay
them out as a clean **vertical list, one question per line** — not a comma-run
inside a sentence. Still one message, still one `❓`-blocking rule.

### 4.3 Gap priority order (producer principle)
`8-producer.md` "The target set for a send" lists Program / Passport /
Appointment date. Make the **ask order explicit**: (1) program, (2) appointment
date, (3) lab note — mandatory first, the optional courtesy last. (Passport is
gathered as its own step per the existing passport rule; it is not a "gap line".)

### 4.4 Lab note — offered, not demanded (producer principle; REVISES current rule)
Current `8-producer.md` "The lab note": *"NEVER ask for a note ritually."*
Revise to: **OFFER** a lab note as a single optional `💬` line the manager may
ignore — it never blocks the send and sits LAST in the gap list. A note the
manager volunteered is still picked up verbatim as `note_uz` (translate after ✅
if she wrote Russian) exactly as today. Draft wording (RU, illustrative — the
brain composes freely): «Что-то передать лаборатории по этой девушке? Если нет —
пропустите.»

### 4.5 Girl-topic card — collapsed by default
Today `open_topic` posts the pinned card with `card_caption(..., expanded=True)`
(`board_service.py:155`) — the checklist hangs open. Change to **`expanded=False`**
so the card opens with the list **hidden**; the existing `[📋 Ro'yxat]` toggle
(unchanged) expands it on demand. Nothing else moves — no accordion, no HTML,
no keyboard change. The deferred-body helper extracted in §4.6 uses the same
`expanded=False`. (Board card is already `expanded=False` — unchanged.)

### 4.6 Eager topic — instant green `📂`, no orphans (DESIGN, owner: option A)
**Today:** `create_send` posts only the board card (status `ANNOUNCED`, whose
keyboard has NO Mavzu button); the personal topic is created **lazily** on the
first `📂` press (`open_topic` → passport `send_photo` + pin + writes ≈ 2 s), and
the button greens only *after* that press completes — the owner's "~2 s lag +
popup".

**Change — eager creation on the fast path, heavy body deferred:**
1. In `create_send`, after the board card, call `topics.ensure_personal_topic`
   (ONE fast `createForumTopic`) → `thread_id`; persist via `set_topic_thread`
   (`created_by=0`, `restored=False`).
2. Render the board card's keyboard with a **🟢 `📂` URL button** from the first
   paint. The `ANNOUNCED` keyboard (`render.py::card_keyboard`) gains the Mavzu
   button (today it appears only in `ARRIVED`); `_mavzu_btn` already renders the
   green URL form when `jump_url` is set.
3. Extract the "post pinned passport card + pin + `set_header_message_id`" tail
   of `open_topic` into a helper (`_post_topic_anchor`) and run it as a
   **supervised fire-and-forget task** (the `_INTAKE_TASKS`-style strong-ref +
   done-callback pattern). The send-confirm returns immediately; the topic body
   fills a beat later. Because the topic already EXISTS, an instant tap on the
   green link lands in a (momentarily empty) topic — never a 404.

**Failure isolation:** the eager block is wrapped so a `createForumTopic`
failure NEVER fails the send — on error the card falls back to the lazy 🔵
(callback) button and the first `📂` press rebuilds via the unchanged
`open_topic`. The DB row + board card remain the source of truth.

**Cleanup / deletion — REUSE both shipped paths (zero new mechanism):**
- **Terminal (no-show / cancel)** — `mark_no_show` / `cancel_send` already delete
  the live topic by `topic_thread_id` (set from birth now) → covered.
- **Idle 12 h sweep (item 16)** — `topic_sweep_source` already deletes an idle
  topic and repaints the board button 🟢→🔵 (`refresh_board_keyboard(force_no_topic=True)`).
  An eager topic nobody opened is reclaimed after 12 h; the `📂` button then
  self-heals to the lazy rebuild-on-press. No orphans, forum stays clean.

`open_topic` stays idempotent (topic-exists → touch), so the eager path and a
later manual `📂` never double-create.

### 4.10 Girl-topic title glyph — status + completeness (DECISION)
`STATUS_GLYPH` is status-only today (`⏳ ANNOUNCED · ✅ ARRIVED · ❌ NO_SHOW/CANCELLED`).
New scheme keys on **status AND slot completeness**:
- **⏳** `ANNOUNCED` (sent, awaiting arrival)
- **🔵** `ARRIVED` + slots INCOMPLETE (arrived, still collecting)
- **🟢** `ARRIVED` + slots COMPLETE (`snapshot.collected`)
- **❌** `NO_SHOW` / `CANCELLED`

`topic_title` gains a `collected: bool` (or the `snapshot`) parameter; the glyph
becomes a small function of `(status, collected)` rather than a dict lookup. The
snapshot is already in hand at both rename call sites (`open_topic:130`,
`mark_came:138`) and at the §4.6 eager-create; `create_send` is `ANNOUNCED` → ⏳.
File-level problems (duplicate/foreign/unreadable) stay INSIDE the topic (verdict
lines), never in the name glyph. (Program icon `icon_custom_emoji_id` is
untouched — set once at creation.)

### 4.11 Lively PROGRESS acks — reword the shipped ladder (verdicts UNCHANGED)
Scope is NARROW: only the progress/waiting moments. The shipped ladder
(`ladder_stage`, `templates.py`) currently returns **bare icons** for stages
`received / waiting / reading / crosscheck`. Give each stage a small **bilingual
`_t` pool** (icon + a few words, on-topic) and pick deterministically by file
index (`pool[file_seq % len(pool)]`) — "каждый раз чуть иначе", code-side (the
ack must fire before the read, so it is NOT brain-composed). Draft pools:
- **received** (`📥`): «📥 Получил файл» · «📄 Вижу файл» · «📎 Файл у меня»
- **waiting/queued** (`⏳`): «⏳ В очереди, скоро обработаю» · «🕐 Встал в очередь»
- **reading** (`👀`): «🔎 Читаю…» · «👀 Смотрю…» · «🧐 Разбираю…»
- **crosscheck** (`🧾`): «🧾 Сверяю перед ответом» · «🧾 Проверяю по списку»

Same stages for video AND documents (video's `reading` just lasts longer — same
text). The EXISTING verdict reply then follows, unchanged, and the board card
headers (`⏳ Проверяю` / `🟡 Собираю` / `🟢 Собрано`) and retry banners stay
byte-for-byte. `_STATUS_LINES` (the per-`FileVerdict` result lines) are NOT
touched — the verdict-coverage test still guards them. For a §4.12 batch, the
per-file `received` ack collapses into the single batch ack; each file's verdict
still posts per file.

### 4.12 Group/batch file drops — sequential order + one batch ack (DECISION)
**Today (the bug):** `on_premature_file` (`handlers.py:188`) fires per message
and dispatches a fire-and-forget task per file (`_fire_and_forget_intake`). A
Telegram album arrives as N messages sharing `media_group_id` (unread today), so
N files → N racing tasks → non-deterministic order AND N replies in a row.

**Fix — two parts:**
1. **Sequential per send.** Serialize intake per `send_id` — an `asyncio.Lock`
   keyed by `send_id` (process-local `dict[int, Lock]`; acceptable — a single
   uvicorn worker, `main.md`) held across the slow read+reply so files land in
   strict arrival order, one at a time. (The DB write is already row-locked in
   `record`; this serializes the slow read+reply that currently reorders.)
2. **Batch detection + ONE ack.** Coalesce a burst into a single batch — by
   `media_group_id` (album) AND a short debounce (~1.5 s) for rapid ungrouped
   drops. Post ONE ack «📥 Принимаю файлы (N), обрабатываю по очереди…», process
   in arrival order, then the existing per-file verdicts. A single file behaves
   exactly as today (no batching).

Async discipline per `async-python-patterns`: locks released in `finally`;
per-send lock dict entries reclaimed when idle; batch debounce is a supervised
task in the strong-ref set (no bare `create_task`). Interplay with §4.11 above.

### 4.13 Consolidate to one main «Анализы» topic (DECISION)
**Today:** the board card is posted to a dedicated `cfg.board_topic_id` topic
(`send_service.py:111`); `on_premature_file` guards it (`handlers.py:207`).
**Change:** Telegram's built-in **General** forum topic is renamed to «Анализы»
via `editGeneralForumTopic` and hosts the board (card + any list), pinned via
`pinChatMessage` (Bot API has no "pin topic"; General is inherently first). The
separate `board_topic_id` topic is **retired** — the board lives in the General
thread. This same General «Анализы» topic also receives the girl-less general
questions (§4.15), so one main topic holds both the board and the general Q&A.

Mechanics to settle in Plan (blast-grep): General's `message_thread_id` (posting
to General = `message_thread_id` omitted / `None`, verify against
`telegram-features` + the mock), the bootstrap that renames General + posts the
board header (`topic_service.py::bootstrap_board`, currently orphaned per obs
3233 — this wires it in), and the `board_topic_id`→board-in-General config
change (backwards-read per `database.md §19` if any persisted config carries it;
`apps/lab/config.py` + `lab_partners`). Reverses the old "hide General" intent.
This is the largest fix-2a item — flagged for careful Plan tasking.

### 4.14 Manager pseudonym — bold on the card (card → HTML)
The board card caption shows NO manager today (`base_caption` / `header_caption`
= emoji + state + date only); the topic TITLE carries "(Manager)". Item 14 =
render the manager `pseudonym` **bold on the board CARD** and drop the seed
"ACC …" prefix (it is seed data — reseed `others/acceptance/seed_lab.py` to a
clean pseudonym).

Since bold needs entities, **drop the card's `parse_mode=None` override** and let
the global HTML default apply; embed the pseudonym as `**bold**` via
`md_to_telegram_html`, HTML-escaping every embedded field (pseudonym, note,
passport name). Forum-topic TITLES stay plain text (Telegram titles have no
HTML) — the topic keeps a plain pseudonym; bold lives on the card only.

**Blast radius (Plan):** EVERY lab-card send/edit site currently passes
`parse_mode=None` explicitly — `create_send`, `open_topic`,
`_post_topic_anchor` (§4.6), `_edit_board_card`, `toggle_list`,
`toggle_topic_card`, `cancel_send`, and the intake sync edit. All must switch
to HTML consistently and route the caption through the escaping helper — a
missed site renders raw `<b>` or breaks parse. The `_utf16_len` caption-budget
check counts tag chars too → it over-counts → conservative (safe); the degrade
path must also emit valid escaped HTML.

### 4.15 Reroute the girl-less "general lab question" into General «Анализы» (item 15)
The girl-less-question feature **STAYS** — only its destination changes. A
general question (NOT about a specific girl) currently lands in a SEPARATE
on-demand «❓ Общие вопросы» topic (`general_topic_id`, key `lab_general:*`).
Retarget it to the **General «Анализы» topic** (§4.13) so that one main topic
holds both the board and the general questions; the separate «❓ Общие вопросы»
topic is retired.
- **Board service** — `board_service.py`: `deliver_message`'s `send_id=None`
  branch delivers to the **General thread** instead of `_ensure_general_topic`;
  drop `_ensure_general_topic` (+ its `set_general_topic_id` persist). The
  girl-topic path (`send_id` set) is unchanged.
- **Lab dialog** — `apps/lab/features/dialog/handlers.py`: the general-topic
  handling now keys off the General «Анализы» thread (an operator reply there
  is a general reply); keep it **deliver-only** for now (no answer-routing —
  that stays future work, see below).
- **Producer tool** — `mcp_producer_tools.py`: `deliver_to_topic(general=true)`
  is KEPT; only its resolved target thread changes (General «Анализы»). The
  `lab_id`-when-general contract stays (it still names WHICH lab's main topic).
- **Brain** — `8-producer.md` "A general lab question NOT about this girl → the
  same tool with general: true" (line 88-89) stays; adjust wording only if it
  names a separate «Общие вопросы» topic (it does not today).
- **Backlog** — the Конвейер-2 "route for partner messages WITHOUT a girl"
  REQUIRED design-input **remains** (the feature lives; the full answer/read
  route is still future work) — do NOT strike it.

The `general_topic_id` config field / `lab_general:*` topic key are no longer
written (retired backwards-compatibly: a reader tolerates a legacy value; no new
writer sets it). No `candidate_events` / `lab_events` schema change.

### 4.16 Idle-topic TTL → 12 h (item 16)
`topic_sweep_source.py::_IDLE_HOURS` 24 → 12 (a hard rule, 12 h in any case) and
fix the stale "24" mention in the `topic_service.py:121` comment. This is the
sweep §4.6's eager-topic cleanup relies on. Trivial.

## 5. Grill results (pre-mortem / red-team)

**"3 months later it failed — why?"**
1. **Eager topic reintroduced the lag on the confirm.** If §4.6 ran the FULL
   `open_topic` (passport post + pin) synchronously in `create_send`, the 2 s
   moves onto the send-confirm. → Mitigated: only the fast `createForumTopic` is
   on the path; the heavy body is deferred (supervised f&f).
2. **Eager `createForumTopic` failure broke sends.** → Mitigated: eager block
   wrapped; on failure the card falls back to the lazy 🔵 button; the send never
   fails.
3. **Race — file dropped / `📂` tapped before `_post_topic_anchor` set
   `header_message_id`.** → Mitigated: the topic exists (no 404); intake tolerates
   a missing header until the anchor lands (queues/repaints on the next event),
   and a manual `📂` press rebuilds idempotently. Plan MUST add an E2E: eager
   topic → immediate file drop before the anchor task completes.
4. **`parse_mode` HTML half-applied (§4.14).** A missed card send/edit site
   renders raw `<b>` or throws "can't parse entities". → Mitigated: Plan
   blast-greps EVERY `parse_mode=None` in `apps/lab/**` card paths; a
   drift-lock/test asserts each card caption is HTML-escaped. Unescaped manager
   text with a literal `<`/`&` is an injection/parse risk → escape at the
   embedding boundary via `md_to_telegram_html`.
5. **General-topic thread semantics wrong (§4.13).** Posting to General with the
   wrong `message_thread_id` scatters the board or 400s. → Mitigated: verify
   against `telegram-features` + the mock BEFORE coding; mock-parity for
   `editGeneralForumTopic` / `pinChatMessage` if not already served
   (`testing.md` Mock-parity). Largest item — Plan tasks it discretely.
6. **Item 15 reroute leaves a dangling `_ensure_general_topic` / `general_topic_id`
   caller** that crashes or still creates the old separate topic. → Mitigated:
   `grep -rn` every `_ensure_general_topic` / `general_topic_id` / `lab_general`
   site repo-wide (tests + fixtures); the reroute is complete only when general
   delivery targets the General «Анализы» thread and no caller recreates the old
   topic. The FEATURE stays — this is a retarget, not a removal.
7. **12 h sweep eats a still-relevant eager topic before arrival.** A girl with
   an appointment 3 days out loses her eager topic at 12 h. → ACCEPTED: the
   button degrades to 🔵 and rebuilds on the next `📂`; keeping the forum clean is
   the point of the sweep. No special-casing (YAGNI).

**Inversion — what would guarantee failure?** Switching the card to HTML without
escaping user fields; running eager `open_topic` synchronously; leaving item-15
callers dangling; conflating the two "general" concepts. All explicitly guarded
above.

**Prerequisite feasibility.** No owner-side/external setup; all changes are
in-repo. `editGeneralForumTopic` / `pinChatMessage` / `createForumTopic` are
standard Bot API the bot already uses elsewhere (topics exist today) — confirmed
against the shipped `TopicService`; the mock may need the General-rename route
(Plan).

## 6. Self-review
- **Duplication** — none introduced; §4.6 EXTRACTS `_post_topic_anchor` shared by
  eager-create and `open_topic` (removes a would-be copy); §4.11 reuses the
  ladder; §4.14 reuses `md_to_telegram_html`.
- **Bottlenecks / SPOF** — the per-send `asyncio.Lock` (§4.12) serializes only
  within one send; single-worker process (`main.md`) makes the process-local
  dict correct. No global lock.
- **Contradictions** — items 13 + 15 converge on the one General «Анализы» topic
  (§3 note), mechanisms kept distinct; §4.5
  (collapsed) and §4.14 (HTML) are independent and both touch the card renderer —
  sequenced in Plan.
- **Scope** — 13 items, all render/brain/UX, no migration; the heavy engine work
  is correctly deferred to fix-2b. Not too big for one phase.
- **Every outcome covered** — eager-topic failure, sweep race, HTML half-apply,
  dangling refs all have mitigations + a required test.
- **Unproven assumptions** — General `message_thread_id` semantics (Plan verifies
  before coding); mock coverage for `editGeneralForumTopic` (Plan). Flagged, not
  assumed.

Self-review PASSED (fixes folded inline).

## 7. Out of scope / follow-up — fix-2b (separate Design)
Deferred from the WIP accumulator (`2026-07-07-conveyor-1-fix-2-design.md`
§4.7-4.9 hold the detail until fix-2b's own Design):
- **7 — model → Sonnet 5** for the Claude reasoning surfaces
  (`normalizer_surface.py`; a TEMP uncommitted `MODEL_SONNET` edit is live in the
  working tree today).
- **8 — per-category vision routing** (passport → Claude/Sonnet frontier vision;
  analyses + video → Gemini).
- **9 — cross-contact duplicate-file guard** (anti-fraud; new
  `FileVerdict.rejected_duplicate_foreign` + `contact_by_hash` lookup +
  `lab_events`).

Each needs its own acceptance and is cross-cutting/security-sensitive — hence the
split. fix-2b is designed after fix-2a ships.

## 8. Knowledge-sync (drafted here, finalized @Execute)
- **Brain** (`dev-ai-brain`) — items 1-4, 15 ARE the brain edits above.
- **System spec** (`dev-system-spec`) — `docs/system/apps/lab/**` board/topic/intake
  spec updates for items 5,6,10,11,12,13,14,16.
- **Manager skill** (`dev-manager-skill`) — the lab/producer skill picks up the
  note-is-optional (4) + one-main-topic (13) + no-girl-less-question (15) changes.
