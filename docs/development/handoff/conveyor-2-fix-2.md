# Hand-off — conveyor-2-fix-2 (group dialog — the F2-53 mechanism)

**Backlog row:** `docs/development/backlog.md` → medtrack → "conveyor-2-fix-2".
**Design:** `docs/development/plans/2026-07-24-conveyor-2-fix-design.md` (§4.0 standards ·
§4.2 fix-2 detail · §4.6 reconciliation · §4.7 riders R1–R3).
**Plan:** `docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md` (THE spec for
Execute — 16 tasks, verbatim tests + texts; follow it task-by-task).

## Checklist
- [x] Plan · commit `5f02654b`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
fix-2 «group dialog» — the eight F2-53 points become the engine contract (questions
buttonless; ONE final message with a single blue «Подтвердить», no cancel; button lifts
when someone writes after it and returns when the re-judged turn changes nothing; albums
never carry the button; bot messages in groups are NEVER deleted — ✏️/◀ and
delete-at-press RETIRE). Satellites: F2-12 `[[REPLY:#id]]` marker · F2-45 speech
composer (SpeakerRole icons) · F2-49 (VERIFIED existing — no build) · F2-52 reply-on-file
seams (`[#id]` lab line tags) · F2-61 service-message cleanup · F2-06 `DONOR_ANSWER`
kind + unknown→CLARIFY default.

## LOCKED decisions
- 5 phases, order rails → group dialog → lab board → doctor delivery → manager+cases
  (owner «5 давай», 2026-07-24) — never re-litigate the slicing.
- ONE design serves all phases; a new Design session only on a genuine decision hole.
- Belt escalation contract: silent in-turn retry → still unbacked → exactly ONE
  error-topic page. Never page-first, never a stream.
- Groups get NO thinking placeholder (F2-47, fix-1) and now NO cancel affordance at all
  (F2-53 §3): a pending confirm ends by ✅, supersede, or the expiry sweep.
- Riders R1–R3 bind: the Plan carries ALL tests/texts verbatim (DONE — Execute
  implements against them, never re-authors); contradiction-first sweep before touching
  any brain-adjacent rule; `BELT_ROWS`/`_BRAIN_TEXT_SITES` are LIVING tables (plan T13).
- Brains change ONLY at the Conveyor-5 polygon; fix-2's contract texts are pre-written
  VERBATIM in plan T14 — copy them into the case bank, do not re-word.
- `can_delete_messages` is GRANTED in all 3 groups (live `getChatMember` 2026-07-24);
  `forum_topic_created` is API-undeletable — excluded by design.
- Plan clarify decisions (see the plan's Clarify log, 13 rows) are SETTLED — notably:
  lab relay speaker = 🔬 + lab name (operators have no name column, mig 019); lab
  confirm previews stay text-only; restore fires on POSTED/SILENT only; reply targets =
  ids the prompt exposes; `board_service._post` flips to `parse_mode="HTML"`.

## SCOPE of next step (Execute)
Invoke `dev-execute`. Implement plan T1→T16 IN ORDER (T4/T5/T8/T11/T12 are [P]-safe),
one commit per task, TDD exactly as written: T1 SpeakerRole→libs · T2 speech composer ·
T3 five relay sites · T4 REPLY marker · T5 `libs/flows/group_confirm.py` + GroupSender
params · T6 engine · T7 runners · T8 donor_answer · T9 press retirement · T10
propose_relay shape · T11 service cleanup · T12 doctor lift via GroupSender · T13
registries · T14 case bank · T15 knowledge-sync · T16 final gate.

## READ-FIRST
1. The PLAN in full — it is zero-context and carries every test verbatim.
2. Design §4.2 + §4.6 (what the old proposal-card world loses) — background only; the
   plan supersedes it for mechanics.
3. `others/acceptance/conveyor-2/conveyor-2-fix.md` §§F2-53 (+доп 1–3), F2-12, F2-45,
   F2-61, F2-06 — the owner's verbatims behind each task.
4. `.claude/skills/dry/cards-libs-flows.md` + `cards-libs-telegram.md` — the cards T2/T5
   extend (card updates ship in the SAME commit as the component).

## GOTCHAS (inherited + new from the Plan session)
- **Three repo gates fire on ordinary work; run them EARLY** after creating
  `libs/telegram/speech.py` / `libs/flows/group_confirm.py`:
  `pytest tests/tooling/ tests/test_skill_size_drift.py tests/test_rule_guards_drift.py`
  + `uv run python -m tooling.dry.symbols.build_symbols` (own commit with the card).
- `brain_dialog.py` sits at 936/1000 lines — ALL new machinery goes to `group_confirm.py`
  (plan constraint); do not inline.
- Marker parse ORDER is a contract (value markers FIRST, CONFIRM LAST — F2-16); the
  REPLY split slots between PHOTO and CONFIRM (plan T4).
- `test_runner.py::_container_with_bot` must gain
  `proposals.pending_for_topic.return_value = []` BEFORE wiring lift/restore, or every
  existing runner test iterates a MagicMock (plan T7 step 1 note).
- `test_confirm_commit.py`: `_mocks()` gains a `"sender"` GroupSender mock + `_Deps` a
  matching `@provide`; DELETE the two delete-at-press tests the plan names — they pin
  the retired world.
- `test_speaker_role_vocabulary_is_pinned_to_the_enum` iterates the ENUM — T1 must scope
  it (`- {SpeakerRole.LAB_OPERATOR}`) or it goes red against the doctor brain.
- The lab parse-mode drift-lock (`test_card_parse_mode_boundary.py::
  test_plain_sites_stay_none`) counts `parse_mode=None` per file — T3's `_post` flip
  updates the count in the SAME commit.
- `TelegramForbiddenError(method=..., message=...)` ctor — verify against an existing
  raiser (`grep -rn "TelegramForbiddenError(" tests/`) before copying plan T11's test.
- Restore re-edits a fresh confirm's own markup → Telegram «message is not modified» —
  DEBUG-suppressed by design (plan T5 helper), never a WARN.
- mypy: `bot.send_photo(photo=..., **common)` with `dict[str, object]` needs
  `# type: ignore[arg-type]` (plan T5 code carries them).
- The engine's group sends ride `GroupSender`; `TelegramRetryAfter` stays ITS alone; no
  hand-rolled retries (`libs.telegram.transient_retry` card).
- Root conftest runs `stamina.set_testing(active=True)` — retry-behaviour tests wrap in
  `with stamina.set_testing(True, attempts=3):` (inherited; unlikely needed this phase).
- Comments cite F2-xx ids or shas, never design sections (repair 148).
- T14 case-bank texts contain `<sha>` placeholders — fill with the REAL T6/T7 short-shas
  at copy time.
- Dev stands may hold in-flight old-style ✅/✏️/◀ proposals at deploy — drain/expire
  them (dev op, no code; design §4.6).

## NOT DONE / residual (mandatory)
- Nothing of Execute is started — Plan produced the plan document only; zero production
  code touched (`git show 5f02654b --stat`: plan + ledger only).
- UZ half of the blue button label («Tasdiqlash») is PROPOSED, not owner-confirmed —
  flagged 🟡 in the session report; Execute ships it as planned, owner veto is a
  one-line template edit later.
- Inherited residuals at OTHER phases (unchanged): F2-21's ✅ confirm path still builds
  `BrainTurnDeps` without `group_sender` (five-dep cap — slot: fix-4); doctor fallback
  string RENDER — fix-4 by design.
- journaled observations this (Plan) session: 0 — no estate defect tripped (stated
  honestly).

## Self-review (mandatory)
- MISS caught late: the first plan draft carried three contract-sketch tests against
  unread harnesses — repaired at the §6 gate only after reading the four fixture files;
  reading test harnesses belongs in §1, not §6 (habit for the next Plan).
- The C26/F2-49 seed risk resolved to «already built + tested» — the fix-2 Plan's only
  scope reduction; recorded as clarify 11 with file:line + test evidence.
- TIME leak: writing the ~2170-line plan in one Write then patching four sections;
  drafting task-by-task after the harness reads would have been one pass.

## NEXT
Execute — invoke `dev-execute` → implement
`docs/development/plans/2026-07-24-conveyor-2-fix-2-plan.md` T1–T16, one commit each.

## OUT of scope
- Phases fix-3..fix-5 (backlog rows); any `ai/**` brain edit (polygon-only; T14's case
  bank is the carrier); the Sonnet→Opus builder switch (F2-17, Conveyor-5); F2-69's six
  deferred topics; DM surfaces (F2-37 is fix-5); card/inbox renders of relayed speech
  (fix-5 sweep).
