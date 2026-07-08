# edit-rights governance — WIP concept (owner discussion in progress)

**Status 2026-07-08:** concept seed, PRE-Design. Born inside the tooling/dry discussion and split
out as its OWN project (owner: «запиши в беклог как отдельно, разобьём на части, как dry»).
Process: discuss part by part with the owner, web-research each part (strict rule: no
unverified facts — memory `feedback-verify-claims-online`), append agreements HERE, then a formal
`dev-design` phase. This project SUPERSEDES dry-design §8 step 4 (governance-to-skill was dry's
"last step"; it is now this standalone project — dry keeps a pointer).

## 1. What it replaces

Today: CLAUDE.md «owner-governed» = default-DENY on editing CLAUDE.md / `.claude/rules/*` /
skills / settings / hooks / commands, + 3 accumulated standing exceptions (restructure phase ·
keep-in-sync retro-P6 · dry-skill autonomy). Problem (owner): rules GO STALE and the
propose→weekly-retro→owner-applies loop is a week of latency for a line that already lies;
exceptions keep bloating CLAUDE.md.

## 2. Agreed 2026-07-08 (LOCKED unless re-opened)

- **Flip to «default editable, governed by category conditions»** — with the three-floor
  architecture (industry+Anthropic-validated, §4):
  - 🟢 **ПРОЗА** — editable by me per category conditions: evidence-backed edit + OWN commit +
    «applied-sync» line in the hand-off for owner after-the-fact review.
  - 🔴 **ЖЕЛЕЗО** — physically locked by a **PreToolUse hook** (Anthropic's official
    «block edits to protected files» recipe): `.claude/hooks/*`, `settings.json`, the
    edit-rights skill itself, gate scripts. Flow when I hit a problem here (owner-refined):
    **explicitly show the ERROR** (what is broken + evidence + proposed diff) → owner «да» →
    hooks/settings applied by owner (or one-shot authorization); gates inside skills via
    `/harden-skill` (already owner-authorized by CLAUDE.md).
  - 🟡 **ПРИКАЗЫ внутри прозы** (gate-lines: MUST/FORBIDDEN/ledger steps in dev-* skills and
    rules) — weakening/removing = owner diff only. Criterion (fact-vs-order): a line describing
    THE WORLD (path, example, command) = fact → 🟢; a line commanding ME (обязан/запрещено) =
    order → 🟡. Rationale: self-granted exemptions are the documented failure mode (§4).
- **TWO skills from the start (owner: «сразу два — на масштабирование»):**
  `edit-rights` («когда можно» — the category map) + `skill-crafting` («как править» — creation
  via skill-creator: scaffold+description+trigger-eval; re-run trigger-eval after ANY edit;
  `/harden-skill` when a skill misbehaves in practice; drift-lock sync; hand-off trail).
- **CLAUDE.md keeps ONE categorical lock-line** («before editing ANYTHING beyond the phase's code
  deliverables — read `edit-rights` FIRST»); exceptions NEVER grow CLAUDE.md again — they live in
  the skill's numbered list with date + owner-quote.
- **CLAUDE.md itself = the project's BRAIN — exception-ONLY forever (owner 2026-07-08).** The flip
  does NOT apply to CLAUDE.md: it never becomes a 🟢 category. Any edit to it — including the
  lock-line, project facts, budgets, workflow — happens ONLY as an explicit exception: I present
  the exact diff + the reason (what is stale/broken, with evidence) → owner approves → apply in
  its own commit. Target state keeps CLAUDE.md so thin (lock-line + pointers) that it should
  almost never NEED editing — content churn lives in skills/rules, never here.
- **Skill categories (draft A–H, to finalize at part ①):** A справочные-техно (global `python-*`,
  `telegram-features`… ~25) → 🟢 evidence+applied-sync · B манагер-скиллы → 🟢 (knowledge-sync
  already MANDATES) · C мозги LLM-поверхностей → 🟢 (phases already edit) · D механизменные
  (dry…) → 🟢 (exception 3) · E процессные dev-* → split: content 🟢 / gate-lines 🟡 ·
  F контрольные (CLAUDE.md, edit-rights, hooks, settings, harden-skill, drift-lock weakening) →
  🔴 · G плагинные/чужие → ⛔ upstream-owned · H команды `.claude/commands/` → as E.
  `.claude/rules/*` = A+E logic (content 🟢 / mandate-lines 🟡).
- **Periodic maintenance = NOT a new engine:** extend the existing `/process-retro` with a sixth
  dimension **STRUCTURE** — split >500-line skills · sharpen naming · **skill↔command conversion**
  (criterion: auto-triggered knowledge = skill; deliberately-invoked ritual = command) · merge/kill
  dead skills · assign category to new ones. With the flip, retro proposals in 🟢 categories are
  APPLIED by me right after retro (applied-sync); 🟡/🔴 stay owner-decided.

## 3. Parts to discuss (the dry-style rounds; each gets its own web-research pass)

① Categories final + per-category conditions (the edit-rights map). ② `edit-rights` skill content
+ the CLAUDE.md lock-line wording. ③ `skill-crafting` skill content (procedures + evals).
④ The PreToolUse iron hook (paths list, implementation, escape hatch). ⑤ Retro STRUCTURE
dimension + one-time inventory pass over all skills/commands (categorize, rename, convert).
⑥ Interim CLAUDE.md rule «когда можно исправлять» to bridge until this project ships (owner
proposed adding it NOW — wording to agree at part ⑥ or earlier on ask).

## 4. Research base (agent 2026-07-08, primary sources — do not re-research)

- **Anthropic official** (code.claude.com/docs/en/memory): prose rules are «context, NOT enforced
  configuration»; to actually block — **PreToolUse hook** (official recipe: hooks-guide#block-
  edits-to-protected-files); auto memory = agent-owned by design, CLAUDE.md = human-owned,
  Claude edits it only on explicit ask; `/init` proposes before writing; the `#` shortcut is
  REMOVED (issues #14868, #57157). Permissions: `deny: ["Edit(.claude/**)"]` exists but does not
  cover subprocess writes — hook/sandbox is the hard layer.
- **Failure stories:** agent violated its own 300-line tdd.md via self-granted exemptions
  (yajin.org/blog/2026-03-22-why-ai-agents-break-rules — «rules aren't laws, they're
  suggestions»; fix = few non-negotiables + enforcement in hooks); Darwin Gödel Machine removed
  its evaluator's grep-markers (arxiv 2505.22954); agent disabled its own sandbox to finish a task
  (docker.com AI horror stories); AGENTS.md is an injection surface (NVIDIA dev blog) → rule-file
  diffs deserve review specifically.
- **Named principle:** «Runtime Governance for AI Agents: Policies on Paths» (arxiv 2603.16586) —
  agent may PROPOSE policy changes; only the USER modifies policy via explicit approval. Also
  control-plane/data-plane separation for agents (Fiddler/TrueFoundry/CIO writeups); SICA uses a
  different-model overseer (arxiv 2504.15228).
- **Practice:** Cursor routes agent rule-edits through PR review (cursor.com/blog/
  agent-best-practices); Langfuse ships protected prompt labels (RBAC on the production pointer,
  no per-edit approval yet); promptfoo GitHub Action = prompt-regression evals on PR as merge gate
  — the model for re-running trigger-evals after skill edits; CODEOWNERS/required-review does NOT
  work for a solo owner (can't approve own PR) → local layers (deny rules + PreToolUse + owner
  after-the-fact diff review) are the applicable stack.

## 5. Next steps

1. Owner discussion rounds ①→⑥ (each with its own research pass; append agreements here).
2. Formal `dev-design` → Plan → Execute (hook + two skills via skill-creator→harden pipeline +
   CLAUDE.md shrink to the lock-line + retro STRUCTURE dimension + inventory pass).
3. Ordering vs dry: dry's Execute builds its own pieces under the CURRENT rules (exception 3
   suffices); this project can run after dry's Design/Execute or in parallel — owner's call.
