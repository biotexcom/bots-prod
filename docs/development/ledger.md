# Ledger — vision-speed · PLAN (2026-07-31)

Session model Opus 5 + xhigh (matches `agent-models.md`: "Plan / Execute (code against ready
decisions)"). This file REPLACES the obzvon-add-dedup Post-work ledger of the closed phase
(that copy lives in `git log`, `1d7b810b9`). Subagents were NOT used — `process.md` forbids
them for the WORK of Plan, and none of the closed exceptions applied.

## Step ledger

- [x] Step 1: DONE — read in full, never skimmed: the design
  (`docs/development/plans/2026-07-31-vision-speed-design.md`, 426 lines) · `CLAUDE.md` +
  every auto-loaded rule · `handlers-potential.md` (path-scoped, loaded on the first
  `apps/potential` touch) · the SOURCE the plan changes — `libs/vision/{route,prompt,
  gemini_reader,reader}.py`, `libs/llm/engine/{claude_process_manager,claude_runner,
  document_reader,normalizer_surface,redis_session_store}.py`, `libs/llm/mcp/{registry,
  tools/read_file}.py`, `libs/flows/{brain_dialog,brain_markers,group_confirm}.py`,
  `libs/telegram/{media_albums,dm_files,file_send,llm_message}.py`, `libs/files/capture.py`,
  `libs/middleware/dialog/content_filter.py`, `libs/providers/{vision,__init__}.py`,
  `apps/potential/{mcp_producer_tools,mcp_producer_messages}.py`,
  `apps/potential/{repositories/passport_repo,services/passport_service,services/
  advisor_context,providers/normalizer}.py`, the producer dialog, the lab download +
  passport-photo sources, and the four brain files — plus the tests that pin each
  (`test_route`, `test_doc_type_vocabulary`, `test_claude_process_manager`,
  `test_normalizer_brain`, `test_brain_corpus_integrity`, `test_mcp_producer_tools`,
  `test_producer_dialog`, `test_think_hard`, `test_content_filter_drift`,
  `test_migrate_fresh_db`, `test_size_ratchets`, `test_rule_guards_drift`).
  look-back: I re-checked what I had NOT opened before writing — the doctor dialog's media
  path and the content filter itself. That second look is what caught Clarify C3 (the filter
  is private-chat-only, so the design's lab blast-radius reasoning, while landing on the
  right answer, rested on the wrong mechanism). What I nearly missed: `handlers-potential.md`
  is path-scoped, not auto-loaded from a cold start — it arrived only when I first read an
  `apps/potential` file.

- [x] Step 2: DONE — skill checklist + audit trail written into the plan's own table. READ in
  full: `python-idioms`, `error-handling-patterns`, `structured-logging`,
  `python-testing-strategies`, `async-python-patterns`, `postgres-patterns`,
  `telegram-features`, `python-design-patterns`, `python-layered-architecture`,
  `redis-patterns`, `mock-telegram-server`, `test-quality`, `dry` (SKILL + all 11 shards),
  `harden-skill` templates. SKIPPED with proof: `fastapi-patterns` (no `APIRouter` in any
  touched file), `python-performance` (no hot loop — the win is I/O placement),
  `docker-patterns`/`docker-networking-images` (no compose change), `tighten-types` /
  `try-except` (Execute-time audit skills by dev-plan §2).
  look-back: I did NOT answer a single library question from memory — every SDK/genai claim
  in the External-API ledger is a command whose output I read. The one place I could have
  fooled myself is the `error_max_turns` literal: it lives in a COMMENT, so I wrote that
  weakness into the plan and into the test's own docstring rather than selling the grep as
  a strong guard.

- [x] Step 3: DONE — External-API ledger filled and cited for `claude-agent-sdk` 0.2.95
  (version via `uv run python -c …`; `ResultMessage` fields read at `types.py:1145-1167`;
  the subtype literal at `_internal/query.py:335`; the result-reaches-the-stream proof at
  `_internal/query.py:297-322`; `max_turns` → `--max-turns` at `types.py:1653` +
  `subprocess_cli.py:259`), `google-genai` 2.10.0 (`GenerateContentConfig.temperature`
  probed live; native retry already wired in `libs/llm/gemini/client.py` and registry-pinned),
  aiogram (`get_file`/`download`/`send_media_group` in live use; `bot.download` proven OUTSIDE
  the session retry middleware) and stamina (`retry_context` in live use, disabled in tests).
  Catalog check: all 11 `cards-*.md` read in full, symbol shards grepped, the reuse probe
  re-run with its output pasted into the plan; nearest neighbours named; the one deliberate
  non-merge (the lab's local-Bot-API `_download`) recorded with its tripwire reason.
  look-back: the probe returning "0 families" is not proof of absence — so I ALSO hand-read
  the four cards nearest each new concept (`libs.vision.prompt`, `libs.telegram.media_albums`,
  `libs.telegram.transient_retry`, `libs.flows.group_confirm`). The transient-retry card is
  what told me the download wrap is legitimately outside the session middleware, which is the
  whole justification for T7 existing at all.

- [x] Step 4: DONE — re-reviewed the design for completeness and closed 14 gaps in the
  Clarify log, four of them real defects in the design's own text: the migration number
  (006 is taken → 011), `passport_photo_source.py`'s home (`apps/lab`, not `apps/potential`),
  the content-filter blast radius (private-chat-only — the "latent lab unblock" does not
  happen), and the double edit of one tool description (§4.3 + §4.4 → one edit, in T3). Also
  answered at Plan rather than left to the executor: the DI cap arithmetic (5 = at the cap,
  legal, no bundle), the read_file mime derivation, the timezone-rule question (no row owed),
  the rules-door question (no rule file is touched at all), the `ai/**` authorization, the
  citation-dangling risk of the deleted rule, and mock parity for photo albums (already
  covered). None of these makes the DESIGN wrong — they are its blanks — so I did not return
  to Design.
  look-back: I asked myself what the executor could still guess at, and the honest answer was
  "which of the two tasks owns the tool description" and "what to do when `row is None` on
  the press path" — so both got their own Clarify rows (C4, C14) and explicit code.

- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-07-31-vision-speed-plan.md` via `superpowers:writing-plans`
  (task structure + bite-sized TDD + No-Placeholders only; the cycle overrides its save path,
  drops the executor header and asks the owner nothing). 13 tasks, each with exact files,
  interfaces, full test code, run commands, expected failure text, a Definition of Done and a
  risk/rollback line; plus the context briefing, global constraints, norms, the 14-row
  clarify log, the task graph and the spec-coverage map.
  look-back: I re-counted the tasks against the design's 12 change rows and found №7 is two
  deliverables (the helper and the video path) that a reviewer would judge separately — so it
  became T7+T8 rather than one fat task. The knowledge-sync task names its templates per
  file, because a bare "sync the docs" is exactly the placeholder that burned fix-3.

- [x] Step 6: DONE — self-verified the WRITTEN plan with fresh eyes, one todo per gate; the
  `## Self-verify (gate — Plan)` block is appended with all 16 items PASS (none N/A, none
  left unticked), including the eight named gates. Fixed during the pass: a stray
  non-English character in a doc snippet, and the RED-FIXTURE claims were upgraded from
  "reads red" to PROVEN red by four live probes (route, passport-date keys, photo marker,
  and the engine amnesia reproduction).
  look-back: the gate I nearly waved through was BLAST-GREP — I had checked the DI graph and
  the migration count but not the ratchets or the boundary guards. Going back for them is
  what surfaced `test_file_send_guard` and `test_dry_skill` as things T10/T13 must keep
  green. The one I could not fully discharge is the latency SUCCESS CRITERION: a plan cannot
  measure 26 s → 12–15 s, so I said so in the coverage map instead of pretending a unit test
  covers it.

- [x] Step 7: DONE — test scope fixed to the one canonical command, `pytest tests/`
  (`testing.md` §1), stated in the briefing with its Docker prerequisite; per-task loops may
  narrow to the named file, but every done/green claim runs the full suite. No enumerated
  subset is offered anywhere in the plan.
  look-back: I checked that no task's Run line quietly became "the" command — the only
  full-suite runs are T13 step 6 and the Execute close.

- [x] Step 8: DONE — Self-verify block confirmed present and complete; this ledger written
  and staged into the finish commit; the phase hand-off
  `docs/development/handoff/vision-speed.md` created via `dev-hand-off` with `NEXT: Execute`;
  the backlog row re-aimed from Design to Plan-done; committed (pre-authorized).
  look-back: the hand-off did NOT exist when this session started — the Design session wrote
  its design doc but never landed the hand-off or committed it. I checked that before
  assuming the stage, and this session ships both the uncommitted design doc and the missing
  hand-off, so the next session inherits a complete route rather than an orphan file.
</content>
