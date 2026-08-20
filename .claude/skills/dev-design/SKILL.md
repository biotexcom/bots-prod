---
name: dev-design
description: Run the Design stage of the dev cycle — frame the problem, choose an approach, pressure-test it, and write the design doc. Invoke at the start of a Design session (the phase hand-off's NEXT says Design, or it is a new un-seeded phase).
---

# Design — frame the problem, choose, pressure-test, write the doc

**LANGUAGE — the design doc is written EXCLUSIVELY in English.** Every dev-cycle artifact (design,
plan, hand-off, ledger, spec) is English-only: precise, unambiguous, tool-friendly. Converse with
the owner in his own language; the WRITTEN artifacts are always English. Non-English content in a
design is a defect — fix it before finishing.

Run all steps in ONE session (no `/clear` between them — they share context).
SCALE every step to the problem (see Triage): a trivial change runs this in minutes; a big one
earns the full chain. Do NOT ritualize small work.
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess** a fact,
file, name, behaviour, or decision. Uncertainty is resolved by asking, not by assuming.

## 1. Triage — one line (Cynefin lens)
Is this TRIVIAL (obvious, one clear way) or NON-TRIVIAL?
- TRIVIAL → short path: Define (§4) + a one-paragraph approach → brief doc (§9) → finish (§11).
  Skip research / matrix / Grill (a purely mechanical change has nothing to research).
- NON-TRIVIAL → run the full chain below.

## 2. Appetite — set the timebox FIRST
Decide how much this problem is worth (a few hours / a day) BEFORE researching. That budget
caps Discover so it cannot balloon.

## 3. Discover — research (MANDATORY by default; timeboxed by the appetite)
Always research a design decision. Skip ONLY a purely mechanical change with ZERO design
decision (rename / typo / obvious one-liner) — and state why you skipped.
1. Draft the research questions across the standard angles:
   - Prior art / reuse: has someone built this? OSS / libraries / products to reuse or adapt?
   - Current best practice: the up-to-date recommended approach / API / pattern AS OF TODAY's
     date (use the session date — NEVER hardcode a year).
   - Pitfalls: what others report going wrong.
   - Our codebase (local): READ the related code + prior designs IN FULL — understand 100% how
     it works, never skim (misreading existing behaviour is the top cause of wrong designs).
     Find existing patterns to REUSE and duplication to EXTRACT to a shared module
     (`libs/` when 2+ projects use it; rule of three). **Reuse gate: invoke the `dry` skill
     (catalog cards + ladder) and open `docs/system/dry-registry.md` BEFORE proposing any new
     module/helper; the design's §2 states the reuse verdict — extend existing component X /
     compose X+Y / build new (with the ladder rung that justified it).** The verdict is a
     literal `Reuse verdict:` line in the design doc — `require-selfverify.sh` BLOCKS the
     Design finish commit of a new design without it (owner-authorized 2026-07-09).
     **Probe step (MANDATORY, dry-3):** write out the design's new components/concepts →
     run `uv run python -m tooling.dry.probe.reuse_probe "<concepts>" [--area <folder> …]`
     → paste the report under a `## New components/concepts` section in the design doc
     (hook-gated: the section must exist and be non-empty; 'nothing found' output is a
     valid report). The report's halves (similar symbols / similar features / duplicate
     families) feed the Reuse verdict, which must cite ≥1 backticked catalog key (an index
     symbol / a registry module / a card) OR the honest hatch
     `build new (no catalog neighbour — <why>)` — the hook's R4 floor blocks anything less.
2. Show the OWNER the research plan (the questions + how many agents); get confirmation
   BEFORE launching.
3. Launch one agent per angle (parallel / background), every agent dispatched with
   `model: "sonnet"` (Sonnet 5 — research is search-and-summarize work, and every
   load-bearing fact is re-verified at source in main context anyway, so a bigger model
   adds cost, not safety). Each agent's prompt is a PRECISE brief: the exact question it
   answers, the angle it owns, the deliverable (facts + source URLs) — never a vague
   "research X"; each MUST cite sources. Web/external angles ONLY — the "Our codebase
   (local)" angle is still read by hand, never delegated. Keep step 2 first: show the
   owner the angles before launching.
   REVERT criterion: an angle whose findings come back visibly shallow or wrong is
   re-dispatched on the session model.
4. Synthesize: what exists, how close, reuse-or-build; capture constraints (hard=must /
   soft=nice); tag each scale pressure FOUNDATIONAL (build the seam now) or SPECULATIVE
   (defer — YAGNI).
Depth (agent count / rounds) is capped by the appetite. Stop at the timebox; carry open
questions to Define.

**External-dependency due diligence — VERIFY, never recall.** For anything the design leans on
OUTSIDE this repo's code — an API/SDK capability or hard limit, a cloud/platform service, an
org/platform policy, a paid service — establish the real facts from an AUTHORITATIVE source before
building on them:
- capability + hard limits → context7 or the vendor's official docs (never from memory);
- constraints + policy → confirm the thing is actually ALLOWED and feasible for our setup (an
  org/domain policy or quota can forbid what the API technically supports);
- cost + pricing tiers → the vendor's LIVE pricing page or calculator (never a remembered number)
  — plus how its spend is tracked 100% in our DB;
- data-at-rest layout → the exact keys / table schema / object paths / retention, whenever the
  design persists anything.
A fact recalled from training instead of verified is the single biggest cause of a design torn up
mid-build. Any load-bearing external fact you cannot verify from docs, you MUST spike (next point) —
never assume it, and never defer it to Plan.

**Agent findings are hypotheses — re-verify before they enter the doc.** A research agent's
"verified" fact is a CLAIM. Before a load-bearing fact enters the design, open its cited source
YOURSELF in main context (the file:line / the URL) and confirm it says what the agent says. A fact
whose citation you cannot open and confirm does NOT enter the doc (proven 2026-07-11: research
agents recorded 6 false facts as "verified" — incl. a nonexistent arxiv principle and an inverted
description of a competitor's flow).

**Spike a load-bearing external bet — a runnable probe beats reading.** When the whole approach
rests on an external capability behaving a certain way (a vision/LLM model reading a format, a size
limit, a safety/content filter, an API accepting an input), do NOT settle it from docs or memory —
write a throwaway script under `others/` (git-ignored), run it against REAL inputs, and record what
actually happened. A spike reveals what docs stay silent on: an undocumented size limit, whether a
safety/content filter blocks the input, real latency, whether a format is accepted. This is Discover
work, done BEFORE committing to the approach; cite the spike file + its result in the design doc AND
in the Step-3 ledger line. When the phase FIXES a broken path, the spike MUST first REPRODUCE the
failure through the REAL wiring (see it red), then prove the cure on that same probe (see it
green) — testing only the new mechanism proves nothing about the disease (proven fix-4 `9cf06ffa`:
a "raise max_turns" fix built on an unreproduced bug was refuted by owner probes).

**Evidence parked in `others/` is not evidence.** `others/` is gitignored and dies with the
session — a decision whose evidence lives only there rots the moment the scratch sweeps. When a
decision rests on research/spike/probe output kept under `others/`, copy the load-bearing quotes
and numbers into the design doc ITSELF; the `others/` path is a courtesy pointer to the full
transcript, never the record.

## 4. Define — compress to one problem statement (MADR shape)
- Context: 2-3 sentences (or a question).
- Decision drivers: the qualities / constraints / forces (these become the scoring criteria).
- Success criteria: how we will know it worked.
- Out of scope: what we are NOT solving.

## 5. Clarify — resolve ambiguity BEFORE brainstorming
List every unclear / open point in the statement. Resolve each: ASK the owner (one question at a
time) or dig back into Discover. Never brainstorm on a fuzzy problem.
**Decision-critical content must be READ by the owner, not just emitted.** Anything the owner
must read to decide — facts, a restated decision, a rights/options matrix, analysis — goes
EITHER inside the `AskUserQuestion` `question` field ITSELF, OR in a standalone reply that
carries no tool call in the same turn. Plain assistant text written in the same turn BEFORE a
tool call (incl. `AskUserQuestion`) may never reach the owner — he sees only the question UI, not
the text preceding it (proven: a rights-matrix confirmation stated before the question call went
unseen; the owner asked twice «you have not answered me» until it was restated with no
following tool call).

## 6. Brainstorm — generate options ONLY
The problem is already framed (§3-5) — do NOT re-run problem discovery. Invoke
`superpowers:brainstorming` solely for its solution work: propose 2-3 approaches to the DEFINED
problem and use its approval discipline. (Write the doc yourself per §9 — our path + structure.)

## 7. Decide — weighted matrix (when ≥3 options AND ≥4 criteria)
Criteria (from the decision drivers) + weights summing to 100, SET BEFORE scoring. Score each
option 1-5, multiply, sum, sensitivity-check the top weights. For a 2-option or one-dominant-
criterion call, skip the matrix — just state the reason.

## 8. Grill — pressure-test the CHOSEN option (before writing the doc)
Invoke `/pre-mortem` in design-grill mode — the subject is THIS design doc, not production code:
use its fragility catalogue + its "it is 3 months later and this failed — why?" framing
(≥5 causes); findings land in design §5. SKIP its own I/O ritual — the AskUserQuestion
scope/output steps and the PRE-MORTEM.md file (two phases adapted it ad-hoc; dry-3 Design
logged the conflict).
Then add:
- Red-team: argue as a hostile reviewer / future maintainer — "what happens when
  <concurrency / scale / bad input / partial failure>?"
- Inversion: what would guarantee failure? are we doing any of it?
- Prerequisite feasibility: if the design depends on an owner-side or external setup step (a cloud
  resource, an access grant, a platform/org policy), confirm it is actually achievable BEFORE
  finalizing — or carry a fallback approach. A setup that proves impossible after approval forces
  a re-design; surface it here, not in Execute.
For each risk: mitigate now / accept / defer. If something is unanswerable → loop back to
Define; do NOT proceed.

## 9. Write the design doc
Path: `docs/development/plans/<YYYY-MM-DD>-<feature>-design.md` (date = today; `<feature>` =
short kebab-case slug, reused as the hand-off filename stem). Structure:
```
# <feature> — design
## 1. Problem            (Define: context + drivers + success + out-of-scope)
## 2. Decision           (options + weighted matrix → chosen, with the "why")
## 3. Changes — overview  (TABLE: №, what changes, files)
## 4. Detail             (per change: 4.1, 4.2, 4.3 …)
## 5. Grill results      (pre-mortem / red-team findings + mitigations)
## 6. Self-review        (record that the self-review passed)
## 7. Out of scope
```
**MANDATORY: split big work into clear medium phases. A super-large monolithic design is
FORBIDDEN.** If §3 spans many independent changes, decompose into phases, design the FIRST,
and list the rest as follow-up phases.
**Decide architecture & placement explicitly** — module boundaries, where code lives, any NEW
package, and what is SHARED (2+ projects → `libs/`). Think the scaling path; read
`python-layered-architecture` + `python-design-patterns` BEFORE settling boundaries or new
abstractions. Scalable patterns up front (no later rewrite); NO speculative abstraction (YAGNI).
**PROPOSE the folder / package layout to the OWNER and get approval (research current
best-practice layouts per §3 BEFORE proposing). Never scaffold a folder/package unconfirmed —
Design only proposes; the structure is created later (Execute) per the approved plan.**
**Number everything** — all sections AND the §3 changes list (1, 2, 3 …). §3 is the completeness
gate: present that numbered overview to the OWNER FIRST ("anything missing?") before writing the
§4 detail, so nothing is dropped — then the owner reviews the full doc (§11) and can request a
change by section / item number. **Counts need names** — a section stating a COUNT of members
(groups, files, parts) must enumerate them BY NAME in that same section; a total is never a
substitute for the member list.
**Relocation completeness — when the design MOVES / renames files:** the change set is NOT just the
moved files. `grep -rn` each OLD path repo-wide and count EVERY reference site — tests + drift-locks
+ fixtures + `.gitignore` / `.dockerignore` / Dockerfile + config templates (`.env.example`,
`pyproject.toml`, compose comments) + docs citations — as part of the change.
Under-counting reference sites (esp. tests that SKIP today so the stale ref hides) is a recurring
defect; surface the full count here so Plan can task each repoint (see `dev-plan` §3 path-grep).
**Deletion completeness — when the design deletes OR retires SYMBOLS** (any deletable named
symbol — e.g. a function, class, tool, column, event; "retire" = stop using, same duty as
delete): for EVERY symbol the design's deletion/retired list names, `grep -rn "<symbol>"`
repo-wide and enumerate its reference sites IN THE DOC — production code, tests, drift-locks,
docs — each with a fate: dies with the symbol / stays (state why) / repoints to a named
replacement. A symbol with an un-enumerated reference site must NOT stay on the deletion list —
the symbol-level twin of the path-grep above (owner 2026-07-30; proven same day: fix-3's design
listed `confirm_turn` as retired while the doctor press path still called it — caught only at
Plan).
**Decision-reversal sweep** — when a core decision changes mid-design, `grep -rn` the superseded
choice across THIS doc + every linked doc (foundation / hand-off) + memory, and update EVERY site;
a stale contradictory reference is a defect.
**Project conventions** — the §4 detail reflects the project's mandatory conventions where they
apply (StrEnum / frozen dataclass / Literal / frozenset for new types; structured logging
`*_started`/`*_completed`; errors → error-topic; i18n `_t`; DI provider-per-file) per
`.claude/rules/*` (incl. `architecture.md`).
**Spec drafting.** Draft the feature's docs with the design via the harden-skill templates —
system spec (`spec-template.md`), manager skill (`user-template.md`), LLM-surface brain
(`brain-template.md` — discuss its logic with the OWNER and write it FULLY here).

## 10. Self-review (author-only, main context — no subagent; the §3 research agents are read-only discovery, never reviewers)
Check the doc for: duplication · bottlenecks (perf / contention / single point of failure) ·
ambiguous wording · contradictions between sections · scope (too big? → split into phases) ·
every outcome / edge case covered · unproven assumptions. Fix inline.
**SIGNATURE-VS-PROSE — the contradiction WITHIN one section.** The list above catches
contradictions BETWEEN sections; a §4 item can just as easily contradict ITSELF. Re-read EVERY
typed signature the doc states — return types, Protocol methods, dataclass / Pydantic fields,
event payloads — against the behaviour prose that CONSUMES it: whatever the prose says the caller
reads, branches on, logs or renders MUST appear in the signature. A return the prose depends on
but the signature omits, or a field the prose reads that the shape never declares, is a defect —
widen the signature here, or drop the prose's dependency on it; never leave both halves standing,
since Plan inherits the contradiction and its mocked tests pass under either one (retro 2026-07-18
§5: a design typed `TopicBatchRunner → Awaitable[None]` under prose that two bullets later
required the runner to report posted / silent / discarded).

## 11. Finish
- Present the design doc to the OWNER; proceed ONLY after approval (revise + re-review if changes
  requested).
- **Step ledger (BLOCKING) — write `docs/development/ledger.md`:** a `## Step ledger` with one line per
  step §1–§11 — `- [x] Step N: DONE — <evidence>` or `- [skip] Step N: SKIPPED — <reason>` (no
  `- [ ]` left); `git add docs/development/ledger.md`. The finish commit is blocked until the ledger is
  complete (a hook enforces it — it records accountability, not truthfulness). Every step line ALSO
  carries `look-back: <what did I re-check — did I call everything, what did I miss>` (D26; the
  ledger gate blocks a step without it).
  Step 3's line MUST name the external-dependency checks done (which fact · which authoritative
  source) + any spike run (file + result) + the KEY facts re-verified at source (fact · citation
  opened) + the design's `Reuse verdict:` (extend / compose /
  build new); a Step 3 that names none of these is incomplete.
- Then create OR update the phase hand-off (invoke `dev-hand-off` — a seeded phase already has the
  file), set `NEXT: Plan`, add/update the backlog
  row, commit (pre-authorized — never ask), `/clear`.
- **Session-end mechanical check (BLOCKING) — run this BEFORE reporting the stage done, after the
  commit above:**
  1. Run `git status --porcelain docs/development/plans/`.
  2. REFUSE to finish if the design doc's path appears in that output at all (any status code,
     `??` included) — an uncommitted or untracked design doc means the commit step above did not
     actually land it; go back and commit it.
  3. REFUSE to finish if `docs/development/handoff/<phase>.md` does not exist on disk for this
     phase — the hand-off step above did not actually create it; go back and invoke `dev-hand-off`.
  Only report the stage complete once both checks pass clean.
