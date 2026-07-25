# conveyor-2-fix-3 — lab board (dates, topic triggers, background send, card layout, video slot) — Execute plan

**Goal:** ship the 12 fix-3 ledger items: F2-32 (no eager topic at send) · F2-34+доп
(visit/close date on the card) · F2-35 (delete the old board card on
reschedule/program-change) · F2-40 (no topic button on a closed send) · F2-29
(background send after ✅ + a watchman) · F2-28 tail (verify the crash-driven
"try again later" text class is dead) · F2-30 (Title Case at passport save) ·
F2-50 (bold verdict word in all 12 status lines) · F2-51 (glance is router-only,
CONCLUSION-category УЗИ protocols take the analysis arm) · F2-54 (board-card
expand/collapse state survives auto-refresh) · F2-56 (a dedicated УЗИ-video
panel slot, mandatory for "собрано") · F2-60 (shared bold-header/blank-line/
3-block card layout, lab half).

**Architecture:** every change rides existing seams — `apps/lab/services/
send_service.py` + `board_service.py` + `lab_intake_service.py`, the ONE card
render (`apps/lab/features/board/intake_render.py::card_caption` /
`render.py::card_keyboard`, routed through `card_ops.py`), the shared forum-card
geometry core `libs/telegram/board_card.py`, and the F2-01 "one page per stuck
row" pattern already shipped at `apps/potential/services/doctor_dispatch.py`
(reused as the template for a new `apps/lab/services/lab_send_watchman.py`).
ONE new DB-facing state field (`LabSnapshot.board_expanded`, JSONB — no
migration) and ONE new panel slot (`uzi_video`, pure Python data — no
migration). Brains are NOT touched — the two brain-facing duties this phase
owes (F2-56's collection-gate voice, F2-51's full-read-wins amendment) land as
verbatim case-bank text (Task 13).

**Executor:** `dev-execute` (main context, TDD, one commit per task). NO subagents.

**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` §4.0 +
§4.3 + §4.6 + §4.7.
**Ledger:** `others/acceptance/conveyor-2/conveyor-2-fix.md` (gitignored,
LAB-only) — F2-28 / F2-29 / F2-30 / F2-32 / F2-34(+доп) / F2-35 / F2-40 / F2-50 /
F2-51 / F2-54 / F2-56 / F2-60.
**Hand-off:** `docs/development/handoff/conveyor-2-fix-3.md`.

## Ledger-delta sweep (design §4.6 intake rule)

Swept 2026-07-25 (this Plan session): `grep -n "^## " others/acceptance/
conveyor-2/conveyor-2-fix.md` shows the newest entries are still F2-68 / F2-69
(2026-07-24), both already dispositioned by the design (fix-4/fix-5/deferred).
No entry newer than the design exists. Nothing new to assign.

## Global constraints

- STRICT ENGLISH in code/comments/docs; user-facing strings ONLY via `_t(ru, uz)`.
  The lab group renders hard-UZ (`force_uz()` at every render entrypoint) — new
  template strings still carry both halves (the RU half feeds the manager-spec
  "All strings" table per `templates.py`'s module docstring).
- Line length ≤ 88 cols (ruff); `noqa` counts for C901/PLR0912/PLR0913/PLR0915
  are a shrink-only ratchet — extract, never suppress.
- Card renders (`card_caption`/`card_keyboard`/`post_card_photo`/
  `edit_card_caption*`) are the ONE lab checklist-card surface — every caption
  edit MUST route through `apps/lab/features/board/card_ops.py` (dry card
  `apps.lab.features.board.card_ops`, ast-grep rule
  `use-card-ops-edit-card-caption`). No new caption-edit call site outside it.
- Group sends/edits ride `GroupSender`; `bot.delete_message`/
  `delete_messages_chunked` are the ONE documented exception (`tests/apps/lab/
  test_no_direct_group_io.py` — "delete_message/schedule_delete are out of the
  send+edit budget scope, design §4.1") — F2-35's card delete uses THIS
  exception, not a new `GroupSender` method.
- `libs.telegram.transient_retry`'s session-level retry (fix-1 F2-38) covers
  ONLY idempotent methods (edit/delete/pin) — SEND methods are deliberately
  excluded (a retried send can duplicate a screen). `post_card_photo`'s
  `send_photo` therefore has NO automatic retry — F2-29's background sender is
  the only safety net for a send-time Telegram failure. Read the card
  (`libs.telegram.transient_retry`) before assuming any send is covered.
- `architecture.md`'s idempotent multi-step posting rule already covers
  `SendService.ensure_send_surface` (fix-1 F2-27/F2-28, tests/apps/lab/
  services/test_send_service_resume.py) — F2-29 makes it the retry target of a
  NEW background path, per its own docstring's forward note (send_service.py:158).
- No DB migration anywhere in this phase — F2-54 and F2-56 are additive JSONB
  fields / pure-Python panel data (database.md §20: adding a JSONB key is
  always safe).
- `pytest tests/` is the one canonical green command (testing.md §1).
- After creating any new module: run
  `pytest tests/tooling/ tests/test_skill_size_drift.py tests/test_rule_guards_drift.py`
  (fix-1 habit — the three repo gates fire on ordinary work).
- New public `libs/` modules need a dry card + `uv run python -m
  tooling.dry.symbols.build_symbols` in the same commit. `apps/lab/services/
  lab_send_watchman.py` (Task 11) is an APP-level service, not `libs/` — no new
  dry card required by that rule, but its nearest card
  (`apps.lab.services.board_service`, cards-lab.md) is checked for a "Contents"
  line addition (Task 12).
- No brain duty is ADDED by this phase (F2-51/F2-56's brain-facing amendments
  extend EXISTING duties already in `tests/test_belt_coverage.py::BELT_ROWS` —
  verified this session, see rider R3 note in the Clarify log) — no new
  `BELT_ROWS` row.

## Skill audit trail (Plan §2)

- READ IN FULL: `python-idioms` (str.title() for F2-30, guard clauses, EAFP) ·
  `error-handling-patterns` (narrow catches for the watchman's inline attempt,
  log-or-raise) · `structured-logging` (event naming for the new watchman
  events + the F2-54 toggle event) · `python-testing-strategies` (AAA,
  AsyncMock at repo/bot boundaries, parametrize) · `async-python-patterns`
  (the F2-29 supervised fire-and-forget — strong-ref set + done-callback,
  mirrors `apps/potential/services/doctor_dispatch.py`) · `telegram-features`
  (SKILL.md's error-handling matrix for the watchman's Telegram catches;
  `delete_message` semantics are already proven by the EXISTING
  `libs/telegram/delete_messages.py` helper being reused, not reinvented) ·
  `test-quality` (F2-51's routing gate and F2-56's completeness gate are
  business-rule logic worth a parametrized/property check, not thin CRUD) ·
  `postgres-patterns` (the new `jsonb_set(..., '{board_expanded}',
  to_jsonb($2::boolean))` call — JSONB idiom #17 — and the watchman's new
  `SELECT ... WHERE board_message_id IS NULL` query — idiom #7 fetch/fetchval).
- SKIPPED with proof: `redis-patterns` (zero new Redis structures — the
  existing `TopicService` Redis cache is untouched) · `fastapi-patterns` (no
  `api/` route touched) · `python-performance` (no hot path — all sends already
  paced by `GroupSender`; the watchman sweep runs every 2 minutes over a tiny
  row count) · `docker-*` / webapp/js/ios skills (no deployment or webapp
  change) · `python-design-patterns` (no new abstraction beyond a
  service-class-per-concern, the established `DoctorDispatchService` shape).
- `context7`: not needed — no external library beyond aiogram/asyncpg, both
  already installed and exercised repo-wide; every call shape used here
  (`bot.delete_message`, `jsonb_set`) already exists verbatim elsewhere in the
  repo (cited per site below).

## External-API verification ledger (Plan §3)

Fix-3 introduces NO new external dependency — every call shape it uses is
already proven live in the repo. Ledger entries cite the EXISTING site each new
use mirrors:
- [x] `bot.delete_message(chat_id, message_id)` (aiogram 3.29.1, installed) —
  already used at `libs/telegram/service_messages.py:107` (`_delete_service_message`)
  and wrapped by `libs/telegram/delete_messages.py::delete_messages_chunked`
  (chunked, swallows `TelegramBadRequest`/`TelegramNotFound`, lets
  `TelegramForbiddenError` propagate). F2-35 (Task 6) calls
  `delete_messages_chunked` directly — zero new Telegram surface.
- [x] `jsonb_set(col, '{key}', to_jsonb($2::TYPE))` (Postgres 18 / asyncpg 0.31,
  installed) — already used at `apps/lab/repositories/lab_repo.py:295-304`
  (`set_header_message_id`, `to_jsonb($2::bigint)`). F2-54 (Task 3) is the SAME
  idiom with a `::boolean` cast — proven safe (postgres-patterns #17).
- [x] `TelegramNetworkError` / `TelegramServerError` / `TelegramBadRequest` /
  `TelegramForbiddenError` / `TelegramNotFound` / `TelegramRetryAfter` classes
  (aiogram.exceptions, installed) — already imported at `send_service.py:18-25`
  for `_maybe_eager_topic`'s catch tuple; Task 11's watchman inline-attempt
  catch reuses the SAME tuple (one more member, `TelegramNetworkError` +
  `TelegramServerError`, already present there).
- [x] `str.title()` (Python 3.13 stdlib) — no SDK; `python-idioms` §8 covers its
  scope (capitalizes after any non-letter boundary, incl. hyphen — matches the
  ledger's "hyphenated/compound surnames" requirement). No new dependency.
- No consumer-shape probe needed (test-quality "when NOT": no new-to-repo
  library surface is exercised by this phase).

**Reuse catalog (Plan §3):** cards read: `cards-lab.md` (both cards: `card_ops`,
`board_service`), `cards-libs-telegram.md` (`group_sender`, `board_card`,
`transient_retry`, `media_albums`, `speech` — Contents skimmed for a "delete"
extension point: none exists, confirming Task 6 reuses `delete_messages_chunked`
rather than extending `GroupSender`), `cards-libs.md` (Contents only — no
overlap with fix-3 concepts: `uzbek_latin`/`vision.prompt`/`dialog_capture`/
`topic_turns`/`observer_proposals`/`delivered_refs`/`files.markers`/
`bare_capture`) + `docs/system/dry-symbols/{lab,libs,potential}.md` (existence
check only — no reuse hit beyond what's cited). Nearest components: `card_ops`
(the ONE card post/edit site — Task 1/2/3/4 route through it, never bypass it),
`board_service.post_topic_anchor`/`open_topic` (Task 5's Keldi trigger calls the
SAME method, no new topic-creation code), `apps/potential/services/
doctor_dispatch.py` (Task 11's structural template — `fire_*`/`run_sweep_once`/
`_page_row` F2-01 pattern, NOT a `libs/` symbol so no card exists for it — cited
by file:line instead). Reused verbatim: `delete_messages_chunked`,
`edit_card_caption`/`edit_card_caption_raw`/`post_card_photo`, `md_to_telegram_html`.
Probe: the design's `reuse-probe-2026-07-24.txt` covers "board card visit date
close date" and "background send watchman retry until success" explicitly —
both hit `board_card`/no-match (build-new confirmed honest for the watchman,
matching the probe's own verdict in design §2 "New components/concepts"); no
re-run needed (fix-3 introduces no concept the probe didn't already cover).

## Norms & safeguards

- Logging: every new/changed path emits a structured event (named per task
  below); `send_id` rides every lab event via `log_extra`-equivalent kwargs
  (matching the existing `lab_*` event shape). New event names are snake_case
  verb phrases.
- Errors: narrow catches only. The watchman's INLINE attempt (Task 11) treats
  `TelegramBadRequest`/`TelegramForbiddenError`/`TelegramNotFound`/
  `TelegramNetworkError`/`TelegramServerError`/`TelegramRetryAfter` as
  EXPECTED-transient (log WARNING, no page — the periodic SWEEP is the
  escalation layer per F2-01); anything else is an unexpected bug and pages
  immediately via the supervised task's done-callback (mirrors
  `doctor_dispatch.py:134-139`'s `_log_dispatch_task`, narrowed per the
  Clarify-log rationale below).
- Card invariant (F2-60 rule 6, generalized): ANY repaint (toggle, auto-refresh,
  sweep repaint) composes the card CAPTION from the FULL current state
  (`send` + `snapshot`) — never a partial/cached fragment. `card_caption` is
  already the single source (`intake_render.py`); Task 1 keeps this true after
  the layout rewrite (no shortcut render path is added).
- Mock parity: no new production `bot.<method>` beyond mock-server coverage.
  `bot.delete_message` is ALREADY routed in `tests/mock_server/` (used by
  `service_messages.py` since fix-2) — `/mock-sync` re-run not needed, verified
  this session (`tests/mock_server/methods/` already has a delete route,
  exercised by `tests/libs/middleware/test_topic_group_guard.py`-adjacent
  service-message tests).

## Clarify log (every ambiguity → resolution; nothing open)

1. **F2-35's "program change" clause has no separate code path.** Read
   `apps/potential/mcp_producer_tools.py::_run_set_switch_program` (lines
   777-856) in full: it only persists `program_type` + writes
   `PROGRAM_SWITCHED` — it never touches a lab send or board card. The ONLY
   code path that cancels one send and posts a replacement is
   `_run_reschedule_send` (lines ~895-993), which the brain already calls
   whenever a girl's active analyses stage needs to move (reschedule OR a
   program change that requires re-sending under a new panel) — confirmed by
   its docstring context and the `is_retake`/`supersedes_send_id` bookkeeping.
   Resolution: Task 6's fix lives ENTIRELY inside
   `SendService.cancel_send(reason="rescheduled")` — the one call site both
   ledger scenarios funnel through. `reason="closed_by_manager"`
   (`_run_close_send`, no replacement card follows) keeps its EXISTING
   tombstone-edit behaviour unchanged — a terminal close has no clutter to fix.
2. **F2-29's inline-attempt error policy diverges from the `doctor_dispatch.py`
   template.** The doctor's `fire_dispatch` pages on ANY exception escaping the
   task. Reusing that literally would page on the FIRST transient Telegram
   failure — violating F2-29's explicit "no message to the manager, no page
   until 10 min stuck" contract (owner: "если не отправит — отправлять в топик
   ошибок… это булевое значение в базе верно?" — the DB flag, not every
   attempt, is the truth). Root cause: `libs.telegram.transient_retry` does
   NOT cover send-class methods (External-API ledger), so a bare network blip
   during `post_card_photo`'s `send_photo` reaches application code raw, on
   the FIRST try. Resolution: the inline attempt catches the SIX transient
   Telegram exception types itself (WARNING, no page); only a genuinely
   unexpected exception (a bug) escapes to the done-callback's immediate page.
   The periodic sweep (`run_sweep_once`) is the SOLE source of the "stuck ≥10
   min" page, matching F2-01's "one problem, one page" contract exactly.
3. **F2-29's staleness window.** Owner-decided verbatim: "10 минут" (§F2-29).
   `_STALE_AFTER = timedelta(minutes=10)`. Sweep interval: mirroring the
   doctor's ratio (`*/5` sweep vs 1h stale = 12 sweeps to escalate),
   `*/2` minutes (5 sweeps to escalate) keeps the same order of granularity
   for a 10-minute window. In-flight skip window: `timedelta(minutes=2)`
   (matches `doctor_dispatch.py`'s `_IN_FLIGHT_WINDOW`, spares the sweep
   useless work on a row the inline attempt still owns).
4. **F2-29's "stuck" signal.** Post-F2-32, a topic is NO LONGER part of the
   required send surface at creation time (Task 5 retires eager-create) — the
   only mandatory surface half is the BOARD CARD. Resolution: the watchman's
   pending query is `board_message_id IS NULL` only (never `topic_thread_id`),
   matching `ensure_send_surface`'s own two independent gates (board card
   `IF NULL`, topic `IF NULL` — the topic gate stays lazy per F2-32 and is
   NEVER the watchman's concern).
5. **F2-35's delete mechanism — `GroupSender` extension vs the existing
   `delete_messages_chunked` exemption.** `tests/apps/lab/
   test_no_direct_group_io.py`'s own comment states deletes are OUT of the
   send+edit budget scope "design §4.1" — `libs/telegram/service_messages.py`
   already proves the pattern (F2-61, shipped fix-2) for a RAW `bot.*` call.
   Resolution: reuse `delete_messages_chunked(bot, chat_id, [message_id])`
   directly — `SendService` gains a `bot: Bot` constructor param (APP-scope
   `Bot`, same singleton every other consumer gets via `InfraProvider`), NOT a
   new `GroupSender` method (no dry-card churn, no pacing-budget debate for an
   operation the drift-lock already exempts).
6. **F2-56's video-slot id + which programs carry it.** The ledger's live
   example (5 УЗИ slots closed by PDFs with no video) and rule 1 ("Лаборатория
   ВСЕГДА присылает ОДНО УЗИ-видео... все зоны разом") establish ONE slot per
   send, not per-zone. `panels.py`'s existing "special slot" precedent
   (`AFC_SLOT_ID`/`ANKETA_SLOT_ID`/`BLOOD_SLOT_ID`, each centralized as a named
   constant + drift-locked in `test_panel_special_slots_drift.py`) is the
   reuse target. Resolution: `UZI_VIDEO_SLOT_ID = "uzi_video"`, `kind="ultrasound"`,
   added to `_SURROGATE` (auto-inherited by `_SURROGATE_DONOR`'s derivation)
   AND explicitly to `_DONOR` (defined independently) — present on EVERY
   program (every program panel has at least one УЗИ zone today), mirroring
   `ANKETA_SLOT_ID`'s "every program" carrier set exactly.
7. **F2-56's "human ask when missing" clause is NOT a new code path.**
   `is_complete()` (`slotting.py:81-83`) already gates `mark_collected`/
   `final_check` on ALL slots filled — adding the video slot makes "собрано"
   mechanically impossible without it, with zero new gate code. The
   conversational "пришлите видео УЗИ" nudge is the SAME class of behaviour as
   any other missing-slot mention the operator brain already produces from the
   `_build_prompt` STATE section's `missing:` list (lab_intake_service.py:1507)
   — a case-bank duty (Task 13), not an engine change.
8. **F2-51's CODE scope vs. its brain-facing "both directions" language.**
   The reproduced live bug (`file_classified category=conclusion` → forked to
   the observer, five УЗИ protocols lost) traces to exactly one line:
   `_ANALYSIS_ARM` (lab_intake_service.py:92-98) excludes
   `FileCategory.CONCLUSION`. Resolution: the CODE fix is the one-line
   addition (Task 9); the "full read outranks the router, both directions"
   PRINCIPLE (the reverse direction — an analysis-arm file that turns out to
   be manager-directed — already has its mechanism, `propose_relay`, shipped
   fix-2 T10) is a case-bank wording amendment (Task 13), not new engine code.
9. **F2-51's case-bank home.** The design's §4.3 case-bank-duties line names
   ONLY F2-56's collection-gate voice — F2-51 has no distinct named anchor.
   The closest EXISTING entry is F2-52's (shipped fix-2, "полное чтение перед
   любым вердиктом") — selfheal ruler §6 (no duplicate homes) means F2-51's
   principle amends THAT entry rather than opening a new section. Resolution:
   Task 13 appends a short paragraph to the EXISTING F2-52 case-bank section,
   not a new heading.
10. **F2-50's HTML flip touches a shared send site.** `_post_outcome_reply`
    (lab_intake_service.py:1233-1258) also carries `could_not_process()` /
    `download_retrying()` / `dead_letter_line()` / `queued_line()` — all fixed
    literal strings with no `<`/`&`/`>` characters (verified by reading
    `templates.py` in full, lines 104-142) — flipping `parse_mode=None` →
    `"HTML"` is safe for them unescaped. The two FREE-text fields that DO ride
    this path (`seen_description`, `duplicate_of_name`) are model/OCR text and
    MUST be escaped at the `file_reply()` composition site (Task 8) — the
    `card_caption` precedent (`md_to_telegram_html` per free field) is reused
    verbatim, not reinvented.
11. **F2-50's MISSING_FOLLICLE_COUNT UZ variant carries an embedded "ask"
    clause the other 11 verdicts don't have.** Owner's rule is "the text next
    to the emoji — bold; the explanation under it — plain." Resolution
    (verbatim strings, Task 8): only the summary clause up to the em dash is
    wrapped in `<b>`; the "ask" clause after the dash stays plain, ON THE SAME
    LINE (no reflow — the source string already has no line break there). RU
    has no ask clause (unchanged structurally) → the whole RU string is bold,
    matching the other 11.
12. **F2-32's third trigger ("Keldi") has no code today.** `SendService.
    mark_came` (send_service.py:281-326) only RENAMES an existing topic if one
    exists — it never CREATES one. Resolution (Task 5): `mark_came` calls
    `board.open_topic(send_id, operator_id=operator_id)` when
    `send.topic_thread_id is None`, reusing the EXISTING lazy create/rebuild
    method (`board_service.py:205-255`) verbatim — no new topic-creation code,
    matching item 4's "обычная (не форсированная) загрузка" requirement (the
    method's existing behaviour IS the non-forced load).
13. **`test_half_send_is_resumable` (test_send_service_resume.py:50-72)
    currently asserts `create_send` RAISES on a board-card crash.** This is
    the EXACT synchronous behaviour F2-29 (Task 11) retires — the test's own
    docstring already anticipates the change ("the fix-3 F2-29 background
    sender is its next caller"). Resolution: Task 11 rewrites this test (no
    longer expects a raise; asserts the DB row commits, `send_id` returns, and
    a background task is observably spawned) — enumerated explicitly in Task
    11's steps, not left as an incidental break.

## Task graph

| # | Task | Depends on | [P]? |
|---|---|---|---|
| T1 | Shared card-layout core (F2-60 lab half) | — | |
| T2 | Visit/close date on the card header (F2-34+доп) | T1 | |
| T3 | Persist board-card expand/collapse state (F2-54) | T1 | |
| T4 | No topic button on a closed send (F2-40) | T1 | |
| T5 | Retire eager topic-at-send; 3 lazy triggers (F2-32) | — | [P] with T1-T4 |
| T6 | Delete the old board card on reschedule (F2-35) | T5 | |
| T7 | Title Case at passport save (F2-30) | — | [P] with everything |
| T8 | Bold verdict word in every status line (F2-50) | T3 | |
| T9 | CONCLUSION-category files take the analysis arm (F2-51) | T8 | |
| T10 | Mandatory УЗИ-video panel slot (F2-56) | T9 | |
| T11 | Background send + watchman + F2-28 tail (F2-29) | T6, T10 | |
| T12 | Dry artifacts + registry check | T1-T11 | |
| T13 | Case-bank contract texts (rider R1 — VERBATIM) | T9, T10 | |
| T14 | Knowledge-sync: specs + logging registries | T1-T11 | |
| T15 | Final gate | all | |

---

### T1 — Shared card-layout core (F2-60 lab half)

**Files:**
- Modify: `libs/telegram/board_card.py` (new geometry helper)
- Modify: `apps/lab/features/board/intake_render.py` (`card_caption` rewrite)
- Create: `tests/libs/telegram/test_board_card_layout.py`
- Modify: `tests/apps/lab/features/board/test_intake_render.py` (existing file —
  verify path with `ls tests/apps/lab/features/board/`; if absent, create it —
  the module has no dedicated test file today per this session's read, so
  CREATE `tests/apps/lab/features/board/test_intake_render.py`)

**Context (read this session):** `card_caption` (intake_render.py:96-132) today
composes `[bold manager line]` + `_status_line(send, snapshot)` (which embeds
`send.created_at`'s date via `base_caption`/`header_caption`, fixed by T2) +
`[note]`, then appends a FLAT `panel_marks(snapshot)` list when expanded (one
`✅/⬜` line per slot, no blank-line separation, no 3-block grouping). F2-60
wants: (a) a BOLD header line "Фамилия И.О. + date" (currently the manager
pseudonym is the bold line, and there is no name+date header at all — the name
only appears in the personal-topic TITLE, `topic_title()`, never on the
caption); (b) the status/verdict line carries NO date (T2 moves the date into
the header exclusively); (c) a blank line after the header, after the status
line, and between each of the 3 checklist blocks; (d) the checklist splits into
3 blocks — analyses / УЗИ (incl. video, T10) / anketa — instead of one flat list.

**Step 1 — RED, `libs/telegram/board_card.py` geometry helper:**

```python
# tests/libs/telegram/test_board_card_layout.py
from __future__ import annotations

from libs.telegram.board_card import bold_card_header, compose_card_body


def test_bold_card_header_escapes_and_bolds_name() -> None:
    assert bold_card_header("Sartbayeva U.A.", "22 iyul") == (
        "<b>Sartbayeva U.A. 22 iyul</b>"
    )


def test_bold_card_header_escapes_html_specials() -> None:
    # A free-text short-name field must never break the caption's HTML.
    assert bold_card_header("A & B", "1 iyul") == "<b>A &amp; B 1 iyul</b>"


def test_compose_card_body_blank_lines_between_all_parts() -> None:
    body = compose_card_body(
        header="<b>Sartbayeva U.A. 22 iyul</b>",
        status="🟡 Yig'yapman 3/34",
        blocks=("✅ Item A", "⬜ Item B\n⬜ Item C", "⬜ Anketa"),
    )
    assert body == (
        "<b>Sartbayeva U.A. 22 iyul</b>\n"
        "\n"
        "🟡 Yig'yapman 3/34\n"
        "\n"
        "✅ Item A\n"
        "\n"
        "⬜ Item B\n⬜ Item C\n"
        "\n"
        "⬜ Anketa"
    )


def test_compose_card_body_collapsed_omits_blocks() -> None:
    body = compose_card_body(
        header="<b>Sartbayeva U.A. 22 iyul</b>",
        status="⏳ Kutyapmiz",
        blocks=(),
    )
    assert body == "<b>Sartbayeva U.A. 22 iyul</b>\n\n⏳ Kutyapmiz"
```

Run: `uv run pytest tests/libs/telegram/test_board_card_layout.py -q` →
EXPECT FAIL (`ImportError: cannot import name 'bold_card_header'` — new symbols,
ImportError-exempt from the RED-FIXTURES live-probe rule per dev-plan §6).

**Step 2 — GREEN, implement in `libs/telegram/board_card.py`** (append after
`compose_topic_title`, same escape-then-compose style as the rest of the
module; the module has NO html-escape today because none of its existing
functions embed HTML — this is the first HTML-emitting function here, so
import `html as _html` at the top):

```python
def bold_card_header(name: str, date_str: str) -> str:
    """The card's ONE header line: bold `{name} {date}` — F2-60. `name` is
    already the surname+initials form (`short_name`); `date_str` is the
    caller's chosen date (visit / close / dispatch, per surface)."""
    return f"<b>{_html.escape(f'{name} {date_str}')}</b>"


def compose_card_body(
    *, header: str, status: str, blocks: tuple[str, ...]
) -> str:
    """The shared F2-60 layout: header, blank line, status, blank line, then
    each block separated by a blank line. Collapsed (`blocks=()`) stops after
    status. `header`/`status` arrive pre-escaped/pre-composed — this function
    is pure layout, no escaping of its own beyond `bold_card_header`'s."""
    parts = [header, "", status]
    for block in blocks:
        parts += ["", block]
    return "\n".join(parts)
```

Run: `uv run pytest tests/libs/telegram/test_board_card_layout.py -q` → PASS.

**Step 3 — RED, `card_caption` rewrite (3-block checklist + new header):**
Read `apps/lab/features/board/panels.py::PanelItem.kind` (`"analysis"` |
`"ultrasound"`) — the 3 blocks are: `kind == "analysis" and not is_document`,
`kind == "ultrasound"`, `is_document` (anketa). Add to
`tests/apps/lab/features/board/test_intake_render.py`:

```python
from __future__ import annotations

from datetime import datetime, UTC

from apps.lab.features.board.intake_render import card_caption
from apps.lab.models.enums import LabProgram, LabSendStatus
from apps.lab.models.send import LabSend
from apps.lab.models.snapshot import build_initial_snapshot


def _send(**over: object) -> LabSend:
    base = dict(
        id=1,
        lab_id=1,
        program=LabProgram.SURROGATE,
        passport_file_id="p1",
        status=LabSendStatus.ARRIVED,
        board_message_id=1,
        topic_thread_id=None,
        snapshot={},
        created_at=datetime(2026, 7, 22, tzinfo=UTC),
        last_activity_at=datetime(2026, 7, 22, tzinfo=UTC),
    )
    base.update(over)
    return LabSend.model_validate(base)


def test_card_caption_expanded_has_three_blank_separated_blocks() -> None:
    send = _send()
    snapshot = build_initial_snapshot(LabProgram.DONOR, "Sartbayeva Uljan")
    caption = card_caption(send, snapshot, expanded=True, manager="Aziza")
    # header / blank / status / blank / analyses / blank / ultrasound / blank / anketa
    assert caption.count("\n\n") == 4
    assert "<b>" in caption  # the header is bold


def test_card_caption_collapsed_has_no_blank_line_after_status() -> None:
    send = _send()
    snapshot = build_initial_snapshot(LabProgram.DONOR, "Sartbayeva Uljan")
    caption = card_caption(send, snapshot, expanded=False, manager="Aziza")
    assert caption.count("\n\n") == 1  # header / blank / status only
```

Run: `uv run pytest tests/apps/lab/features/board/test_intake_render.py -q` →
EXPECT FAIL (current caption has 0-1 blank lines total, not the new geometry —
live-probed this session by reading `card_caption`'s current body join at
intake_render.py:120-121: `f"{body}\n\n{panel_marks(snapshot)}"` — a SINGLE
`\n\n`, never the header or the 3-block split).

**Step 4 — GREEN, rewrite `card_caption`** (`intake_render.py`):

```python
def _block(snapshot: LabSnapshot, *, kind: str, is_document: bool) -> str | None:
    displays = _slot_displays(snapshot)
    items = {i.id: i for i in panel_items(snapshot.program)}
    lines = [
        f"{'✅' if slot.filled else '⬜'} {displays.get(slot.panel_item, slot.panel_item)}"
        for slot in snapshot.slots
        if items.get(slot.panel_item)
        and items[slot.panel_item].kind == kind
        and items[slot.panel_item].is_document == is_document
    ]
    return "\n".join(lines) if lines else None


def checklist_blocks(snapshot: LabSnapshot) -> tuple[str, ...]:
    """F2-60/F2-51: analyses / УЗИ (incl. video, F2-56) / anketa, blank-line
    separated, each block omitted when empty (a program with no anketa slot
    renders 2 blocks, never a stray blank)."""
    candidates = (
        _block(snapshot, kind="analysis", is_document=False),
        _block(snapshot, kind="ultrasound", is_document=False),
        _block(snapshot, kind="analysis", is_document=True),
    )
    return tuple(b for b in candidates if b is not None)


def card_caption(
    send: LabSend,
    snapshot: LabSnapshot,
    *,
    expanded: bool,
    manager: str | None,
) -> str:
    """The ONE checklist-card caption (F2-60 layout): bold `{name} {date}`
    header, blank line, status/verdict line (no date — T2 owns the date
    choice), blank line + 3 checklist blocks (blank-line separated) when
    expanded. `manager`/`note_uz` ride as extra lines under the status
    (unchanged position) so the header stays a single clean line."""
    force_uz()
    header = bold_card_header(*_header_name_and_date(send, snapshot))
    status_parts = [_status_line(send, snapshot)]
    if manager:
        status_parts.append(md_to_telegram_html(f"**{manager}**"))
    if send.note_uz:
        status_parts.append(f"\U0001f4dd {md_to_telegram_html(send.note_uz)}")
    status = "\n".join(status_parts)
    blocks = checklist_blocks(snapshot) if expanded else ()
    full = compose_card_body(header=header, status=status, blocks=blocks)
    if _utf16_len(full) <= CAPTION_BUDGET:
        return full
    filled = sum(1 for slot in snapshot.slots if slot.filled)
    missing = "\n".join(
        f"⬜ {_slot_displays(snapshot).get(slot.panel_item, slot.panel_item)}"
        for slot in snapshot.slots
        if not slot.filled
    )
    degraded = BoardTemplates.collected_short(filled)
    body = f"{header}\n\n{degraded}\n{missing}" if missing else f"{header}\n\n{degraded}"
    return body
```

Add the import line `from libs.telegram.board_card import bold_card_header,
compose_card_body` and keep `_header_name_and_date` as a `NotImplementedError`
stub for now — **T2 implements it** (this task's DoD does not require the real
date; a placeholder returning `(short_name-or-fallback, "")` keeps T1
independently green — see DoD below).

**DoD:** `pytest tests/libs/telegram/test_board_card_layout.py
tests/apps/lab/features/board/test_intake_render.py -q` green;
`_header_name_and_date` exists (T2 fills its body) so `card_caption` compiles
and every OTHER existing `intake_render`/`card_ops` test still passes
(`pytest tests/apps/lab/ -q` green — no regression in the pre-existing
`test_card_caption_*` suite, if any exists under a different filename — grep
`grep -rln "card_caption" tests/apps/lab/` before this task and diff the hit
list against this task's touched file to catch a hidden test home).

**Commit:** `"fix-3 T1: shared card-layout core (F2-60 lab half)"`.

---

### T2 — Visit/close date on the card header (F2-34 + доп)

**Files:**
- Modify: `apps/lab/features/board/intake_render.py` (`_header_name_and_date`)
- Modify: `apps/lab/features/board/render.py` (drop `_date_str`'s callers from
  `base_caption`/`header_caption` — the date leaves the status line)
- Modify: `tests/apps/lab/features/board/test_intake_render.py`

**Context:** `LabSend.appointment_date: date | None` already exists
(`apps/lab/models/send.py:28`, set by `mcp_producer_tools.py`'s `send_to_lab`/
`reschedule_send`). Today NOTHING renders it — `_date_str`
(render.py:94-95) always returns `format_day_month(send.created_at.date())`
(the SEND date). F2-34's rule: live card (ANNOUNCED/ARRIVED) → `appointment_date`;
closed card (NO_SHOW/CANCELLED) → the date the send was CLOSED — read from the
matching CLOSE event's `created_at` (`LabEventType.NO_SHOW` for no-show,
`LabEventType.CANCELLED` for cancelled) via `LabRepository`, Tashkent-local
(`timezone.md` rule 1).

**Step 1 — RED (repo layer):**

```python
# tests/apps/lab/repositories/test_lab_repo_close_date.py (new file)
from __future__ import annotations

import pytest

pytestmark = [pytest.mark.asyncio(loop_scope="session")]


async def test_closed_at_returns_the_terminal_event_timestamp(
    lab_repo, make_lab_send_row  # existing repo-test fixtures — verify names
    # via `ls tests/apps/lab/repositories/conftest.py` before writing; if the
    # fixture names differ, use the ACTUAL fixture names from that conftest.
) -> None:
    send_id = await make_lab_send_row(status="no_show")
    closed_at = await lab_repo.closed_at(send_id)
    assert closed_at is not None
```

(Executor note: read `tests/apps/lab/repositories/conftest.py` FIRST — this
step's fixture names are illustrative; wire them to the ACTUAL fixtures that
file exposes, following the existing repo-test file next to it as the exact
pattern, e.g. `tests/apps/lab/repositories/test_lab_repo.py`.)

Add to `LabRepository` (`lab_repo.py`, after `has_event`):

```python
async def closed_at(self, send_id: int) -> datetime | None:
    """The terminal event's timestamp for a NO_SHOW/CANCELLED send (F2-34
    доп: the closed card shows the CLOSE date, not the send date)."""
    return await self._pool.fetchval(
        "SELECT created_at FROM call_bot.lab_events "
        "WHERE send_id=$1 AND event_type IN ('no_show', 'cancelled') "
        "ORDER BY id DESC LIMIT 1",
        send_id,
    )
```

Run the repo test → RED (`AttributeError: closed_at`) → implement → GREEN.

**Step 2 — RED (render layer):** `_header_name_and_date` needs the closed date
as an INPUT (repo access doesn't belong in `intake_render.py`, a pure render
module) — thread it through the SAME way `manager`/`snapshot` already are: the
callers (`card_ops.post_card_photo`/`edit_card_caption`, `_sync_card`,
`_edit_board_card`) already fetch from the repo before rendering, so add a
`closed_at: date | None = None` kwarg to `card_caption`/`post_card_photo`/
`edit_card_caption` (default None — the 5 LIVE-state call sites never pass it;
the 2 CLOSED-state call sites — `SendService.mark_no_show`'s `_edit_board_card`
and `cancel_send`'s tombstone path — resolve it via the new `closed_at()` repo
call and pass it through).

```python
def _header_name_and_date(
    send: LabSend, snapshot: LabSnapshot, *, closed_at: date | None
) -> tuple[str, str]:
    name = short_name(snapshot.passport_name) if snapshot.passport_name else format_day_month(send.created_at.date())
    if send.status in (LabSendStatus.NO_SHOW, LabSendStatus.CANCELLED):
        date_str = format_day_month(closed_at) if closed_at else format_day_month(send.created_at.date())
    else:
        date_str = format_day_month(send.appointment_date or send.created_at.date())
    return name, date_str
```

`card_caption`'s signature gains `closed_at: date | None = None` and threads it
to `_header_name_and_date`. Update `card_ops.post_card_photo`/`edit_card_caption`
signatures identically (default None, passthrough), and their 2 closed-state
callers in `send_service.py` (`_edit_board_card` gains a `closed_at` param
threaded from `mark_no_show`/`cancel_send`'s new `await self._repo.closed_at(send_id)`
call).

**Step 3 — tests (parametrized RED→GREEN):**

```python
@pytest.mark.parametrize(
    ("status", "appointment", "closed", "expected_fragment"),
    [
        ("arrived", "2026-07-25", None, "25 iyul"),   # live → visit date
        ("no_show", "2026-07-20", "2026-07-23", "23 iyul"),  # closed → close date
    ],
)
def test_card_header_date_by_status(status, appointment, closed, expected_fragment) -> None:
    ...  # build LabSend(status=..., appointment_date=date.fromisoformat(appointment)),
        # call card_caption(..., closed_at=date.fromisoformat(closed) if closed else None)
        # assert expected_fragment in caption
```

**DoD:** `pytest tests/apps/lab/repositories/test_lab_repo_close_date.py
tests/apps/lab/features/board/test_intake_render.py -q` green; a live
ANNOUNCED/ARRIVED card's header carries `appointment_date`, never
`created_at`; a NO_SHOW/CANCELLED card's header carries the terminal event's
date; `render.py::base_caption`/`header_caption` no longer emit a date
fragment (grep `grep -n "_date_str" apps/lab/features/board/render.py` returns
only the (now header-only) definition, zero call sites left inside the STATUS
line functions — moved entirely to `intake_render.py`).

**Commit:** `"fix-3 T2: visit/close date on the card header (F2-34+доп)"`.

---

### T3 — Persist board-card expand/collapse state (F2-54)

**Files:**
- Modify: `apps/lab/models/snapshot.py` (`LabSnapshot.board_expanded: bool = False`)
- Modify: `apps/lab/repositories/lab_repo.py` (`set_board_expanded`)
- Modify: `apps/lab/services/board_service.py` (`toggle_list` persists)
- Modify: `apps/lab/services/lab_intake_service.py` (`_sync_card` reads it)
- Modify: `tests/apps/lab/models/test_snapshot.py`,
  `tests/apps/lab/repositories/test_lab_repo.py`,
  `tests/apps/lab/services/test_board_service.py`,
  `tests/apps/lab/services/test_lab_intake_service.py`

**Context:** `_sync_card` (lab_intake_service.py:1422-1459) hardcodes
`expanded=False` for the BOARD half on every auto-refresh (line 1455) — the
exact bug: an operator who opened the list loses it on the next accepted file.
The TOPIC half stays `expanded=True` always (line 1442, UNCHANGED by this
task — ledger scope is the board card only).

**Step 1 — RED, model field:**

```python
# tests/apps/lab/models/test_snapshot.py (append)
def test_board_expanded_defaults_false() -> None:
    snap = build_initial_snapshot(LabProgram.DONOR, "X")
    assert snap.board_expanded is False
```

Add to `LabSnapshot` (snapshot.py, after `header_message_id`):
```python
    # F2-54: the board card's current expand/collapse state — an
    # auto-refresh (file accepted, sweep repaint) must repaint the card IN
    # its current view, never silently re-collapse it. Additive; old jsonb
    # parses via the default (database.md §20).
    board_expanded: bool = False
```

**Step 2 — RED, repo persistence:**

```python
# tests/apps/lab/repositories/test_lab_repo.py (append)
async def test_set_board_expanded_persists(lab_repo, make_lab_send_row) -> None:
    send_id = await make_lab_send_row()
    await lab_repo.set_board_expanded(send_id, True)
    snap = await lab_repo.read_snapshot(send_id)
    assert snap.board_expanded is True
```

Add to `LabRepository` (after `set_header_message_id`):
```python
async def set_board_expanded(self, send_id: int, expanded: bool) -> None:
    """Surgically set ONE snapshot key (jsonb_set) — F2-54: the board card's
    expand/collapse state, so an auto-refresh repaints in the current view."""
    await self._pool.execute(
        "UPDATE call_bot.lab_sends "
        "SET snapshot = jsonb_set(snapshot, '{board_expanded}', "
        "to_jsonb($2::boolean)) WHERE id=$1",
        send_id,
        expanded,
    )
```

**Step 3 — RED, `BoardService.toggle_list` persists on press:**

```python
# tests/apps/lab/services/test_board_service.py (append)
async def test_toggle_list_persists_expand_state() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(send_id=5, status="arrived")
    repo.read_snapshot.return_value = build_initial_snapshot(LabProgram.DONOR, "X")
    svc = _board_service(repo)  # existing test helper — verify its name in the file

    await svc.toggle_list(5, show=True)

    repo.set_board_expanded.assert_awaited_once_with(5, True)
```

Modify `BoardService.toggle_list` (board_service.py:355-379) — add ONE line
before the `return`:
```python
        await self._repo.set_board_expanded(send_id, show)
```

**Step 4 — RED, `_sync_card` reads the persisted state instead of `False`:**

```python
# tests/apps/lab/services/test_lab_intake_service.py (append)
async def test_sync_card_repaints_in_the_persisted_expand_state(
    make_intake_service,
) -> None:
    svc, repo, sid = await make_intake_service(LabProgram.DONOR)
    snap = await repo.read_snapshot(sid)
    snap = snap.model_copy(update={"board_expanded": True})
    await repo.apply_to_snapshot(sid, lambda s: (snap, []))

    await svc._sync_card(sid, group_id=-100, snapshot=snap)

    _, kwargs = svc._sender.edit_message_caption.await_args_list[-1]
    # the board edit (second call — topic is first) rendered expanded
    board_call = svc._sender.edit_message_caption.await_args_list[1]
    assert "✅" in board_call.args[2] or "⬜" in board_call.args[2]  # checklist present
```

(Executor note: adapt the exact assertion shape to `edit_message_caption`'s
REAL call signature — confirmed at `card_ops.py:130-136`,
`sender.edit_message_caption(group_id, message_id, caption, reply_markup=kb,
parse_mode=...)` — positional args are `(group_id, message_id, caption)`.)

Change `_sync_card`'s board half (line 1455) from `expanded=False` to
`expanded=snapshot.board_expanded`.

**DoD:** `pytest tests/apps/lab/models/test_snapshot.py
tests/apps/lab/repositories/test_lab_repo.py
tests/apps/lab/services/test_board_service.py
tests/apps/lab/services/test_lab_intake_service.py -q` green; an expanded
board card stays expanded (with fresh checkmarks) across the next accepted
file; a collapsed one stays collapsed (fresh counter) — both directions
covered by the parametrization in Step 4's twin (add the `board_expanded=False`
case alongside `True`).

**Commit:** `"fix-3 T3: persist board-card expand/collapse state (F2-54)"`.

---

### T4 — No topic button on a closed send (F2-40)

**Files:**
- Modify: `apps/lab/features/board/render.py` (`card_keyboard`)
- Modify: `apps/lab/services/send_service.py` (`_edit_board_card`,
  `refresh_board_keyboard`, `toggle_list` — drop the `has_topic` computation)
- Modify: `apps/lab/services/board_service.py` (`refresh_board_keyboard`,
  `toggle_list` — same drop)
- Modify: `tests/apps/lab/features/board/test_render.py` (verify filename via
  `ls tests/apps/lab/features/board/` — create if absent)
- Dev cleanup (Step 4, not a test): delete the live stray thread 442 left by
  the reproduced bug — a manual Telegram action documented in the commit
  message, NOT code (there is no code representation of a stray Telegram
  thread to clean up programmatically).

**Context:** `card_keyboard`'s terminal branch (render.py:208-213) is:
```python
    if has_topic:
        return InlineKeyboardMarkup(inline_keyboard=[[_mavzu_btn(send, jump_url=jump_url)]])
    return InlineKeyboardMarkup(inline_keyboard=[])
```
`has_topic` is computed at 3 call sites — `BoardService.refresh_board_keyboard`
(board_service.py:317-319), `BoardService.toggle_list` (365-367),
`SendService._edit_board_card` (default `has_topic: bool = False`, only
`mark_no_show` passes a real value at send_service.py:344,347) — ALL keyed on
`send.status is LabSendStatus.NO_SHOW and await self._repo.has_event(send_id,
TOPIC_CREATED)`. `has_event(TOPIC_CREATED)` is TRUE FOREVER once a topic
existed (append-only event log) — even after `mark_topic_swept` NULLs
`topic_thread_id`, so the button re-renders and a press re-creates an empty
topic (the reproduced thread-442 bug).

**Step 1 — RED:**

```python
# tests/apps/lab/features/board/test_render.py
from apps.lab.features.board.render import card_keyboard
from apps.lab.models.enums import LabSendStatus


def test_no_show_card_never_shows_the_topic_button(make_lab_send) -> None:
    send = make_lab_send(status=LabSendStatus.NO_SHOW, board_message_id=1)
    kb = card_keyboard(send, place="board", expanded=False, collected=False, jump_url=None)
    buttons = [b.text for row in kb.inline_keyboard for b in row]
    assert not any("Mavzu" in t or "Топик" in t for t in buttons)


def test_cancelled_card_never_shows_the_topic_button(make_lab_send) -> None:
    send = make_lab_send(status=LabSendStatus.CANCELLED, board_message_id=1)
    kb = card_keyboard(send, place="board", expanded=False, collected=False, jump_url=None)
    assert kb.inline_keyboard == []
```

Run → RED IF a caller still passes `has_topic=True` for a NO_SHOW send with a
stale `TOPIC_CREATED` event (live-probed: `card_keyboard(send_no_show,
place="board", expanded=False, collected=False, jump_url=None, has_topic=True)`
today returns a non-empty keyboard — confirms the branch is reachable and
therefore genuinely red once the `has_topic` PARAMETER is removed in Step 2,
since the caller can no longer force it True).

**Step 2 — GREEN, remove the branch + parameter:**

```python
    # NO_SHOW / CANCELLED (terminal): the topic is deleted for good — no
    # recreate button, ever (F2-40). A new send gets its own topic.
    return InlineKeyboardMarkup(inline_keyboard=[])
```

Delete the `has_topic: bool = False` parameter from `card_keyboard`'s
signature and the now-dead `_mavzu_btn(send, jump_url=jump_url)` call in that
branch (selfheal ruler §4 — dead code removed with its mechanism).

**Step 3 — propagate the signature change:** remove `has_topic` from
`BoardService.refresh_board_keyboard`/`toggle_list` and
`SendService._edit_board_card`/`mark_no_show`'s call sites — delete the
`await self._repo.has_event(send_id, LabEventType.TOPIC_CREATED)` computation
at all 3 sites (board_service.py:317-319, 365-367; send_service.py's
`mark_no_show` no longer computes `had_topic`) — grep
`grep -rn "has_topic" apps/lab/` after this step returns EMPTY.

Also remove `has_topic: bool = False` from `card_ops.post_card_photo`/
`edit_card_caption` (card_ops.py:60, 92) — it threads to `card_keyboard`
exclusively and has no other consumer (verify with
`grep -rn "has_topic" apps/lab/features/board/card_ops.py` before deleting).

**Step 4 — dev cleanup (not code):** delete the stray thread 442 by hand in
the dev lab group (Telegram client or `bot.delete_forum_topic` one-off script)
— note this in the commit message, e.g. `"dev cleanup: thread 442 deleted by
hand, no code represents it"`.

**DoD:** `pytest tests/apps/lab/features/board/ tests/apps/lab/services/ -q`
green; `grep -rn "has_topic" apps/lab/` empty; a NO_SHOW/CANCELLED board card's
keyboard is ALWAYS `[]` — no code path can show a Mavzu button on a closed
send again (F2-40's exact contract).

**Commit:** `"fix-3 T4: no topic button on a closed send (F2-40)"`.

---

### T5 — Retire eager topic-at-send; 3 lazy triggers (F2-32) [P] with T1-T4

**Files:**
- Modify: `apps/lab/services/send_service.py` (`ensure_send_surface`,
  `_maybe_eager_topic` DELETED, `mark_came`)
- Modify: `apps/lab/services/board_service.py` (module docstring — the
  "created EAGERLY at send time" claim is now false)
- Modify: `tests/apps/lab/services/test_send_service.py`,
  `tests/apps/lab/services/test_send_service_resume.py` (the two eager-topic
  tests at lines 108-155 change shape — see Step 3)

**Context:** `ensure_send_surface` (send_service.py:148-193) calls
`self._maybe_eager_topic(...)` at line 187 whenever `send.topic_thread_id is
None` — this is `create_send`'s ONLY caller of `ensure_send_surface`
(currently). Removing the call retires eager-create WITHOUT touching the
button-press fast-shell mechanics (`handlers.py::on_topic` → `board.open_topic`,
UNCHANGED — ledger item 3, "механика нажатия БЕЗ изменений"). Item 2's third
trigger, "Keldi", needs a NEW call in `mark_came`.

**Step 1 — RED, `create_send` no longer eager-creates a topic:**

```python
# tests/apps/lab/services/test_send_service.py (append)
async def test_create_send_never_creates_a_topic() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, status="announced", board_message_id=None)
    bot = AsyncMock(spec=Bot)
    bot.send_photo.return_value = MagicMock(message_id=42)
    topics = AsyncMock(spec=TopicService)
    svc = _service(repo, bot, topics)  # existing helper

    await svc.create_send(lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="p1")

    topics.ensure_personal_topic.assert_not_awaited()
```

Run → RED (`_maybe_eager_topic` today calls `ensure_personal_topic` whenever
`self._board is not None` — the existing fixture wires a `board`, so this is
genuinely red against current code).

**Step 2 — GREEN, delete `_maybe_eager_topic` + its call site:**
Remove the `if send.topic_thread_id is None: await self._maybe_eager_topic(...)`
block from `ensure_send_surface` (lines 186-193) and delete the
`_maybe_eager_topic` method (195-279) whole, plus its now-dead supporting
symbols `_ANCHOR_TASKS`/`_log_anchor_task`/`drain_pending_anchor_tasks`
(lines 62-78) — grep `grep -rn "drain_pending_anchor_tasks\|_ANCHOR_TASKS" apps/
tests/` FIRST to confirm no other caller (the E2E teardown drain list in
`tests/mock_server/client.py::_drain_all_renders`, per testing.md §21, MUST
drop its call to `drain_pending_anchor_tasks` in the SAME commit — enumerate
that file's drain list and remove the lab-anchor-tasks line).

**Step 3 — the two `test_send_service_resume.py` eager-topic tests
(`test_existing_topic_skips_eager_create`, lines 108-129, and
`test_missing_topic_attempts_eager_create_with_board_mid`, lines 132-155)
DELETE — the mechanism they guard no longer exists.** Note the deletion
explicitly in this task's commit (selfheal ruler §4 — dead code removed WITH
its test).

**Step 4 — RED, `mark_came` creates the topic when none exists (trigger #1,
"Keldi"):**

```python
# tests/apps/lab/services/test_send_service.py (append)
async def test_mark_came_creates_the_topic_when_none_exists() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(send_id=5, status="arrived", topic_thread_id=None)
    board = AsyncMock(spec=BoardService)
    svc = _service(repo, AsyncMock(spec=Bot), AsyncMock(spec=TopicService), board=board)

    await svc.mark_came(5, operator_id=9)

    board.open_topic.assert_awaited_once_with(5, operator_id=9)


async def test_mark_came_skips_open_topic_when_one_already_exists() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(send_id=5, status="arrived", topic_thread_id=77)
    board = AsyncMock(spec=BoardService)
    svc = _service(repo, AsyncMock(spec=Bot), AsyncMock(spec=TopicService), board=board)

    await svc.mark_came(5, operator_id=9)

    board.open_topic.assert_not_awaited()
```

(Executor note: `SendService` currently has NO `board` reference beyond the
optional `_board: BoardService | None` used solely by the now-deleted
`_maybe_eager_topic`. `mark_came`'s new call needs `BoardService.open_topic`
— since `_board` is already an existing constructor param [optional], reuse
it; `mark_came` guards `if self._board is not None` the same way the old
eager path did, so a test that constructs `SendService` WITHOUT a board still
passes [degrades to no-op, matching the "eager-create never fails the send"
spirit].)

Run → RED (`mark_came` today has no `open_topic` call at all).

**Step 3 — GREEN**, in `mark_came` (send_service.py:281-326), right after
`await self._repo.mark_came(...)` and the `send = await self._repo.get(...)`
re-fetch, before the existing `if send.topic_thread_id is not None:` rename
branch:
```python
        if send.topic_thread_id is None and self._board is not None:
            await self._board.open_topic(send_id, operator_id=operator_id)
            send = await self._repo.get(send_id)  # re-fetch: open_topic set the thread
            assert send is not None
```
(the existing rename branch below now naturally fires too, since `send` was
just re-fetched with the new `topic_thread_id` — no separate title-rename
logic needed, `open_topic`'s own `post_topic_anchor` already sets the topic
NAME via `topic_title(...)` at creation, matching the rename branch's intent).

**Step 4 — module docstring fix:** `board_service.py`'s top docstring ("The
personal topic is created EAGERLY at send time (item 6 —
`SendService._maybe_eager_topic`)...") is now FALSE — rewrite to describe the
3-trigger lazy model (Keldi / first delivered question / blue button).

**DoD:** `pytest tests/apps/lab/services/test_send_service.py
tests/apps/lab/services/test_send_service_resume.py -q` green; `grep -rn
"_maybe_eager_topic\|_ANCHOR_TASKS" apps/lab/ tests/` empty;
`grep -rn "drain_pending_anchor_tasks" tests/mock_server/` empty (or the drain
list line removed — verify by reading the file, not just grepping for the
lab-specific call).

**Commit:** `"fix-3 T5: retire eager topic-at-send, 3 lazy triggers (F2-32)"`.

---

### T6 — Delete the old board card on reschedule (F2-35)

**Files:**
- Modify: `apps/lab/services/send_service.py` (`__init__`, `cancel_send`)
- Modify: `apps/lab/providers/lab.py` (`send_service` provider — add `bot: Bot`)
- Modify: `tests/apps/lab/services/test_cancel_send.py`,
  `tests/apps/lab/services/test_send_service_resume.py` (`_service()` helper
  gains a `bot` passthrough — it ALREADY receives `bot: Bot` as a param, so
  only the `SendService(...)` construction line needs `bot=bot` added)
- Modify: `tests/apps/lab/services/test_send_service.py` (same helper touch,
  if it has its own local `SendService(...)` construction — verify via
  `grep -n "SendService(" tests/apps/lab/services/test_send_service.py`)

**Context (Clarify 1, 5):** `cancel_send`'s `reason == "rescheduled"` branch
(send_service.py:381-403) currently calls `edit_card_caption_raw(...)` to
tombstone the card in place. Change ONLY this branch to DELETE instead.
`reason == "closed_by_manager"` keeps the tombstone (unchanged).

**Step 1 — RED:**

```python
# tests/apps/lab/services/test_cancel_send.py (append)
async def test_reschedule_deletes_the_old_board_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(
        send_id=5, status="announced", board_message_id=42, reason=None
    )
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))  # existing helper, + bot passthrough

    await svc.cancel_send(5, reason="rescheduled")

    bot.delete_messages.assert_awaited_once_with(GROUP_ID, [42])


async def test_closed_by_manager_still_tombstones_the_card(
    make_lab_send: Callable[..., LabSend],
) -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.get.return_value = make_lab_send(send_id=5, status="announced", board_message_id=42)
    bot = AsyncMock(spec=Bot)
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    await svc.cancel_send(5, reason="closed_by_manager")

    bot.delete_messages.assert_not_awaited()
```

Run → RED (`cancel_send` today has no `bot` dependency at all — `TypeError` on
the `_service()` helper once it's updated to pass `bot=bot`, OR an
`AttributeError`/behavioural mismatch if the helper isn't updated yet — either
way genuinely red against current code; update the `_service()` helper in the
SAME step since it's test infrastructure, not production code).

**Step 2 — GREEN:**
`SendService.__init__` gains `bot: Bot` (import `from aiogram import Bot` at
the top), stored as `self._bot` (add `"_bot"` to `__slots__`, alphabetically
between `"_board"` and `"_registry"` matching the existing sorted order).

`cancel_send`'s rescheduled branch (send_service.py:381-403) becomes:
```python
        if send.board_message_id is not None:
            if reason == "rescheduled":
                # F2-35: a reschedule/program-change posts a REPLACEMENT card
                # right after — delete the old one instead of tombstoning it
                # (history lives in the topic + DB, never the board).
                await delete_messages_chunked(
                    self._bot, cfg.group_id, [send.board_message_id]
                )
                logger.info(
                    "lab_board_card_deleted_on_reschedule",
                    send_id=send_id,
                    message_id=send.board_message_id,
                )
            else:
                force_uz()
                word = BoardTemplates.cancelled_by_manager()
                body = BoardTemplates.card_line(
                    program_emoji(send.program), word, format_day_month(send.created_at.date())
                )
                await edit_card_caption_raw(
                    self._sender, cfg.group_id, send.board_message_id, body, None
                )
```
Add `from libs.telegram.delete_messages import delete_messages_chunked` to the
imports.

**Step 3 — DI wiring:** `apps/lab/providers/lab.py::send_service` gains a
`bot: Bot` parameter (import `from aiogram import Bot`), passed as
`bot=bot` into `SendService(...)`. Grep `grep -rln "Bot" apps/lab/providers/`
confirms `Bot` is already an APP-scope Dishka key elsewhere (e.g.
`group_sender.py`'s provider) — no new provider method needed, just an
additional constructor arg on the EXISTING `send_service` `@provide`.

**BLAST-GREP:** `SendService(` construction sites (4 total, enumerated this
session): `apps/lab/providers/lab.py` (Step 3), `tests/apps/lab/services/
test_cancel_send.py`, `tests/apps/lab/services/test_send_service.py`,
`tests/apps/lab/services/test_send_service_resume.py` — all 3 test files'
`_service()`/equivalent helper gets a `bot=bot` passthrough in the SAME
commit (their existing signatures already accept `bot: Bot` as a param for
`GroupSender(bot, ...)` — just thread the same `bot` into the new kwarg).

**DoD:** `pytest tests/apps/lab/services/ -q` green; `mypy --strict
apps/lab/services/send_service.py apps/lab/providers/lab.py` clean (new `Bot`
param typed).

**Commit:** `"fix-3 T6: delete the old board card on reschedule (F2-35)"`.

---

### T7 — Title Case at passport save (F2-30) [P] with everything

**Files:**
- Modify: `apps/potential/services/passport_service.py` (`apply`)
- Modify: `tests/apps/potential/services/test_passport_service.py` (verify
  filename via `ls tests/apps/potential/services/ | grep passport`)

**Context:** `PassportApplyService.apply()` (passport_service.py:33-123) joins
`surname`/`given_name`/`patronymic` VERBATIM (line 58) — these arrive ALL CAPS
from MRZ/vision extraction. The fix normalizes ONLY the stored/displayed name
(contacts.name + the passports row's own surname/given_name/patronymic
columns); the `mrz` string itself is untouched (verified separately by
`verify_mrz`, unrelated to this fix).

**Step 1 — RED:**

```python
# tests/apps/potential/services/test_passport_service.py (append)
async def test_apply_title_cases_the_stored_name(passport_service, passport_repo) -> None:
    passport_id, _ = await passport_service.apply(
        contact_id=1,
        surname="SARTBAYEVA",
        given_name="ULJAN",
        patronymic="ARAPBOYEVNA",
        dob=date(1992, 10, 27),
        passport_no="AC1931575",
        doc_type="passport",
        mrz=None,
        telegram_file_id="f1",
        file_row_id=None,
        created_by=9,
    )
    row = await passport_repo.get(passport_id)
    assert row.surname == "Sartbayeva"
    assert row.given_name == "Uljan"
    assert row.patronymic == "Arapboyevna"


async def test_apply_title_cases_hyphenated_surnames(passport_service, passport_repo) -> None:
    passport_id, _ = await passport_service.apply(
        contact_id=1,
        surname="SARTBAYEVA-TESTOVA",
        given_name="ULJAN",
        patronymic=None,
        dob=date(1992, 10, 27),
        passport_no="AC1931576",
        doc_type="passport",
        mrz=None,
        telegram_file_id="f2",
        file_row_id=None,
        created_by=9,
    )
    row = await passport_repo.get(passport_id)
    assert row.surname == "Sartbayeva-Testova"
```

(Executor note: use the REAL `passport_service`/`passport_repo` fixtures from
this test file's existing conftest — a live DB-backed repo test per
`testing.md` §11, matching the file's OTHER tests' style; do not mock the
repo here since the assertion reads the STORED row back.)

Run → RED (current code stores the ALL-CAPS args verbatim).

**Step 2 — GREEN**, in `apply()` (passport_service.py), right after the
`dob is None` guard (line 51-57), before the `name = " ".join(...)` line:
```python
        surname = surname.title()
        given_name = given_name.title()
        patronymic = patronymic.title() if patronymic else patronymic
```
The existing `name = " ".join(p for p in (surname, given_name, patronymic)
if p)` (line 58) and the `self._repo.insert(surname=surname, given_name=
given_name, patronymic=patronymic, ...)` call (lines 79-91) now both receive
the normalized values automatically — no further edits needed in this
function.

**DoD:** `pytest tests/apps/potential/services/test_passport_service.py -q`
green; MRZ verification (`verify_mrz(mrz)`, still called on the ORIGINAL `mrz`
string param, untouched) is unaffected — add one assertion to an existing MRZ
test confirming `mrz_ok` is unchanged by this task (regression guard).

**Commit:** `"fix-3 T7: Title Case at passport save (F2-30)"`.

---

### T8 — Bold verdict word in every status line (F2-50)

**Files:**
- Modify: `apps/lab/features/board/templates.py` (`_STATUS_LINES`, 12 members)
- Modify: `apps/lab/features/board/intake_render.py` (`file_reply` — escape
  free fields)
- Modify: `apps/lab/services/lab_intake_service.py` (`_post_outcome_reply`
  parse_mode flip)
- Modify: `tests/apps/lab/features/board/test_templates.py`,
  `tests/apps/lab/features/board/test_intake_render.py`

**Context:** All 12 `_STATUS_LINES` entries (templates.py:171-206) are plain
`_t(ru=..., uz=...)` strings today, sent with `parse_mode=None`
(`lab_intake_service.py:1255`). `file_reply()` (intake_render.py:30-46)
appends `duplicate_of_name` (free OCR/DB text) and a second line
`seen_description` (free operator/model text) — BOTH need HTML-escaping once
the send flips to `parse_mode="HTML"` (Clarify 10).

**Step 1 — RED, all 12 members carry `<b>`:**

```python
# tests/apps/lab/features/board/test_templates.py (append)
import pytest

from apps.lab.features.board.templates import _STATUS_LINES
from apps.lab.models.enums import FileVerdict
from libs.core.i18n import _lang_var


@pytest.mark.parametrize("verdict", list(FileVerdict))
def test_every_status_line_is_bold_in_both_languages(verdict: FileVerdict) -> None:
    for lang in ("ru", "uz"):
        _lang_var.set(lang)
        line = _STATUS_LINES[verdict]()
        assert line.startswith("<b>")
        assert "</b>" in line
```

Run → RED (current lines have zero `<b>` tags).

**Step 2 — GREEN, wrap each member.** 11 of 12 wrap the WHOLE string; the
12th (`MISSING_FOLLICLE_COUNT`, Clarify 11) wraps only the summary clause:

```python
_STATUS_LINES: dict[FileVerdict, Callable[[], str]] = {
    FileVerdict.ACCEPTED: lambda: _t(ru="<b>🟢 Принято</b>", uz="<b>🟢 Qabul qilindi</b>"),
    FileVerdict.ACCEPTED_STALE: lambda: _t(
        ru="<b>🟢 Принято, старше недели</b>",
        uz="<b>🟢 Qabul qilindi, bir haftadan eski</b>",
    ),
    FileVerdict.REJECTED_FOREIGN: lambda: _t(ru="<b>⛔ Другое имя</b>", uz="<b>⛔ Boshqa ism</b>"),
    FileVerdict.REJECTED_OLD: lambda: _t(
        ru="<b>⛔ Старше 2 недель</b>", uz="<b>⛔ 2 haftadan eski</b>"
    ),
    FileVerdict.NOT_IN_PANEL: lambda: _t(
        ru="<b>⛔ Нет в списке</b>", uz="<b>⛔ Ro'yxatda yo'q</b>"
    ),
    FileVerdict.DUPLICATE: lambda: _t(ru="<b>🔁 Дубликат</b>", uz="<b>🔁 Dublikat</b>"),
    FileVerdict.NOT_A_FORM: lambda: _t(
        ru="<b>⚠️ Не результат анализа</b>", uz="<b>⚠️ Tahlil natijasi emas</b>"
    ),
    FileVerdict.UNREADABLE: lambda: _t(
        ru="<b>⚠️ Не удалось прочитать</b>", uz="<b>⚠️ O'qib bo'lmadi</b>"
    ),
    FileVerdict.QUEUED: lambda: _t(
        ru="<b>⏳ Ожидает обработки</b>", uz="<b>⏳ Tanishishni kutmoqda</b>"
    ),
    FileVerdict.NOT_AN_ULTRASOUND: lambda: _t(
        ru="<b>⚠️ Это не видео УЗИ</b>", uz="<b>⚠️ Bu UZI videosi emas</b>"
    ),
    FileVerdict.REJECTED_DUPLICATE_FOREIGN: lambda: _t(
        ru="<b>⛔ Файл другой девушки</b>", uz="<b>⛔ Boshqa qizning fayli</b>"
    ),
    # F2-50 Clarify 11: only the SUMMARY clause bolds — the UZ "ask" clause
    # after the dash stays plain (RU has no ask clause, so its whole line bolds).
    FileVerdict.MISSING_FOLLICLE_COUNT: lambda: _t(
        ru="<b>⚠️ Нет подсчёта фолликулов</b>",
        uz="<b>⚠️ Follikulalar soni yo'q</b> — uzistdan qo'shishni so'rang",
    ),
}
```

**Step 3 — RED, `file_reply` escapes free fields + `duplicate_of_name`:**

```python
# tests/apps/lab/features/board/test_intake_render.py (append)
def test_file_reply_escapes_html_specials_in_seen_description() -> None:
    reply = file_reply(FileVerdict.ACCEPTED, "A & B <test>")
    assert "&amp;" in reply
    assert "<test>" not in reply  # escaped, not passed through raw


def test_file_reply_escapes_duplicate_of_name() -> None:
    reply = file_reply(FileVerdict.REJECTED_DUPLICATE_FOREIGN, "", "A & B")
    assert "&amp;" in reply
```

Run → RED (current `file_reply` does zero escaping).

**Step 4 — GREEN**, `file_reply` (intake_render.py:30-46):
```python
def file_reply(
    verdict: FileVerdict,
    seen_description: str,
    duplicate_of_name: str | None = None,
) -> str:
    status = BoardTemplates.status_line(verdict)
    if verdict is FileVerdict.REJECTED_DUPLICATE_FOREIGN and duplicate_of_name:
        status = f"{status}: {_html.escape(duplicate_of_name)}"
    if not seen_description:
        return status
    return f"{status}\n{_html.escape(seen_description)}"
```
Add `import html as _html` to the file's imports.

**Step 5 — GREEN, parse_mode flip:** `lab_intake_service.py:1255`,
`parse_mode=None` → `parse_mode="HTML"` in `_post_outcome_reply`.

**DoD:** `pytest tests/apps/lab/features/board/ -q` green; live-probe (this
session, already run): `templates.py`'s 4 non-status literal strings
(`download_retrying`, `dead_letter_line`, `could_not_process`, `queued_line`)
contain no `<`/`&`/`>` characters (verified by reading the file in full) — no
change needed there, confirmed safe under the new `parse_mode="HTML"`.

**Commit:** `"fix-3 T8: bold verdict word in every status line (F2-50)"`.

---

### T9 — CONCLUSION-category files take the analysis arm (F2-51)

**Files:**
- Modify: `apps/lab/services/lab_intake_service.py` (`_ANALYSIS_ARM`)
- Modify: `tests/apps/lab/services/test_lab_intake_service.py`
  (`test_analysis_and_unclassified_files_take_the_operator_arm`, line 1489-1523)

**Context (Clarify 8):** `_ANALYSIS_ARM` (lab_intake_service.py:92-98) is
`{ANALYSIS_FORM, ULTRASOUND_VIDEO, UNCLASSIFIED}` — `FileCategory.CONCLUSION`
is the reproduced live bug (5 УЗИ protocols glance-classified `conclusion`,
forked to the observer, never slotted). A УЗИ protocol IS a form for a slot
(ledger rule 4, "как кровь и моча").

**Step 1 — RED**, extend the EXISTING parametrized test
(lab_intake_service.py test file, line 1489-1491):
```python
@pytest.mark.parametrize(
    "category",
    [FileCategory.ANALYSIS_FORM, FileCategory.UNCLASSIFIED, FileCategory.CONCLUSION],
)
async def test_analysis_and_unclassified_files_take_the_operator_arm(
```
Run `uv run pytest tests/apps/lab/services/test_lab_intake_service.py -k
test_analysis_and_unclassified_files_take_the_operator_arm -q` → the NEW
`CONCLUSION` case FAILS (falls through to `_fork_non_analysis` today — the
existing two cases still pass unchanged).

**Step 2 — GREEN**, `lab_intake_service.py:92-98`:
```python
_ANALYSIS_ARM = frozenset(
    {
        FileCategory.ANALYSIS_FORM,
        FileCategory.ULTRASOUND_VIDEO,
        FileCategory.UNCLASSIFIED,
        # F2-51: a УЗИ protocol classified «conclusion» by the glance is a
        # FORM for a slot — same as blood/urine — never the observer's job.
        FileCategory.CONCLUSION,
    }
)
```

**DoD:** `pytest tests/apps/lab/services/test_lab_intake_service.py -q` green
(the parametrized test now covers 3 categories, all passing); the OTHER
existing test, `test_non_analysis_file_forks_to_the_observer` (uses
`FileCategory.RECEIPT`, line 1439), is UNCHANGED and still green — confirms
the fork path itself is untouched for genuinely non-analysis categories.

**Commit:** `"fix-3 T9: CONCLUSION-category files take the analysis arm (F2-51)"`.

---

### T10 — Mandatory УЗИ-video panel slot (F2-56)

**Files:**
- Modify: `apps/lab/features/board/panels.py` (new `_UZI_VIDEO_ITEM` +
  `UZI_VIDEO_SLOT_ID`, added to `_SURROGATE` + `_DONOR`)
- Modify: `apps/lab/services/lab_intake_service.py` (`_build_prompt`'s "video"
  branch — name the slot explicitly)
- Modify: `tests/apps/lab/features/board/test_panels.py` (2 existing tests
  update their counts, lines 16-31), `tests/apps/lab/features/board/
  test_panel_special_slots_drift.py` (1 new test)

**Step 1 — RED**, `test_panels.py` (existing tests, updated in place —
this IS the RED fixture, live-probed this session: SURROGATE has exactly 5
ultrasound slots and DONOR exactly 2, TODAY):
```python
def test_surrogate_has_six_distinct_ultrasound_slots() -> None:
    items = panel_items(LabProgram.SURROGATE)
    us = [i for i in items if i.kind == "ultrasound"]
    assert len(us) == 6
    assert {i.id for i in us} == {
        "us_pelvis", "us_abdomen", "us_kidneys_bladder",
        "us_thyroid", "us_breast", "uzi_video",
    }


def test_donor_has_three_ultrasound_slots() -> None:
    us = [i for i in panel_items(LabProgram.DONOR) if i.kind == "ultrasound"]
    assert {i.id for i in us} == {"us_pelvis_afc", "us_breast", "uzi_video"}
```
(renames + count bumps on the two EXISTING tests, `test_surrogate_has_
five_distinct_ultrasound_slots` and `test_donor_has_two_ultrasound_slots` —
selfheal ruler §4, the stale name goes with the stale count).

Add to `test_panel_special_slots_drift.py`:
```python
def test_uzi_video_slot_on_every_program() -> None:
    assert _carriers(UZI_VIDEO_SLOT_ID) == set(LabProgram)
```
(import `UZI_VIDEO_SLOT_ID` alongside the existing `AFC_SLOT_ID`/etc.).

Run → RED (`ImportError: UZI_VIDEO_SLOT_ID`, then count mismatches once the
import is stubbed — both ImportError-exempt AND live-probed-red per
dev-plan §6).

**Step 2 — GREEN**, `panels.py`:
```python
UZI_VIDEO_SLOT_ID = "uzi_video"  # F2-56: ONE mandatory УЗИ video per send
```
(added next to `AFC_SLOT_ID`/`ANKETA_SLOT_ID`/`BLOOD_SLOT_ID`, lines 25-27).

```python
_UZI_VIDEO_ITEM = _us(UZI_VIDEO_SLOT_ID, "UZI videosi", "Видео УЗИ")
```
(added next to `_AFC_PELVIS_ITEM`'s definition, lines 61-66).

Add `_UZI_VIDEO_ITEM` to the `_SURROGATE` tuple (after `_us("us_breast", ...)`,
before `_ANKETA_ITEM` — line 109-110) and to the `_DONOR` tuple (after
`_us("us_breast", ...)`, before `_ANKETA_ITEM` — line 123-124).
`_SURROGATE_DONOR` inherits it automatically via its `_SURROGATE`-derivation
comprehension (no edit needed there — verified this session by reading its
definition, lines 132-136: it iterates `_SURROGATE` and only swaps
`us_pelvis`, every other item incl. the new one passes through unchanged).

**Step 3 — RED/GREEN, `_build_prompt`'s video branch names the slot
explicitly** (removes the ambiguity that let the model target a zone slot
instead — Clarify 8's root-cause note; this is a prompt-text precision fix,
not a new gate):

```python
# tests/apps/lab/services/test_lab_intake_service.py — extend the existing
# _build_prompt test (grep `def test.*_build_prompt` for its exact name/home)
# to assert the video branch names UZI_VIDEO_SLOT_ID:
def test_build_prompt_video_branch_names_the_video_slot() -> None:
    prompt = _build_prompt(send, snapshot, "video", "f1")
    assert "uzi_video" in prompt
```

`lab_intake_service.py:1519-1528`:
```python
    elif file_kind == "video":
        lines += [
            "INPUT:",
            f"An ultrasound video (file_id={file_id}) arrived. Read it with "
            "read_file: is this an ultrasound? Then call record_analysis with "
            f"send_id={send.id}, file_id={file_id} (echo this exact id so the "
            f"reply attaches to the video), is_ultrasound=<your judgment>, and "
            f"slots=[{{'panel_item': '{UZI_VIDEO_SLOT_ID}', ...}}] — the video "
            "ALWAYS fills this ONE slot, never a per-zone one (the paper "
            "forms cover the zones separately). If it is NOT an ultrasound, "
            "set is_ultrasound=false.",
        ]
```
Import `UZI_VIDEO_SLOT_ID` from `apps.lab.features.board.panels` in
`lab_intake_service.py`'s existing `from apps.lab.features.board.panels import
...` line (alongside whatever it already imports — verify with `grep -n
"from apps.lab.features.board.panels" apps/lab/services/lab_intake_service.py`).

**DoD:** `pytest tests/apps/lab/features/board/test_panels.py
tests/apps/lab/features/board/test_panel_special_slots_drift.py
tests/apps/lab/services/test_lab_intake_service.py -q` green;
`is_complete()` (slotting.py:81-83, UNCHANGED code) now mechanically requires
`uzi_video` filled before `mark_collected` can fire — verified by
`test_donor_has_three_ultrasound_slots` proving the slot exists on every
program's `panel_items()`.

**Commit:** `"fix-3 T10: mandatory УЗИ-video panel slot (F2-56)"`.

---

### T11 — Background send + watchman + F2-28 tail (F2-29)

**Files:**
- Modify: `apps/lab/services/send_service.py` (`create_send` backgrounds
  `ensure_send_surface`)
- Create: `apps/lab/services/lab_send_watchman.py`
  (`LabSendWatchmanService`, `fire_lab_surface`, `drain_pending_surface_tasks`)
- Modify: `apps/lab/repositories/lab_repo.py` (`pending_surface_sends`)
- Modify: `apps/lab/providers/lab.py` (new `@provide` for
  `LabSendWatchmanService`)
- Modify: `scheduled_jobs.py` (`_run_lab_send_watchman_sweep_once` +
  `all_jobs()` entry)
- Modify: `tests/apps/lab/services/test_send_service_resume.py`
  (`test_half_send_is_resumable`, lines 50-72 — rewritten per Clarify 13)
- Create: `tests/apps/lab/services/test_lab_send_watchman.py`

**Context:** `ensure_send_surface`'s docstring already names this task as its
"coming caller" (send_service.py:158). `create_send` (112-146) currently
`await`s `self.ensure_send_surface(...)` inline — F2-29 makes this a
supervised background task, mirroring `apps/potential/services/
doctor_dispatch.py`'s `fire_dispatch`/`run_sweep_once`/`_page_row` F2-01
pattern (Clarify 2-4 pin the exact deviations: inline attempt swallows
EXPECTED Telegram transients at WARNING, no page; only the sweep pages, after
10 minutes stuck).

**Step 1 — RED, `create_send` no longer blocks on the surface post:**

```python
# tests/apps/lab/services/test_send_service.py (append)
async def test_create_send_returns_before_the_surface_post_lands() -> None:
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(send_id=5, status="announced", board_message_id=None)
    bot = AsyncMock(spec=Bot)
    hangs = asyncio.Event()

    async def _never_returns(*a, **k):
        await hangs.wait()
        return MagicMock(message_id=1)

    bot.send_photo.side_effect = _never_returns
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    send_id = await asyncio.wait_for(
        svc.create_send(lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="p1"),
        timeout=1.0,
    )

    assert send_id == 5  # returned WITHOUT waiting for the hung send_photo
    hangs.set()  # release the background task so the test can drain it cleanly
    await drain_pending_surface_tasks()
```

Run → RED (current `create_send` awaits `ensure_send_surface` inline —
`asyncio.wait_for(..., timeout=1.0)` times out against the hung `send_photo`).

**Step 2 — GREEN**, `create_send` (send_service.py:112-146), replace the
`await self.ensure_send_surface(send_id, resumed=False, snapshot=snapshot)`
line with:
```python
            fire_lab_surface(self, send_id=send_id)
            logger.info("lab_send_surface_backgrounded", send_id=send_id)
```
(import `fire_lab_surface` from the new `lab_send_watchman.py` module — a
TOP-of-function import would create a circular import since the watchman
module imports `SendService` for its type hints; use `TYPE_CHECKING` +
a local import inside `create_send`, OR — cleaner — define `fire_lab_surface`
to accept a `Callable[[int], Awaitable[None]]` (the bound
`self.ensure_send_surface` method) instead of a `SendService` instance, which
avoids the circular import entirely and matches `doctor_dispatch.py`'s
`fire_dispatch(service, ...)` shape less literally but keeps this module's
dependency graph acyclic — the executor decides at Execute time per
`error-handling.md`'s narrow-scope discipline; either shape passes this
task's tests, but the `Callable` form is RECOMMENDED to avoid the import
cycle).

**Step 3 — `lab_send_watchman.py` (new file):**

```python
"""LabSendWatchmanService — the F2-29 background surface poster + F2-01
one-page-per-stuck-row escalation for lab sends.

`create_send` no longer blocks the confirming manager on the board-card POST
(a network blip during `send_photo` has no session-level retry —
`libs.telegram.transient_retry` deliberately excludes SEND methods). This
module fires the FIRST attempt supervised-background (swallows EXPECTED
Telegram transients at WARNING — never a page on attempt one) and the
periodic sweep (`run_sweep_once`, scheduled_jobs.py) is the SOLE escalation:
a send whose board card is still missing 10 minutes after creation pages the
error topic ONCE (mirrors `apps/potential/services/doctor_dispatch.py`'s
`_page_row` re-arm contract exactly).
"""

from __future__ import annotations

import asyncio
from collections.abc import Awaitable, Callable
from datetime import timedelta

import structlog
from aiogram.exceptions import (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNetworkError,
    TelegramNotFound,
    TelegramRetryAfter,
    TelegramServerError,
)

from apps.lab.repositories.lab_repo import LabRepository
from libs.core.timezone import now_tashkent

logger = structlog.get_logger(__name__)

_IN_FLIGHT_WINDOW = timedelta(minutes=2)
_STALE_AFTER = timedelta(minutes=10)  # owner-decided verbatim (ledger F2-29)

_TRANSIENT = (
    TelegramBadRequest,
    TelegramForbiddenError,
    TelegramNotFound,
    TelegramNetworkError,
    TelegramServerError,
    TelegramRetryAfter,
)

_SURFACE_TASKS: set[asyncio.Task[None]] = set()


def _log_surface_task(task: asyncio.Task[None]) -> None:
    if task.cancelled():
        return
    exc = task.exception()
    if exc is not None:
        # Only an UNEXPECTED exception (a bug) reaches here — _attempt_surface
        # already swallowed every routine Telegram transient (Clarify 2).
        logger.error("lab_send_surface_task_failed", error=str(exc), exc_info=exc)


async def _attempt_surface(
    ensure_surface: Callable[[int], Awaitable[None]], send_id: int
) -> None:
    try:
        await ensure_surface(send_id)
    except _TRANSIENT as exc:
        logger.warning(
            "lab_send_surface_inline_attempt_failed", send_id=send_id, error=str(exc)
        )


def fire_lab_surface(
    ensure_surface: Callable[[int], Awaitable[None]], *, send_id: int
) -> None:
    """Supervised fire-and-forget — the manager's confirm never waits on the
    board-card POST (F2-29)."""
    task = asyncio.create_task(
        _attempt_surface(ensure_surface, send_id), name=f"lab-surface-{send_id}"
    )
    _SURFACE_TASKS.add(task)
    task.add_done_callback(_SURFACE_TASKS.discard)
    task.add_done_callback(_log_surface_task)


async def drain_pending_surface_tasks() -> None:
    """E2E teardown (testing.md §21)."""
    if _SURFACE_TASKS:
        await asyncio.gather(*_SURFACE_TASKS, return_exceptions=True)


class LabSendWatchmanService:
    """Re-attempts every send whose board card never landed; pages the error
    topic once per row past the 10-minute stale window (F2-01)."""

    __slots__ = ("_pages", "_repo", "_send_service")

    def __init__(self, repo: LabRepository, send_service: object) -> None:
        self._repo = repo
        self._send_service = send_service  # SendService — untyped here to
        # avoid the circular import; Execute may re-type this via TYPE_CHECKING.
        self._pages: dict[int, str] = {}

    def _page_row(self, send_id: int, event: str, *, reason: str, **fields: object) -> None:
        if self._pages.get(send_id) == reason:
            logger.info(event, reason=reason, **fields)
            return
        self._pages[send_id] = reason
        logger.error(event, reason=reason, **fields)

    async def run_sweep_once(self) -> int:
        now = now_tashkent()
        rows = await self._repo.pending_surface_sends(now - _IN_FLIGHT_WINDOW)
        posted = 0
        for row in rows:
            try:
                await self._send_service.ensure_send_surface(row.id)
                after = await self._repo.get(row.id)
                if after is not None and after.board_message_id is not None:
                    posted += 1
                    self._pages.pop(row.id, None)
                elif now - row.created_at > _STALE_AFTER:
                    self._page_row(
                        row.id,
                        "lab_send_surface_stuck",
                        reason="stuck",
                        send_id=row.id,
                        pending_for_s=int((now - row.created_at).total_seconds()),
                    )
            except Exception as exc:  # noqa: BLE001 — sweep-item isolation,
                # mirrors doctor_dispatch.py's per-row catch: one row's failure
                # must never abort the rest of the sweep.
                self._page_row(
                    row.id,
                    "lab_send_surface_sweep_item_failed",
                    reason=type(exc).__name__,
                    send_id=row.id,
                )
        pending_ids = {r.id for r in rows}
        self._pages = {k: v for k, v in self._pages.items() if k in pending_ids}
        logger.info(
            "lab_send_surface_sweep_completed", posted=posted, pending=len(rows)
        )
        return posted
```

**Step 4 — RED, `LabRepository.pending_surface_sends`:**

```python
# tests/apps/lab/repositories/test_lab_repo.py (append)
async def test_pending_surface_sends_returns_board_message_id_null_rows(
    lab_repo, make_lab_send_row
) -> None:
    stuck_id = await make_lab_send_row(board_message_id=None)
    await make_lab_send_row(board_message_id=99)  # posted — must NOT appear
    rows = await lab_repo.pending_surface_sends(now_tashkent() - timedelta(days=1))
    assert [r.id for r in rows] == [stuck_id]
```

```python
@dataclass(frozen=True, slots=True)
class PendingSurfaceRow:
    id: int
    lab_id: int
    created_at: datetime


async def pending_surface_sends(self, cutoff: datetime) -> list[PendingSurfaceRow]:
    """F2-29: sends whose board card never posted (Clarify 4 — post-F2-32 the
    topic is never part of the required surface, only the board card is)."""
    rows = await self._pool.fetch(
        "SELECT id, lab_id, created_at FROM call_bot.lab_sends "
        "WHERE board_message_id IS NULL AND created_at <= $1 ORDER BY id",
        cutoff,
    )
    return [PendingSurfaceRow(id=r["id"], lab_id=r["lab_id"], created_at=r["created_at"]) for r in rows]
```

**Step 5 — DI + scheduling:** `apps/lab/providers/lab.py` gains:
```python
    @provide(scope=Scope.REQUEST)
    def lab_send_watchman(
        self, repo: LabRepository, send_service: SendService
    ) -> LabSendWatchmanService:
        return LabSendWatchmanService(repo, send_service)
```
(import `LabSendWatchmanService` from the new module).

`scheduled_jobs.py` gains (mirroring `_run_doctor_dispatch_sweep_once`,
lines 199-208):
```python
async def _run_lab_send_watchman_once(app: FastAPI) -> None:
    """One pass of the F2-29 lab-send surface retry sweep: a send whose board
    card never posted is retried; a row stuck > 10 min escalates once."""
    from apps.lab.services.lab_send_watchman import LabSendWatchmanService

    container = app.state.dishka_container
    async with container() as request:
        service = await request.get(LabSendWatchmanService)
        await service.run_sweep_once()
```
and a new `ScheduledJob` entry in `all_jobs()` (Clarify 3):
```python
        ScheduledJob(
            id="lab-send-watchman",
            func=_run_lab_send_watchman_once,
            trigger=CronTrigger(minute="*/2", timezone=TASHKENT),
            args=(app,),
        ),
```

**Step 6 — rewrite `test_half_send_is_resumable` (Clarify 13):**

```python
async def test_half_send_is_resumable(make_lab_send: Callable[..., LabSend]) -> None:
    """F2-29: create_send no longer raises on a board-card crash — the
    background attempt swallows it (WARNING), and ensure_send_surface stays
    resumable (unchanged: this is the sweep's retry target)."""
    repo = AsyncMock(spec=LabRepository)
    repo.create_send.return_value = 5
    repo.get.return_value = make_lab_send(
        send_id=5, lab_id=LAB_ID, status="announced", board_message_id=None
    )
    bot = AsyncMock(spec=Bot)
    bot.send_photo.side_effect = TelegramBadRequest(
        method=SendMessage(chat_id=1, text="x"),
        message="can't use file of type Document as Photo",
    )
    svc = _service(repo, bot, AsyncMock(spec=TopicService))

    send_id = await svc.create_send(
        lab_id=LAB_ID, program=LabProgram.SURROGATE, passport_file_id="photo_1"
    )
    await drain_pending_surface_tasks()

    assert send_id == 5
    repo.set_board_message_id.assert_not_awaited()  # the half-send persists

    bot.send_photo.side_effect = None
    bot.send_photo.return_value = MagicMock(message_id=44)

    await svc.ensure_send_surface(5)

    repo.set_board_message_id.assert_awaited_once_with(5, 44)
```

**Step 7 — RED/GREEN, `LabSendWatchmanService.run_sweep_once` tests** (new
file, mirrors `doctor_dispatch.py`'s own test suite shape — grep `tests/apps/
potential/services/test_doctor_dispatch.py` for the exact fixture pattern to
copy):

```python
# tests/apps/lab/services/test_lab_send_watchman.py
async def test_sweep_retries_a_pending_row_and_marks_it_posted() -> None: ...
async def test_sweep_pages_once_after_ten_minutes_stuck() -> None: ...
async def test_sweep_does_not_repage_an_already_paged_row() -> None: ...
async def test_sweep_repages_after_the_row_recovers_then_sticks_again() -> None: ...
```
(4 tests — happy path, stale escalation, dedup, re-arm — mirroring
`doctor_dispatch.py`'s own `_page_row` contract 1:1; the executor writes their
bodies against the ACTUAL `LabRepository`/`SendService` mock shapes used
elsewhere in this test directory, per `python-testing-strategies`'s
mock-at-boundary rule).

**DoD:** `pytest tests/apps/lab/services/ tests/apps/lab/repositories/ -q`
green; `grep -rn "попробуйте позже\|попробуй.*позж" apps/lab/ apps/potential/`
(F2-28 tail verification) returns EMPTY — re-run this exact grep at Task 11's
end (it was already empty this Plan session; re-confirm post-change since
`create_send`'s error path changed) and record the empty result in the commit
message as the F2-28 tail's proof.

**Commit:** `"fix-3 T11: background send + watchman + F2-28 tail (F2-29)"`.

---

### T12 — Dry artifacts + registry check

**Files:**
- Modify: `.claude/skills/dry/cards-libs-telegram.md` (`board_card` entry)
- Modify: `.claude/skills/dry/cards-lab.md` (Contents line, if a new reuse
  surface is named — `board_service`'s card already covers `post_topic_anchor`/
  `deliver`; no new card needed, verify only)

**Step 1:** Append to `libs.telegram.board_card`'s "Extension points" bullet
(cards-libs-telegram.md:109-111): `bold_card_header(name, date_str)` /
`compose_card_body(header, status, blocks)` — the F2-60 shared card-layout
pair (lab wires it fix-3; doctor wires it fix-4, per design §4.4).

**Step 2:** `uv run python -m tooling.dry.symbols.build_symbols` (no NEW
`libs/` module was created this phase — `lab_send_watchman.py` lives in
`apps/lab/services/`, so this rebuild only picks up the 2 new `board_card.py`
symbols).

**Step 3 — rider R3 belt-map check (stated, not edited):** re-read
`tests/test_belt_coverage.py::BELT_ROWS` this session — F2-51/F2-56's
brain-facing amendments (Task 13) extend EXISTING duties ("full read before
verdict" is already a belt row from F2-52/fix-2; the video-slot gate is
CODE-enforced via `is_complete()`, not a new brain duty needing its own row).
No new row added — recorded here as the explicit rider-R3 verification the
design mandates.

**DoD:** `pytest tests/tooling/ tests/test_skill_size_drift.py
tests/test_rule_guards_drift.py -q` green (dry gates + belt-coverage
well-formedness).

**Commit:** `"fix-3 T12: dry artifact update (board_card layout helpers)"`.

---

### T13 — Case-bank contract texts (rider R1 — VERBATIM, copy-paste as-is)

**Files:**
- Modify: `docs/development/conveyor-5-brain-case-bank.md` (append at the end)

- [ ] **Step 1:** append VERBATIM:

```markdown
## fix-3 engine amendment — full read outranks the router, both directions (F2-51, engine sha <sha>)
Amends the existing F2-52 entry ("полное чтение перед любым вердиктом") —
same principle, the code-side half fix-3 shipped:
- A file the glance labels «заключение» is no longer routed away from you —
  a УЗИ protocol IS a form for a slot, exactly like a blood or urine result.
  Read it and slot it the same way you slot any analysis form.
- The reverse still applies: a file that arrives on your paid-read path but
  turns out to be manager-directed (not an analysis at all) — after you have
  actually READ it — is handled by `propose_relay`, not by inventing a
  verdict. Never speak about a file's content before you have opened it.

## fix-3 engine contract — the collection-gate voice line (F2-56, engine sha <sha>)
Engine facts for the polygon (lab-operator brain):
- Every send now carries ONE mandatory УЗИ-video slot (`uzi_video`) beside
  the per-zone paper-form slots. A video always fills THIS slot, never a
  zone slot — the paper forms keep covering the zones separately.
- «Собрано» is mechanically impossible until this slot is filled — there is
  no code override. When it is the only slot still open, say so the same
  human way you already mention any other missing item: ask the lab for the
  УЗИ video, plainly, without inventing new wording rules beyond your
  existing "coming missing" voice.
```

- [ ] **Step 2:** commit `"fix-3 T13: case-bank engine amendments (F2-51/F2-56)"`.

---

### T14 — Knowledge-sync (enumerated — no bare "sync the docs")

**Files / template per file (harden-skill templates — Read each template IN
FULL + run its self-review gate before editing):**
- `spec-template.md` → `docs/system/apps/lab/general-board.md` — read the WHOLE
  file first (302 lines, read in full this Plan session; rider R2
  contradiction-first editing applies):
  - "Card states + transitions" table (lines 65-70): the `no_show` row's
    keyboard column drops the `[📂 Mavzu] iff a topic_created event exists`
    clause (F2-40) → `(none)`; the card-line column syncs to the new F2-34
    date rule (visit vs close date) and the F2-60 layout (bold header, no
    date in the status line).
  - "Topic lifecycle + sweep" (lines 93-133): the "Eager create at send time"
    paragraph (95-103) is REWRITTEN to describe the 3 lazy triggers (F2-32) —
    the eager path no longer exists.
  - "Resumable send surface" section (lines 289-303): rewritten for the F2-29
    background split — `create_send` no longer calls `ensure_send_surface`
    inline; the watchman (`LabSendWatchmanService`) is its retry driver; the
    "fix-3 background sender (F2-29) becomes its second caller" forward-note
    is now PAST TENSE, describing the shipped mechanism.
  - New subsection (or an appended paragraph under "Card states"): the F2-56
    УЗИ-video slot + the F2-54 persisted expand state.
- `docs/system/apps/lab/logging-events.md` — add
  `lab_send_surface_backgrounded`, `lab_send_surface_inline_attempt_failed`,
  `lab_send_surface_sweep_completed`, `lab_send_surface_stuck`,
  `lab_board_card_deleted_on_reschedule`; retire nothing (no event this phase
  renames — `lab_send_surface_posted` stays, now fired from the background
  path instead of the inline one).
- `user-template.md`: N/A — no trainee/manager-DM-facing behaviour change
  (every fix-3 change is inside the lab group or the passport-save path).
- `brain-template.md`: N/A — brains untouched; Task 13 carries the two
  amendments as case-bank text, per the standing rule.

- [ ] Steps: edit each file per its template; run each template's self-review
  gate; `pytest tests/ -q -k "docs or spec or drift"` for any docs-structure
  locks; commit `"fix-3 T14: specs + logging registries synced"`.

---

### T15 — Final gate

- [ ] `ruff check . && uv run mypy .` (or the `/lint` flow) → clean.
- [ ] `pytest tests/` → ALL green (canonical command; ~30s).
- [ ] `pytest tests/tooling/ tests/test_skill_size_drift.py
  tests/test_rule_guards_drift.py -q` → green (dry gates, size caps, rule
  guards).
- [ ] Grep sweeps (each must return empty):
  `grep -rn "has_topic" apps/lab/`,
  `grep -rn "_maybe_eager_topic\|_ANCHOR_TASKS" apps/lab/ tests/`,
  `grep -rn "попробуйте позже" apps/lab/ apps/potential/` (F2-28 tail).
- [ ] Update the hand-off (`dev-hand-off`) → `NEXT: Post-work`; backlog row;
  commit.

---

## Spec-coverage map (requirement → task)

| Requirement | Task(s) |
|---|---|
| F2-32 no eager topic; 3 lazy triggers | T5 |
| F2-34(+доп) visit/close date on header | T2 |
| F2-35 delete old card on reschedule | T6 |
| F2-40 no topic button on closed send | T4 |
| F2-29 background send + watchman | T11 |
| F2-28 tail («попробуйте позже» dies) | T11 (verification step), T15 (final grep) |
| F2-30 Title Case at passport save | T7 |
| F2-50 bold verdict word, all 12 lines | T8 |
| F2-51 glance=router only, CONCLUSION→analysis arm | T9, T13 (case bank) |
| F2-54 persisted board-card expand state | T3 |
| F2-56 mandatory УЗИ-video slot | T10, T13 (case bank) |
| F2-60 shared bold-header/blank-line/3-block layout | T1, T2 (date), T3 (expand wiring) |
| Case-bank duties (design §4.3 end) | T13 |
| Knowledge-sync gate | T14 |
| Dry catalog / rider R3 belt-map | T12 |

## Suggested skill/rule improvements (propose-only)

- `docs/system/apps/lab/general-board.md`'s "Resumable send surface" section
  (lines 289-303) already forward-references fix-3 by name — a genuinely
  useful pattern (a spec anticipating its own next edit); no change needed to
  the AUTHORING convention, just noting it worked as intended once T14 lands.
- `tests/apps/lab/services/test_send_service_resume.py`'s docstring (lines
  1-7) will need its OWN forward-reference retired at T11 (it currently reads
  "the fix-3 F2-29 background sender is its next caller" — becomes simple past
  tense once shipped); flagged here so Post-work's spec-sync sweep does not
  miss a stale forward-reference inside a TEST docstring (not just `docs/`).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §4.3 ledger item maps to a task (spec-
  coverage map); terminology matches code read this session
  (`LabSend`/`LabSnapshot`/`FileVerdict`/`PanelItem`/`LabSendWatchmanService`
  all named per the actual source).
- [x] COMPLETENESS: PASS — 12 ledger items, all dispositioned; the Clarify log
  closes 13 ambiguities (including the F2-35 "program change" gap and the
  F2-29 error-policy deviation from its structural template); error paths
  named per task (watchman inline-attempt catch, sweep per-row isolation,
  card-delete `TelegramForbiddenError` propagation via the already-proven
  `delete_messages_chunked`).
- [x] GRANULARITY: PASS — 15 tasks, each independently testable + rejectable;
  no task exceeds ~1 file-family's worth of change; the one XL-adjacent item
  (F2-29, T11) is still a single coherent unit (no natural sub-split — the
  background-split and its watchman are one mechanism).
- [x] DEPENDENCY: PASS — graph column verified topologically: T1→T2/T3/T4;
  T5 independent of T1 (different files, confirmed by file-overlap check in
  this session's research); T6 after T5 (same file, send_service.py); T8→T9→T10
  (same file, lab_intake_service.py, sequential functions); T11 after T6 and
  T10 (send_service.py + panels.py both settled first). No migrations → no
  two-deploy split anywhere.
- [x] TESTABILITY: PASS — every task names its test file(s), the exact RED
  command, and the expected FAIL reason (ImportError for new symbols,
  behavioural mismatch for changed logic — both exempt/live-probed per
  dev-plan §6); verbatim test bodies included throughout (R1).
- [x] FRESH-EXECUTOR: PASS — every task cites exact file:line for both the
  CURRENT code being changed and the NEW code's insertion point, read live
  this session (not from memory): e.g. `card_keyboard`'s NO_SHOW branch at
  render.py:208-213, `_sync_card`'s hardcoded `expanded=False` at
  lab_intake_service.py:1455, `_ANALYSIS_ARM` at lines 92-98,
  `MISSING_FOLLICLE_COUNT` at templates.py:202-205.
- [x] SAFETY: PASS — no migrations, no data ops beyond ordinary transactional
  UPDATEs already proven safe (`jsonb_set`); T4's dev cleanup (stray thread
  442) is explicitly flagged as a MANUAL action, never scripted; T11's
  behavioural cliff (create_send no longer raises) has its own Clarify-13
  rationale + the exact test rewrite.
- [x] RELOCATIONS: PASS — no file is moved or renamed this phase (only new
  files: `lab_send_watchman.py`, `test_board_card_layout.py`,
  `test_lab_send_watchman.py`, `test_lab_repo_close_date.py` — all CREATE,
  never a move) — no repoint sweep needed.
- [x] OBSERVABILITY: PASS — every new/changed path's event named per task:
  `lab_send_surface_backgrounded`/`_inline_attempt_failed`/
  `_sweep_completed`/`_stuck` (T11), `lab_board_card_deleted_on_reschedule`
  (T6); registry sync at T14. INFO+ carries `send_id` throughout, matching
  the existing `lab_*` event shape.
- [x] ERROR-SURFACING: PASS — T11's watchman pages exactly once per stuck row
  (F2-01 pattern, re-arm on recovery); T6's card-delete lets
  `TelegramForbiddenError` propagate (matching `delete_messages_chunked`'s
  documented contract — a rights loss is NOT swallowed there); no new silent
  path anywhere (every new catch is named + justified in Clarify 2).
- [x] GROUND-TRUTH: PASS — External-API ledger filled; every "new" call shape
  cited against an EXISTING proven site in the repo (zero genuinely new
  Telegram/Postgres surface this phase); every internal fact carries its
  file:line, verified by reading the code THIS session (not recalled):
  `_maybe_eager_topic`'s only caller (send_service.py:187), `has_topic`'s 3
  compute sites, `_STATUS_LINES`'s 12 members, `_ANALYSIS_ARM`'s 3-then-4
  members, `panels.py`'s exact tuple insertion points. Zero deferrals.
- [x] CROSS-REFS: PASS — grepped the finished doc for every `T\d+` reference
  after final numbering (T1-T15); all targets exist; Clarify references
  (1, 2, 3, 4, 5, 8, 9, 10, 11, 12, 13) each point at the task that resolves
  them (verified by re-reading each Clarify entry against its citing task).
- [x] RED-FIXTURES: PASS — every claimed-red assertion was checked against
  LIVE code this session: `card_keyboard`'s NO_SHOW branch currently returns
  a non-empty keyboard when `has_topic=True` (read verbatim); `_sync_card`'s
  board half is hardcoded `expanded=False` (read verbatim);
  `test_analysis_and_unclassified_files_take_the_operator_arm`'s parametrize
  list currently excludes CONCLUSION (read verbatim, confirms T9's added
  case is genuinely red); `_STATUS_LINES`'s 12 entries carry zero `<b>` tags
  (read verbatim, full file). New-module tests (`lab_send_watchman.py`,
  `board_card.py`'s two new functions) are ImportError-exempt.
- [x] PATH-PIN: PASS — every cited path read/verified to exist this session
  (`ls`/Read on all 20+ touched files); new files marked "Create" in their
  task's Files list (`apps/lab/services/lab_send_watchman.py`,
  `tests/apps/lab/services/test_lab_send_watchman.py`,
  `tests/apps/lab/repositories/test_lab_repo_close_date.py`,
  `tests/libs/telegram/test_board_card_layout.py`); test-home uncertainties
  (T1's `test_intake_render.py`, T2's repo-test fixture names) are explicitly
  flagged with the exact verification command the executor runs FIRST.
- [x] BLAST-GREP: PASS — `SendService(` construction sites enumerated (4:
  1 production `apps/lab/providers/lab.py` + 3 test files, T6); `has_topic`
  grep enumerated (3 compute sites, T4); no `container.get(` added in
  business code (the new `LabSendWatchmanService` is a normal `@provide`
  REQUEST-scope resolution, matching the `send_service`/`board_service`
  pattern in the SAME provider file); no DI graph cycle (T11's `Callable`
  param shape sidesteps the `SendService`↔watchman import cycle explicitly,
  per Clarify-adjacent note in T11 Step 2); no hardcoded inventory this phase
  invalidates except `test_panels.py`'s 2 ultrasound-count assertions
  (enumerated + updated in T10) and no fresh-DB migration count changes
  (zero migrations this phase, stated in Global constraints).
- [x] REUSE-CATALOG: PASS — the §3 catalog line names the cards read
  (`cards-lab.md` both entries, `cards-libs-telegram.md` full read) and the
  nearest components (`card_ops`, `board_service.post_topic_anchor`,
  `doctor_dispatch.py`'s structural template, `delete_messages_chunked`);
  probe = the design's `reuse-probe-2026-07-24.txt`, which explicitly covers
  "board card visit date close date" and "background send watchman retry
  until success" — both concepts this phase introduces, no re-run needed.
