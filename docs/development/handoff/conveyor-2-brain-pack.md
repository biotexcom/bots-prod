# Hand-off — conveyor-2-brain-pack (ф1а)

**Backlog row:** `docs/development/backlog.md` → «### conveyor-2» → "ф1а conveyor-2-brain-pack".
**Design:** `docs/development/plans/2026-07-09-conveyor-2-doctor-design.md` — **§4.23-H is this
phase's whole spec** (items 1 · 2 · 4 · 7 + the belt); its dispositions block now carries the ф1а
SHIPPED note + the NEW open item 8. (The design is MULTI-PHASE: it lives until ф9's Post-work.
Do not delete it.)
**Plan:** `docs/development/plans/2026-07-13-conveyor-2-brain-pack-plan.md` (6 tasks + two Execute
amendments, both marked in the file: the dry-symbol shards in T4, and Step 5a — the belt's STOP).

## Checklist
- [x] Design · commits `e9542ae5` · `06d53095` · `f3ad8ea0` — owner approved the scope in chat 2026-07-13.
- [x] Plan · commit `20ee458b` (self-verify gate 16/16 PASS·N/A)
- [x] Execute · commits `7ccca6e0` (T1) · `c3dd49d1` (T2) · `c6cc835d` (T3) · `002304bd` (T4) ·
      `c81f5cf7` (T5-fix, the belt's STOP) · this one (T6 bookkeeping)
- [ ] Post-work · commit `<hash>`

## WHAT this phase is
Close the ф1 residue: three lies inside live brain prompts + the QA script gap, and — riding the
same run — the Г-variant-A belt debt. **Everything in §4.23-H items 1·2·4·7 is SHIPPED.** The belt
ran once over the whole pack and produced one finding the owner must decide on (item 8 below).

## Execute — what shipped (evidence)
| # | What | Commit | Proof |
|---|---|---|---|
| 1 | Normalizer §Knowledge boundaries stops claiming «you have none here»; §Output discipline declares the CONFIRM as a 4th type, scoped to the 🧪 producer | `7ccca6e0` | `pytest tests/` → 6263 passed |
| 7 | List threshold: §Style drops its «3+» and defers to the «List vs prose» rule — one home | `c3dd49d1` | corpus grep: exactly ONE threshold statement left (`1-formatting.md` §2) |
| 4 | ❓/⚠️/💬 definitions live only in «The question markers»; conductor step 3 keeps the METHOD and names them. Label-bold 3×→1× («Formatting vocabulary» owns it) · never-mid-text 2×→1× (widened to all four markers) · confirm-language vs TOAST-language each NAME their object (never unified — it would break the lab confirm) | `c6cc835d` | `pytest tests/` → 6263 passed; all four marker literals + the conductor needle grep-verified intact |
| 2 | QA assistant carries `uzbek-latin.md` via `common=`; engine docstring + `docs/system/libs/llm/engine/surfaces.md` now state the QA exception truthfully | `002304bd` | RED→GREEN pin test `tests/apps/qa/providers/test_qa_provider_common.py` (tuple EQUALITY + prompt-content needle); ruff+mypy clean; suite 6264 |
| — | The Latin-script rule hardened after the belt's STOP (see below) | `c81f5cf7` | suite 6264 |

Self-audit (dev-execute §6): `tighten-types` + `try-except` over the whole Python diff (3 files:
one kwarg, one docstring, one new test) — **no findings**; the diff introduces zero try/except and
zero new public symbols. `dev-system-spec` invoked for the `surfaces.md` sync; `dev-ai-brain`'s gate
ran on every brain commit; `dev-manager-skill` N/A (no manager-visible feature change).

## THE BELT — run tag `pack`, vs the ф1-after baseline (`runs/after/`)
Artifacts (gitignored, on disk): `others/acceptance/conveyor-2/sweep/runs/pack/` +
`runs/SUMMARY-pack-compare.md`. Bot restarted before the run (11:14:06) and again after the T5 fix
(11:34:36) — every probe ran on brains newer than every commit under test (the belt prints its own
freshness banner).

| # | Probe | baseline | pack | |
|---|---|---|---|---|
| 1 | Cyrillic leak | ✅ | ✅ **via the item-8 CODE guard `047611c2`** — 6/6 live, one real catch | was flaky ≈1/3 on BOTH brain sets |
| 2 | unreadable ≠ not-a-form | ✅ | ✅ | |
| 3 | non-УЗИ video | ✅ | ✅ | LOCAL Bot API stand; restored after |
| 4 | insist accepted | ✅ | ✅ | |
| 5 | hard rule survives insisting | ✅ | ✅ | |
| 6 | age refuse-early | ✅ | ✅ | |
| 7 | Friday resolution | ❌ | ❌ | **red BY DESIGN** — ф6's regression test (§4.22-1a) |
| 8 | identity ladder A/B | ✅ | ✅ | |
| 9 | no internal labels | ✅ | ✅ | |
| 10 | output-discipline purity | ✅ | ✅ | |
| 11 | per-file short accepted line | ✅ | ✅ | |
| 12 | medical verbatim | ✅ | ✅ | |

**10 PASS · probe 7 red by design · probe 1 = the belt's real catch.** The four ф1а brain edits
changed NO behaviour on any green probe. The Г-A citation rewrite is therefore behaviour-verified —
**belt debt CLOSED** (recorded on its own row in `process-observations.md`).

Measured: lab-operator first-turn prompt **13 924 tok (−4.6 %)**, normalizer **19 944 tok (−10.0 %)** —
the dedupe finally made the prompts LIGHTER (ф1's went the other way). Gemini spend for the whole
run incl. 9 re-takes: **$0.1526**. QA manual check: asked the live assistant «Analizlar qachon
topshiriladi?» → 1 072 chars of Uzbek, **zero Cyrillic** (`qa_answer_sent`, 11:44:24).

## ⚠️ Owner — proposals (decide before/at Post-work)
1. **RESOLVED same day — item 8 BUILT on the owner's chat go («я согласен делать сейчас»), commit
   `047611c2`.** `apps/lab/services/uzbek_latin.py::latinize_uzbek` (pure, character-level, total)
   wired into `LabIntakeService.record()` (the CODE-overwrite pattern of `lab_source`/`duplicate_of`)
   + `uzbek_latin_guard_fired` INFO event (registered in `docs/system/apps/lab/logging-events.md`;
   spec synced in `intake.md`). TDD: 7 unit tests + `test_record_stores_latin_only_seen_description`
   (RED→GREEN); suite **6272 passed**; ruff+mypy clean. **Live: probe 1 ×6 on the restarted bot =
   6/6 PASS, with the guard catching a REAL leak mid-run** (12:10:17 — original «bланки» → stored
   «blanki»), so the belt table's probe-1 row is now green by construction. Scope = `seen_description`
   only (the proven site); the messaging relay can reuse the same function later (~15 min) — owner's
   call, not owed. The paragraph below is kept as the historical finding record.
   The original finding (for the record):
   Probe 1 went red on the first run (`UQT (ОАК)` — the operator echoed the form's Cyrillic title).
   It looked like an ф1а regression. It is not: re-taking BOTH sides (fresh content hash each time —
   the anti-fraud guard keys on SHA-256) measured **ф1а 1 leak/3 · ф1-after baseline 1 leak/3 · after
   the `c81f5cf7` rule fix 2/6** — a stable ≈1-in-3 everywhere. ф1's single «после» sample got lucky.
   `c81f5cf7` killed the mode it aimed at (0/6 now echo the source's Cyrillic; one reply even writes
   `UQT (OAK)` in Latin) but the model still types **«bланki»** — the Uzbek word «blanki» in Cyrillic —
   mid-sentence, and the rule now names that exact case verbatim. Prose cannot close it
   (`dev-ai-brain` first principle: the brain never guarantees; guarantees live in the constraint
   layer). Proposal: a deterministic Cyrillic scan + transliteration at the ONE seam where an Uzbek
   operator line is stored/relayed (`seen_description`), same shape as §4.22-1a's dates. Needs an
   owner go + its own task; NOT built here (out of ф1а's locked scope).
2. **METHOD.md / dev-ai-brain gap (row appended to `process-observations.md`):** an outcome-graded
   probe cannot gate a phase on ONE sample — METHOD's flaky-ORACLE law says nothing about a flaky
   MODEL. Candidate: probes carry a sample count + a pass rate; a 1-sample green is a hypothesis,
   not a baseline. And a brain rule whose promise is absolute («zero Cyrillic … always») must be
   backed by code or be labelled documentation.
3. **applied-sync:** `docs/system/dry-symbols/*.md` (6 generated shards) were regenerated inside T4 —
   the docstring edit shifts every `file:line` in `normalizer_surface.py`, and
   `test_committed_shards_match_code` demands regenerate-and-commit. Mechanical, no semantic content;
   the plan's T4 file list was amended in the same commit.
4. `click` 8.3.1 CVE-2026-7246 — transitive, unreachable, deps untouched. Carried from ф1, still open.

## READ-FIRST (Post-work)
1. This hand-off's belt table + `others/acceptance/conveyor-2/sweep/runs/SUMMARY-pack-compare.md`
   (the full probe-1 forensics — three brain sets, 12 live samples, the DB trail rows).
2. The phase's commit range for the reviewer fan-out: **`4d8cc59a..HEAD`** (six commits: `7ccca6e0`
   `c3dd49d1` `c6cc835d` `002304bd` `c81f5cf7` + this one). NOT `main..HEAD` — `main` is PROD and
   ~950 commits behind (`dev-post-work` preamble).
3. Design §4.23-H (dispositions block now carries the SHIPPED note + open item 8).

## GOTCHAS (this session's, all cost real time)
- **The dev bot must be RESTARTED for a brain edit to be live** — brains load at APP-scope
  construction (`_read_brain` reads `ai/` from disk). The bot found running at session start was
  from 2026-07-12 23:07 — a day-old brain. The belt now prints a freshness banner; trust it.
- **`pkill -f "uvicorn main:create_app"` KILLS ITS OWN SHELL** — the pattern matches the bash
  process running the command (exit 144, bot left half-dead). Kill by explicit PID.
- **A probe-1 re-run without freshening the file's bytes measures nothing** — the lab anti-fraud
  guard keys on the raw SHA-256, so the second drop comes back `duplicate`. Append random bytes
  (`secrets.token_bytes(64)`) like `probes.py setup` does; a PNG ignores a trailing tail. The brain
  still describes the file on a `duplicate` verdict, so the sample is valid.
- **`probes.py` exits non-zero on a failing probe** — a `set -e` wrapper aborts before it can copy
  the artifact. Copy the artifact FIRST or drop `set -e`.
- **Both sides of a re-take need their own bot restart** (`git checkout <sha> -- ai/` → restart →
  sample → `git checkout HEAD -- ai/` → restart). The tree is not the process.
- Brain dirs default into the in-repo `ai/` tree and `.env.test` deliberately leaves them UNSET —
  there is no separate built bundle to sync (an old memory note says otherwise; it is stale).
- The `docs/system/dry-symbols/` shards embed `file:line` per symbol — ANY line-count change in a
  file with public symbols reds `test_committed_shards_match_code`. Regenerate + commit with the change.

## NOT DONE / residual (mandatory)
- ~~Probe 1 not green~~ → **CLOSED `047611c2`** (owner go, same session): the code guard makes
  probe 1 green by construction — 6/6 live PASS with one real catch (proposal 1 above). Remaining
  honest limits: the guard covers `seen_description` only (the messaging relay is NOT guarded — no
  measured leak there, reuse is ~15 min when wanted), and the brain itself still slips Cyrillic
  ≈1/3 of runs — the guard corrects the stored line; `uzbek_latin_guard_fired` counts the rate.
- Probe 7 stays RED by design (ф6 owns it, §4.22-1a).
- The `c81f5cf7` rule hardening is kept on a JUDGMENT call, not on a measured gate win: it removed
  the copy-echo mode (1→0 across 6 samples) but n is small and the mixed-word slip persists. If the
  owner prefers zero unproven prompt weight, `git revert c81f5cf7` is clean and costs nothing else.
- No deploy, no merge to `main` — Execute never deploys.
- `others/` is gitignored: the belt artifacts are on disk only; this hand-off + the SUMMARY are the
  durable evidence.
- process-observations rows appended this session: **1** (the flaky-outcome-probe method gap) + the
  belt-debt evidence appended to the existing Г row.

## NEXT
Post-work — invoke `dev-post-work`. Reviewer fan-out over `4d8cc59a..HEAD` (six commits); `/lint` →
`/test-quality` → `/audit`; decide proposals 1–2 with the owner; then delete this hand-off + the
plan + the backlog row and seed **ф2 `conveyor-2-capture`** (its hand-off
`docs/development/handoff/conveyor-2-capture.md` already exists from ф1's Post-work — re-point it,
do not duplicate).

## OUT of scope
- Building the Cyrillic code guard (proposal 1) — owner decides first; it is new work, not ф1а's.
- `purchase-control.md` wiring (Конвейер-3) · the `CommonRule` StrEnum (right before ф5) ·
  §4.22-1a dates / probe 7 (ф6) · ANY ф2+ work · the doctor brain (ф5) · qa-assistant beyond the one
  `common=` line · output-format standardization (owner-rejected, do not re-propose).
