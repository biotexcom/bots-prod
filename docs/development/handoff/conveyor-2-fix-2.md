# Hand-off — conveyor-2-fix-2 (group dialog — the F2-53 mechanism)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-2".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.2 fix-2 detail · §4.6 reconciliation · §4.7 riders R1–R3).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md` (THE spec — 16 tasks;
carries 10 `**Amended at Execute**` blocks recording every deviation).

## Checklist
- [x] Plan · commit `5f02654b`
- [x] Execute · commit `8d593424` (T1–T16; ten plan-amendment commits interleaved)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-2 «group dialog» — SHIPPED. The eight F2-53 points are now the engine contract:
questions buttonless; ONE final message with a single blue «Подтвердить» (no cancel);
the button lifts when someone writes after a pending confirm and returns when the
re-judged turn changes nothing (POSTED/SILENT); albums never carry the button; bot
messages in groups are NEVER deleted (a passed ✅ STRIPS the pressed keyboard; ✏️/◀ and
delete-at-press RETIRED). Satellites all shipped: F2-45 speech composer, F2-12
`[[REPLY:#id]]`, F2-49 (verified existing), F2-52 lab `[#id]` tags, F2-61 service-message
cleanup, F2-06 `donor_answer` kind + present-unknown→CLARIFY default.

## LOCKED decisions (unchanged from Plan + settled at Execute)
- 5 phases; ONE design serves all. Belt escalation contract; brains change ONLY at the
  Conveyor-5 polygon (T14's case bank is the carrier — appended verbatim with the real
  T6/T7 shas `7f8b5b86`/`36d17a96`).
- Strip dep-budget (Execute): the DOCTOR confirm handler is at the 5-`FromDishka` cap +
  `container.get` shrink-only pin, so its strip is a raw `cb.bot.edit_message_reply_markup`
  (the pre-fix-2 gate pattern; F2-21 GroupSender routing stays the fix-4 residual fix-1
  already deferred). The LAB hard-enforces F2-21 (`test_no_direct_group_io`), so its strip
  MUST use the injected GroupSender — threaded via the `_RelayPress` bundle to stay under
  the arg cap.
- F2-06 default: an ABSENT `[[FACTS:]]` kind stays confident VERDICT (legacy lenient
  default); only a PRESENT-but-unrecognized kind files CLARIFY/unsure. Distinguishing them
  is the precise reading of the owner intent (the E2E `test_two_writers…` proved it).
- `donor_answer`/`LAB_OPERATOR` are engine-added but BRAIN-named only at the polygon; the
  two enum-iteration pins (`test_decision_kind_vocabulary_pinned`,
  `test_speaker_role_vocabulary_is_pinned_to_the_enum`) scope them out until then.

## SCOPE of next step (Post-work)
Invoke `dev-post-work` — the strict sequential quality gate. Nothing to build; verify the
shipped diff. The Execute self-audit (`try-except` + `tighten-types`) already ran clean,
so Post-work's `/lint` → `/test-quality` → `/audit` should CONFIRM, not repair. The
reviewer fan-out owns bug-hunting the whole diff (T1–T16 across 32 production files +
their tests).

## READ-FIRST
1. `docs/development/ledger.md` — the Execute step ledger (§1–§7, per-task commit shas,
   look-backs) — the honest record of what shipped and every deviation.
2. The plan's ten `**Amended at Execute (2026-07-24)**` blocks — each divergence, why it
   was forced (a ratchet/cap/drift-lock the plan's BLAST-GREP under-enumerated), and how
   it was resolved. NOT design holes.
3. `docs/system/apps/doctor/observer.md` + `.../lab/general-board.md` +
   `.../libs/flows/topic-turns.md` + both `logging-events.md` — the T15 knowledge-sync
   (delete-at-press → strip, single button, files-in-confirm, F2-61, lift/restore).

## GOTCHAS (for Post-work's reviewers)
- The two enum-iteration brain-contract pins are DELIBERATELY scoped (LAB_OPERATOR /
  DONOR_ANSWER excluded) — a reviewer flagging "brain doesn't name it" is WAI (polygon duty).
- `record_album_msg_ids` + the `brain_dialog.confirm_keyboard()` alias were DEFERRED from
  T9 to T10 (their last callers lived in T10's `mcp_tools_observer.py`) — the T9→T10
  ordering is intentional so every commit stayed green.
- `_without_album_ids` STAYS (old rows carry `album_msg_ids`; the C8 compare needs it);
  the C8 test now injects the key via raw SQL, not the retired `record_album_msg_ids`.
- The doctor confirm strip is raw `cb.bot` BY NECESSITY (dep budget); the lab strip is
  GroupSender. This asymmetry is correct — each respects its handler's cap/drift-lock.
- 18 repo-wide ruff errors are ALL pre-existing debt in untouched hypothesis/render test
  files — zero in fix-2's 54 changed .py files (`ruff check <changed>` → All checks passed).
- `pytest tests/` = the ONE green command (~30s): 7774 passed / 2 skipped / 1 xfailed.

## NOT DONE / residual (mandatory)
- Post-work not started — this session shipped Execute only.
- Inherited residuals at OTHER phases (unchanged): F2-21's ✅ confirm path builds
  `BrainTurnDeps` without `group_sender` for the DOCTOR (five-dep cap — slot: fix-4; fix-2
  made the strip a raw `cb.bot` edit within that constraint, did not resolve the residual);
  doctor fallback string RENDER — fix-4 by design.
- The 18 pre-existing repo-wide ruff errors (untouched files) are NOT fixed — out of
  fix-2's scope; Post-work's `/lint` runs on changed files only, so they do not block.
- journaled observations this session: 0 — no estate defect tripped. The ten plan
  amendments were all in-cycle deliverables (the door contract: marker + own commit),
  NOT self-repairs, so none is a selfheal journal row.

## Self-review (mandatory)
- MISS: the plan's §-self-verify BLAST-GREP claimed to enumerate hardcoded-inventory hits
  but MISSED five ratchet/pin/drift-lock collisions that only surfaced at Execute
  (doctor_link import lock, the `container.get` pin twice, the noqa ratchet twice, the
  DecisionKind enum pin, the M4 property test, the lab F2-21 `test_no_direct_group_io`).
  Each cost one plan-amendment cycle. HABIT for the next Plan: the BLAST-GREP must also
  enumerate the SHRINK-ONLY ratchets (`test_noqa_counts_do_not_grow`,
  `test_no_container_get_in_business_code`) and per-app F2-21 drift-locks against every
  new dep/arg/strip the plan introduces — not just the enum/count tables it did cover.
- TIME leak: syncing all specs at T15 in one batch instead of at each producing task —
  the doc-sync was one big pass with repeated context re-loads; per-task sync would have
  been incremental (the plan's own T15 structure, worth revisiting for multi-doc phases).
- SIMPLER: T7's `run_turn_with_confirm_lift` + T9's `_RelayPress` bundle are genuine DRY
  wins forced by the arg cap — they made BOTH runners / relay seams read cleaner, not just
  pass the ratchet. A good outcome from a constraint.

## NEXT
Post-work — invoke `dev-post-work` → run the sequential quality gate over the fix-2 diff,
then close the phase (delete plan + hand-off + backlog row, seed fix-3).

## OUT of scope
- Phases fix-3..fix-5 (backlog rows); any `ai/**` brain edit (polygon-only; T14's case
  bank is the carrier); the Sonnet→Opus builder switch (F2-17, Conveyor-5); F2-69's six
  deferred topics; DM surfaces (F2-37 is fix-5); card/inbox renders of relayed speech
  (fix-5 sweep). The pre-existing repo-wide ruff debt (untouched files).
