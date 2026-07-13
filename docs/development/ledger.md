# Dev-cycle ledger — conveyor-2-lab-enrich (ф3) · Execute stage · 2026-07-13

Plan doc: `docs/development/plans/2026-07-13-conveyor-2-lab-enrich-plan.md`. NOT deployed
(whole conveyor-2 waits for the owner's big-bang; cherry-pick blocked by the apps-move).

## Step ledger
- [x] Step 1: DONE — `superpowers:executing-plans`. Loaded the plan in full, built one todo per
  task (T1–T14), confirmed `git log` had no Execute commits yet (last was `57d84ca8` Plan). The
  2 dirty files at session start (`dry-4-research-brief.md`, `tooling/dry/probe/kpi.json`) are
  UNRELATED to ф3 — left untouched, never staged.
- [x] Step 2: DONE — `superpowers:test-driven-development` on every task. Each: wrote the failing
  test IN FULL → ran → confirmed FAIL for the right reason (ImportError / AttributeError /
  TypeError / assertion) → minimal impl → PASS → `/lint` the touched files → commit. Strict-typed
  as-written (`Literal`/`StrEnum`/frozen models, `tuple[str,int,int]` key, `| None` over
  sentinels); narrow-except + stable snake_case INFO events per the plan's shift-left spec.
  DRY-in-flow: extracted `_document_slot_ids` + `_fill_decisions` helpers (slotting), `close_meta`
  single-source close (recorder); the `libs.llm.capture.model`/`.recorder` DRY cards updated in
  T11's commit (CLAUDE.md standing exception 3). Drift-lock T12 mutation-verified (removed a
  `signals.dialog_id` stamp → RED → restored → GREEN). Evidence = the task commits
  `89a7247f`→`8c1b93e3`.
- [x] Step 3: DONE — `superpowers:verification-before-completion` at each task's gate: ran the
  proving `pytest <path>` FRESH + FULL, read output + exit code, claimed done only on that.
  Done-gate `pytest tests/` FRESH twice: the 1st caught 6 cross-task gate failures (noqa ratchet,
  close_for signature, symbol docstring, dry shards, manager-skill Cyrillic) → fixed →
  `6380 passed, 1 xfailed` (25.15s). No piped proving commands. Every surprise root-caused
  (`superpowers:systematic-debugging`): main.py C901 traced to HEAD-latent; the noqa-ratchet
  baseline was read before choosing the fix.
- [x] Step 4: DONE — one small single-purpose commit per green task (T1–T14) + one gate-fix commit
  `33377f05` for the cross-task corrections surfaced by the done-gate. `git log --oneline
  89a7247f..HEAD` is the durable ledger.
- [x] Step 5: DONE — two plan micro-divergences NOTED in the plan before coding: (a) T6 folds the
  minimal `record(blood_type=…)` param declaration in to keep the mypy gate green (T8 adds the
  fire logic); (b) carry-in 2's noqa resolution was REVISED — the noqa-count ratchet forbids a
  new noqa, so main.py uses a complexity-neutral bare exception-safe drain and T5's `apply_slotting`
  extracts `_fill_decisions` instead of a PLR0912 noqa. No silent drift; the design stayed frozen
  (no return to Design). No config/deploy/deps/security file touched beyond the plan's named set.
- [x] Step 6: DONE — self-audit over the whole diff. `tighten-types`: no change — mypy --strict was
  green on every touched file; `finding_entries -> list[dict[str, object]]` matches the established
  JSONB sink-payload boundary (a one-sided TypedDict would diverge from the numeric side). `try-except`:
  no change — the 2 blocks introduced are correct (the `_report_blood` narrow-infra catch mirrors
  `_report_collected`; `_parse_deviations` extended its tolerant external-payload skip with
  `AttributeError` for non-dict entries). No cleanups → suite stays green (from Step 3). **Doc skills
  invoked:** `dev-system-spec` → synced `docs/system/apps/lab/intake.md` (§5 Slot/panels + §9e УЗИ
  storage/AFC seatbelt/анкета/blood + §5а findings/blood hook + `record()` sig) +
  `docs/system/apps/lab/logging-events.md` (`lab_blood_type_verified`/`lab_blood_sink_failed`/
  `lab_sink_blood_written`) + `docs/system/apps/potential/lab-receive.md` + `events-catalog.md`
  (finding entries + `blood_type_verified`). `dev-manager-skill` → synced
  `ai/surfaces/qa-assistant/lab/skills/lab-intake/SKILL.md` (§8a special forms + `⚠️ No follicle
  count` string, UZ byte-matched to code). `dev-ai-brain` → T13 added the four additive
  lab-operator rules (УЗИ reading / donor AFC / blood_type / анкета); brain drift-lock green.
- [x] Step 7: DONE — this ledger + hand-off `NEXT: Post-work` + backlog row updated + committed
  (pre-authorized). 2 process-observations appended (main.py latent-complexity gate tension;
  pre-existing lab-intake skill freshness drift). `/clear` next.
