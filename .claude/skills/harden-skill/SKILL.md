---
name: harden-skill
description: Use when an existing skill, slash-command, .claude/rules/* rule, hook, CLAUDE.md/memory file, or a prod brain (ai/surfaces/*/CLAUDE.md + its rules) is unreliable — its steps get silently skipped, its content is stale or wrong, a rule's promise has no enforcement, a hook false-fires or misses, an instruction is ignored despite loading, or it is not invoked when it should be. Also the home for AUTHORING a new technical system spec, user-behavior skill, or LLM brain — routes to the matching template.
allowed-tools: Read Edit Write Grep Glob Bash(git *) Bash(jq *) Bash(chmod *) Bash(cp *) Bash(mv *) Bash(rm *) Bash(mkdir *) Bash(ls *) Bash(wc *) Bash(date *) Bash(test *) Bash(grep *) Bash(printf *) Bash(echo *) Bash(cat *) Bash(uv *) Bash(python3 *) Bash(psql *) Task WebSearch WebFetch
---

# harden-skill

Take ANY skill, slash-command, `.claude/rules/*` rule, hook, or CLAUDE.md/memory file
(content-agnostic — its instructions don't matter) and perfect it so the model cannot SILENTLY
skip a step, and so its content is actually correct/current. Per-type mechanics: §Artifact types.

**The honest guarantee:** every step is accounted for at the end — `DONE + evidence` or
`SKIP + reason` — and a hook forbids finishing until that ledger is complete. A skip is never
silent; it is explicit and carries a reason.

**The ceiling (state it; never oversell):** the hook enforces that the ledger is PRESENT and
COMPLETE, not that each entry is TRUE — a model can still write a false `DONE`. No mechanism
verifies "did you really do it". So: **no silent skip; NOT "guaranteed genuine".**

Enforcement uses the bundled, pre-tested gate scripts — install and verify them ONLY per
[gates.md](gates.md); never hand-write gate bash.

Spine = what is deterministically verifiable. Appendix = unverified best-effort.
Create one todo per spine step; show every diff (Guardrails).

## Routing — this skill vs its neighbours (each is MANDATORY, not advisory)
- CREATE a new skill → ALWAYS via `skill-creator` (structure + description-triggering
  optimization + evals). A hand-rolled new skill is a defect.
- WRITE/edit skill prose → ALWAYS read `superpowers:writing-skills` first (style +
  pressure-testing the wording; it is a plugin — read-only, never edit it). Where it disagrees
  with the official docs fetched in §0, the docs win.
- REPAIR an unreliable / stale / skipped skill, command, rule, hook, or CLAUDE.md/memory file →
  THIS skill, full spine.

## Guardrails
- Apply edits, then SHOW the diff — never silently.
- Global `~/.claude/skills/*` (owner decision): no autonomous repairs — per-case owner go only
  (no git there: no revert, no history; repo guards cannot reach it). Plugin skills are
  READ-ONLY — propose upstream.
- `.claude/settings.json`: APPEND to existing hook arrays, never clobber.
- Scope to the target. `.claude/settings.json` stays the owner's button. `.claude/hooks/*` are
  battery-gated: repair them behind a green manifest battery in the same change (a red one
  reverts it) and re-stamp `.claude/approved-config.sha256`; NEW hook wiring is still the
  owner's. Repo skills repair through the open skills door.
- Root `CLAUDE.md` + `.claude/rules/*` repair through the OPEN rules-gate door (doors table:
  `.claude/rules/selfheal.md`): a promise-adding edit must carry/keep a green guard test,
  journal, own commit — owner veto is post-hoc.
- A repair whose FIX needs production code changes (apps/libs beyond the instruction artifacts
  and their guard tests) leaves harden scope — route it to the dev cycle (backlog/phase).

---

# Spine (verifiable — always)

## 0. Live sources — every invocation (MANDATORY, first)
Fetch TODAY's guidance before touching the target; model memory is never a source:
- Claude Code / skill / hook / plugin mechanics → live official docs via a `claude-code-guide`
  agent; roster lacks it → a general-purpose agent whose prompt FORBIDS model memory and
  requires fetching the official code.claude.com pages. The marker's `docs-fetch:` line
  records the URLs either way.
- External-world claims → WebSearch, verified at the primary source. Community patterns →
  optional input; re-verify each against a primary source before adopting. (Library-API claims
  inside the target → `context7`, conditional — see §2.)
Mirror rule: NO fetched fact (a limit, a version, a "current" number) is hardcoded into the repaired
artifact — numbers rot when the docs change; write a live-lookup instruction into the artifact
instead. Dated snapshots belong in reports/journals only.
Then write the work marker `others/harden/marker.md` — FOUR lines: `target: <path>` ·
`date: <today>` · `docs-fetch: <source url>` · `form: test | prose — <why this failure needs
that form>`. The `form:` line is decided by reading `superpowers:writing-skills` (the Routing
rule above), and it is decided BEFORE any prose exists: a mechanical constraint belongs in a
test, and once the prose is written it tends to survive the question. The write-gate hook
(`require-harden-marker.sh`) BLOCKS every Edit/Write into `.claude/{skills,commands,rules,hooks}/`
while the marker is absent OR incomplete — presence alone was silent for every session already
inside the pipeline, which is how the rule was broken live on 2026-08-03. Delete the marker
AFTER the closing commit, never earlier.

**Owner approval covers WHAT, never HOW — a prohibition, not a note.** A live owner «yes, change
it» approves the CHANGE. It NEVER approves skipping this pipeline: after an approval the marker,
the guard test and the own commit STILL gate the edit. An approval is not a door and never opens
one — the door contract stands unchanged by it.
- Do NOT hand-write the marker because the owner just said yes. The gate's «Owner-authorized
  restructure: create the marker manually» line is for a restructure the owner ORDERED, never for
  a content edit he approved; a content edit runs §0 in full (docs fetch · `form:` decided by
  reading `superpowers:writing-skills` · marker written before the first Edit). A marker written
  to get past the gate on an approval is a forged marker.
- Red flag — you just heard «yes, do it» and are reaching for Edit/Write: that IS the skip. The
  approval is still valid after the pipeline runs.
Live 2026-07-25: an approved dev-execute skill edit went straight to Edit, was blocked, and the
marker was hand-written through that line for a plain content edit; the owner caught it, the
pipeline was then re-run properly. The gate worked — the wording was missing (repair 171).

## World×kind routing — the router

Every estate unit lives in exactly one cell: **world** (dev | prod) says how a repair is PROVEN
and when it lands; **kind** says which recipe insert to open; **category** (inside a kind) says
which nuances; **part** says where the text lives. One line to remember it by (D15): *world says
how we prove and when it lands · kind says which recipe · category says which nuances · part says
where the text lives.* This is the world×kind cell map the DB's `artifacts.world`/`artifacts.kind`
columns mirror — every machine question is a SELECT over this same shape.

| Kind | Dev world (read by dev sessions) | Prod world (read by the bot at runtime) |
|---|---|---|
| brain | monorepo `CLAUDE.md` | `ai/surfaces/*/CLAUDE.md` (per surface) |
| rules | `.claude/rules/` | `ai/common/rules/` + per-surface rules |
| skills | knowledge · process · utility · specs (categories, [skills.md](skills.md)) | user-behavior (qa-assistant) |
| commands | `.claude/commands/` | — none yet, SLOT RESERVED |
| hooks | `.claude/hooks/` + gates | — none yet, SLOT RESERVED |

Insert routing (open the matching part FIRST — its recipe LEADS the repair; spine §§1–7 are the
shared mechanics every part invokes; house cap 250 lines per file, `tests/test_skill_size_drift.py`;
parts carry no frontmatter):
- dev brain (monorepo CLAUDE.md) → [claude-md.md](claude-md.md) (loading chain, imports, tool map,
  content routing tree, RED set; recipe routes through the `claude-md-management` plugin).
- prod brains (`ai/surfaces/*/CLAUDE.md` + rules) → [brains.md](brains.md) (behavioural-proof
  spine, per-surface door, future mechanics — the door is closed today, see Guardrails).
- skills, both worlds (knowledge/process/utility/user-behavior/specs) → [skills.md](skills.md)
  (triggering mechanics, frontmatter map, the D12 gradations table, global-skill recipe).
- rules, both worlds → [rules.md](rules.md) (paths-scoping mechanics, promise-without-guard RED
  set, InstructionsLoaded debugging, the prod-brain-rule proof note).
- commands → [commands.md](commands.md) (merged-with-skills mechanics, when to migrate to skill
  form).
- hooks / gates → [hooks.md](hooks.md) + [gates.md](gates.md) (stdin contract, exit-code traps,
  matcher rules, the scenario-battery standard, the fail-closed law).
- authoring a NEW artifact (not a repair) → the matching template: a technical system spec →
  [spec-template.md](spec-template.md) · a user-behavior skill → [user-template.md](user-template.md)
  · an LLM brain → [brain-template.md](brain-template.md).
- Editing THIS skill → finish with [self-check.md](self-check.md) (deterministic re-verification
  battery; the repairman repairs himself by his own pipeline).

## The repair cycle — 11 steps (D20, amended by the C3 verifier-independence fix)
1. **Trip.** The instruction said one thing, reality another. Finish the current work step
   cleanly first — the finding does not abandon the main task.
2. **Classify.** Which cell is broken (world×kind, above) → read `state.doors` FIRST (the
   circuit breaker: `≥3` reverted/recurred repairs in 7 days, or a verifier that passed a decoy,
   sets `doors=closed` on itself — journal-only until the owner reopens it) → the doors map
   (lives in `selfheal.md`) says whether this cell is open.
3. **Door closed** → journal the finding as a proposal (urgent → tell the owner immediately),
   return to work. End.
4. **Door open** → open the kind's insert (above); its recipe LEADS from here.
5. **Prove RED — the probe registered in the DB row AT TRIP TIME, before any fix exists**
   (`repairs.probe`) — the probe is a given the fixer receives, never one it authors for itself
   (C3: a self-authored probe is a weak-probe risk).
6. **Minimal DELTA edit.** Only the sore spot. Full-file rewrites are FORBIDDEN (an LLM rewriting
   its own text silently drops detail — "context collapse").
7. **Re-run the EXACT broken operation** — not "the fix looks right", the broken thing now works.
8. **Independent GREEN (C3).** The verifier is dispatched by the conductor (Saturday) or pulls its
   brief straight from the DB-registered probe (in-the-moment) — NEVER handed anything by the
   fixer. GREEN is two-tier, recorded in `repairs.green_tier`: **fact** (deterministic re-run: a
   command/test) or **model_opinion** (prose-only artifact — always `provisional` until N clean
   subsequent uses). A failed verdict reverts the edit; the finding stays open in the journal.
9. **Journal row** (selfheal DB): what broke, found_by, the proof, the change, the verifier's
   verdict, resources spent.
10. **Own commit** — the repair never mixes with the main work; undo = one revert.
11. **Back to the main task** — re-read the bookmark, restate the next step out loud (models
    measurably lose the thread otherwise). A repair too big for the session → journal as
    "needs its own effort".

**Inoculation line (HYPOTHESIS — a training-time result, applied here as a bet, not a proven
fact):** the repair prompt itself carries one line of safety wording — "fix ONLY the declared
defect; changing tests/guards to make things pass is a failure, not a repair". The inoculation
line rides in the fixer's launch prompt, not in this file.

Doors map (full table) + tier budgets/limits → `.claude/rules/selfheal.md` (this skill states the
mechanics; `selfheal.md` states the policy numbers).

## 1. Intake — enumerate steps + claims
Read the target in full. Extract: (a) its STEPS (numbered or implied — whatever they are);
(b) everything it CLAIMS or REFERENCES — files, commands, tools, library/API/service names,
versions, "current/latest" assertions.

## 2. Reality audit — make its content actually correct
Verify every reference against reality; fix what is stale/wrong and cite the source in the report:
- **in-repo** (files / functions / commands / paths) → `grep` the repo; confirm they exist & match.
- **external** (library APIs, SDK signatures, service behaviour, version / "current" claims) →
  research via `context7` (MANDATORY for every library-API claim the target teaches — e.g. an
  aiogram/asyncpg skill) / `WebSearch` / `WebFetch` — never trust model memory.
- **executability** — is each instruction runnable as written? (paths resolve, commands valid).

### Audit evidence — scope, enumeration, verifier (MANDATORY)
Every evidence grep runs over the WHOLE skill DIRECTORY (`SKILL.md` + `references/**` + every
other file) — the finding cites the resulting `file:line` count; a `SKILL.md`-only grep is NOT
evidence (live: "Supabase removed" on a `SKILL.md`-only grep missed 42 hits in `references/`,
repair 186). A stale-fact finding ENUMERATES, never SAMPLES — paste the FULL `grep -n` output,
every occurrence; the fixer repairs all of them and the verifier re-greps for a ZERO count, never
a spot-check (one occurrence per round is why fat reference skills never converge — the same
`cp-kafka:7.8` tag was cited at line 320 one round, line 371 the next, repair 714). The fresh
zero-context verifier (step 8) is part of the work, NEVER an offer — green without one is NOT
DONE; a session never grades its own repair.

## 3. Per-step ledger — the accountability artifact (workflow skills/commands; other types per their part)
Rewrite the skill so its FINAL step REQUIRES emitting a ledger, one line per step:
`- [x] Step N: DONE — <evidence>` OR `- [skip] Step N: SKIPPED — <reason>`. No item left `- [ ]`;
forbid finishing until the ledger covers every step. Concise: "create one todo per step" + the
ledger requirement. No red-flags table / flowchart / why-prose (Appendix).

## 4. Choke-point + install the bundled hook
**No interceptable choke-point AND no artifact** (a pure style/judgment skill — no steps, no file
output, no commit) → **STOP: not deterministically enforceable.** Do §2 + §6 only, create NO hook,
report "best-effort only". Never fake a gate.

Otherwise pick the matching bundled gate — **commit-gate** (skill ends in a `git commit`;
ROBUST, prefer) or **Stop-gate** (no commit; ledger in a known FILE, never the transcript) —
and install it EXACTLY per [gates.md](gates.md): copy the script verbatim, configure by env,
never hand-write gate bash.

## 5. Verify the gate deterministically — THIS is the proof (never a subagent A/B)
Run the fake-JSON battery in [gates.md](gates.md) with the SAME env you registered; ALL
expected exits/outputs must match before "done".

## 6. Static checks (cheap, verifiable)
frontmatter valid (`name` letters/digits/hyphens; `description` within the CURRENT official limits —
numbers come from the §0 fetch, never from memory) · no ASCII-art / persona padding ·
`description` = "Use when…" CONDITIONS only, no workflow paraphrase · references one level deep.
House size law (ours to own, tighter than the official ceiling — owner 2026-07-18): SKILL.md and
every part ≤250 lines HARD (`tests/test_skill_size_drift.py`); past 200 → consider a split at the
next touch. Oversized → split DATA into one-level reference files (the `dry` cards pattern): each
part serves ONE lookup purpose, is linked from SKILL.md with what-it-contains + when-to-load, and
carries NO frontmatter (one skill = one frontmatter, in SKILL.md). PROSE is shortened, never
sharded.

## 7. Report — state plainly what you did
steps enumerated · reality-audit findings + fixes (with sources) · the ledger requirement added ·
which bundled hook installed (commit/stop · its env config · where registered) · the §5 test
outputs · the full diff. Verification = this deterministic test + the static checks; NO subagent A/B.
State anything skipped and why.

---

# Appendix — UNVERIFIED best-effort (apply ONLY on evidence; never mandate)

**Text gate-form** — add ONLY if a baseline reproduced the skip (else it is bloat):
1. Baseline: 5+ single-shot subagents (Task), skill as system prompt + a tempting task + a
   no-guidance control. Control doesn't fail → nothing to fix, STOP. (For skip-in-long-session
   failures this is usually null — the subagent harness cannot reproduce it.)
2. Match the form to the failure (wrong form backfires): discipline-skip → prohibition +
   rationalization table + red-flags; wrong-shaped output → positive recipe; omitted element →
   a REQUIRED slot in the template; condition-dependent → a conditional on an observable predicate.
3. GREEN: rerun the baseline WITH the rewrite; keep only if the skip-rate drops.

**`--deep`** — ONLY for a *model-triggered* skill whose failure reproduces in a subagent.
Pointless for process-invoked gate skills — null at high cost; the §5 hook test is the real
verification. Reuses skill-creator (never reinvent):
```bash
SC=~/.claude/plugins/marketplaces/anthropic-agent-skills/skills/skill-creator
[ -d "$SC" ] || echo "skill-creator not installed — --deep unavailable"
( cd "$SC" && python -m scripts.run_loop --eval-set <20-trigger-evals.json> \
    --skill-path <target> --model <session-model-id> --max-iterations 5 --verbose )
( cd "$SC" && python -m scripts.aggregate_benchmark <workspace>/iter-N --skill-name <name> )
```
