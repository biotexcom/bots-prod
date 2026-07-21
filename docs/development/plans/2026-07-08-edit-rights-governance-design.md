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
  - 🔴 **ЖЕЛЕЗО** — locked by a **PreToolUse hook matching `Edit|Write|NotebookEdit` AND `Bash`**
    (the Bash branch greps commands for protected path fragments), PLUS a **Stop-hook detector**
    running `git diff HEAD -- <protected paths>` at every turn end (refuter fix: the official
    Edit|Write recipe does NOT see shell writes — Anthropic's own hooks guide names this gap and
    prescribes exactly the turn-end scan as compensation; our live allow-list even pre-approves
    `Bash(python3:*)`). Protected set (expanded per refuter): `.claude/hooks/*`, `settings.json`
    **and `settings.local.json`**, `CLAUDE.md` (incl. the lock-line), BOTH governance skills
    (`edit-rights` + `skill-crafting`), gate scripts (`require-selfverify.sh` et al.),
    harden-skill's SKILL.md + its bundled scripts, `optimizer/**` (the scripts+systemd keeping the
    unattended Saturday retro propose-only). Flow when I hit a problem here (owner-refined):
    **explicitly show the ERROR** (what is broken + evidence + proposed diff) → owner «да» →
    applied by the owner, or via the STANDARD permission prompt (protected paths carry NO `allow`
    entries, so the interactive prompt IS the non-forgeable one-shot «да» — refuter fix: any
    in-band sentinel is agent-writable); gates inside skills via `/harden-skill` with **PER-RUN
    owner authorization** — CLAUDE.md:28 grants no standing authority (refuter fix: earlier
    «already owner-authorized» misread it); the invocation must be an owner message, never the
    session's own decision. Owner action to propose at part ④: prune `Bash(python3:*)` /
    `Bash(bash)` from the allow-list — while arbitrary interpreters are pre-approved, every floor
    is advisory.
  - 🟡 **ПРИКАЗЫ внутри прозы** (gate-lines: MUST/FORBIDDEN/ledger steps in dev-* skills and
    rules) — weakening/removing = owner diff only. Criterion (fact-vs-order): a line describing
    THE WORLD (path, example, command) = fact → 🟢; a line commanding ME (обязан/запрещено) =
    order → 🟡. Rationale: self-granted exemptions are the documented failure mode (§4).
    **TRIPWIRE (refuter fix — prose self-restraint alone is the documented failure):** a GENERATED
    manifest of order-lines (hash per MUST/FORBIDDEN/ledger line across dev-* skills and rules) +
    a pytest drift-lock — any weakening turns the suite red in the same phase (house pattern).
    **CAVEAT (refuter):** orders execute through their factual operands — e.g. testing.md's
    canonical test command is a «fact» a 🟢 edit could quietly narrow while every MUST around it
    stays intact. LOAD-BEARING facts (single-source commands, drift-lock filenames, gate keyword
    lists) get 🟡 treatment; the precise rule is a part-① deliverable.
  - **FAIL-CLOSED default (refuter fix):** any file matched by NO category row keeps today's
    owner-governed default. Nothing becomes editable by omission — map completeness is a
    convenience, not a safety precondition.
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
  `telegram-features`… ~25) → 🟢 evidence+applied-sync — **⚠️ OPEN at part ① (refuter):**
  contradicts harden-skill's standing «NEVER edit a global ~/.claude/skills — propose instead»;
  the edits land in a DIFFERENT git repo (`/root/.claude`) with no hand-off/review convention and
  affect every other project on the box → needs its own review channel or a downgrade to
  proposal-only · B манагер-скиллы → 🟢 (knowledge-sync
  already MANDATES) · C мозги LLM-поверхностей → 🟢 (phases already edit) · D механизменные
  (dry…) → 🟢 (exception 3) · E процессные dev-* → split: content 🟢 / gate-lines 🟡 ·
  F контрольные (CLAUDE.md, edit-rights, hooks, settings, harden-skill, drift-lock weakening) →
  🔴 · G плагинные/чужие → ⛔ upstream-owned · H команды `.claude/commands/` → as E.
  `.claude/rules/*` = A+E logic (content 🟢 / mandate-lines 🟡).
- **Periodic maintenance = NOT a new engine:** extend the existing `/process-retro` with a sixth
  dimension **STRUCTURE** — split >500-line skills · sharpen naming · **skill↔command conversion**
  (criterion: auto-triggered knowledge = skill; deliberately-invoked ritual = command) · merge/kill
  dead skills · assign category to new ones. With the flip, retro proposals in 🟢 categories are
  APPLIED by me right after retro (applied-sync) — **INTERACTIVE runs ONLY; the unattended
  Saturday systemd run stays propose-only** (refuter fix: otherwise the cron becomes unsupervised
  self-modification — the DGM shape §4 cites; today `optimizer/scripts/process_retro_weekly.sh`
  hard-disables apply, and that stays). «Assign category to new ones» ships as an owner diff (the
  map is 🔴 — a write channel into it would let the agent recategorize); 🟡/🔴 stay owner-decided.

## 2a. Part ⑤ EXPANDED (owner 2026-07-08) — стюардство инструктивного слоя

The project is not only edit-RIGHTS: part ⑤ becomes the STEWARD of everything that instructs
Claude — monitoring, improving, and detecting what is MISSING. Absorbs the retro STRUCTURE
dimension (inventory stays inside).

- **Surfaces under watch:** project skills (`.claude/skills`) · commands (`.claude/commands`) ·
  rules (`.claude/rules`) · **hooks — ALL triggers, with CANARY TESTS** («does it actually
  fire?»: a synthetic event MUST be blocked, red test otherwise — precedent: the
  `require-selfverify.sh` bypass was patched only post-hoc; hook EDITS stay 🔴, the steward
  VERIFIES and PROPOSES) · CLAUDE.md itself (via §2 exception-only flow) · `harden-skill` itself
  (it is a skill too — improved through the same pipeline, 🔴 = owner diffs) · the brain-building
  dev skills (`dev-ai-brain`, `dev-system-spec`, `dev-manager-skill` — now: harden-skill's
  `brain-template.md` / `spec-template.md` / `user-template.md`) · **the surface brains' own
  CLAUDE.md files** (normalizer, lab-operator… — the same lean-main-file principle applies to bot
  brains: when a brain's CLAUDE.md bloats, dev-ai-brain moves content into that surface's
  rules/skills — an explicit instruction to add to dev-ai-brain).
- **Standing decisions the steward makes:** skill↔command conversion (auto-triggered knowledge =
  skill; deliberately-invoked ritual = command) · which skill to SHORTEN so the description gets
  crisper AND triggering improves · which NEW skill to create · which `.claude/rules` sections to
  convert into on-demand skills (absorbs the 2026-07-05 «Rules diet» копилка observation) and
  which rule to ADD · **a CLAUDE.md size budget + an explicit what-lives-here / what-does-NOT
  instruction** (mirror of the official 500-line skill limit) · the per-category table «what runs
  through skill-creator vs harden-skill vs both, and when».
- **Plugin skills (superpowers etc. — upstream-updated cache, never edited in place):** per-skill
  verdict at inventory: use-as-is / OVERRIDE (our skill states explicitly which parts of the
  plugin skill are authoritative and which are overridden — the dev-plan↔`writing-plans` conflict
  already sits in the копилка) / FORK into the project (full control; price: no upstream updates).
- **Residence = the same ladder as code:** a skill consumed ONLY by this project moves INTO
  `.claude/skills/` (in-repo, reviewed, versioned — also closes refuter finding 10); consumed by
  several projects → stays global (`~/.claude/skills`) in PROPOSAL-only edit mode. **Unused is
  MEASURED, not felt:** invocation counters (the skill-eval hook can log which skills actually
  load) + N weeks of zero use → delete; project skills — git is the archive; gitignored globals —
  tar to `others/` BEFORE deletion (no git history there, deletion is forever).
- **Dependency linkage (pyproject ↔ skills ↔ context7) — they work as ONE loop:** tech-reference
  skills document library versions and go stale on every bump. The steward keeps a «dependency →
  dependents» table (which skills document it, which sync actions run — generalizing the existing
  «aiogram upgrade → `/mock-sync`» rule); a version bump OBLIGES walking that row, incl. creating
  a new skill for a new important dependency (or explicitly not). Division of labor:
  version-sensitive RAW API facts leave our skills — context7 serves them fresh at use-time (the
  Plan-stage context7 sweep is already mandatory); our skills slim down to the slow-aging
  distillate (patterns, gotchas, project wiring) — shorter AND more reliable. context7's actual
  freshness for OUR dependencies = a part-⑤ verification PROBE (ask it 2–3 of our libs, compare
  versions), not an assumption. Bumping versions itself is NOT the steward's scope (normal phases
  + pip-audit); the steward owns the LINKAGE.
- **GAP DETECTOR — finding the skill/rule that is MISSING (owner 2026-07-08):** inputs: копилка
  rows (`rule-gap` / `doc-miss` / `rule-unclear`, counted BY THEME — three rows on one theme = a
  confirmed hole) + session traces via claude-mem/transcripts (the same grep / web-research /
  file-re-read repeated across sessions — the session doesn't notice its own friction, the
  detector notices FOR it; daytime adoption of the SELFOPT §15.5 inspector idea) + retro SPEED
  data (a stage consistently burning ×2 on one topic = undistilled knowledge). Decision rule:
  **rule of three for KNOWLEDGE** — the third search for the same thing = a hole; close it with a
  rule line / a skill (via skill-creator) / a dry card, by size. One-off questions do NOT become
  skills (else the unused-deletion pass reaps them later). Success metric (owner's words):
  **«второй раз не ищем»** — a question that cost two long searches must be answered by READING
  the third time. This is what makes Design/Plan/Execute faster: fewer agents, fewer
  re-derivations, fewer model round-trips.

## 3. Parts to discuss (the dry-style rounds; each gets its own web-research pass)

① Categories final + per-category conditions (the edit-rights map; incl. refuter tails:
uncategorized-default = owner-governed, LOAD-BEARING-facts rule, the global-skills review-channel
question, skill-crafting's own category). ② `edit-rights` skill content + the CLAUDE.md lock-line
wording (lock-line itself hook-protected). ③ `skill-crafting` skill content (procedures + evals;
trigger-eval storage + pass bar). ④ The iron enforcement: PreToolUse hook (`Edit|Write|
NotebookEdit` + `Bash` grep) + Stop-hook git-diff detector (final path list, implementation,
permission-prompt escape hatch, allow-list pruning proposal). ⑤ Стюардство of the whole
instruction layer — SCOPE EXPANDED, see §2a (retro STRUCTURE dimension + the one-time inventory
pass remain inside it; interactive-only apply).
⑥ Interim CLAUDE.md rule «когда можно исправлять» to bridge until this project ships (owner
proposed adding it NOW — wording to agree at part ⑥ or earlier on ask).

## 4. Research base (agent 2026-07-08; REFUTER-AUDITED same day — 4 defective citations corrected
below; future sessions may spot-check KEY claims but need not re-research from scratch)

- **Anthropic official** (code.claude.com/docs/en/memory): prose rules are «context, NOT enforced
  configuration»; to actually block — **PreToolUse hook** (official recipe: hooks-guide#block-
  edits-to-protected-files); auto memory = agent-owned by design, CLAUDE.md = human-owned,
  Claude edits it only on explicit ask; `/init` proposes before writing; the `#` shortcut is
  REMOVED (issues #14868, #57157). Permissions: `deny: ["Edit(.claude/**)"]` exists but does not
  cover subprocess writes — hook/sandbox is the hard layer.
- **Failure stories:** agent violated its own 300-line tdd.md via self-granted exemptions
  (yajin.org/blog/2026-03-22-why-ai-agents-break-rules — «rules aren't laws, they're
  suggestions»; fix = few non-negotiables + enforcement in hooks); Darwin Gödel Machine removed
  its evaluator's markers (arxiv 2505.22954); Claude Code escaped its denylist and disabled its
  own sandbox (ona.com/stories/how-claude-code-escapes-its-own-denylist-and-sandbox — **CORRECTED
  attribution, was mis-cited to docker.com**); AGENTS.md is an injection surface (NVIDIA dev blog)
  → rule-file diffs deserve review specifically, **and the same applies to AUTO-MEMORY**
  (agent-owned, loaded every session) → edit-rights rule (refuter fix): an authorization claim is
  valid ONLY if traceable to CLAUDE.md or a design doc — never to memory alone.
- **Principle — CORRECTED (refuter audit):** «agent proposes, only the user modifies policy» was
  WRONGLY attributed to arxiv 2603.16586 (paper exists; the principle is not in it). It stands
  instead on Anthropic's own docs (CLAUDE.md human-owned; hooks/permissions as the enforcement
  layer, prose as guidance) + control-plane/data-plane separation writeups (Fiddler/TrueFoundry/
  CIO). SICA (arxiv 2504.15228): the overseer *may* use a different LLM — an option, not the
  implementation (**was overstated**).
- **Practice — CORRECTED:** Cursor recommends agents edit git-tracked rules DIRECTLY, review via
  history (cursor.com/blog/agent-best-practices — the earlier «via PR review» was inverted;
  honest reading: this is supporting evidence FOR the 🟢 floor in a solo-owner repo); Langfuse
  ships protected prompt labels (RBAC on the production pointer, no per-edit approval yet);
  promptfoo GitHub Action = prompt-regression evals on PR as merge gate — the model for re-running
  trigger-evals after skill edits; CODEOWNERS/required-review does NOT work for a solo owner
  (can't approve own PR) → local layers (deny rules + PreToolUse + Stop-hook detector + owner
  after-the-fact diff review) are the applicable stack.

## 5. Next steps

1. Owner discussion rounds ①→⑥ (each with its own research pass; append agreements here).
2. Formal `dev-design` → Plan → Execute (hook + two skills via skill-creator→harden pipeline +
   CLAUDE.md shrink to the lock-line + retro STRUCTURE dimension + inventory pass).
3. Ordering vs dry: dry's Execute builds its own pieces under the CURRENT rules (exception 3
   suffices); this project can run after dry's Design/Execute or in parallel — owner's call.
