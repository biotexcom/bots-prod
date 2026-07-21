# Hand-off — selfheal (ф2 Harden reform)

**Backlog row:** `docs/development/backlog.md` → «### selfheal» (bottom section) → "selfheal-ф2 — Harden reform".
**Design:** `docs/development/plans/2026-07-20-selfopt-bootstrap-design.md` (the ONE design for all nine phases; ф2 material: §3-F, §3-E second click, §3-J ф2 guards, D8, D12, D15, D16/D17, D20+D29-C3, D26, D30 row ф2).
**Plan:** `docs/development/plans/2026-07-21-selfheal-f2-plan.md` (READ FIRST at Execute — 18 tasks, T15 = the owner click; T18 = the D31 owner-report rule, appended post-commit with the owner in-chat).

## Checklist
- [x] Plan · commit `f46753e9`
- [ ] Execute · commit `<hash>`
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
selfheal-ф2 "Harden reform" — rebuild `harden-skill` into the machine's repair engine
(D8: SKILL.md spine with world×kind routing + the D20 11-step cycle amended by D29-C3;
7 inserts incl. new `brains.md`; 3 authoring templates absorbing dev-system-spec /
dev-manager-skill / dev-ai-brain; `self-check.md`; DELETE `skills-global.md`), plus the
**rules-gate** (opens the rules door), the **per-repair "own declared file only" write
gate** (the ф2 second owner click), the **ledger per-step self-check (look-back)**, and
the ф1-seeded hook repairs 26/31/32 folded into ONE owner click.

## LOCKED decisions
- ONE design serves all nine phases; no further designs (D30). Do not re-litigate ф1.
- Doors map D18 + circuit breaker D27.1 (`state.doors=closed` — machine repairs stay
  journal-only; the phase itself is owner-supervised construction). Verifier
  independence D29-C3. Advisor policy D26. Naming `selfheal` everywhere.
- Skill edits follow `writing-skills` + `skill-creator` discipline (test wording first,
  probe mandatory); owner's explicit go per governed file — batch the asks as the plan's
  Global constraints say (harden set · dev-*/process.md repoints · the T15 click).
- Plan Clarify decisions (owner may veto — see proposals): the three doc skills are
  DELETED at ф2 (D11 "dissolves", seed 26 covered_by); skills-global.md deleted, its
  no-git recipe compresses into skills.md; look-back applies to ALL stage ledgers
  (uniform gate); promise tokens = uppercase MUST/NEVER/ALWAYS/FORBIDDEN/MANDATORY;
  write-gate allowed set = declared artifact path + tests/** + others/**; repair 26
  (brain-sync commit-message token) ships in the click.

## SCOPE of next step (Execute)
Follow the plan task-by-task: T1–T9 harden reform in place (marker + selfcheck-stamp
discipline per commit) · T10–T12 staged hooks in `others/selfheal-f2-batch/` · T13
dev-* ledger look-back wording BEFORE the click · T18 owner-report rule
(`.claude/rules/owner-report.md`, D31 — owner-authorized 2026-07-21 in-chat) · T14
battery-c (HOOKS_DIR-param) + idempotent apply.sh · T15 OWNER CLICK (hooks + settings
+ sha stamp + selfheal.md doors-row flip) · T16 DB sync (verifier per D29-C3, repairs
26/31/32 closed, artifacts supersede) · T17 full-suite close. EVERY session-end chat
report from now on closes with the D31 findings table (plain English, affected files
in bold) — the owner reads ONLY the chat, never the cycle files.

## READ-FIRST
1. The plan (above) — its Global constraints section carries the marker/stamp/click
   mechanics; its Clarify log carries every resolved ambiguity.
2. Design §3-F + D20 + D29-C3 + D12 (the exact content the reform must ship) and D16/D17
   (brains.md content), §3-E + D29-C1(2) (write gate).
3. `.claude/skills/harden-skill/*` as it exists today + the three doc skills (absorbed).
4. selfheal DB: repairs 26/31/32 (+33, the stale-marker proposal from Plan); probes for
   31/32/26 get registered into `repairs.probe` at T12 step 1 BEFORE any fix (C3).

## GOTCHAS
- **Stale harden marker** `others/harden/marker.md` (2026-07-20, target dev-post-work)
  was left behind — it holds the write gate OPEN park-wide. Journaled (obs row + DB
  proposal id=33). Execute REPLACES it with its own marker at start; do not reuse.
- **Every hook byte-change breaks `.claude/approved-config.sha256`** → all hook edits
  (incl. the comment repoint in require-harden-marker.sh:9) ride the T15 click; expect
  ONE loud watchman red mid-apply before the stamp regen (say so aloud).
- **`commit-ledger-gate.sh` exists twice** (installed hook + harden-skill/scripts/
  bundled template) — T5/T12 keep them byte-identical; T9's self-check adds a diff
  check.
- **T13 (look-back wording) must land BEFORE T15** (the gate starts enforcing it);
  T17's own ledger must already carry look-back lines — first dogfood.
- **`docs/development/plans/2026-07-10-dry-4-research-brief.md` is DIRTY** in the main
  checkout (another session's work) — never stage it; always commit with explicit
  pathspecs, stage and commit in SEPARATE Bash calls (selfverify/ledger gates block
  combined calls while it is dirty).
- **Gate substring over-breadth** (known journaled friction): Bash calls that merely
  MENTION `git commit` (e.g. battery snippets) get pre-blocked by require-selfverify /
  dev-ledger-gate — put probe payloads in script FILES and run those (the Plan session's
  `red_probes.sh` pattern).
- **battery-c is HOOKS_DIR-parameterized** — same battery proves staged AND installed
  sets; no repoint dance (ф1 lesson).
- **ConfigChange watchman is armed**; after the owner-approved apply regenerate:
  `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`.
- **Enum↔CHECK drift-lock** (`tests/tooling/selfheal/test_model_sql_sync.py`) — no
  schema change is planned; if Execute is tempted to add one, STOP (plan says none
  needed: `repairs.probe` + `green_tier` already exist).
- Live selfheal DB is real; repo tests never touch it (throwaway `selfheal_test_*` on
  :5433 only). Battery scenario 10 inserts+deletes its own synthetic row.

## NOT DONE / residual (mandatory)
- Execute not started — no code/skill/hook change made this session (Plan only).
- Repairs 31/32 still open as proposals; 26 waiting; 33 (stale marker) journaled as
  proposal — all close at Execute T15/T16 (33 stays a proposal unless the owner says
  otherwise; deleting the stale marker happens naturally when Execute writes its own).
- The `install.sh` idempotency-guard residual from ф1 is covered by T14's apply.sh
  design (marker-count + JSON single-registration asserts) — not yet built.
- process-observations this session: 1 row appended (stale harden marker).

## Self-review (mandatory)
- **What I missed at first:** the T1 RED grep matched `world` in the CURRENT SKILL.md
  ("external-world claims") — caught on the §6 fresh-eyes pass and tightened to
  `world×kind`; two Cyrillic words leaked into the English plan (`никогда`, `без`) —
  caught by the pre-commit Cyrillic grep, both fixed. Lesson: run the Cyrillic grep on
  every dev artifact BEFORE the fresh-eyes pass, not after.
- **What I did twice:** the RED-probe batch ran twice — the first compound Bash call
  was pre-blocked by require-selfverify (a fake `git commit` JSON payload inside the
  command string + a dirty foreign plan doc); the rerun went through a script file.
  Already-journaled friction class (hook-gap row 2026-07-21).
- **What could be simpler:** the repoint sweep (T7) enumerates 20+ files; a single
  `git grep -l` loop in the task would have sufficed for the mechanical docstring
  hits — kept the explicit list anyway because RELOCATIONS demands per-hit
  accountability.
- **Where time leaked:** reading the four always-read skills (~1100 lines) for a
  phase with near-zero Python; the audit-trail law has no "bash-only phase" carve-out
  — noted as a possible dev-plan §2 refinement for the owner, NOT applied.

## ⚠️ Owner — proposals
- **Plan Clarify decisions to veto/confirm** (each recorded in the plan's Clarify log):
  (1) delete dev-system-spec/dev-manager-skill/dev-ai-brain at ф2 (templates absorb);
  (3) look-back on ALL stage ledgers, not only Execute; (6) write-gate lease =
  declared path + tests/** + others/** (literal D29-C1 reading would deadlock the
  rules-gate's guard requirement).
- **applied-sync (planned for Execute):** `process.md:33-34` knowledge-sync citations
  repoint to the harden templates — the standing citation-sync exception; will be
  listed again in the Execute hand-off after application.
- **Stale-marker hygiene** (obs row + DB proposal 33): gated-edit hooks could treat a
  marker older than ~24h as absent — candidate for a later click, NOT in ф2 scope.
- **dev-plan §2 carve-out idea** (from Self-review): an explicit rule for phases with
  no Python surface — proposal only.
- ф3 contract seeded by this plan: the fixer launcher must set `SELFHEAL_REPAIR_ID`
  (the write gate keys on it) — carry into the ф3 seed at Post-work.

## NEXT
Execute — invoke `dev-execute` → follow
`docs/development/plans/2026-07-21-selfheal-f2-plan.md` task-by-task (T15 is the owner
click — never proceed past it without the explicit go).

## OUT of scope
ф3+ material: `tooling/selfheal/` conductor/limits/leases/decoys (only the
`SELFHEAL_REPAIR_ID` env CONTRACT is defined here), Saturday works, rot checker,
package mechanism, file-accumulator deaths, CLAUDE.md full rewrite, anything
autonomous. Prod brains, night code runs, Telegram (D30). The pre-existing `apps/`
ruff/jscpd debt. No DB schema changes.
