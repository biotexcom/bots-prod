# Ledger — conveyor-2-group-engine (ф5а) EXECUTE session 2026-07-15

Deliverable: all 16 plan tasks implemented, TDD, one commit per task (T1 `f50b80fd` · T2 `ccac7120`
· T3 `30022397` · T4 `7fcf6e05` · T5 `b8319fed` · T6 `5fe5534c` · T7 `8e02b023` · T8 `95f1e907` ·
T9 `4bf1cfd1` · T10 `b3cfa129` · T11 `96825d54` · T12 `037ca809` · T13 `89f08651` + owner-directed
`ac531983` · T14 `99f02eea` · T15 `d4a30dcf` · T16 `d4f52694`) + a DRY-gate reconciliation
`ec0c729f` + 5 plan amendments committed the moment reality diverged.

## Step ledger
- [x] Step 1 (Start — superpowers:executing-plans): DONE — plan read IN FULL (1868 lines incl.
  Clarify log 1–30 + Global constraints), critical review noted the T6→T7/T8 transient states and
  honored them; `git log` checked (HEAD `69a7cb15`, no Execute work existed); test-PG container
  verified up; 16 todos created and driven to completed.
- [x] Step 2 (Each task — TDD): DONE — every task ran RED → GREEN → commit; RED evidence per task
  (e.g. T1 `AttributeError` then strategy mismatch; T2 ImportError; T11 PROBE2 2-calls; T14
  drift-lock naming exactly the 7 unmarked modules). No 3rd-duplicate extraction was needed beyond
  the planned `REBUILD_LINE` promotion to `libs/flows/topic_turns.py` (doctor+lab share it without
  a cross-app import). New public symbols carry one-line docstrings (W4 gate green in `ec0c729f`);
  `topic_turns` names checked against the dry glossary (`queue_key_for`, `build_*_runner`).
- [x] Step 3 (Verify before claiming): DONE — every task's proving command ran fresh; the FINAL
  full-suite proof ran with `set -o pipefail` and its own exit code read: `pytest tests/` →
  `6727 passed, 1 xfailed` (pre-existing), exit 0, 2026-07-15. Two surprises went through
  systematic debugging: the xdist-only E2E failures (root cause: commit-race + `created_by` is an
  event-row column, not a payload key) and the rebuild-loop (root cause below, Step 5).
- [x] Step 4 (Checkpoint commits): DONE — 18 work commits on master, each single-purpose with
  explicit pathspec in BOTH `git add` and `git commit` (hook-enforced separate calls); the two
  parallel-session files were never named.
- [x] Step 5 (Divergence → plan first): DONE — 5 plan amendments, each committed BEFORE the code:
  `9174bd49` (T1: `dp.fsm.strategy`, not `dp.fsm_strategy`), `67813300` (T6 bridge awaits
  run_topic_turn; `_deps` moves in T6), `8016782f` (T8: the citation directive lands with the
  schema key — the brain-contract test couples them), `d1ad7aa3` (T13 OWNER-DIRECTED: SpeakerRole
  enum EN +owner; English-only brain instructions), `3b6ab283` (T15: the rebuild probe must be
  `size > len(batch)`, not `size > 0` — an E2E-caught PLAN defect, fixed in both runners).
- [x] Step 6 (Self-audit + doc skills): DONE — `tighten-types` pass: `mypy --strict` over all 32
  changed source files → `Success: no issues found` (no weakening found; new types already
  frozen/enum/`| None`). `try-except` pass: every new catch audited — all are boundary/supervisor
  catches logging `logger.exception` → error topic; narrow suppresses are `TelegramBadRequest`-only
  or parser APIs; no by-catch, no changes needed. NOT a mechanical-move phase → `/prove-pure-move`
  n/a. Doc skills INVOKED via the Skill tool: `dev-ai-brain` (T13 — doctor `1-verdict.md` +
  `CLAUDE.md`, lab `CLAUDE.md`, token pins, 3 probes; plus the owner-directed English/enum pass
  `ac531983`) · `dev-system-spec` (T16 — `verdict.md`, `core.md`, NEW
  `docs/system/libs/flows/topic-turns.md` + floor-list row, both logging registries) ·
  `dev-manager-skill` NOT invoked — deliberate skip, nothing manager-visible changed (design §4.13,
  recorded in T16).
- [x] Step 7 (Finish): DONE — suite green (Step 3 evidence), this ledger written, hand-off updated
  to `NEXT: Post-work` + backlog row synced, 4 process-observation rows appended this session.
