# docs-reorg — design

> **STATUS: COMPLETE — awaiting owner sign-off.** All blocks (§4.1–§4.6) are LOCKED with the
> owner; §5 Grill + §6 self-review done. On sign-off → hand-off (`NEXT: Plan`) + backlog row + commit.

## 1. Problem
### Context
The repo's `docs/` tree mixes two unlike things: **manager-facing specs** (flat
`docs/<proj>/*.md` — each one a Claude Code `SKILL.md` for the in-bot assistant) and
**system/technical specs** (`docs/<proj>/system/*.md` + `docs/libs/*`). The manager specs
are ALREADY committed byte-identical under `ai/surfaces/qa-assistant/<proj>/skills/…/SKILL.md`
(drift-locked), so `docs/` holds a second copy of every skill. Separately, a loose top-level
`scripts/` folder holds one orphan probe + two ops runbooks, and `.gitignore` carries dead
entries. The owner wants a clean, single-rule separation and authorised this restructure
(rules/CLAUDE.md/ignore edits included — see CLAUDE.md «owner-governed», restructure exception).

This is the **`docs/` phase** of the repo restructure (order: `libs` reorg → `apps` move →
**`docs/`+process-rules (this)** → `ai` → Gemini-review).

### Decision drivers
- **One rule, no duplication** — a fact lives in exactly one place; no spec has two homes.
- **Mirror the code** — technical docs mirror the package tree they describe (`libs/` exactly;
  projects under `apps/`), so a reader maps doc↔code by path.
- **Zero behaviour change** — pure docs/tooling move; the assistant runtime reads `ai/`, never
  `docs/`, so nothing user-facing shifts.
- **Lean always-loaded rules** — `CLAUDE.md` + `.claude/rules/*` are in context every session;
  move bulky how-to prose into on-demand skills.
- **Drift-locks stay green** — every reference site (tests, drift-locks, comments, ignore,
  pyproject, compose) is repointed in the same phase; no stale ref left to hide.

### Success criteria
- `docs/` contains ONLY `development/` + `system/`; `system/` = `apps/<proj>/…` + `libs/<mirror>`.
- The 31 flat manager specs exist ONLY under `ai/` (single home); drift-locks updated to match.
- `scripts/` holds only the temporary deploy runbook; probe gone, dev runbook folded into the rule.
- Full test suite green after the move (every repointed ref verified).

### Out of scope
- Behaviour / code-logic changes. The `apps/` code move + `deployment/{prod,dev}` split (own
  phase). `libs/` internals reorg (own phase). `ai/` brain-bundle internals (own phase).
  Building the deploy migration as a script/make/profile (YAGNI — one-off, deleted after use).

## 2. Decision (locked choices + why)
1. **`docs/` = two buckets under `system/`** — `apps/<project>/…` (all project specs) and
   `libs/<full code mirror>`. No more per-project nested `<proj>/system/`. *Why:* one clean rule
   ("apps vs libs"), each tech doc sits at its code path.
2. **`ai/` is the SOLE home of manager specs** — delete the 31 flat `docs/<proj>/*.md`; the
   committed `SKILL.md` copies become canonical. *Why:* kills the duplicate; `ai/` is what ships.
3. **`libs/` mirror = full package path (deep)** — e.g. `docs/system/libs/llm/engine/pool.md`,
   not a conceptual `claude/`. Cross-module specs go under their PRIMARY package. *Why:* owner
   asked for an exact mirror of the code tree.
4. **All project doc-dirs under `apps/`** (incl. `webapp`, `visa`) — one grouping rule, even
   though code `webapp/` stays at repo root and `visa` has no code yet. *Why:* "application
   projects live under apps/"; reads as one rule.
5. **Root `docs/logging-events.md` → `docs/system/libs/middleware/dispatcher/logging-events.md`**
   — it documents the central `BehaviourLogMiddleware`/`LoggingContextMiddleware`. Per-project
   `logging-events.md` (lab, potential) stay under their app dir.
6. **`visa` is all technical** — no assistant, no `ai/` copies, not a `SKILL_PROJECT`; its whole
   tree (flat + system) → `docs/system/apps/visa/`.
7. **Deploy runbook stays put, temporary** — `scripts/migrate_to_local_bot_api.md` is an
   owner-gated one-off for a not-yet-done prod migration; keep it where it is (no churn) and
   DELETE it after the migration (git log = archive). Kept a plain markdown runbook — NOT
   automated (irreversible `logOut` + 10-min lockout; SRE/AWS guidance: document, don't automate).
8. **Dev runbook → the dev rule** — fold `scripts/dev_local_bot_api.md` into
   `.claude/rules/dev-setup.md` (owner-authorised), delete the file.

## 3. Changes — overview (completeness gate)
| № | Change | Files |
|---|---|---|
| 1 | Move all system specs → `docs/system/apps/<proj>/…` | `docs/{ad_telegram,call,lab,potential,qa,webapp}/system/**`, `docs/visa/**` → `docs/system/apps/<proj>/` |
| 2 | Move `docs/libs/**` → `docs/system/libs/<full code-path mirror>` | 7 specs (see §4.1 table) |
| 3 | Move root `docs/logging-events.md` → `docs/system/libs/middleware/dispatcher/logging-events.md` | 1 file |
| 4 | Delete the 31 flat manager specs (ai/ is sole home) | `docs/{ad_telegram,call,lab,potential,qa,webapp}/*.md` |
| 5 | Delete `scripts/probe_lab_document_reader.py`; drop `"scripts/*"` ruff rule; clean 2 mentions | `scripts/`, `pyproject.toml:76`, `tests/lab/fixtures/documents/README.md:13`, `docs/.../intake.md:306` |
| 6 | Fold dev runbook into the rule; fallback → compose comment; delete file; repoint refs | `.claude/rules/dev-setup.md`, `scripts/dev_local_bot_api.md`, `deployment/compose.dev.yaml:15,32`, `docs/.../intake.md:277,305` |
| 7 | `.gitignore` — remove 3 dead `unitalk_recorder/*` lines | `.gitignore` |
| 8 | Rewrite the 6 docs drift-lock tests for the new layout + ai/-as-canonical | `tests/libs/docs/*.py` |
| 9 | Repoint the 1 functional + N comment refs to moved docs paths | `tests/lab/test_logging_events.py:19` (functional); comments in `lab/features/board/panels.py`, `potential/services/report/**` (×6), `tests/lab/features/board/test_render.py`, `tests/potential/.../test_compute_finale_preconditions.py` |
| 10 | Create THREE authoring skills (§4.5.1–4.5.3) | `.claude/skills/{dev-system-spec,dev-manager-skill,dev-ai-brain}/SKILL.md` |
| 11 | Wire the skills into the cycle (Variant B) + remove CLAUDE prose | `.claude/rules/process.md` (gate), `.claude/skills/{dev-design,dev-plan,dev-execute,dev-post-work}/SKILL.md` (pointers + re-verify), `CLAUDE.md` (delete `## Spec sync` entirely) |

## 4. Detail
### 4.1 docs/system/ end-state (LOCKED)
```
docs/
├── development/                      (unchanged — backlog, plans, handoff)
└── system/
    ├── apps/
    │   ├── ad_telegram/   ad-intake.md
    │   ├── call/          access · add-contact · batch-distribution · batch-list ·
    │   │                  calling · contact-phones · db-schema · disposition ·
    │   │                  error-reporting · i18n-mapping · log-module-tag ·
    │   │                  redis-keys · refresh · sip-cause-codes · tabs · telephony
    │   ├── lab/           general-board · intake · logging-events · normalizer/doctor-operator
    │   ├── potential/     card-modes · db-schema · events-catalog · list · llm-normalization ·
    │   │                  logging-events · main-card · obzvon-gate · pipeline-overview ·
    │   │                  redis-keys · terminal · track-a..d · transfer ·
    │   │                  normalizer/{analyses, history-scoping,
    │   │                              potential-normalizer-lifecycle, program-panels}
    │   ├── qa/            claude-code-errors-and-compaction · report
    │   ├── visa/          architecture · database · rules · alerts · post-birth · stay-history ·
    │   │                  actions/{archive,calc-date,manual-dates,photo-stamps,pregnancy} ·
    │   │                  girls/{add-girl,buttons-keyboard,cards-moldova,cards-ukraine,
    │   │                         cards-uzbekistan,girl-card,girl-list} · menu/menu
    │   └── webapp/        add-contact · design-decisions · edit-form
    └── libs/                         (full mirror of the libs/ code tree)
        ├── llm/engine/   pool.md (claude_pool.py) · surfaces.md (normalizer_surface.py)
        ├── llm/mcp/      surface-gate.md
        ├── llm/mcp/tools/ read-file-service.md (read_file.py)
        ├── middleware/dispatcher/ logging-events.md  (← root docs/logging-events.md)
        ├── middleware/feature/    group-guard.md (topic_group_guard.py)
        ├── models/       laboratory-role.md (models/ + core/lab_registry.py)
        └── topics/       topic-service.md (topic_service.py)
```
**Deleted (single home now `ai/`):** 31 flat manager specs —
`ad_telegram/ad-intake`; `call/{access,add-contact,batch-list,calling,disposition,obzvon-guide,
phones,refresh,tabs,telephony}`; `lab/{general-board,intake}`; `potential/{list,list-filters-search,
list-sorting,llm-normalization,main-card,main-card-buttons,main-card-subcards,pipeline-guide,
terminal,track-a..d,transfer}`; `qa/{assistant,report}`; `webapp/{add-contact,edit-form}`.

### 4.2 scripts/ (LOCKED)
- **Delete** `scripts/probe_lab_document_reader.py` (orphan). Remove `"scripts/*" = ["T201"]`
  from `pyproject.toml`. Clean the 2 prose mentions (fixtures README, intake.md).
- **Dev runbook** `scripts/dev_local_bot_api.md` → folded into `.claude/rules/dev-setup.md`
  (§4.3); fallback paragraph → comment in `compose.dev.yaml`; file deleted; refs repointed.
- **Deploy runbook** `scripts/migrate_to_local_bot_api.md` → **stays in `scripts/`** unchanged
  (temporary; deleted after the prod migration). Add an in-file note: bake uid-1001 into the
  `telegram-bot-api` image so the manual `chown` is unnecessary (research finding).
- `scripts/` therefore SURVIVES this phase with one file; `.dockerignore` `scripts` block stays
  (still needed — `*.md` is root-scoped in Docker and would not catch `scripts/*.md`).

### 4.3 dev-setup.md (LOCKED — owner-approved full text)
Insert one section after `## Running locally`:
```
## Local Bot API server (dev — optional)
Only to test >20 MB files (УЗИ video) with on-disk paths like prod: a `telegram-bot-api --local`
container runs beside host uvicorn. The webhook is UNCHANGED (`DOMAIN` → Caddy → uvicorn :8080).
- `.env.test`: `TELEGRAM_API_ID`/`TELEGRAM_API_HASH` (my.telegram.org),
  `LAB__BOT_API_BASE_URL=http://localhost:8081`, and set BOTH `TG_BOT_API_DIR` and
  `LAB__BOT_API_WORK_DIR` to the SAME absolute host path, `HOST_UID`/`HOST_GID` = your
  `id -u`/`id -g`. **The two dir vars MUST match** — else every intake parks (host must open &
  unlink the exact path `getFile` returns).
- One-time logOut (DEV token, NEVER prod): `curl ".../bot<DEV_TOKEN>/logOut"` — one-way for ~10 min.
- Up: `docker compose --env-file .env.test -f deployment/compose.dev.yaml up -d`, then run uvicorn
  as usual. Teardown: same with `down`.
```

### 4.4 ignore files (LOCKED)
- `.gitignore` — remove the 3 dead lines `unitalk_recorder/.env`, `.env.dev`, `.env.prod`
  (folder does not exist). Everything else verified legit (on-demand generated dirs, PII
  `contacts`, `.env.example` correctly tracked).
- `.dockerignore` — no functional change (already correct for the new layout: `docs` ignored,
  `ai` ships, `scripts` block retained).

### 4.5 CLAUDE.md SPEC SYNC → skills
**Decision (locked):** extract the heavy SPEC-SYNC / ENGLISH-SKILLS / ASSISTANT-DELIVERY prose out
of always-loaded `CLAUDE.md` into **two on-demand `dev-*` skills, split by artifact**:
`dev-system-spec` (technical twin) + `dev-manager-skill` (manager-facing assistant skill). **No
third "rules" skill** — editing `.claude/rules/*`/`CLAUDE.md` is owner-governed, not a routine
cycle operation; that boundary stays in `CLAUDE.md`. `CLAUDE.md` keeps a 2–3 line pointer only.

**Research validation (cited in the design session):** the literature ("sync-owner-gate", Tessl
"spec-as-source", Anthropic SKILL.md best-practices) calls the **duplicated copy the prime drift
source** — our reform makes `ai/` the SINGLE home of each manager skill (the `docs/` copy is
deleted), which *adopts* the single-source recommendation. The `ai == docs` byte-identity lock
(`test_qa_skills_mirror_docs`) is therefore **removed**; the remaining manager-skill locks
(english-only, one-string-one-table, no-trainee, flat-clean) **retarget from `docs/<proj>/` to
`ai/surfaces/qa-assistant/<proj>/skills/*/SKILL.md`**.

> **Execute note — fence un-escaping.** Each skill body in §4.5.1–4.5.3 is embedded inside a
> ` ```markdown ` block with its inner House-structure fence escaped as `\``` ` (backslash +
> triple-backtick) so it nests in this design. When writing the real `SKILL.md`, copy the body and
> replace every escaped `\``` ` with a plain triple-backtick. Verify each created file renders with
> a normal fenced House-structure block.

#### 4.5.1 `dev-system-spec` — LOCKED (file to create at `.claude/skills/dev-system-spec/SKILL.md`)
```markdown
---
name: dev-system-spec
description: Use when writing, updating, or syncing a feature's TECHNICAL system spec under docs/system/apps/<proj>/ or docs/system/libs/<code-path> — whenever a feature's behaviour, screens, data, or flows change. The developer-facing half of the spec pair.
---

# System spec — the technical twin

The system spec is the LIVING technical reference for one feature: every screen→file,
data shape, branch, invariant. It is the developer-facing half of the spec pair; the
manager-facing half is the skill in `ai/` (see `dev-manager-skill`).

## Where it lives
- App feature → `docs/system/apps/<proj>/<feature>.md`.
- Shared `libs/` code → `docs/system/libs/<exact package path>.md` (mirror the code tree).
- One file = one feature. New feature → new file; never bloat an existing one.

## Hard rules (non-negotiable)
1. **All technical detail lives HERE, and only here.** The manager skill carries ZERO
   technical tokens (drift-locked): file, symbol, column, enum, event, branch → system spec.
2. **English only** — prose, headings, tables. The ONE exception is a verbatim on-screen
   string you quote (button / popup / any user-facing functional text), and it MUST appear
   as its FULL language pair `RU «…» / UZ «…»` (plus every future UI language) — never a
   bare single language. Prefer `emoji + English meaning` (`🟢 Done`, `◀ Back`); quote the
   literal pair only when the exact wording carries behaviour.
3. **Source of truth is the CODE.** `grep`/read it — never invent. Something planned but
   absent from code is marked `does not exist in code (grep empty)`, never written as live.

## Procedure (build)
1. **Read the code first** — handlers, services, renderers, models, migrations. List every
   user-facing surface and the symbol that produces it.
2. **Map Screens ↔ files** — one table row per surface → `path.py::symbol`.
3. **Document state + events** (if stateful) — enum transitions and every payload key.
4. **Walk every branch** — each flow, edge case, invariant, each citing `file.py::symbol`.
5. **Mark dead code** — symbols with no live caller, grep-verified.
6. **Write the footer** — `## Files` list + cross-links to sibling system specs.

## House structure
\```
# System — <feature>
Technical twin of the `<proj>:<feature>` manager skill. Source of truth: apps/<proj>/ code.
Cross-links: `system/<other>.md`, …

## Screens ↔ files
| Surface | File · symbol |

## State + events     (if stateful: enum transitions, payload keys)
## <flows / invariants / rules>   (each cites `file.py::symbol`)
## Dead code          (optional: dead symbols, marked "grep empty")
## Files              (footer: file list + cross-links)
\```

## Lifecycle in the dev cycle
- Design — draft alongside the design doc.
- Plan — re-review ("what outcome did we miss?").
- Execute — FINAL task: 100% match with shipped code, then run the gate below.

## Self-review — the 100%-match gate
Invoke `superpowers:verification-before-completion`, then re-read the spec against the CODE:
- [ ] every surface the feature renders → a `file·symbol` row (nothing user-visible missing)
- [ ] every state transition + event/payload key documented
- [ ] every branch / edge / invariant covered, each backed by code
- [ ] every cited `file·symbol` re-grepped — exists, not stale or invented
- [ ] dead code grep-verified and marked
- [ ] prose English-only; quoted on-screen strings are full RU/UZ pairs
- [ ] no technical token leaked into the manager skill; no manager-only wording here
- [ ] `## Files` footer + cross-links current
- [ ] a brand-new spec added to the floor list in `tests/libs/docs/test_docs_system_structure.py`
Fix inline until the re-read is clean — only then update the hand-off.

## Related skills
`dev-manager-skill` (the paired half) · `dev-design` (upstream design doc) ·
`dev-hand-off` (file-naming convention, no-thin-docs rule).
```

#### 4.5.2 `dev-manager-skill` — LOCKED (file to create at `.claude/skills/dev-manager-skill/SKILL.md`)
Mandatory invokes: `skill-creator` (narrow — description + triggering) + `verification-before-completion`
(done-gate); `superpowers:writing-skills` is required background; `harden-skill` optional.
```markdown
---
name: dev-manager-skill
description: Use when writing, updating, or syncing a feature's MANAGER-FACING assistant skill — the SKILL.md under ai/surfaces/qa-assistant/<proj>/skills/<proj>-<feature>/ that the in-bot assistant reads to answer managers in their own language. The non-technical half of the spec pair.
---

# Manager skill — the assistant's answer source

The manager skill is the in-bot assistant's ONLY knowledge of a feature. It explains, in plain
language, what the manager SEES in Telegram and WHY each rule is so. It is the non-technical half
of the spec pair (technical half: `dev-system-spec`). It is a Claude Code SKILL.md whose single
home is `ai/surfaces/qa-assistant/<proj>/skills/<proj>-<feature>/SKILL.md` — there is no `docs/` copy.

## Required background (read, do not restate)
- `superpowers:writing-skills` — the craft: keep workflow OUT of the description (or the agent acts
  on it and skips the body), progressive disclosure, the rationalization-table technique.
- `skill-creator` — SKILL.md anatomy + description/triggering optimization (used narrowly in step 6).

## Hard rules (non-negotiable, drift-locked)
1. **STRICT-RULE banner** right after the H1 (the literal block — see House structure). (lock: banner.)
2. **Zero technical content** — no file / symbol / column / enum / code token; those live in the
   system spec. (lock: flat-clean, over `ai/`.)
3. **Explain the WHY, not just the what** — every rule carries its purpose: why it exists, what
   problem it solves, how the manager uses it, the philosophy. This is the half managers actually
   ask about — make it explicit, not an afterthought.
4. **Manager's-eye view** — describe ONLY what appears on the Telegram screen (buttons, messages,
   emojis, popups); refer to every on-screen label by `emoji + English meaning` (`🟢 Wants the
   program`, `◀️ Back`), never by a code name.
5. **English everywhere except the RU/UZ tables** — prose AND screen mock-ups are English (English
   placeholders, transliterated sample names, English dates, e.g. `🌙 25 May · in 5 days`).
6. **ONE STRING = ONE TABLE** — every RU/UZ on-screen string lives ONLY in `## All strings
   (RU / UZ)` (grouped: buttons / popups / prompts / formats) OR as the sole source in a per-state
   `| State | RU | UZ |` table — NEVER both. Condition/logic tables refer to a string by emoji +
   English meaning (rule 4), never an RU/UZ copy. (lock: one-string-one-table — duplicates are the
   prime drift source.)
7. **UZ verbatim from code** — `grep` the feature's `_t(ru=…, uz=…)` (+ `weekday.py` /
   `relative_date.py` for dates); copy UZ exactly, never invent or machine-translate. This IS the
   drift audit.
8. **No bundled sub-files** — the assistant runs with `Read` disabled. Body over ~500 lines → split
   into MORE skills by sub-topic (e.g. a big `list` → `list` / `list-sorting` / `list-filters`),
   never add files. (Deliberate stricter variant of Anthropic's "split into reference files".)
9. **`name = <proj>-<feature>`** (lowercase/hyphens, no "claude"/"anthropic"); **no `trainee` /
   `тренер`** anywhere — the assistant would echo it to the manager. (locks: frontmatter name, no-trainee.)

## Procedure (build)
1. **Grep `_t(ru=…, uz=…)`** in the feature's `templates/*.py` — the raw on-screen strings (also a
   drift check against the system spec).
2. **Write the H1 + STRICT-RULE banner.**
3. **Write the body in plain English** — per surface, what the manager sees AND its WHY/philosophy
   (rules 3–4).
4. **Build `## All strings (RU / UZ)`** — grouped tables; UZ from code (rule 7).
5. **Mock-ups, if any, in English.**
6. **Write a trigger-rich `description`** — the manager's real questions/phrasings this skill
   answers + the WHY topics; no workflow. Then invoke `skill-creator` NARROWLY: use it only to
   refine this `description` and sanity-check triggering (representative manager questions select
   THIS skill) — NOT its full from-scratch interview (the house structure above is fixed).
7. **Frontmatter last** — `name` + the refined `description`.

## House structure
\```
---
name: <proj>-<feature>
description: Use when the manager asks <real questions + WHY topics> … (triggers only)
---

# <plain-language title>

> **!! STRICT RULE !!**
> This document describes ONLY what the manager sees in Telegram — buttons, messages, emojis,
> popups. NO code, NO variable names, NO database columns, NO programming terms.

<English prose: what the manager sees + WHY/philosophy; labels as `emoji + English meaning`>

## <condition/logic tables>   (reference strings by emoji + English meaning — NOT RU/UZ)

## All strings (RU / UZ)      (the SOLE home of every on-screen string, grouped; UZ from code)
**Buttons** | RU | UZ |
**Popups**  | RU | UZ |
\```

## Lifecycle in the dev cycle
- Design — draft alongside the design doc.
- Plan — re-review ("what outcome did we miss?").
- Execute — FINAL task: 100% match with shipped UI strings, then the gate below.

## Self-review — the gate (before hand-off)
Invoke `superpowers:verification-before-completion`, then:
- [ ] re-read once against every Hard rule (1–9) — all hold
- [ ] re-grep `_t(uz=…)` per string — UZ byte-matches code (the top drift source)
- [ ] body ≤500 lines (else split per rule 8)
- [ ] Triggering eval (`skill-creator`): representative manager questions select THIS skill
- [ ] Answer eval: 2–3 real manager questions answered by pulling the RU **or** UZ form from
      §"All strings"
Optional: invoke `harden-skill` to bulletproof a high-traffic skill.

## Related skills
`dev-system-spec` (paired technical half) · `dev-design` · `dev-hand-off`.
```

#### 4.5.3 `dev-ai-brain` — LOCKED (file to create at `.claude/skills/dev-ai-brain/SKILL.md`)
Covers the brain side of an `ai/` surface (`CLAUDE.md` + `.claude/rules/*` + shared `ai/common/rules/*`).
Triggered skills a surface also ships → authored via `dev-manager-skill` (which mandates `skill-creator`).
Grounded in the live brains (`potential-normalizer`, `lab-operator`, `document-reader`, `qa-assistant`)
+ two research rounds (Anthropic system-prompt best-practices · multilingual/MCP). Calibrations folded
in: judgment→brain but correctness-critical→code/harness; avoid CAPS imperatives; English skeleton framed
as a consistency/anti-leakage choice (not a proven instruction-following gain).
```markdown
---
name: dev-ai-brain
description: Use when creating or editing an LLM surface BRAIN — the CLAUDE.md system prompt plus its .claude/rules/* and shared ai/common/rules/* for a Claude-driven surface (normalizer, lab-operator, doctor, document-reader, qa-assistant). The system-prompt half of a surface — not a manager skill, not a system spec.
---

# AI brain — the system prompt of a working LLM surface

A brain is the `system_prompt` of a Claude-driven surface (injected with `setting_sources=[]`). Use
this skill to CREATE a new brain or EDIT an existing one. It is NOT a manager skill
(`dev-manager-skill`) and NOT a system spec (`dev-system-spec`). It governs three file kinds: the
core `CLAUDE.md`, its `.claude/rules/*` (layered knowledge), and shared `ai/common/rules/*`.

## First principle
The brain shapes what the agent TRIES; it never guarantees. Guarantees come from the constraint
layer — harness permissions (`disallowed_tools` / deny rules), locked RU/UZ string tables,
deterministic data filters — plus tests/evals. Write the brain well; enforce in code/harness; verify
with evals.

## Hard rules (the laws)
1. **Language & leakage** — write the brain in English (for reasoning, consistency, and so a Russian
   word can never leak into an Uzbek reply — NOT a proven instruction-following gain). One explicit
   "reply in the user's language (RU/UZ)" line. DNT terms — proper nouns, drug names, on-screen
   labels — pass verbatim from the locked table/code, never translated; inject only the relevant
   glossary slice ("use X, not Y"). Uzbek is 100% Latin (zero Cyrillic). Cross-side translation
   follows `ai/common/rules/messaging.md`.
2. **Separation of concerns** — the surface does ONLY its own job (reader reads, operator slots &
   relays, doctor judges); it never crosses into another surface's decision.
3. **Enforce in the harness, not the prose** — tool scope is set by `disallowed_tools` (removes the
   tool) / deny rules (win under every mode, incl. bypass). Prose "do not use X" is a hint, not a
   boundary: state it in the brain AND set it in the harness.
4. **Logic placement** — move JUDGMENT over unstructured input into the brain (+ MCP tools to fetch);
   keep correctness-critical, irreversible, or "what is allowed" rules in deterministic code / the
   data layer (filter violating data so the model can't act on it). Prompt enforcement is only
   probabilistic.
5. **Anti-hallucination** — permit "I don't know"; answer only from provided context; take every
   norm / price / number from the document, not memory; lose no medical detail (verbatim).

## Prompt-engineering baseline (Anthropic — apply, don't re-teach)
Right altitude: the smallest set of high-signal tokens (bloat lowers recall). Say what TO do, not
lists of what NOT to do. State the WHY once, in normal prose — avoid CAPS "CRITICAL / MUST /
FORBIDDEN" (current models over-trigger on them). Few-shot examples in `<example>` tags (3–5,
diverse). Put long inputs above the query. Mark the static brain with prompt caching. (Restyling the
existing CAPS-heavy brains repo-wide is a separate owner decision.)

## Procedure (build / edit)
1. **Take the logic from the design** — the brain's logic is the project's logic, authored in Design
   (see Lifecycle). Do not invent it here.
2. **Write `# Role`** — who the agent is, the labelled input blocks it receives, its jobs in strict order.
3. **Add `## Knowledge boundaries` + `## Output discipline`** — knows only its rules/prompt/context,
   may say "I don't know", ambiguous → ASK; the reply is exactly one of a fixed named set, no filler.
4. **Add `## Language`** — reply-language + DNT + Uzbek Latin (Hard rule 1).
5. **Add `## Tools`** (only if it has tools) — each tool's when-to-call, minimal & read-only-default,
   call-vs-ask; then set the scope in the harness (Hard rule 3).
6. **Place knowledge** — always-needed → a `.claude/rules/N-topic.md`; sometimes-needed & large → a
   triggered skill (via `dev-manager-skill`); shared by 2+ brains → `ai/common/rules/*` (see below).
7. **Add few-shot examples** in `<example>` tags; enable prompt caching on the static brain.
8. Run the Self-review gate.

## House structure
\```
# Role
<who the agent is; labelled input blocks (ACTION/HISTORY/STATE/INPUT …); jobs in strict order>

## Knowledge boundaries
<only its rules/prompt/context; may say "I don't know"; ambiguous → ASK; stays in its lane>

## Output discipline
<reply is EXACTLY one of a fixed named set; never mixed; no greeting/"done"/filler — content only>

## Language
<reply in the user's language; DNT verbatim; Uzbek 100% Latin; translation via messaging.md>

## Tools            (only if the surface has tools)
<each tool: when to call / not; minimal; read-only by default; missing arg → ASK, don't call>

## Style + domain sections
<verbatim medical detail; norms/prices from the document; observations, not verdicts>
\```

## Rules vs skills, and shared knowledge
- **`.claude/rules/N-topic.md` = a RULE** — always-loaded, single-topic layered knowledge, numbered
  (formatting / glossary EN·RU·UZ / examples / actions / domain). No `description`, no triggering,
  **no `skill-creator`**.
- **A chunk that is large and needed only SOMETIMES = a triggered SKILL, not a rule** — it carries a
  `description` and is authored via `dev-manager-skill` (which mandates `skill-creator`). Rule =
  always-loaded; skill = loaded on trigger.
- **Shared by 2+ brains → extract to `ai/common/rules/*`** (DRY, rule of three). Check what is already
  shared before writing a new rule; promote duplicated knowledge up to `common/`.
- `@import` does NOT save context (loads at launch); only a rule-vs-skill split defers load.

## Lifecycle in the dev cycle
The brain's logic IS the project's logic. In **Design** it is MANDATORY to (a) discuss the logic with
the OWNER and (b) write the brain FULLY in the design — never improvised later in Execute. Caught
something in Plan/Execute → append it and re-confirm.

## Self-review — the gate (before hand-off)
Invoke `superpowers:verification-before-completion`, then:
- [ ] follows the House structure; the WHY is stated; prose is high-signal (no bloat, no CAPS)
- [ ] Language: English skeleton, explicit reply-language, DNT verbatim, Uzbek 100% Latin, no leakage
- [ ] tool scope set in the HARNESS (deny/allow), not only prose; minimal read-default surface
- [ ] correctness-critical logic lives in code/data, not only the prompt
- [ ] rule-vs-skill choice correct; knowledge shared by 2+ brains extracted to `ai/common/rules/*`
- [ ] golden-task eval — BOTH should-do and should-refuse; grade the outcome, not the tool sequence;
      code-check > LLM-judge > human
- [ ] a brand-new brain/surface is registered where the engine wires brains

## Related skills
`dev-manager-skill` (the surface's triggered skills — mandates `skill-creator`) · `dev-system-spec` ·
`dev-design` · `dev-hand-off`.
```

### 4.6 process/stage wiring + Post-work re-verify + CLAUDE.md removal — LOCKED (Variant B)
Verbatim edits (Execute applies them; written here so Execute is mechanical, not re-derived).

**(a) `process.md` — add to `## At session END (MANDATORY)`:**
```
- **Knowledge-sync gate (before hand-off).** If this session created or changed a feature's
  behaviour, sync its docs to the shipped code before the hand-off — the technical system spec
  (`dev-system-spec`), the manager skill (`dev-manager-skill`), and any LLM-surface brain
  (`dev-ai-brain`). Draft @Design · re-review @Plan · finalize @Execute.
```

**(b) stage skills — one pointer line each (Variant B — explicit at every stage):**
- `dev-design` (at the spec-drafting step): "Draft the feature's docs with the design — system spec
  (`dev-system-spec`), manager skill (`dev-manager-skill`), LLM-surface brain (`dev-ai-brain` —
  discuss its logic with the OWNER and write it FULLY here)."
- `dev-plan`: "Re-review the feature's system spec / manager skill / brain — 'what outcome did we
  miss?' (`dev-system-spec` · `dev-manager-skill` · `dev-ai-brain`)."
- `dev-execute` (final task): "Finalize the system spec, manager skill, and any brain to 100% match
  shipped code; run each skill's self-review gate (`dev-system-spec` · `dev-manager-skill` ·
  `dev-ai-brain`)."

**(c) `dev-post-work` — add a re-verify task to the sequential gate:**
"Re-verify the three doc artifact types against shipped code — for every spec/skill/brain this phase
touched, run the self-review gate of `dev-system-spec` / `dev-manager-skill` / `dev-ai-brain`."

**(d) `CLAUDE.md` — REMOVE entirely:** delete the whole `## Spec sync — MANDATORY` section (the
SPEC SYNC + ENGLISH SKILLS + ASSISTANT DELIVERY bullets, current lines ~40–44). **No replacement,
no pointer** — the obligation lives in `process.md` (gate, always-loaded) + the three skills.
Rationale: `process.md` is itself always-loaded (auto-loaded rule + "read it every session"), so a
CLAUDE pointer would duplicate it across two always-loaded files (the prime drift source).
ALSO update CLAUDE.md's stale path line (current line ~57): `Business specs: docs/call/, docs/potential/,
docs/visa/, docs/webapp/` → `Manager skills: ai/surfaces/qa-assistant/<proj>/skills/. System specs:
docs/system/apps/<proj>/ + docs/system/libs/.` (grep CLAUDE.md for any other `docs/<proj>` ref and repoint.)

**(e) citation repoint (folds into §8 test rewrites):** the only references to the removed CLAUDE
section are drift-lock docstrings/error messages citing "CLAUDE.md § ENGLISH SKILLS / § SPEC SYNC"
(`test_manager_skills_english_only.py`, `test_manager_skills_one_string_one_table.py` — verified by
grep). Repoint each to `dev-manager-skill`, and retarget their globs from `docs/<proj>/` to
`ai/surfaces/qa-assistant/**/SKILL.md`. No rule/skill cross-reference is orphaned.

## 5. Grill results (pre-mortem + red-team)
"It is 3 months later and this restructure caused a problem — why?"

- **R1 — apps-move ordering.** The docs `apps/` grouping is a documentation convention, independent
  of the code move; but `dev-system-spec`'s template example "Source of truth: apps/<proj>/" assumes
  apps-move has landed. Mitigation: run docs-reorg AFTER apps-move (the restructure order
  libs→apps→docs→ai already enforces this); the example is forward-looking regardless. ACCEPT.
- **R2 — `apps/` conceptual vs `libs/` literal.** `docs/system/libs/` is a LITERAL mirror of the
  code package tree; `docs/system/apps/` is a CONCEPTUAL grouping (code `webapp/` stays at repo
  root; `visa` has no code yet). A future reader might "fix" `webapp`/`visa` out of `apps/`.
  Mitigation: documented here as a deliberate rule — `apps/` groups ALL project doc-trees by concept,
  NOT by code location; only `libs/` is a literal code mirror. ACCEPT.
- **R3 — drift-lock green-while-empty.** A rewritten lock that globs a wrong new path iterates ZERO
  files and passes green. Mitigation: every rewritten lock KEEPS a floor assertion (each expected
  dir exists AND is non-empty) — mirror the existing `test_skill_projects_ship_flat_specs` /
  `_twins_are_non_empty` patterns, retargeted to the new trees.
- **R4 — manager-skill locks must RETARGET, not just lose a guard.** Removing
  `test_qa_skills_mirror_docs` (ai==docs) is safe ONLY if `english-only` / `one-string-one-table` /
  `no-trainee` / `flat-clean` are retargeted from `docs/<proj>/` to
  `ai/surfaces/qa-assistant/**/SKILL.md` in the SAME phase — else the ai/ manager skills lose every
  guard. Mitigation: §8 RETARGETS these locks (a hard Plan/Execute task), and repoints their
  "CLAUDE.md § …" citations to `dev-manager-skill` (§4.6e).
- **R5 — CLAUDE.md stale path refs beyond the removed section.** Found in self-review: line ~57
  ("Business specs: docs/call/ …") is stale. Mitigation: §4.6(d) now also updates it + grep-repoints
  any other `docs/<proj>` ref in CLAUDE.md.
- **R6 — pre-existing dead code comments.** `archive_confirm.py`/`callback_confirm.py`/`finale.py`/
  a test cite `docs/potential/{archive,callback,final}-flow.md`, which DO NOT EXIST today (already
  broken). Mitigation: not caused by this move; optional cleanup noted in §3 row 9, not blocking.

### 5.1 Inversion ("what would GUARANTEE this fails?" — are we doing any of it?)
- **Move files but skip a reference site** → broken refs / silently-skipped tests. Guarded: every
  ref site enumerated (§3 rows 8–9, §4.6e, CLAUDE line-57); runtime doesn't read `docs/` (grep).
- **Delete the manager-spec locks without retargeting** → ai/ skills unguarded. Guarded by R4.
- **One giant un-reviewable diff** → mistakes hide. Mitigation for Plan: execute in small verifiable
  batches (system-spec move · flat-spec deletion · libs mirror · scripts · ignore · 3 skills · wiring
  · test rewrites), run the suite after each.
- **Scaffold folders/skills before sign-off** → unconfirmed structure. Guarded: Design only proposes;
  Execute creates per the approved plan (no files created this stage except this design doc).
- **Remove CLAUDE prose leaving the obligation nowhere** → discipline lost. Guarded: obligation lives
  in `process.md` (always-loaded gate) + the 3 skills + `dev-post-work` re-verify.
Verdict: none of the failure-guaranteeing moves are present in the plan.

(Note: `dev-design §8` references a `pre-mortem` skill; it is not installed in this environment, so the
pre-mortem / red-team / inversion were performed inline — ≥5 failure causes captured above.)

## 6. Self-review (passed)
- **Duplication** — the three new skills share parallel sections (Lifecycle / Self-review / Related);
  intentional symmetry, distinct content; not harmful. Within each skill, House structure = template,
  Hard rules = laws (sibling-consistent overlap level).
- **Contradiction** — `apps/` conceptual vs `libs/` literal could read as inconsistent; resolved by
  the explicit R2 rule. No other contradictions.
- **Completeness** — every moved path's reference sites are enumerated (§3 rows 8–9 + §4.6e + the
  CLAUDE line-57 fix added during this review). Runtime does NOT read `docs/` (verified by grep) →
  zero behaviour risk.
- **Scope** — one cohesive hygiene phase (docs tree + scripts + ignore + 3 skills + wiring); medium
  size, tightly coupled; not split further. Heavy authoring detail lives in the 3 skills, not in
  always-loaded files (right altitude).
- Fixes applied inline this review: CLAUDE line-57 update (§4.6d), R2 rule, R4 retarget emphasis.

## 7. Out of scope
See §1. Plus: the `apps/` code move, `deployment/{prod,dev}` split, `libs/` internals, `ai/`
internals, and automating the deploy migration.
