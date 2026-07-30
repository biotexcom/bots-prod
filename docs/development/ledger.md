# Step ledger — conveyor-2-fix-3 POST-WORK (2026-07-30)

Deliverables: the three Post-work commits on `master` — `c4ba14a58` (gate fixes),
`1c3dc39c6` (six-reviewer triage), plus this close-out docs commit. This file
REPLACES the fix-3 Execute ledger (that copy lives in `git log` at `cebeb28cf`).

## Step ledger

- [x] Step 0: DONE — full `uv run pytest tests/` → 8386 passed, 7 skipped, 1 xfailed
  (matches the Execute gate). Anti-reward-hacking read over `b9adbad27..HEAD -- tests/`
  (+3246/−1744): every deleted assertion maps to an owner-locked feature deletion
  (T4 confirm machinery, T6 lab note, T12 retired layout, T17 instruction posts,
  T18 General arm); no weakened assertion covers live code. look-back: I re-checked
  the two foreign commits (`a2a0a8baf`/`f6da344f2`) are backlog-docs only before
  treating the range as the phase's own; what I missed here was a THIRD importer of
  the formatter I later moved (grep truncated by `head`) — caught at step 6 and fixed.
- [x] Step 1: DONE — ruff clean (1 EOF reformat, `producer.py`); mypy exit 0 over all
  115 changed files AFTER fixing the three long-standing `libs/vision` google-genai
  errors for good (`contents: list[types.PartUnion]` — `transcribe`/`classifier`/
  `gemini_reader`, vision tests 67 passed). look-back: the first two annotation
  attempts bounced off list invariance; the fix that landed matches the stub's own
  accepted alias, not a cast.
- [x] Step 2: DONE — `/db-audit` TRIGGERED → clean (2 ADD-only `IF EXISTS` drop
  migrations with §19 preconditions stated in-file; new queries index-served; no
  service-layer SQL). `/mock-sync` NOT triggered (evidence: the three added `bot.*`
  methods all routed in `tests/mock_server/server.py:166-174`). `/e2e` TRIGGERED →
  wrote the owed lab→manager mirror scenario proof (`test_mirror_repaint_e2e.py`,
  2 tests, RED-proven by reverting the harness wiring; harness `lab_sink` now
  carries the real `MirrorService`); 70 scenario tests green. `/perf` TRIGGERED
  advisory → no findings (ruff PERF clean over 60 prod files; the mirror path is
  human-frequency with slots/frozensets). Doc templates TRIGGERED → `user-template.md`
  READ IN FULL (Execute's owed debt) and its gate caught REAL drift: both lab manager
  skills still described the retired card — `lab-general-board` (states, captions,
  no-show-buttons claim, cancelled state missing, 2 ghost strings) and `lab-intake`
  (retired progress-header table §6/§8 + description) — synced verbatim to
  `templates.py`, UZ byte-checked incl. `25 iyul` from `format_day_month`.
  look-back: the skill drift proves the retired-caption sweep phrase list missed
  «natijani kutyapmiz» — recorded in the report, not silently absorbed.
- [x] Step 3: DONE — dry gate GREEN: canary hit, jscpd 42 pairs / 0 new / 6
  rule-of-three radar, all size ratchets OK, symbols `--check` OK. delta read:
  0 new symbols, 0 card candidates; 1 unstamped module (`card_dates`) report-only.
  Probe cross-check recorded: `kpi record hit` (runs 58 → hits 17, misses 1).
  Hatches: no growth. Do-or-drop: the one `### dry` row is 2 days old — kept.
  look-back: I re-ran the gate rather than reusing T21's output — the delta had to
  be MINE, not the Execute session's.
- [x] Step 4: DONE — 8 new property tests (merge invariants ×3 · progress-bar ×3 ·
  MRZ candidate-line fuzz ×2), all green; manual mutation analysis planted 4 mutants
  in the phase's key predicates (merge survival, bar floor, mirror dialog-guard,
  came-gate) — 4 killed, 0 survived, all reverted (`git checkout` verified).
  look-back: M3's kill evidence was cut off by `tail` on the first run — I re-ran it
  in isolation rather than inferring the 4th failure.
- [x] Step 5: DONE — complexity avg A (3 pre-existing E-rank enumerations pinned by
  the C901 ratchet 34/34 — recorded, split rejected as enumeration-scattering);
  dead code: `format_candidate_state_lines` (the hand-off's question) ANSWERED by
  deletion → moved to `tests/.../state_line_helper.py`, prod dropped; vulture's
  `icon_color` = Protocol-signature false positive; bandit clean; pip-audit no known
  CVEs; gitleaks over all 32 phase commits — no leaks; tighten-types (owed): strict
  mypy clean on new modules, only sanctioned `Any` (jsonb payloads); try-except
  (owed): 13 added try blocks, all narrow except 3 justified supervisor/sweep
  catches, each paging the topic. look-back: the deletion initially missed
  `test_formatting_s18.py` (head-truncated grep) — repaired at step 6; the honest
  lesson is grep-for-consumers without `| head`.
- [x] Step 6: DONE — 6 reviewers dispatched on the explicit sha list (sonnet,
  read-only in shared tree, mutators in worktrees with `PG_TEST_NS`), findings
  triaged per receiving-code-review, fixes in `1c3dc39c6`: CRITICAL dialog-screen
  guard armed (`session` REQUIRED + 4 call sites + pin test); press sync-loop
  exception boundary; per-send anchor lock (RED-proven race test); doctor-sink
  mirror parity; `TelegramServerError` completes every file_send degrade catch;
  PDF render → `asyncio.to_thread` ×2; download stamina retry ×2; `_optional_list`;
  stale `NOT_DISPATCHED_YET` reworded; `Screen` Literal + `MrzChecksPayload`
  TypedDict; dead `card_line` deleted; 6 comment-rot sites cured; simplifier's 3
  changes harvested by patch; test-analyzer's 7 gaps closed + false-green repaired.
  Pushed back with reason: mirror `payload` param removal (uniform hook signature
  wins), watchman loop merge + fire-and-forget abstraction (house idiom), the
  send_service gather-helper (wrong-abstraction risk). Worktrees removed, zero
  `agent-*` copies. look-back: I held every shared-tree edit until the last
  read-only reviewer finished — the one rule from the retro I nearly broke when the
  critical landed mid-wait.
- [x] Step 7: DONE — fresh full `uv run pytest tests/` → **8405 passed, 7 skipped,
  1 xfailed** (19 net new tests); ruff check + format clean; mypy exit 0 over every
  changed file (measured with the exit code of mypy itself, not the pipe tail).
  look-back: the first step-7 run caught two straggler reds (the reworded-refusal
  test and the shard drift-lock) — both fixed before claiming green, never around.
- [x] Step 8: DONE — `1c3dc39c6` (38 files, +605/−236) with the full triage story;
  `c4ba14a58` committed at the step-6 pre-dispatch gate carries the step-1..5 fixes
  (26 files, +491/−203). No `.env`/secrets; shards regenerated pre-add both times.
  look-back: I re-read `git status` before each add — the only surprise was staged
  shard regen from the dry gate, which belongs in the commit anyway.
- [x] Step 9: DONE — citation-sweep: design+plan+hand-off → 0 live citations (hits
  = the deleted trio itself, the deleted backlog row, foreign-worktree copies, a
  gitignored snapshot); deleted `2026-07-30-conveyor-2-fix-3-design.md` +
  `...-plan.md` + `handoff/conveyor-2-fix-3.md` + the backlog row (single-phase
  design — this was its last phase); orphan sweep: every remaining handoff/plan is
  backlog-referenced, zero orphans; worktree-branch sweep: merged
  `worktree-backlog-obzvon-dedup-seed` removed + branch deleted, UNMERGED
  `worktree-seed-add-existing-to-potential` (9 obzvon-add-dedup seed commits) kept
  → owner-proposal line in the chat report; no next phase to seed (obzvon-add-dedup
  starts un-seeded per process.md rule 1; Конвейер-5 is the owner's own polygon);
  new `### dry` row records the download-retry rule-of-three + FileKind alias;
  selfheal journal: repair 230 (gate-friction — `pytest` needs the `uv run` prefix
  the canonical command omits); no feature retired → no spec deletion.
  look-back: I re-checked the DEPLOY NOTES before deleting the hand-off — the
  owner-corrected note says nothing needs a deploy-time action, so nothing is lost
  with the file; the unmerged seed branch is the one thing that MUST outlive this
  close, and it does, by name, in the owner report.
