# Ledger — conveyor-2-fix · Plan session for fix-2 (2026-07-24)

Stage: Plan for fix-2 «group dialog» (F2-53 mechanism + satellites). Deliverable:
`docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md` (16 tasks, verbatim tests +
texts per rider R1). No production code touched this session.

## Step ledger
- [x] Step 1: DONE — read IN FULL: CLAUDE.md + process.md (session start), design
  `2026-07-24-conveyor-2-fix-design.md` (all of §1–§7), the F2 ledger
  `others/acceptance/conveyor-2/conveyor-2-fix.md` (all 1922 lines), and the source the
  phase touches: `brain_dialog.py` (936 ll), `brain_markers.py`, `topic_turns.py`,
  `observer_proposals.py` (982 ll), doctor dialog handlers/runner/media, lab dialog
  handlers/runner/templates, `group_sender.py`, `llm_message.py`, `media_albums.py`,
  `dm_files.py`, `delete_messages.py`, `dialog_collapse.py`, `colored_button.py`,
  `speech`-relevant sites (`relay_executor.py`, `doctor_link.py`, `board_service._post`,
  `mcp_producer_tools` 1130–1580, `mcp_tools_observer` 470–560), `topic_group_guard.py`,
  `service_messages.py`, `decision_rights.py`, `speakers.py`, both registry tests
  (`test_belt_coverage.py`, `test_brain_text_boundary.py`) + the fixture files of every
  test suite the plan edits.
  look-back: what did I miss on the first pass — the test HARNESSES; the first plan
  draft had three contract-sketch tests, caught at §6 and repaired only after reading
  `test_runner.py` / `test_confirm_commit.py` / `test_topic_group_guard.py` /
  `test_general_relay.py` fixtures in full.
- [x] Step 2: DONE — skills READ IN FULL: python-idioms, error-handling-patterns,
  structured-logging, python-testing-strategies, telegram-features (+ references
  messages.md, forum-topics.md service sections), mock-telegram-server,
  async-python-patterns, python-design-patterns, python-layered-architecture,
  test-quality. SKIPPED with proof (recorded in the plan's audit trail):
  postgres-patterns (zero SQL — `kind` column plain text), redis-patterns (no new Redis
  structures), fastapi-patterns, python-performance, docker-*, webapp/js/ios,
  telegram-webapp.
  look-back: the audit trail lives in the plan doc itself, so Execute inherits the
  read/skip reasoning instead of re-deriving it.
- [x] Step 3: DONE — External-API ledger deps verified: aiogram 3.29.1 probed LIVE
  (`uv run python`: ContentType service members, ReplyParameters fields,
  InlineKeyboardButton.style, send_photo reply_parameters, delete_messages signature);
  delete-permission matrix + album/button bounds from telegram-features references +
  the campaign's own live ПРОБЫ 1–7 and the 2026-07-22 Bot API agent check (ledger
  F2-53/F2-61); bot default parse mode pinned at `infra.py:93`. Reuse: all 5 dry card
  shards + registry + symbol shards read; design probe report
  `reuse-probe-2026-07-24.txt` covers every fix-2 concept (sole new concept =
  `donor_answer`, an enum extension of a carded module — no probe re-run).
  look-back: probing the installed aiogram found `CHAT_OWNER_CHANGED`/`CHAT_OWNER_LEFT`
  members the ledger's prose list («смена владельца») needed but the current
  SERVICE_CONTENT_TYPES lacks — memory alone would have shipped the old 12-member set.
- [x] Step 4: DONE — design re-review: ledger-delta sweep clean (newest entries F2-68/69
  = 2026-07-24, both dispositioned by the design); the seed's flagged MISS risk closed
  by evidence — the F2-49 lab-General→manager route EXISTS
  (`handlers.py:421-544` + green `test_general_relay_body_manager_dm_delivers_and_records`);
  found and resolved 13 ambiguities into the plan's Clarify log (incl. the lab
  operators-have-no-name-column fact, mig 019; the SpeakerRole contract-pin collision
  with LAB_OPERATOR; the `_post` parse-mode drift-lock collision).
  look-back: the contract-pin collision (`test_speaker_role_vocabulary_is_pinned_to_
  the_enum` iterates the ENUM) would have been a red Execute surprise — the
  enum-iteration BLAST-GREP is what caught it.
- [x] Step 5: DONE — plan written to
  `docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md` (~2170 lines): 16 tasks,
  dependency graph with [P] marks, verbatim tests + user-facing strings (R1), case-bank
  contract texts verbatim (T14), enumerated knowledge-sync (T15), spec-coverage map.
  `superpowers:writing-plans` invoked for structure; cycle overrides applied (path,
  no executor header, no end question).
  look-back: where did time leak — writing tests before reading their harnesses; the
  T3/T7/T9/T11 test patches were a second pass that reading order would have avoided.
- [x] Step 6: DONE — self-verify gate run in main context: all 16 items PASS (incl. the
  eight named gates); RED fixtures PROVEN by live probes (classify → VERDICT/CONFIDENT;
  observer confirm keyboard = 3 buttons; no `reply_to_id` attr; guard ignores service
  plaques — pinned by the existing green test); CROSS-REFS grepped after final
  numbering (16 task targets + clarify refs 7/8/10/11 verified); PATH-PIN: every cited
  path ls/read-verified, new files marked "create"; BLAST-GREP: dead-symbol consumers
  (10 files), enum-iteration pin, SERVICE set equality test, parse-mode count table,
  keyboard-shape asserts all enumerated with update steps. The `## Self-verify (gate —
  Plan)` block is in the plan.
  look-back: two block claims went stale after the §6 test patches (FRESH-EXECUTOR
  wording, lab strip phrase) — fixed; a gate block written before the fixes it claims
  is itself a drift risk.
- [x] Step 7: DONE — test scope stated in the plan: `pytest tests/` is the canonical
  command (testing.md §1); per-task run commands narrow only for the edit loop.
  look-back: nothing to add — the rule is one line and the plan cites it.
- [x] Step 8: DONE — this ledger + hand-off ticked (Plan · work commit) + backlog row
  synced to `NEXT: Execute`; commits pre-authorized. Journaled observations this
  session: 0 (no estate defect tripped — stated honestly).
  look-back: did I call everything — the one unresolved item is deliberately OPEN, not
  missed: the UZ half of «Подтвердить» («Tasdiqlash») is proposed, flagged 🟡 to the
  owner in the session report and in the plan's clarify 1.
