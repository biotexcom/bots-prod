# Ledger — conveyor-2-triage-buttons (f8) Design session, 2026-07-17

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (four owner protocol packs + map row + ordered
  fixes); full chain run.
- [x] Step 2 (Appetite): DONE — one working day; Discover capped to local code + protocol
  mapping (no open solution space to research wide).
- [x] Step 3 (Discover): DONE — web agents SKIPPED (0 launched; stated reason: every WHAT
  is owner-LOCKED in the hand-off protocol blocks; the only external surface is the
  Telegram Bot API). External-dependency checks at authoritative source: bot delete
  limits — own group messages deletable at ANY age, the 48 h cap binds user messages
  only (`telegram-features/references/messages.md` permission matrix, opened + quoted;
  corrected the hand-off's DELETION item 6 claim — process-observation appended);
  `ReplyParameters`/media-group semantics (same skill). No paid/cloud dependency added;
  no spike needed (no unproven external capability — vision classify + hash dedup are
  shipped in-repo code, read at source). Local code read IN FULL: parent design
  §0/§4.17/§4.19/§4.23 · `observer.md` · `verdict.md` · `topic-turns.md` ·
  `general-board.md` · f7 git narrative `882207d2..8b283c1b` · `decision_rights.py` ·
  doctor+lab dialog handlers/runners · `brain_dialog.py` · `topic_turns.py` ·
  `observer_proposals.py` · `relay_executor.py` · `mcp_tools_observer.py` · both board
  `render.py` + `__init__.py` · `topic_group_guard.py` · `intake_batch.py` ·
  `lab_intake_service.py` · `intake_render.py` · lab `templates.py` + board
  `handlers.py` · `claude_banners.py` · `observer.py` templates · `1-observer.md` +
  doctor-operator `CLAUDE.md` · `files/repo.py` · `vision/classifier.py` · PLAYBOOK
  §Fresh-session re-run · `scheduled_jobs.py` job map · poller retry constants.
  Reuse gate: `dry` skill + both card shards + `docs/system/dry-registry.md` read;
  `tooling.dry.probe.reuse_probe` run scoped to `apps/doctor`/`apps/lab`/`libs`
  (report pasted in design §New components/concepts; 0 duplicate families in-area).
  Reuse verdict (design §2): extend `libs.flows.observer_proposals` +
  `libs.flows.topic_turns` + `libs.telegram.group_sender`; compose
  `libs.vision.classifier` + `libs.files.repo`; extract the twin board renders to
  `libs/` (PLACE rule 2); build new `delivered_refs` (no catalog neighbour — shape
  fixed by parent §4.17-A5).
- [x] Step 4 (Define): DONE — design §1 (context · drivers · success · out-of-scope).
- [x] Step 5 (Clarify): DONE — four open points (R1 slice · R2 wordings · R3
  program-switch fate · R4 General relay recipients) presented to the owner in chat and
  ALL resolved 2026-07-17 (design §3.1 records the resolutions; R4 = owner revision of
  the draft rule).
- [skip] Step 6 (Brainstorm): SKIPPED — no open solution space: the WHAT is owner-LOCKED;
  only three 2-option HOW choices remained, each decided with stated reason in design §2
  (`superpowers:brainstorming` therefore not invoked).
- [x] Step 7 (Decide): DONE — weighted matrix not applicable (no ≥3-option decision);
  the three 2-option calls carry their reasons in design §2.
- [x] Step 8 (Grill): DONE — `pre-mortem` skill invoked in design-grill mode (ritual
  skipped per dev-design §8); design §5: 8 failure causes + red-team + inversion +
  prerequisite feasibility, then a second catalogue pass added items 9–11
  (string-vocabulary drift · dual cleanup homes · FACTS-evidence best-effort).
- [x] Step 9 (Write the doc): DONE —
  `docs/development/plans/2026-07-17-conveyor-2-triage-buttons-design.md` (§1–§7 + §New
  components/concepts; 33 numbered changes; three-phase map; supersession record;
  placement decisions follow drift-locked precedents cited in-doc).
- [x] Step 10 (Self-review): DONE — design §6 (fixes recorded: QUEUED-line ambiguity,
  lab owner-bypass scope).
- [x] Step 11 (Finish): DONE — owner APPROVED in chat 2026-07-17 (R1–R4); this ledger;
  hand-off rewritten for ф8а `conveyor-2-press-protocol` with `NEXT: Plan`; backlog
  rows re-sliced; commits pathspec-scoped.
