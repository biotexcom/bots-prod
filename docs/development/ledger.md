# Ledger — lab-acceptance-queue · PLAN (2026-08-06)

Session model **Opus 5 (1M)** — matches the stage table (`agent-models.md`: Plan = Opus 5 +
xhigh; ultracode adds nothing at Plan because subagents are forbidden for the stage's work).
Checked against the table at session start; no mismatch to report.
Plan written: `docs/development/plans/2026-08-06-lab-acceptance-queue-plan.md` — ONE plan for the
whole backlog row, **47 tasks**, reported to the owner for his split decision.

## Step ledger

- [x] Step 1 (Read everything, in full): DONE — `CLAUDE.md` + every auto-loaded rule (already in
  context) · the design (619 lines) · the queue §1–§16 (258 lines) · the CANCELLED plan at its
  reconcile sha (`git show f244feba3` — part 1, 1298 lines, incl. the appended T0 reconcile;
  part 2, 493 lines) · the source under change, read not skimmed: `main_card.py`,
  `sub_track_b_menu.py`, `track_b_analyses_line.py`, `fold.py`, `identity_search.py`,
  `mcp_producer_tools.py` (the identity arms), `brain_reply_send.py`, `file_send.py`,
  `card_ops.py`, `intake_render.py`, `render.py`, `send_service.py` (the four tails +
  `_edit_board_card`), `lab_intake_service.py` (`_sync_card`, `_recreate_card`,
  `_fork_exception`, `_post_outcome_reply`), `board_service.py::_post`, `brain_dialog.py`
  (the seam + `reply_marker_params`), `topic_turns.py`, `runner.py`, `topic_group_guard.py`,
  `test_file_send_guard.py`, `db/migrate.py`, `test_migrate_fresh_db.py`, and the producer
  brain's screen-B section.
  look-back: what did I re-check — that the design's §2.2 (6) condition («delete the fold thread
  IF the re-grep confirms») was actually RUN, not assumed; it was (C23), and it confirms. What I
  nearly missed: the cancelled plan's APPENDED T0 reconcile changes two migration namespaces
  away from the plan BODY's text — reading the body alone would have shipped the owner's flagged
  defect again, so the reconcile was read first (the prior hand-off's own self-review warned of
  exactly this).
- [x] Step 2 (Skill checklist + audit trail): DONE — recorded in the plan §1. READ IN FULL:
  `python-idioms` · `error-handling-patterns` · `structured-logging` · `python-testing-strategies`
  (the four always-read) + `telegram-features` · `postgres-patterns` · `python-layered-architecture`
  · `python-design-patterns` · `async-python-patterns` · `redis-patterns` · `docker-patterns` ·
  `docker-networking-images` · `test-quality` · `mock-telegram-server` · the `dry` skill
  (SKILL.md + all eleven `cards-*.md` shards). SKIPPED with proof: `fastapi-patterns` (no route
  added — the only `main.py` edit is `set_webhook`'s argument list) · `python-performance` (no hot
  path) · every `webapp-*`/`ios-*`/`mobile-*`/`js-*`/`vanilla-js-*`/`telegram-webapp` (no webapp
  file touched) · `tighten-types`/`try-except` (Execute-time audit skills).
  look-back: did I call everything the File Map demands — yes, and one skill the map does NOT
  name (`mock-telegram-server`) turned out MANDATORY via `testing.md`'s parity rule; that gap is
  proposed to the owner as a file-map row rather than silently patched.
- [x] Step 3 (Best solution + codebase study + reuse): DONE — plan §2 (External-API ledger) and
  §3 (catalog check). Deps VERIFIED, each with its source: **aiogram 3.29.1** (installed package
  — `ChatPermissions` 16 fields, `ChatAdministratorRights` 17, `SetChatMemberTag` present,
  `InlineKeyboardButton.style` present, `EditMessageText.rich_message` present, and the finding
  that `InputRichMessage` has NO `blocks` and no `InputRichBlock*` class exists) · **aiogram
  3.30.0** (installed into a throwaway venv and probed — every rich-block field name, `is_open`
  as the collapse flag, `has_checkbox`/`is_checked` on the LIST ITEM, `InputRichBlockPhoto.photo:
  InputMediaPhoto`, `InputRichBlockSectionHeading.size` required, the `SendRichMessage` signature,
  a real payload built and dumped) · **PyPI live** for aiogram (3.30.0 latest, aiohttp<3.15 kept)
  and PyroTGFork (2.2.24 latest; 2.1.33.6/2.2.19/2.2.20 yanked) · **core.telegram.org** for
  `setWebhook`'s REPLACE semantics · **google-genai** (proven against the in-repo consumer
  `libs/vision/classifier.py`) · **asyncpg/migrations** (namespace order + per-namespace maxima +
  the 56→59 arithmetic, read from `db/migrate.py` and the migration dirs) · **the mock server**
  (route list read from `server.py`). Four facts carry the explicit unverifiable-at-Plan flag.
  Reuse: all eleven card shards read, symbol shards grepped, the probe RE-RUN for the fixes' own
  new names.
  look-back: the fact I almost took from the design instead of the package was «both №3 and №10
  need `send_rich_message`» — the probe shows 3.29.1 already HAS it, and the real blocker is the
  block model; correcting that is why the ledger's dep line names the venv probe, not memory.
  Also caught: three dry cards whose claims this plan REVERSES, now owed in the same commits as
  their component changes.
- [x] Step 4 (Re-review the design for completeness): DONE — twelve NEW clarify rows (C19–C30)
  came out of it, four of them real gaps the design left: what the confrontation's buttons DO
  (C19), who composes «Совпадает» (C20), what stops the brain double-posting (C21), and how «one
  reply per file» survives a BATCHING conductor (C22). Each is closed in the plan, not deferred.
  look-back: what outcome did I miss on the first pass — the brain-delta question (C21); I found
  it only when asking «who else writes this message», which is the completeness question the
  stage exists for. The design is not wrong, it is silent there, so the plan closes it rather
  than returning to Design.
- [x] Step 5 (Write the plan): DONE — `superpowers:writing-plans`' task structure applied under
  this cycle's overrides (path `docs/development/plans/<date>-<slug>-plan.md`, no executor
  header, no end-of-plan question). 47 tasks, each with exact files, interfaces with signatures,
  ordered TDD steps, a DoD with concrete values, and a rollback.
  look-back: did I do anything twice — yes, deliberately: T15–T46 LIFT the cancelled plan's task
  bodies with their recorded amendments instead of re-deriving them (the design's own order), and
  the amendments (three migration namespaces, four guard construction sites, 31 `force_uz` sites,
  the dev session workdir) are folded INTO the bodies so the executor never reads a stale line.
- [x] Step 6 (Self-verify the written plan): DONE — the `## Self-verify (gate — Plan)` block is
  appended with every item PASS or N/A, including all eight named gates. Mechanically re-checked,
  not asserted: 47 `### T…` headings with no gap and no duplicate; zero `<!--APPEND-->` sentinels
  left; zero placeholder strings; zero blank lines between bullet items (`markdown-style.md`);
  the reused-component table counted (18) against the claim; the RED-fixture probes RUN and their
  outputs pasted.
  look-back: what did the pass CATCH — two real defects. (1) T31's allowlist assertion referenced
  «its T13 size», which is undefined if T10's probe kills T13; reworded to «the size it had when
  this task started». (2) T13 needed `GroupSender.send_rich_message` to satisfy the lab
  transport lock, and the file was missing from its file list — added, with its dry card. Also
  added T12's transport/access paragraph (a DM, so the group budget and the lab transport lock
  do not apply, and the handler inherits the existing router's access layer).
- [x] Step 7 (Test scope): DONE — `uv run pytest tests/` is the one canonical command, stated in
  §0.4 and in §6's per-task run norm; every task's DoD requires it green before its commit.
  look-back: no enumerated subset appears anywhere in the plan (the retired trio was the exact
  trap `testing.md` §1 warns about).
- [x] Step 8 (Finish): DONE — this ledger · the plan committed · the hand-off updated to
  `NEXT: Execute` with the 47-task count, the two gates and the Fable-session note · the backlog
  row re-aimed · the owner told the task count in chat so the split decision is his.
  look-back: commit order kept honest — plan first, its sha into the hand-off, hand-off second;
  the ledger rides the finish commit so the gate can read it.
