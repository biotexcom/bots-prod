# lab-two-rooms — PLAN, PART 2 (T16–T32)

> Date: 2026-08-06 · Stage: Plan · **Part 2 of 2** (split at the owner's ask, 2026-08-06:
> ~16 tasks per Execute session).
> **PART 1 IS THE BRIEFING — read `docs/development/plans/2026-08-06-lab-two-rooms-plan.md`
> FIRST and IN FULL.** It carries the context briefing (§0), the skill audit trail (§1), the
> External-API verification ledger (§2), the reuse ledger (§3), the norms & safeguards (§4), the
> 18-row clarify log (§5), the task graph with every dependency edge plus the run-command /
> rollback / E2E-marker / boundary-guard norms (§6), the spec-coverage map (§8), the RED-fixture
> evidence (§9) and the PATH-PIN list (§10). **None of it is repeated here** — this file is
> tasks only, and it is not followable on its own.
> **Order:** part 1's T0–T15 land first (T0 reconcile · S0 daemon/MCP/permissions · S1 the three
> migrations + the registry · S2 access, language, join+tags). This file starts at T16.
> Design: `docs/development/plans/2026-08-06-lab-two-rooms-design.md`.

## The cut, and what it costs

**Part 1 builds the rooms; part 2 makes them mirror.** After T15 the surface is HALF migrated —
the registry knows two rooms and people can join and be answered in each room's language, but
cards and topics still live in one room and nothing mirrors. That is acceptable only because
nothing is deployed: the in-between states live on `master`/LAB alone (design §6). Part 2 must
follow part 1 without a long gap, and its FIRST act is the same reconcile discipline T0 applied:
re-grep the seams part 1 moved (`LabConfig.rooms`, `force_lang`, the roster) before writing code.

## 7 (continued). Tasks — T16…T32

### T16 — Card + topic in EVERY active room (design §4.5)

**Files:** `apps/lab/services/send_service.py` (`ensure_send_surface`) ·
`apps/lab/services/board_service.py` (`open_topic`, `post_topic_anchor`) ·
`apps/lab/features/board/render.py` (`_mavzu_btn` — the blue branch dies) ·
`libs/telegram/board_card.py` (`topic_jump_button` keeps its signature; only the lab stops
passing `callback_data`) · tests.

**Rule:** `ensure_send_surface(send_id)` loops the lab's ACTIVE rooms and, per room:
posts the board card into that room's General → creates the girl's topic WITH the card
(queue §9a i) → posts + pins the topic card → writes/updates the `room_send_surfaces` row.
Every step is idempotent on the persisted row (the `IS NULL` gate contract). Both jump buttons
are ALWAYS the green URL variant; the blue create-on-press branch and `LabCardAction.TOPIC`
handler are DELETED.

**TDD**
1. `::test_a_send_gets_a_card_and_a_topic_in_both_rooms` — RED → PASS.
2. `::test_ensure_is_idempotent` — call it three times, assert exactly two cards and two topics.
3. `::test_a_failed_room_leaves_the_other_intact_and_is_retried` (C14) — one room's post raises
   a transient; the other room's row exists; the watchman re-attempt fills the gap.
4. `::test_the_jump_button_is_always_a_url_button` — no callback variant is ever built.
5. `::test_each_room_renders_its_own_language`.
Commit: `feat(lab-two-rooms): T16 a send's surfaces exist in every room of its lab`.

**DoD:** the five tests green; `grep -rn "LabCardAction.TOPIC" apps/ tests/ --include=*.py`
returns only the enum member's removal (delete the member too if nothing else reads it).

---

### T17 — The repaint-ALL-copies seam + the N-copies drift-lock

**Files:** `apps/lab/services/lab_intake_service.py` (`_sync_card` → `_sync_all_cards`) ·
`apps/lab/services/send_service.py` (`_edit_board_card`) · NEW
`tests/apps/lab/test_card_repaint_all_copies_drift.py`.

**Rule:** ONE seam enumerates `room_send_surfaces` for the send and repaints EVERY copy
(topic + board, per room = up to 4 today), each in its room's language, each through
`card_ops`. A card-editing call site OUTSIDE the seam is a drift-lock violation; deliberate
single-copy sites keep a SHRINK-ONLY allowlist.

**Drift-lock shape (source-grep, per `testing.md` §27):** walk `apps/lab/**.py`, find every call
to `edit_card_caption` / `edit_card_caption_raw` / `post_card_photo`, and assert each module is
either the seam, `card_ops` itself, or in `_SINGLE_COPY_ALLOWLIST` (frozen, shrink-only).

**TDD**
1. `::test_every_copy_is_repainted` — 2 rooms × 2 copies; assert 4 edits with the right
   `chat_id`/`message_id` pairs.
2. `::test_a_lost_copy_is_recreated_and_the_others_still_repaint` (the F2-62 rule, per copy).
3. `::test_the_drift_lock_reds_on_a_new_out_of_seam_edit` — add a temporary module in `tmp_path`?
   No: assert the allowlist is exactly the expected frozenset, so ADDING a site without
   updating the allowlist fails.
4. `::test_each_copy_uses_its_room_language`.
Commit: `feat(lab-two-rooms): T17 repaint every copy — the N-rooms seam + its drift-lock`.

**DoD:** the four tests green; the allowlist has ≤ the number of entries it had at T0.

---

### T18 — Twin links both ways (queue §12 (7))

**Files:** `apps/lab/features/board/render.py` (the topic card gains «🗂 Карточка» /
«🗂 Kartochka» green URL button) · `apps/lab/features/board/templates.py` · tests.

**Rule:** the board card keeps «📂 Топик»→her topic; the topic card gains «🗂 Карточка»→her board
card. Both `style="success"` URL buttons. If the board card is EVER re-posted (T17's recreate),
the topic-side link is rewritten in the SAME operation.

**TDD**
1. `::test_topic_card_links_to_the_board_card`.
2. `::test_board_card_links_to_the_topic`.
3. `::test_a_recreated_board_card_rewrites_the_topic_side_link` (the queue's own warning).
4. `::test_both_buttons_are_green_url_buttons`.
Commit: `feat(lab-two-rooms): T18 the two cards are twins, linked both ways`.

---

### T19 — Reschedule reuses the card + the topic (queue §9a iii, C7)

**Files:** `apps/lab/services/send_service.py` (`cancel_send`, `create_send`) ·
`apps/lab/adapters/lab_link.py` · `apps/lab/features/board/render.py` (`ClosedGlyph` loses
`RESCHEDULED`; `status_glyph` stays TOTAL with `assert_never`) ·
`apps/lab/repositories/lab_rooms_repo.py` (`transfer_surfaces`) · tests.

**Rule:** `cancel_send(reason="rescheduled")` no longer deletes the board card and no longer
tombstones; `create_send` for the replacement TRANSFERS the surfaces (C7), updates the date,
restores ⏳ and the arrival keyboard. Any OTHER cancel reason keeps today's tombstone.
The 📅 glyph is retired; the surviving set is ⏳ 🔵 🟢 🔴 ❌.

**TDD**
1. `::test_a_reschedule_keeps_the_same_card_and_topic` — assert ZERO `deleteMessage` and ZERO new
   `sendPhoto`; the same message ids now belong to the new send.
2. `::test_a_reschedule_restores_the_waiting_glyph_and_the_arrival_buttons`.
3. `::test_a_terminal_close_still_tombstones`.
4. `::test_the_calendar_glyph_is_gone` — `"📅" not in {g.value for g in ClosedGlyph}` and
   `status_glyph` remains total (a new status trips `assert_never`).
5. `::test_the_db_still_writes_one_send_row_per_round` (history completeness).
Commit: `feat(lab-two-rooms): T19 a reschedule reuses her card and her topic`.

**DoD:** five tests green; `grep -rn "📅" apps/lab --include=*.py` empty.

---

### T20 — `RoomTranslator` port + `GeminiTranslator`

**Files:** NEW `libs/rooms/translator.py` · NEW `libs/providers/rooms.py` (or extend the one
created in T10) · `libs/models/enums.py` (`LlmPurpose.TRANSLATE`) ·
`tests/libs/rooms/test_translator.py`.

**Interfaces**
```python
class RoomTranslator(Protocol):
    async def translate(self, text: str, *, source: RoomLanguage, target: RoomLanguage,
                        contact_id: int | None = None) -> str | None: ...
        # None = the engine failed; the caller posts the ORIGINAL + pages
class GeminiTranslator:  __slots__ = ("_client","_model","_recorder")
```
Body: one `generate_content` with a plain-text prompt («Translate … into Uzbek (Latin script) /
Russian. Reply with the translation only, no commentary.»), `types.GenerateContentConfig()`,
inside a module-level `asyncio.Semaphore(4)`. `except errors.APIError` → log
`room_translate_failed` WARNING, return `None`. On success: record usage
(`LlmPurpose.TRANSLATE`), and when `target == "uz"` pass the text through
`guard_uzbek_latin(text, field="translation")` before returning.

**TDD**
1. `::test_translate_returns_the_models_text` (fake client).
2. `::test_an_api_error_returns_none_and_warns` — never raises into the mirror.
3. `::test_uz_output_passes_the_latin_guard` — a Cyrillic answer comes back Latinized.
4. `::test_usage_is_recorded_with_purpose_translate`.
5. `::test_empty_text_short_circuits_without_a_call` (a caption-less file costs nothing).
Commit: `feat(lab-two-rooms): T20 the room translator (Gemini Flash behind a narrow port)`.

**DoD:** five tests green; `LlmPurpose.TRANSLATE` exists and NOTHING else changed in the enum.

---

### T21 — The mirror engine (messages · files · albums · replies)

**Files:** NEW `libs/rooms/mirror.py` · NEW `apps/lab/features/rooms/handlers.py` ·
`apps/lab/features/rooms/__init__.py` (router `setup()` discovered by `auto_discover`) · tests.

**Interfaces**
```python
class RoomMirror:
    async def mirror_message(self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage) -> None
    async def mirror_edit(self, *, origin: RoomRef, twin: RoomRef, msg: MirrorMessage) -> None
    async def mirror_reaction(self, *, origin: RoomRef, twin: RoomRef, r: MirrorReaction) -> None
```
`MirrorMessage` / `MirrorReaction` are frozen dataclasses of PRIMITIVES — no aiogram types cross
into the service (`handlers.md` §3). The handler translates the aiogram `Message` into them.

**Order (design §4.3):** feed row (origin) → translate → resolve twin destination
(same `place`; a girl topic maps through `room_send_surfaces`) → post via `GroupSender` using
`compose_relayed_speech(role, name, translated)` / `send_file` / `post_file_albums` with the
SAME `file_id` → feed row (twin, `author_kind='bot_mirror'`, `mirror_of=<origin id>`).
Replies: `reply_parameters` aimed at the twin of the replied-to message (feed lookup); a missing
twin drops the quote and keeps the message.

**Echo:** the guard already drops bot-authored MESSAGES before any handler — pinned by a test
here so a future guard change cannot silently open the loop.

**TDD**
1. `::test_a_uz_line_appears_translated_in_the_ru_room` — the full round trip over the mock
   server; assert the twin's text and the icon+bold-name shape.
2. `::test_a_file_rides_the_same_file_id` — no re-upload; the kind matches the stored truth.
3. `::test_an_album_is_partitioned_and_captioned_on_the_last_item`.
4. `::test_a_reply_lands_as_a_reply_to_the_twin`.
5. `::test_a_reply_whose_target_was_deleted_keeps_the_message_and_drops_the_quote`.
6. `::test_a_translation_failure_posts_the_original_and_pages` —
   `room_mirror_untranslated` at ERROR, the twin still gets the words.
7. `::test_a_bot_message_never_enters_the_mirror` (echo).
8. `::test_a_girl_topic_line_without_a_twin_surface_is_skipped_loudly` (C14).
9. `::test_both_feed_rows_are_written_before_and_after_the_post`.
Commit: `feat(lab-two-rooms): T21 the mirror — every human word reaches both rooms`.

**DoD:** nine tests green; `flow_run_id` present on every emitted event; the pair
`room_mirror_started`/`room_mirror_completed` exists.

---

### T22 — Edits, reactions, and the explicit `allowed_updates` (C4, C9)

**Files:** `apps/lab/features/rooms/handlers.py` (`edited_message`, `message_reaction`) ·
`main.py` (`_setup_webhook` gains `allowed_updates`) · NEW
`tests/test_allowed_updates_drift.py` · tests.

**Rules**
- `set_webhook(..., allowed_updates=sorted(dp.resolve_used_update_types()))` at BOTH call sites
  (`main.py:196` and `main.py:235` — the retry loop must carry the same list or a retry would
  silently narrow the set).
- Edits: append an `edit` feed row (`revises` = the previous row), re-translate,
  `edit_message_text`/`edit_message_caption` on the twin.
- Reactions: `setMessageReaction` with the SAME standard emoji on the twin; a custom/paid emoji
  the bot cannot set is SKIPPED with `room_reaction_unmirrored` INFO; removal mirrors the same
  way (the update carries old/new lists). **Echo guard (C4).**

**TDD**
1. `tests/test_allowed_updates_drift.py::test_the_webhook_names_every_update_the_bot_uses` —
   build the production dispatcher, assert the resolved set contains `message`,
   `edited_message`, `callback_query`, `chat_join_request`, `message_reaction`; assert
   `set_webhook` is called WITH `allowed_updates` (spy).
2. `::test_an_edit_is_mirrored_and_the_previous_version_survives`.
3. `::test_a_standard_reaction_is_mirrored`.
4. `::test_a_custom_emoji_reaction_is_skipped_not_crashed`.
5. `::test_removing_a_reaction_is_mirrored`.
6. `::test_the_bots_own_reaction_does_not_loop` (C4).
Commit: `feat(lab-two-rooms): T22 edits + reactions mirror; the webhook names its updates`.

**DoD:** six tests green. **Risk:** the `allowed_updates` list REPLACES Telegram's default — the
drift-lock is the only thing standing between a refactor and a dead surface; its failure message
must say so.

---

### T23 — Deletion mirroring (daemon ↔ feed)

**Files:** `tooling/mcp/tg_rooms/daemon/observer.py` (from T3) · `libs/rooms/feed.py`
(`mark_deleted`) · tests.

**Rule:** the daemon stamps `deleted_at` and deletes the TWIN with its own creator rights
(design §2.4). The bot does nothing. A twin that is already gone is success. A delete failure
logs `room_deletion_twin_failed` at ERROR and leaves the mark (the next human action does not
retry — deletion is best-effort by design; the feed still records the truth).

**TDD**
1. `::test_a_human_deletion_marks_the_row_and_deletes_the_twin`.
2. `::test_a_deletion_of_an_unknown_message_is_ignored`.
3. `::test_a_twin_delete_failure_keeps_the_mark_and_pages`.
4. `::test_the_original_row_is_never_erased` (text intact after the mark).
Commit: `feat(lab-two-rooms): T23 deletions mirror through the userbot`.

**DoD:** four tests green + T6 probe 3 recorded.

---

### T24 — Bot-authored room texts exist in BOTH rooms (C6)

**Files:** `apps/lab/services/lab_intake_service.py` (`_post_outcome_reply`,
`_post_trail_outcome`) · `libs/rooms/mirror.py` (a `post_both` helper) ·
`apps/lab/features/dialog/*` (Claude's answers) · tests.

**Rule:** a bot text a human can read in one room is posted into the twin too.
A CODE-composed string renders its own `_t` half per room (no translation call). A CLAUDE
sentence is translated (C6/C17). The anchor in the twin is the twin of the message the original
replies to; when there is none, the text posts un-anchored rather than not at all.
Feed rows: `bot_own` for the origin, `bot_mirror` for the twin.

**TDD**
1. `::test_a_file_outcome_reply_appears_in_both_rooms_in_each_language`.
2. `::test_a_claude_answer_is_translated_for_the_twin_room`.
3. `::test_the_twin_reply_anchors_to_the_twin_of_the_file`.
4. `::test_a_silent_verdict_stays_silent_in_both_rooms` (the `SILENT_VERDICTS` contract survives).
Commit: `feat(lab-two-rooms): T24 the bot's own words reach both rooms too`.

---

### T25 — Mock-server parity (`testing.md` §Mock parity — MANDATORY)

**Files:** NEW `tests/mock_server/methods/reactions.py` · `chat_members.py` (join requests +
tags + invite links); EDIT `tests/mock_server/server.py::_route_method`,
`tests/mock_server/updates.py` (`make_message_reaction_update`,
`make_chat_join_request_update`), `tests/mock_server/chat_state.py` (reaction + member state);
NEW `tests/mock_server/tests/test_reactions.py`, `test_join_requests.py`; EDIT the skill's
coverage table `~/.claude/skills/mock-telegram-server/references/api-coverage.md` (the five new
methods move out of «Not implemented»); run `/mock-sync`.

**Routes added:** `setMessageReaction` · `approveChatJoinRequest` · `declineChatJoinRequest` ·
`createChatInviteLink` · `setChatMemberTag`.

**TDD**
1. `tests/mock_server/tests/test_api_parity_drift.py` — run it FIRST; it must be RED once T15/T22
   land production calls, and GREEN after this task (that red-then-green IS the proof).
2. `test_reactions.py::test_set_message_reaction_records_the_emoji_on_the_message`.
3. `test_join_requests.py::test_approve_and_decline_are_recorded` +
   `::test_set_chat_member_tag_stores_the_tag`.
4. `::test_create_chat_invite_link_returns_a_link_with_creates_join_request`.
Commit: `test(lab-two-rooms): T25 mock-server parity for reactions, join requests and tags`.

**DoD:** `uv run pytest tests/mock_server -q` green AND the parity drift-lock green.

---

### T26 — Narrow the brain entry (design §4.6)

**Files:** `apps/lab/features/dialog/handlers.py::on_lab_dialog_text` · tests.

**Rule:** a girl-topic human message enters the conductor ONLY when it is a REPLY TO A BOT
message or a direct address (`is_direct_address`). Everything else mirrors without a brain turn.
General lines never enter (unchanged).

**TDD**
1. `::test_a_plain_line_is_mirrored_and_never_reaches_the_conductor` (RED first — today every
   line is submitted).
2. `::test_a_reply_to_a_bot_message_enters_the_conductor`.
3. `::test_a_direct_address_enters_the_conductor_urgently`.
4. `::test_a_reply_to_another_human_does_not_enter`.
Commit: `feat(lab-two-rooms): T26 only a reply to the bot (or a direct address) wakes Claude`.

---

### T27 — Claude's two jobs; answers post DIRECTLY

**Files:** `apps/lab/features/dialog/runner.py` (drop `run_turn_with_confirm_lift` for the lab) ·
`apps/lab/features/dialog/handlers.py` (the ✅ commit path dies with the confirm) ·
`apps/lab/services/lab_intake_service.py` (second look: one fresh vision call per file,
image-only, no history, no girl name) · the mix-up belt's answer seam re-wired onto the direct
path (`FateHookSeams.mixup_answer` → the same `resolve_mixup_answer` contract) · tests.

**Rules:** answers post directly (no confirm screen). CODE always sets `reply_parameters`
(queue §9 anchor rule). `SelfReportCheck` STAYS on the surface; `RelayDutyCheck` is unwired here
and DELETED in T30 after the consumer sweep.

**TDD**
1. `::test_an_answer_about_a_file_posts_as_a_reply_to_that_file` (the anchor is code's).
2. `::test_no_confirm_screen_is_ever_posted_on_the_lab_surface`.
3. `::test_a_second_look_runs_once_per_file_and_is_image_only`.
4. `::test_a_second_second_look_is_refused` (the once-per-file rule).
5. `::test_the_mixup_answer_still_resolves_through_the_direct_path` — the lab-dob belt's
   `resolve_mixup_answer` contract is unchanged (its own tests stay green).
6. `::test_self_report_check_is_still_wired`.
Commit: `feat(lab-two-rooms): T27 Claude does exactly two things, and answers land directly`.

**DoD:** six tests green; `tests/apps/lab/.../test_*mixup*` and the lab-dob suite still green.

---

### T28 — Relay teardown, step C (unwire — queue §13)

**Files:** `apps/lab/features/dialog/*` · `apps/lab/providers/dialog.py` ·
`apps/lab/services/board_service.py` (delivered-refs relay reads) ·
`apps/potential/features/potential_pipeline/handlers/track_b/thread.py` (performer=lab arm) ·
the unread counters' lab contribution (`services/track_state/conversation_state.py`,
`models/list_page.py`, `render/list_view.py`, `render/sub_track_b_menu.py`,
`render/main_card.py`) · tests.

**Rule:** UNWIRE the lab's use; DELETE NOTHING here (queue §13 fix shape). The DOCTOR arms stay.

**TDD**
1. `::test_the_lab_no_longer_writes_a_thread_message` — a lab answer produces no
   performer=lab thread row.
2. `::test_the_doctor_thread_arm_is_untouched` (the doctor's own tests stay green).
3. `::test_the_lab_unread_badge_stops_counting_and_the_doctor_badge_does_not`.
4. `::test_the_manager_card_keeps_send_reschedule_close_and_program` (C16).
Commit: `refactor(lab-two-rooms): T28 unwire the lab from the relay (step C)`.

---

### T29 — Sweep removal (queue §9a ii)

**Files:** DELETE `apps/lab/services/topic_sweep_source.py`; `scheduled_jobs.py`
(`_run_lab_topic_sweep_once`, `_close_lab_channel`, the job registration) · `main.py`
(`_post_startup_catchup`'s lab pass) · `apps/lab/providers/lab.py` (`overdue_source`) ·
`apps/lab/repositories/lab_repo.py` (`overdue_topics`, `mark_topic_swept` if orphaned) · tests
(delete the sweep tests, keep `TopicService.sweep`'s own — the doctor still uses it).

**TDD**
1. `::test_no_lab_sweep_job_is_registered` — assert `all_jobs()` has no `lab-topic-sweep`.
2. `::test_topic_service_sweep_still_serves_the_doctor` (the shared engine survives).
3. `grep -rn "LabOverdueTopicSource\|_run_lab_topic_sweep_once\|CLOSED_QUIET_HOURS\|CLOSED_CEILING_HOURS" apps/ libs/ tests/ --include=*.py` → empty.
Commit: `refactor(lab-two-rooms): T29 topics accumulate — the lab sweep is gone`.

---

### T30 — Consumer sweep + step B deletions (queue §13, order C→B)

**Steps**
1. Re-run the sweep command for EVERY symbol on §13's B list:
   `grep -rn "<symbol>" apps/ libs/ --include="*.py" | grep -v test`.
2. Delete ONLY what shows ZERO consumers: `RelayDutyCheck` + `_relay_duty_violation`
   (`libs/llm/hooks/claim_guard.py` — its sibling arms STAY),
   `TopicGroupTemplates.no_writing_here` / `flood_wait` (already gone at T13),
   `BoardTemplates.cancelled_by_manager` (queue §13 A — delete once a fresh grep confirms),
   `BoardTemplates.list_show`/`list_hide` + `board_expanded` IF fixes №7/№10 have not already
   removed them (T0 says which).
3. `uv run pytest tests/ ` full green after each deletion.

**TDD:** the deletion of each symbol is proven by its own grep (pasted in the commit body) plus
the full suite. Add `tests/apps/lab/test_relay_is_gone.py::test_no_module_constructs_a_relay_duty_check`
as the permanent lock.
Commit: `refactor(lab-two-rooms): T30 delete what the sweep proves dead (step B)`.

**DoD:** `grep -rn "RelayDutyCheck\|cancelled_by_manager" apps/ libs/ --include=*.py` empty;
`libs/llm/hooks/claim_guard.py` still exports `SelfReportCheck` + the claim arms.

---

### T31 — Knowledge-sync (MANDATORY — the phase changes feature behaviour)

Each step NAMES its template (a bare «sync the docs» is a placeholder — proven fix-3 `3bce22c0`):

| File | Template (from `harden-skill`) | What lands |
|---|---|---|
| `docs/system/apps/lab/general-board.md` | `spec-template.md` | two rooms, per-room language, the access matrix, twin cards, reschedule reuse, the sweep's removal |
| `docs/system/apps/lab/intake.md` | `spec-template.md` | the narrowed brain path, Claude's two jobs, bot texts in both rooms |
| NEW `docs/system/libs/rooms.md` | `spec-template.md` | the rooms registry, the feed, the mirror, the translator port |
| NEW `docs/system/tooling/tg-rooms-mcp.md` | `spec-template.md` | the daemon, the MCP tools, profiles, the prod guardrails, the runbook (unit start, local-scope registration) |
| `docs/system/apps/lab/logging-events.md` | `spec-template.md` | every new event name (rooms section) |
| `ai/surfaces/qa-assistant/lab/skills/lab-general-board/SKILL.md` | `user-template.md` | what a lab worker/manager/doctor SEES |
| `.claude/skills/dry/cards-libs.md` (+ a NEW `cards-libs-rooms.md` if the shard passes 250 lines) | the `dry` skill's card format | one card per NEW component (§3's «BUILT NEW» list) |
| `.claude/rules/testing.md` | — | NO edit owed (the mock-parity rule already covers T25) |

Read each template IN FULL and run its self-review gate. Commit:
`docs(lab-two-rooms): T31 sync the specs, the user skill and the dry cards`.

---

### T32 — Green gate

1. `uv run pytest tests/` — FULL suite (the one canonical command).
2. `uv run mypy apps libs main.py` — ZERO errors.
3. `/lint` on every changed file.
4. `uv run pytest tests/tooling/dry -q` — size ratchets + card freshness.
5. Re-run the reuse probe and update the cards' `verified <sha>` stamps.
**DoD:** every command's output pasted into the hand-off (evidence-or-it-didn't-happen).

---

---

## Self-verify (gate — Plan, part 2)

This block certifies the SPLIT and part 2's own content. The phase-level gates were run once,
over the whole plan, before the split and are recorded in part 1's `## Self-verify (gate —
Plan)` — they are not re-litigated here, only re-checked for damage the split could cause.

- [x] **CONSISTENCY: PASS** — the seventeen task bodies are the SAME text the whole-plan gate
  passed, moved verbatim (`sed -n '996,1411p'` of the pre-split file); no task was reworded,
  renumbered or dropped in the move.
- [x] **COMPLETENESS: PASS** — T16…T32 are all present and contiguous; part 1 ends at T15 and
  points here; part 1's coverage map (§8) still maps every design change to a task, and the
  tasks it names in this half all exist in this file.
- [x] **GRANULARITY: PASS** — unchanged by the split (each task is still one commit).
- [x] **DEPENDENCY: PASS** — the graph lives in part 1 §6 and is unchanged; the split runs
  BETWEEN T15 and T16, and no edge crosses that line backwards (nothing in T0–T15 depends on a
  task ≥T16). Forward edges that cross it — T9+T10→T16, T7/T11→T15's sibling work, T20→T21 —
  all point from part 1 into part 2, which is the execution order.
- [x] **TESTABILITY: PASS** — every task still names its test file, test names and the
  run-command norm (part 1 §6).
- [x] **CONTINUITY-WIRING: PASS** — unchanged: the mirror round-trip (T21) runs over the real
  mock server, the twin map over real Postgres (part 1 T8), the daemon socket over a real unix
  socket (part 1 T3).
- [x] **FRESH-EXECUTOR: PASS** — the header states, in the first two lines, that part 1 must be
  read first and in full, and names every section that governs both parts. A session that opens
  ONLY this file is told so immediately rather than discovering it at task 3.
- [x] **SAFETY: PASS** — rollback is unchanged (one commit per task); the split adds one new
  risk, the half-migrated intermediate state after T15, which is stated in the header and in
  part 1's bridge block instead of being left for the executor to notice.
- [N/A] **RELOCATIONS: N/A** — no source file moves in this half either; the only relocation is
  this document's own text, moved verbatim and proved by the extraction command above.
- [x] **OBSERVABILITY: PASS** — unchanged (part 1 §4 norm 3 governs both halves; the event names
  are listed in part 1's self-verify block).
- [x] **ERROR-SURFACING: PASS** — unchanged; the paths that page the error topic in this half
  are the mirror's translate/post failures, the twin-delete failure and the per-copy card loss.
- [x] **GROUND-TRUTH: PASS** — unchanged; every external fact this half relies on (aiogram's
  reaction/tag/join methods, the `setWebhook` replace semantics, PyroTGFork's raw update, the
  Gemini surface) is proven in part 1 §2 with its source.
- [x] **CROSS-REFS: PASS** — re-run after the split: every `T<n>` in THIS file resolves to a
  heading here or to a part-1 task named as such; every `§N` reference points at part 1 and says
  so; part 1's bridge names this file's exact path.
- [x] **RED-FIXTURES: PASS** — the four probed claims that belong to this half (T19's live 📅
  glyph, T22's absent `allowed_updates`, T25's unrouted `setMessageReaction`, T26's
  unconditional `conductor.submit`) are recorded with their probe output in part 1 §9.
- [x] **PATH-PIN: PASS** — part 1 §10 lists every path both halves cite, split into
  «exists today» and «created by Task N»; this file adds no new path.
- [x] **BLAST-GREP: PASS** — unchanged; the invalidated count (fresh-DB 56→59) belongs to part 1
  T9, and the boundary guards this half must keep green are enumerated in part 1 §6.
- [x] **REUSE-CATALOG: PASS** — unchanged; part 1 §3 carries the card reading, the symbol greps,
  the re-run probe and the reused-vs-new component table.
