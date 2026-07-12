# Hand-off — dry-3-fix (repair the dry-3 read-side + deferred review findings)

**Backlog row:** `docs/development/backlog.md` → infra → "dry-3-fix".
**Design:** `docs/development/plans/2026-07-12-dry-3-fix-design-v2.md` (READ FIRST — the
buildable spec, 32 numbered changes) + `2026-07-12-dry-3-fix-design.md` (the SEED —
findings inventory authority; do not re-derive) + the still-authoritative dry-3 pair:
`2026-07-11-dry-3-design.md` (mechanism spec) and `2026-07-09-dry-3-design.md`
(§OWNER DECISIONS, binding).
**Plan:** — not written yet

## Checklist
- [x] Design · commit `fb669a15`
- [ ] Plan · commit ``
- [ ] Execute · commit ``
- [ ] Post-work · commit ``

## WHAT this phase is
Fix the dry-3 read-side: the symbol catalog is blind to methods of every non-service
class (541 dataclass + 135 Protocol methods invisible), plus ~25 verified findings across
gate blindness, probe quality, type design, tooling-internal DRY, docs/language policy
and test gaps. Fire patches shipped in dry-3 (`83ac52cf`); the design v2 §3 is the full
32-row work inventory with fix-or-reject verdicts.

## LOCKED decisions
- dry-3 §OWNER DECISIONS (seed 2026-07-09) remain binding.
- Fire patches (`83ac52cf`) stand; the ONE authorized supersession: 7b loses `--prune`
  (design §2.4) — the check-before-shrink essence is PRESERVED; its order test updates in
  the same task.
- **Owner forks (chat 2026-07-12): Q1 engine = walk ALL non-excluded classes, pydantic
  validators excluded by decorator final segment; Q2 prune OUT of the gate, `--check`
  reds on dead hatches, auto-shrink STAYS; Q3 `tests/tooling/` added to `testing.md` §1
  canonical command (rules edit AUTHORIZED — applied-sync); Q4 `tooling/dry/common/` =
  `paths.py · git.py · ratchet.py · generated.py`, composition, NO ABC.**
- **Design APPROVED 2026-07-12** (delegated finalization); **skill edits №19/№20 and the
  baseline merge №2 are AUTHORIZED — Execute does NOT re-ask.** Owner procedure for skill
  edits: apply per design → skill-creator validation → `/harden-skill` at phase end.
- Merge = delete `tooling/dry/symbols/baseline.json` + `--snapshot`, ONE commit,
  baseline + shards only (~1224 ids; size re-measured after the engine change lands).
- Registry/FEATURES get the gate `--check` determinism tooth ONLY — NO committed-freshness
  suite locks (pre-mortem correction; only shards get the suite lock, W1-aligned).

## SCOPE of next step
Plan session: read design v2 in full → zero-context TDD plan over the 32 rows honoring
the §3 ordering pins — (i) №1+№3+№4 one task; (ii) №2 sized+run after №1; (iii) №16
before №9; (iv) №10 updates the 83ac52cf order test in-task — and the cut line
(№22–24, №25–28 tail; core №1–4, №5–11+30, №16–18 must ship). Skill-edit tasks follow
the owner procedure (edit per design → skill-creator → harden at end). `testing.md` §1
edit is an applied-sync line in the Execute hand-off.

## READ-FIRST
1. `docs/development/plans/2026-07-12-dry-3-fix-design-v2.md` — whole doc; §3 pins + §4
   details are the task source.
2. Seed §2 (`2026-07-12-dry-3-fix-design.md`) — finding context when a §4 detail needs
   its original evidence.
3. `git show 83ac52cf` — the shipped floors/tests the plan must not regress (except §2.4).
4. `tooling/dry/check.sh` + `tooling/dry/symbols/check_new_symbols.py` — the two files
   most rows touch.

## GOTCHAS
- griffe traps (all hit already): `try_relative_path=False` required; use `filepath`,
  never `relative_filepath` (CWD trap); decorated symbols record the FIRST decorator line
  (header-span helper exists); decorator canonical paths may not resolve on aliased
  imports → match the FINAL dotted segment (design §4.1).
- The №4 suite lock changes the daily workflow: ANY new public symbol reds the suite
  until shard regen rides the same commit — deliberate (W1-aligned), red message must
  carry the regen command.
- The merge swallows hatched-but-undocumented symbols into the baseline and their hatches
  become legally dead (0 live hatches today — rule is preventive, design §2.2).
- `xdist_group` is BANNED (testing.md §1/§19) and inert under `--dist worksteal`.
- The hook `require-selfverify.sh` blocks combined stage+commit for plans/ docs (stage
  and commit in SEPARATE Bash calls) and requires a `## Self-verify` block in every new
  plans/ doc (this session hit both).
- 4 dry cards ARE stamped (`be9f6869`) — `CardScope` change is in-memory only, the
  on-disk card format is untouched (design §4.14).
- The blind-scan floors red on "0 undocumented vs non-empty baseline" — the merge MUST go
  through delete + `--snapshot`, never `--shrink`.
- The prod suite command excludes `tests/tooling/` UNTIL №29 lands — sequence the
  testing.md edit before relying on the suite tooth day-to-day.
- Scan roots exclude `tooling/` — the probe/index never see tooling symbols; №16's
  duplication counts came from direct grep, do not expect probe confirmation.

## NOT DONE / residual (mandatory)
- Plan/Execute/Post-work not run — this session produced the design only.
- Ruff D1 count (1668) carried from the dry-3 spike, not re-measured this session — №30
  computes both sides live in the test, and Execute re-measures anyway.
- The `-v2` design supersedes the seed's §1–§2 OPTIONS only; the seed's §2 findings list
  was NOT re-verified line-by-line this session (verified at dry-3 Post-work 2026-07-12;
  spot-confirmed: RU-remnant sites, jscpd pin duplication, parents[N]/git-site counts).
- process-observations rows appended this session: 0 (honest zero — no new rule/skill
  defect observed; the dev-plan RU-line contradiction was already a seed finding, №20).
- /harden-skill × 6 still deferred to phase end (№31).

## NEXT
Plan — invoke `dev-plan` → `docs/development/plans/<date>-dry-3-fix-plan.md` (TDD tasks
over design v2 §3/§4).

## OUT of scope
- No cycle re-gating / CLAUDE.md edits; the ONLY rules edit is the authorized
  `testing.md` §1 line (№29).
- No semantic-search probe source (dry-4 owns it); no `griffe dump` adoption (§7).
- No mass hand-written docstrings for merged ids; no prod `libs/` edits (`empty_registry`
  rejected, design §4.15).
- The WA/obzvon/conveyor backlogs — untouched.
