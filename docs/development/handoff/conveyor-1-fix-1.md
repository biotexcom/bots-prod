# Hand-off — Конвейер-1-fix-1 (intake mechanics)

**Backlog row:** `docs/development/backlog.md` → medtrack → "Конвейер-1-fix-1".
**Design:** `docs/development/plans/2026-07-06-conveyor-1-fix-design.md` (READ FIRST — the full spec; this phase = §3 rows 1–9, detail §4.1–§4.9, grill §5).
**Plan:** — not written yet.

## Checklist
- [x] Design · commit `c96be667`
- [ ] Plan · commit `<hash>`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
The MECHANICS half of the live-acceptance fixes — everything invisible that
makes lab intake lose nothing and never lie: central flood-aware `GroupSender`
+ archive-first + journal-first (#14, closes F-C7 file loss), the
recorded-file-never-parked invariant + poller repaint + final_check recovery
(#11/#12C, closes the false «🔁 Dublikat»), error-middleware retry catches
(#7), guard ignores bot/service messages (#6), vision doc_type vocabulary +
last-resort reply (#12A/E), the `unreadable` record outcome (#13), the single
14-day freshness threshold, passport date facts computed in code (#2), and the
think-hard line on file-carrying producer turns (#4).

## LOCKED decisions
- Every per-finding target behaviour = OWNER decision (acceptance 2026-07-06 +
  this design session) — recorded per §4 item; never re-litigate.
- `GroupSender` class in `libs/telegram/group_sender.py`; its APP-scope Dishka
  provider in `apps/lab/providers/` (new file, auto-discovered). Konveyor-2
  doctor group is the second consumer.
- Order in `intake_file`: download → capture → queue-row INSERT (journal-first,
  due now+5min, mark_done on success) → placeholder reply (via sender) →
  operator.
- Enqueue predicate: real technical failure ONLY (`error_text` non-empty);
  NEVER after a recorded trail; clean no-trail turn → fallback reply, WARNING,
  no queue.
- Freshness: single `MAX_AGE_DAYS = 14` (owner: «2 weeks covers holidays»);
  `Freshness.STALE` deleted; `FileVerdict.ACCEPTED_STALE` kept LEGACY-READ
  only (LAB dev snapshots contain it; prod has no lab rows); `REJECTED_OLD`
  text → «⛔ 2 haftadan eski»; undated forms stay accepted.
- Guard semantics: bot-authored + service messages are silently IGNORED
  (return None) — NOT passed to handlers (Bot API 10.0 lets bots see certain
  other bots' group messages; a pass-through would feed foreign files into the
  paid intake).
- #7 stays the minimal fix (wrap the retry call in the same catches); a
  call-level-retry middleware rework is explicitly OUT of scope (§4.3 records
  the known hazards).
- The lab-operator brain rule for #12 (record non-forms as seen BEFORE asking)
  is ALREADY APPLIED and committed in `c96be667` — Execute smoke-tests it
  live, does not rewrite it.
- Gemini cross-review of the design: SKIPPED by owner decision — do not re-run
  at Plan for the design; Plan does its OWN Gemini step per dev-plan (server
  `gemini-reviewer` is re-enabled in `.claude/settings.local.json`, tool loads
  in a fresh session).
- fix-2 (§3 rows 10–13) and `lab-access-mcp` (§4.14) are separate phases.

## SCOPE of next step
Plan stage only: a zero-context TDD plan for §3 rows 1–9 (~17–20 tasks
estimated: sender ≈6 · invariant/poller/final_check ≈3 · vision vocab+fallback
≈2 · unreadable ≈2 · freshness ≈2 · date facts ≈3 · #7 ≈1 · #6 ≈1 · #4 ≈1).
If the count exceeds ~20, the Plan MAY shift #2/#4 into fix-2 (design allows).
Migration to check: `lab_intake_queue.reply_message_id` nullability (Change C).

## READ-FIRST
1. Design §4.1–§4.9 + §5 — the full spec with verified file:line anchors.
2. `apps/lab/services/lab_intake_service.py` — the whole orchestrator
   (`intake_file` order, `_ensure_reply`, `_on_failure`, `_park_unexpected`,
   `_edit`, `_sync_header`, `_build_prompt`).
3. `apps/lab/services/intake_queue_poller.py` + `apps/lab/repositories/lab_repo.py`
   queue methods (`enqueue/claim_due/bump_attempt/mark_done/mark_dead`) — the
   journal-first change lands here.
4. `apps/lab/services/slotting.py` + `apps/lab/mcp_tools.py` — freshness +
   `unreadable` outcome.
5. `libs/middleware/dispatcher/error_handler.py` (17 lines of change) +
   `libs/middleware/feature/topic_group_guard.py` (+ `ManagerAccessMiddleware`'s
   `_svc` list to extract into `libs/telegram/`).
6. `libs/vision/gemini_reader.py::_NEUTRAL_PROMPT` + `libs/vision/claude_reader.py`
   + `libs/llm/engine/document_reader.py:38` (UNREADABLE sentinel — untouched).
7. `libs/llm/mcp/tools/read_file.py` + `libs/core/mrz.py` + `libs/models/age.py`
   — the date-facts insertion point (#2).
8. `apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py:196-320`
   — the think-hard insertion point (#4; trigger = THIS turn carries a file,
   NOT the persisted `last_file_id`).
9. `.claude/rules/testing.md` «Mock parity» — the sender uses `pinChatMessage`
   (already mocked) + `editForumTopic`; VERIFY the mock routes `editForumTopic`
   before relying on it in tests (NOT verified this session).

## GOTCHAS
- Sends AND edits share ONE 20-msg/min group budget (TDLib maintainer,
  tdlib/td#3034) — the sender meters both; ~18/min pacing + ≥1.1 s
  same-message edit spacing (the latter is a heuristic margin, no documented
  number exists).
- A no-op edit still burns a budget slot AND raises «message is not modified»
  — the sender diffs against the last-sent hash before sending.
- On `TelegramRetryAfter` the WHOLE per-chat queue pauses `retry_after`
  seconds (PTB global-brake model); a large retry_after → halve drain rate
  for a minute.
- Replies: always explicit `message_thread_id` (topic inheritance is
  unconfirmed; omitted id → lands in General — field reports);
  `allow_sending_without_reply=True` works only within the SAME topic
  (Telegram forces it False across topics); deleted target error string:
  «message to be replied not found».
- `editForumTopic`: omit `icon_custom_emoji_id` to KEEP the icon (empty string
  STRIPS it — aiogram None = omitted = safe); no-op rename → 400
  `TOPIC_NOT_MODIFIED`; there is NO way to read a topic's current name back —
  compute names from own state only; clamp at 128 chars.
- Callback answer window ~10–15 s (unpublished); after the middleware's
  RetryAfter sleep the re-run's `callback.answer` may die with «query is too
  old and response timeout expired» — that IS the #7 fix's target.
- `events_isolation` keeps the user's FSM key locked while the middleware
  sleeps (up to 60 s) — known, accepted, recorded in §4.3.
- The queue poller re-derives mime coarsely (`document` → `application/pdf`);
  the video branch of `intake_file` resolves an ABSOLUTE local-server path —
  the capture-first reorder must keep both branches intact
  (`lab_intake_service.py:272-330`).
- `_ACCEPT_VERDICTS` keeps `ACCEPTED_STALE` for legacy trail reads; the
  drift-lock asserts no WRITER emits it.
- LAB dev DB contains `accepted_stale` trails + live acceptance fixtures —
  do NOT purge; legacy-read compat is the chosen path.
- Caption/text limits count UTF-16 code units after entities parsing (emoji=2)
  — length guards must measure `len(s.encode('utf-16-le'))//2`.
- The Z-gaps acceptance session (evening-2) produced NEW findings (F-Z1a
  identity suppression dead — HIGH, F-Z1b phone never searched, F-Z8a, Z9.6)
  — they are OUT of this phase (owner scope decision); they live in
  `others/acceptance/conveyor-1/solution-packet.md` + captures and await the
  owner's да/нет batch.

## NOT DONE / residual (mandatory)
- Gemini cross-review of the design: skipped — owner decision («джемини ревью
  не делаем»); MCP tool could not load mid-session (server was disabled at
  session start; re-enabled now — evidence: `.claude/settings.local.json`
  clean vs HEAD).
- Appetite was set internally (one session) but not announced to the owner as
  an explicit number.
- Mock-server routing of `editForumTopic` NOT verified this session (READ-FIRST
  item 9 covers it at Plan).
- The throwaway Gemini runner `others/gemini_design_review_conveyor1fix.py`
  was created, its run stopped on the owner's order before completion — no
  ledger row, no cost incurred; the file stays in git-ignored `others/`.
- Manager-pseudonym read for `topic_title` (fix-2 concern) intentionally left
  to fix-2's Plan.
- process-observations: 1 row appended this session (gemini mid-session
  unavailability → teach dev-design §10 the start-check + direct-call
  fallback).

## ⚠️ Owner — proposals
- [MED] dev-design §10 (Gemini review): add «check the MCP server is enabled
  at session START; if it was disabled, the tool cannot load mid-session —
  name the direct-call fallback (`libs.llm.gemini.mcp_server.run_review`) and
  ask the owner» (observation row 2026-07-06). Re-run: any future Design.
  Harden: `/harden-skill dev-design`.

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-conveyor-1-fix-1-plan.md`.

## OUT of scope
- fix-2 (§3 rows 10–13: Mavzu button, reply ladder + unified photo-card,
  topic titles/icons/👶, DROP panel) — own phase, hand-off seeded at fix-1
  Post-work.
- `lab-access-mcp` (§4.14: access MCP, userbot decision, bootstrap_lab,
  foreign-member policy) — own future Design WITH the owner.
- Z-gaps findings batch; F-S1 toast language; WAITING_* stranded callback
  (pre-big-bang list); manager-DM dialog animation; treatment surface.
