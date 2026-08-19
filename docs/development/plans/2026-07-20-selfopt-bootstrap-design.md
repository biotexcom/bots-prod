# selfheal — autonomous self-repair machine for the instruction estate — Design

**Date:** 2026-07-20 → finalized 2026-07-21
**Status:** FINAL — owner-approved 2026-07-21. Serves ALL nine phases of the «### selfheal» backlog section — no further designs are written; lives until ф9's Post-work.
**Phase name:** the backlog row was seeded as "SELFOPT-bootstrap"; the built thing is **selfheal** (D20/D22) — one name everywhere.
**Inputs:** owner phase design 2026-07-19 (deliverables A–K, memory `project_autonomous_self_repair_design.md`) · `2026-06-26-selfopt-design.md` §15 · prior-art (reward hacking is the default failure; frozen judge) · estate inventory `others/audit/2026-07-18-estate.md` · rule-guards report `others/audit/rule-guards-report.md` (2026-07-20).

## 1. Problem (frame)
- **Context:** the repo's instruction estate (skills, rules, commands, hooks, CLAUDE.md, specs, user-behavior skills) rots continuously — versions age, promises lose their guards, texts drift from code — and every repair currently queues through the owner. The owner wants "a session noticed a defect → the session repaired it", with the owner reviewing post-factum instead of pre-approving each action.
- **Decision drivers:** autonomy with PROVABLE safety (mechanical guards, never prose) · everything through the DB, no growing files · one universal repair pipeline for every artifact type · speed without quality loss (green judges untouchable) · extensible tables the machine can grow itself · plain-language artifacts (owner correction, D27 header).
- **Success criteria:** the owner's share of found defects (`found_by=owner`) falls toward zero · repairs hold (`outcome=holding`, low recurrence) · stage-time/token trends fall week over week · estate coverage grows (passports, guards, 250-cap, merged homes).
- **Out of scope (owner, D30):** night CODE-improvement runs · live-run auto-acceptance · prod-brain repairs (door closed = propose-only; mechanics recorded for the future) · Telegram delivery of anything.
- **Decision shape:** no single weighted matrix — the architecture was decided point-by-point WITH the owner across D1–D30 (each block owner-confirmed), then adversarially reviewed by a zero-context Fable session (D29). The D-blocks ARE the decision record.

## 2. Decisions (owner-confirmed, D1–D30)

### D1. The machine's overall shape — three times of operation
- **In the moment (any session):** a session that trips over an estate defect (skill lied, rule contradicts code, command points nowhere) repairs it IMMEDIATELY through the harden pipeline — without asking — IF its door is open. Behind a closed door: journal + propose, as today.
- **Saturday (one nightly bundle):** the checker sweeps the registry passports against reality and repairs/queues the rot; the retro walks the week's repairs and stamps each `outcome` (holding / recurred; recurred → revert or a new attempt), plus the normal process retro.
- **Owner (post-factum):** Saturday summary — the owner REVIEWS what was done, never pre-approves each action; veto = git revert + journal mark. Owner involvement shrinks to Saturday reading + buttons on the closed doors.
- **Insurances:** every repair is its own commit (one-revert rollback); the fixer never grades its own repair; everything lands in the journal (invisible repairs do not exist); prod is unreachable without the owner's merge.
- Owner note: Saturday mechanics and the repair pipeline got their dedicated deeper passes — D21 (runtime), D22 (Saturday/engine), D29 (adversarial fixes).

### D2. Detection — a ruler of 10 principles
- The ruler (initial set — open to extension and refinement by the machine itself):
  1. **LIE** — instruction contradicts reality (file gone, API changed, version stale).
  2. **CONTRADICTION** — two rules/skills disagree about one thing.
  3. **NAKED PROMISE** — always/never/MUST with no guard test behind it.
  4. **DEAD** — artifact nothing invokes; orphan without a home or trigger.
  5. **REPEAT** — third time searching/doing the same thing → knowledge lacks a home.
  6. **BLOAT** — oversized file, duplication, knowledge at the wrong address.
  7. **FRICTION** — a gate false-fires or a step is habitually skipped → the instruction is defective, not the people.
  8. **ROT** — artifact passport older than its rot clock.
  9. **SELF-REVIEW** — after significant work: what did I miss, what did I do twice, what could be simpler, where did time leak.
  10. **KNOWLEDGE HOLE** — repeated web/doc lookups for the same fact → the knowledge needs a home (skill/card).
- **Three detection channels:** collision during normal work (primary) · self-review after work · Saturday sweep. NOTHING scans in the background of a normal session.
- **One ruler for both sides:** the session checks itself against it, the owner checks the session against the same list. Blindness metric: share of defects found only by the checker (and by the owner) — both should fall.
- The ruler is itself an artifact with a registry row — extended and improved through the same repair pipeline, changes visible at the Saturday review.

### D3. Where the principles live — three loading tiers (by context price)
- **CLAUDE.md — the order, ~3 lines:** tripping over an instruction = estate defect → repair through an open door or journal, never walk past silently; after significant work — self-review with fresh eyes (ruler: selfheal.md); never grade your own repair.
- **`.claude/rules/selfheal.md` — the ruler, ~30 lines (full contents list: Build inventory §3-B), auto-loaded every session:** the 10 principles + the doors + where findings go. The detector must ALWAYS be in the head — on-demand loading cannot work for noticing.
- **harden-skill — the repair mechanics, loaded only when actually repairing:** ladder, RED/GREEN, per-type recipes.
- **Prose alone is not enforcement** (own statistics: only ~37% of rule promises guarded, the rest ignored for months): the self-review is anchored mechanically — the hand-off gate rejects a hand-off without a non-empty self-review section, same as it rejects a missing NOT-DONE section today.

### D4. New CLAUDE.md — principles only, ~40 lines
- Header: **Clinic Bot** (the current "Call Bot" header is one project's name stuck on the whole monorepo — a live LIE example). ONE header line for the whole monorepo listing the projects; a new project must NOT grow CLAUDE.md.
- Blocks: process (2 lines: the cycle + read process.md) · self-heal order (3 lines, D3) · principles one line each: **STRICT ENGLISH everywhere** (code, comments, any file, backlog, commits — Claude thinks in English; the exceptions are enumerated by skills: manager skills RU/UZ, user-facing strings, verbatims) · **throwaway files only in `others/`** (gitignored; no debris in the tree) · evidence or it didn't happen · scalability (no littering the repo root; a new thing = a folder designed for growth; tools live in the tools' home) · reuse before new (dry) · prod/hooks/settings — owner's button only · git: master=dev, main=prod, push/deploy on explicit ask · bot AI budget $200/mo one line · pointers (rules auto-load; skills index; docs/development/).
- Everything else in today's CLAUDE.md (the 12 "During development" mirrors, agent model tiers, budget detail, dry exception, markdown style) moves to rules/skills or dies as a duplicate. Exact line-by-line mapping = Execute work; the cut principle is fixed here.
- CLAUDE.md is itself an improvement target: **smaller and sharper is better** — every session must follow the main brain precisely, so the main brain stays short, principled, and keeps improving.

### D5. Repair is universal — one spine, thin type-inserts
- One spine for the ENTIRE estate: **RED proof** (reproducible evidence, not opinion) → **minimal fix** → **GREEN verdict by a fresh zero-context agent** (never the fixer) → **journal row** (selfheal DB) → **own commit**.
- A type-insert (harden part-file) exists ONLY where the type genuinely differs in its RED definition or verification shape:
  - `brains.md` — LLM-surface brains (`ai/**`: potential-normalizer, lab-operator, doctor-operator, qa-assistant, document-reader, common rules): GREEN = a behavioural probe run, not pytest.
  - User-behavior (qa-assistant) skills get NO separate insert — superseded by D8/D12: they are a ROW in the `skills.md` family table (their particulars: RU/UZ verbatim table, prod-runtime reader, deploy-gated effect).
- System specs need NO separate insert — their only particular ("truth = the code") is one line in the generic recipe.
- `skills-global.md` DIES after the global-skills move into the repo — they gain git + guard reachability and become ordinary skills. Consolidation shrinks the repair machine itself.
- **Experimentation right:** the repair pipeline itself keeps improving — the machine may, when it sees a reason, try an ALTERNATIVE repair approach in parallel with the standard one, compare the results, and propose "I would do it this new way". Recorded like any repair; adoption of a new standard approach goes through the Saturday review.

### D6. Journal + metrics — DB, food for the machine
- Repair journal ≡ the `repairs` table in the `selfheal` Postgres DB (no growing md files; wherever this doc says "journal", read "the DB"). Each repair carries `found_by`: `collision` / `self_review` / `checker` / `owner`. `owner` = the owner had to point the defect out — a detection failure; its share must fall toward zero.
- **Metrics are the MACHINE's food, not owner reporting:** the machine decides what to repair and whether its changes paid off. No dashboards; the owner asks ad-hoc in any session. The Saturday summary stays a repairs review (what was repaired, verdicts, what waits for a button), not a metrics report.
- Honest speed measurement: NOT "same task cheaper" (no two tasks are identical) but **stage trends** — median tokens/time for Design/Plan/Execute/Post-work week over week (transcript miner already exists: `others/retro_speed_mine.py`) + waste signals (full-suite runs per session, repeated greps/lookups, re-reads).
- Schema must SCALE: a new metric = a key in JSONB, no migration, addable by the machine itself. Table details: settled in D25.

### D7. Extra mechanisms (accepted)
- **Auto-archive:** a skill/command unused past the D23 thresholds (≥2 weeks AND ≥10 sessions; transcript miner counts) → a deletion proposal in the Saturday summary; deletion only after the owner's yes. The proposal and the decision are recorded in the DB; the CONTENT archive is git history (after the global-skills move, everything lives in the repo — git is the eternal archive; no tar needed for repo files).
- **Veto patterns:** every repair carries a class; a class with ≥2 owner vetoes is auto-demoted by the machine to "propose-only" (a selfheal.md edit through the normal pipeline, visible in the next summary). Precedent already live in /process-retro.
- **Gate false-fire accounting:** every hook block is logged; a session that catches a FALSE block marks it; Saturday aggregates ("gate X: 12 blocks, 4 false → repair the gate").

### D8. The skills FAMILY — one engine, one construction standard
- Knowledge skills (python/telegram/docker/...) · process dev-skills (dev-*, dry, harden) · manager (qa-assistant) skills · system specs (per D9) = ONE family: pure skills.
- **One engine:** created and updated ONLY via `skill-creator` + `writing-skills` (structure, description-trigger optimization, trigger eval) — never hand-rolled.
- **One construction standard:** frontmatter `name` + `description` (the trigger loaded at session start); **max 250 lines per file** (tightened from 500 — why load 500 lines where half is unneeded; the size drift-lock updates 500→250, oversized existing skills get split by the machine); bigger → part-files by domain with SKILL.md as the index of links; naming per the dry glossary.
- **In-family differences = one TABLE ROW each, not separate part-files:** truth source (official docs / session transcripts / manager questions + code / code) · GREEN probe shape · enforcement attachments (ledgers+gates only for process skills) · language (EN everywhere; qa verbatim table per D10).
- Harden file inventory after consolidation (canonical; matches the D11 tree): `SKILL.md` (spine + world×kind routing) · inserts `skills.md` (whole family, incl. the user-behavior and specs rows) · `rules.md` · `brains.md` (NEW) · `commands.md` · `hooks.md` · `gates.md` · `claude-md.md` · templates `spec-template.md` / `user-template.md` / `brain-template.md` · `self-check.md`. `skills-global.md` DIES.

### D9. System specs become skills
- Specs move OUT of `docs/system/` into skill form — so any session finds them by description instead of knowing the path. Repair-wise they are ordinary family members with truth = the code.
- Granularity RESOLVED by the D11 tree: ONE `specs/` skill — index-router SKILL.md (the only description loaded at session start) + per-project subfolders + per-feature part-files ≤250 lines. Rejected alternative (per-feature skills): sharper triggers but dozens of descriptions taxing every session.

### D10. User-behavior skills (ex "manager skills") — redefined
- Category renamed: **user-behavior skills**. Owner's defining formula, verbatim: *"a user of ANY surface must not need to know the code, but must be able to learn EVERYTHING about how it works — the skill describes the behaviour of our written code, without code."* User = anyone: manager, lab operator, doctor, owner. ONE skill per feature for every audience — no per-role split.
- **Plain language is a HARD rule:** simple, general wording understandable to whoever uses the Telegram group/bot; NO code terms, NO developer jargon (no "callback", "handler", "FSM"); things named exactly as the user sees them on screen. Applies to the skill text AND to the assistant's answers built from it.
- Full family standard otherwise: same engine, 250 cap, splitting/naming. Skill prose strictly ENGLISH; everything the user actually sees on screen lives ONLY in a dedicated verbatim table: columns RU | UZ, strings verbatim from code. **A new language = a new column.** Supersedes the old "manager skills in RU/UZ prose" convention.
- They STAY at `ai/surfaces/qa-assistant/<proj>/skills/` — the prod bot reads them from that path at runtime (moving = breaking the loader); the reform happens in place.
- **Coverage promise gets a GUARD** (today it is prose-only and the holes show: doctor 0 skills, lab 2 vs its shipped features, ad_telegram 1): "every shipped user-facing feature has a behaviour skill, synced in the SAME phase" → drift-lock (feature list ↔ skill exists) + the Saturday checker sees holes through the registry.
- Template home: `harden/user-template.md` (ex dev-manager-skill).
- Pairing principle: spec (how it is built — for developers) + behaviour skill (how it works — for users) are two halves of one feature; both are family members with one pipeline.
- Execute note: the qa-assistant brain gets the line "answer in the asker's language; on-screen strings only from the verbatim table".
- Fact check (2026-07-20): skills under `ai/` exist ONLY at `ai/surfaces/qa-assistant/<proj>/skills/` (qa · potential · call · lab · ad_telegram · webapp, ~32); the other surfaces are brains (CLAUDE.md + rules), no skills.

### D11. Skills consolidation — the target tree (similar skills MERGE into one named skill-folder)

**SUPERSEDED IN PART by selfheal-f7b (2026-08-19), which SHIPPED this consolidation.** Three
of the names and one whole row below did not survive contact with the vendor's own rules:
the four groups are GERUND-named — `writing-python`, `building-telegram-bots`,
`building-webapps`, `running-infra` — because `python`/`infra` are the class the vendor's
avoid-list names (`documents`/`data`/`files`) and the name is what feeds selection; and the
`dev/` row was CUT, because merging the five process skills would rewire `process.md`'s stage
table and every commit gate for about four description slots, while those five are already in
the repo, already guarded and already under the cap. The `webapp/` row also split in two: the
Mini App SDK lives with the bot (`building-telegram-bots`), the front-end with the webapp
(`building-webapps`). Read the shipped tree in `docs/system/tooling/selfheal.md` and
`.claude/skills/`; the block below is the 2026-07-20 intent, kept for its reasoning.
```
.claude/skills/                  ← the ONE skills home (git)
├── python/    SKILL.md index + parts: idioms · patterns · architecture · performance
│              · async · errors · testing · logging · typing        (merges 12 ex-global)
├── telegram/  index + parts: bot-api · webapp-sdk · mock-server    (merges 3)
├── webapp/    index + parts: architecture · styles · js-modern · js-performance
│              · forms · ios-style · testing · audit · lint · test  (merges 10)
├── infra/     index + parts: docker · docker-networking · postgres · redis · fastapi (merges 5)
├── dev/       index + parts: design · plan · execute · post-work · hand-off (merges 5 process skills)
├── dry/       stays as is
├── harden/    the repair machine (see D12) — ABSORBS dev-system-spec → spec-template.md,
│              dev-manager-skill → user-template.md, dev-ai-brain → brain-template.md
│              (+ brains.md repair insert); skills-global.md DIES
├── specs/     NEW: index-router + per-project subfolders, per-feature parts ≤250 (from docs/system)
└── pre-mortem/ stays separate (methodology, not a Python knowledge part)
ai/surfaces/qa-assistant/<proj>/skills/   ← user-behavior skills stay (prod runtime path)
~/.claude/skills/                         ← EMPTIES (27 merged into repo; 13 debris dirs + broken symlink deleted)
docs/system/                              ← EMPTIES (content became specs/)
```
- Session-start description list shrinks ~40 → ~10; trigger quality held by each index's description.
- Everything referencing old skill names (process.md stage table, hooks, gates, cross-skill links) is repointed at Execute under a zero-broken-links guard.
- dev-ai-brain dissolves into harden like the other two authoring skills (decided at the brains discussion, D15/D16): repair knowledge → `brains.md`, authoring template → `brain-template.md`.

### D12. The gradations table and its home
- Common block (whole family): creation ONLY via skill-creator + writing-skills · frontmatter name+description trigger · ≤250 lines/file · parts + SKILL.md index when bigger · dry-glossary naming · registry passport · one repair spine (RED → fix → GREEN by fresh agent → journal → own commit).
- Differences table (the ONLY per-type content; columns: truth source · GREEN probe · language+exceptions · hooks/gates · reader+effect of an edit · rot speed):

| Category | Truth source | GREEN probe | Language | Enforcement | Reader / effect | Rot |
|---|---|---|---|---|---|---|
| Knowledge (python, telegram, webapp, infra) | live official docs (context7/web), never memory | claims checked against docs | EN | none | dev sessions; immediate | FAST (external versions) |
| Process (dev, dry, harden) | real session transcripts | zero-context agent performs the step as written | EN | YES: ledgers + commit gates + write-gate; a repair MUST preserve them | dev sessions; immediate | medium (our process changes) |
| Utility (audit/lint/test parts) | the tools themselves | tool run | EN | none | dev sessions | medium |
| User-behavior (qa-assistant) | user questions + code verbatims | user question → correct answer in RU AND UZ, jargon-free | EN prose + verbatim table RU\|UZ (the only English exception); plain language hard rule | none | PROD bot at runtime; effect only after deploy | per feature release |
| Specs | the code | "spec = code" check | EN | cycle sync-gate (draft@Design → final@Execute) | dev sessions + assistant as reference | per feature release |

- **Permanent home of this table: `harden/skills.md`** (the family insert — open exactly when working on a skill). The design doc carries it only for the phase's lifetime (designs are ephemeral). `artifacts.type` values = exactly these categories, so the DB and the table speak one language.

### D13. CLAUDE.md carries a "where to find things" map
- The pointers block becomes a one-line-per-home map: feature behaviour truth → `specs` (consult BEFORE changing a feature) · technical knowledge → skills by description · reuse → `dry` · process → `dev` · estate repair → `harden` · code rules → `.claude/rules/` (auto-load). A new home = one new line; CLAUDE.md does not otherwise grow.

### D14. Separate phases for the big migrations
- **specs-migration** (docs/system → specs skill) and **global-skills merge** (27 → python/telegram/webapp/infra) are SEPARATE phases: dozens of artifacts each, every one through skill-creator (structure, description, trigger eval) — too big for the core phase. Both are prime candidates for AUTONOMOUS execution by the machine once the core is proven (like passportization, D-deliverable).

### D15. The TOP level — two worlds, one symmetric estate hierarchy
- The skill categorization (D8–D12) is a LOWER floor; ABOVE it sits the main division: **the development world vs the production world**. The world determines the two most important things: **how a repair is PROVEN** (dev: deterministic gates ruff/mypy/pytest + zero-context agent probes; prod: behavioural probes, 2–3 runs, frozen judge) and **when it takes effect** (dev: immediately, next session; prod: only after the owner's deploy).
- Both worlds have the SAME five kind-slots (symmetric; empty slots reserved):

| Kind | Dev world (read by dev sessions) | Prod world (read by the bot at runtime) |
|---|---|---|
| brain | monorepo `CLAUDE.md` — 76 lines (target ~40) | `ai/surfaces/*/CLAUDE.md`: normalizer 56 · lab 183 · doctor 104 · assistant 72 · document-reader 46 |
| rules | `.claude/rules/` — 16 files / 637 lines | `ai/common/rules/` 7/329 + per-surface (normalizer 8/586, doctor 1/316) |
| skills | knowledge · process · utility · specs | user-behavior (~32, qa-assistant) |
| commands | `.claude/commands/` (10) | — none yet, SLOT RESERVED (owner: "maybe later") |
| hooks | `.claude/hooks/` + gates (11) | — none yet, SLOT RESERVED |

- **Rules are ONE kind across both worlds**: same recipe (unit = a promise/instruction); the world changes only the proof — dev rule → guard test, prod-brain rule → behavioural probe (it is a brain part).
- Level logic in one line: **world says "how we prove it and when it lands", kind says "which repair recipe", category says "which nuances inside the recipe", part says "where the text lives".**
- **Where the hierarchy is stored:** (1) the LIVING instance = the `artifacts` registry — columns `world` · `kind` · `category`; every estate unit is a row; all machine questions are SELECTs over these three. (2) The readable DEFINITION = harden: the level-1/2 map (world × kind → which insert) in SKILL.md's routing; level-3 category tables inside the kind inserts. (3) Short consequences only: selfheal.md carries the doors; CLAUDE.md carries one pointer line. The design doc holds it only for the phase's lifetime.
- Insert routing by world × kind: dev brain → `claude-md.md` · prod brains → `brains.md` · skills of both worlds → `skills.md` (differences are table rows) · rules → `rules.md` (with the prod-proof note) · commands → `commands.md` · hooks → `hooks.md`/`gates.md`. When prod commands/hooks appear, they add a `world=prod` row to existing recipes — no new machinery.

### D16. How prod brains are repaired + their door + roadmap
- Same spine, behavioural proof: RED = the brain misbehaved (failed probe, prod incident, owner complaint) → minimal text fix in a worktree → GREEN = rerun of the surface's FROZEN probe bank, 2–3 runs (non-determinism), judge + bank OUTSIDE the fixing session's reach, any diff touching them = auto-reject (prior-art lesson; same construction as the conveyor-2 brain-polish polygon — that project's own ф10, not a phase of THIS map) → journal → own commit. **Reaches prod only via the owner's normal deploy.**
- **Brains door opens PER SURFACE, by probe-bank readiness**: a surface with a frozen probe bank → door open; until then journal + propose. (The same "door by guard readiness" rule — here the guard IS the probe bank. conveyor-2 banks are born in that project's brain-polish polygon; the normalizer has partial probes today.)
- Prod-brain rules are brain parts — repaired the same way.
- **Roadmap (owner):** prod brains later move to "no rules — skills instead": a thin CLAUDE.md conductor + skills loaded by description — the same progressive disclosure being built for the dev world, applied to prod (less context per bot turn = cheaper + faster). NOT in this phase; after the conveyor-2 brain-polish polygon provides the measuring stick.

### D17. Brain lifecycle — the brain engine (mirrors the skills engine)
No official Anthropic "brain-creator" exists (verified against docs 2026-07-20: `skill-creator` evals are skills-only; `/init` is one-shot dev-CLAUDE.md generation; `claude-md-management` audits without evals; the Console Evaluation Tool is manual/browser-only). Our procedure IS the engine, assembled from official bricks:
- **Engine mapping:** skill-creator ↔ `harden/brain-template.md` (birth checklist) · trigger-eval ↔ probe-bank run · writing-skills wording test ↔ "the text WORKS on a probe, not sounds right" · 250-cap ↔ thin conductor CLAUDE.md + rules-parts, size watched (lab-operator at 183 is already a diet candidate) · language: strictly EN, code-shared vocabulary = enums.
- **Lifecycle:**
  1. **Create** (new surface): per brain-template.md — who am I / whose messages I see · available actions+tools · reply format · hard bans · what I do NOT do. Thin conductor + rule parts; shared `ai/common/rules/` are referenced, never copied. **HARD RULE: the probe bank is born WITH the brain** — minimum scenarios covering each duty, written in the same phase. A brain without a bank is not created, it is hoped for.
  2. **Extend** (a phase adds behaviour): knowledge-sync in the SAME phase — minimal text insert + NEW probes for the new behaviour + full-bank rerun (old behaviour intact). The bank grows with the brain and stays complete.
  3. **Rewrite/polish** (structure, diet, tone): worktree → edit → frozen bank 2–3 runs → judge out of reach → journal → owner deploy. A brain may SHRINK if the bank holds (the brain-polish principle).
  4. **Repair** = same path as 3, entered via a RED incident (D16).
- **Probe-bank format: steal the skill-creator evals pattern** (proven by Anthropic on skills): `evals.json` scenarios → fresh subagent run per scenario → grading → benchmark (pass rate / time / tokens). Applied to brains, not reinvented.
- **Detector + door in one rule:** the checker flags a brain without a bank (RED); D16's door opens only for surfaces WITH a frozen bank.
- Homes: creation/extension procedure → `harden/brain-template.md`; repair/rewrite → `harden/brains.md`; the banks themselves live outside the fixing sessions' reach — their exact home is NOT settled in this design (dropped per D30: brains are not repaired in this construction; settles if/when that door opens).

### D18. Doors — final map (owner-confirmed 2026-07-20)
→ SUPERSEDED for the HOOKS door by the f5a design (closed at Post-work 2026-07-29; git log `861d99207`, shipped state `docs/system/tooling/selfheal.md`) §4.6 (ф5а, shipped 2026-07-28): hooks are
OPEN behind their manifest battery, not the owner's button. `settings.json` and NEW hook
wiring are unchanged — still the owner's, forever.

A door = permission for the machine to repair a category ITSELF, without asking; open only when its mechanical guard exists. The full map:

| Door | State | Guard that opens it |
|---|---|---|
| Skills (whole family, both worlds) | **OPEN** | write-gate hook, battle-proven |
| Pure text moves (CLAUDE.md → rule, verbatim) | **OPEN** | /prove-pure-move verbatim proof |
| Rules + CLAUDE.md (dev) | opens with the **rules-gate** ("an edit carrying a promise must carry/keep a green guard test, else block") — built as part of this work | rules-gate |
| Prod brains | **per surface**: frozen probe bank exists → open (D16/D17) | the probe bank |
| Hooks + gates | **CLOSED now — owner button.** Machine finds the defect, prepares the diff, runs the block/pass battery itself; owner applies. Two proposal paths: **urgent** — in the moment, diff+green battery straight to the owner, one click, work continues (an unattended session that hits it parks the slice and ships the diff in the morning report); **planned** — the week's non-urgent hook diffs batch into the Saturday summary, each one click. **"Last door" (future, separate effort, NOT this phase):** may open once FROZEN batteries exist — hook scenario batteries stored outside the fixing session's reach (like the judge); a hook edit must rerun them green; a diff touching the battery itself = auto-reject. |
| settings.json | **CLOSED FOREVER — owner button** (confirmed). It is the outer lock: it defines what an autonomous session may write at all; a machine that can edit settings can grant itself any right in one diff. The verify-the-verifier chain must end OUTSIDE the machine — at the owner. Machine prepares the diff; owner clicks. |

### D19. Growing the estate — creation through the same doors (owner-confirmed 2026-07-20)
The machine not only repairs the estate — it GROWS it. Rules:
- **Creation door = the category's repair door.** New skill/part — open (only via skill-creator, full family standard, registry row, journal entry kind=created). New command — open (GREEN = a run). New rule — after the rules-gate; until then a proposal. New hook — owner button. New PROD artifact (brain, surface) — that is PRODUCT, not estate: owner + normal cycle only (exception: the user-behavior skill of a new feature — demanded by the coverage guard, born in the feature's phase).
- **Detectors** (already in the ruler): №10 KNOWLEDGE HOLE — repeated lookups of the same fact (the Saturday miner finds them mechanically in transcripts). **context7 / live official-doc fetches are EXCLUDED** — library truth must stay live-fetched, never baked into skills (baked docs = guaranteed rot); the detector counts only repeated NON-doc lookups: our own gotchas, patterns, infra facts. №5 REPEAT / self-review — "third time typing the same action chain" → a new command. Standing friction → a rule-line proposal.
- **Anti-bloat counterweight (creation is HARDER than repair):** rule of three with EVIDENCE (≥2–3 documented repeats, links to transcripts/journal — never "seemed useful"); dry-check first (extend an existing home over creating a new one); the auto-archive loop closes it (created → miner counts invocations → unused past the D23 thresholds, ≥2 weeks AND ≥10 sessions → deletion proposal). The estate breathes: grows on evidence, shrinks where dead.
- **Knowledge maintenance is THREE moves, not one:** extend the missing · prune the stale in the SAME touch (baseline: Python 3.13+ — lines teaching older ways go under the knife on first touch) · **DELETE the whole skill when it is wholly outdated** (RED-proven wrong) — autonomously, through the open skills door; git history is the archive. Merely-unused-but-not-wrong stays the D7 proposal path (judgment, not proof → owner).
- **Everything through the DB — no new tracking files, ever:** lookup counters, skill/command invocations, repeated chains — rows in `selfheal` (JSONB metrics, written by the Saturday miner). Principle: data lives in the DB; files exist only for instructions.
- **Success metric: "never search twice"** — the repeat-lookup share must FALL after each skill birth; if lookups continue, the trigger is defective → normal RED repair.
- **DB safety (owner concern — the dev Postgres is used for testing):** `selfheal` is a SEPARATE database on the native Postgres (never a schema inside `bots_dev`); repo tests hit the dedicated :5433 container only, so their TRUNCATE/cleanup physically cannot reach it; cleanup fixtures and bot migration namespaces know nothing of selfheal (its migrations live in their own namespace); the Saturday run dumps `selfheal` to `tooling/selfheal/backups/` (gitignored) as a cheap restore point.
- Prior-art web sweep on "how others do this": DONE — findings and adopted steals recorded in D20; raw reports in `others/research/`.

### D20. The feature name, the in-the-moment cycle, and prior-art adoptions (owner-confirmed 2026-07-20)

**Name: selfheal (RU: само-починка).** "Autocorrection" kept as a spoken synonym; file/DB names use `selfheal`.

**The in-the-moment cycle** (inside ANY working session — Execute, Design, any; Saturday is a separate topic):
1. **Trip.** The instruction said one thing, reality another (file gone, command fails, rule contradicts code). The current work step is finished cleanly — the finding does not abandon the main task.
2. **Classify.** Which unit is broken: world (dev/prod), kind (skill/rule/command/hook/brain) → the door map says whether repair is allowed.
3. **Door closed** → journal the finding as a proposal (urgent → owner immediately), return to work. End.
4. **Door open → repair now.** Open the kind's recipe in harden.
5. **Prove the breakage.** Reproducible, never opinion: this command → this error; this quote → this contradicting code. The proof is saved.
6. **Minimal edit.** Only the sore spot, as a delta. Full-file rewrites FORBIDDEN (ACE: an LLM rewriting its own text silently drops detail — "context collapse").
7. **Re-run the broken operation** (SkillOpt steal): the EXACT operation that tripped now passes — not "the fix looks right" but "the broken thing works".
8. **Independent confirmation.** A separate fresh helper with zero memory of who fixed what gets ONLY the proof from step 5 and reruns it. Confirms → proceed; fails → the edit is reverted, the finding stays open in the journal. The fixer NEVER confirms itself.
9. **Journal row** (selfheal DB): what broke, found_by, the proof, the change, the verifier's verdict, resources spent.
10. **Own commit** — the repair never mixes with the main work; undo = one revert.
11. **Back to the main task.** Small repair = minutes; a big one that does not fit the session → journaled as "needs its own effort".

**Prior-art adoptions (13 + 1):**
From the broad sweep: (1) offline re-run of the originally-failing operation (SkillOpt — the biggest single steal, step 7); (2) computable rot math: age + declared TTL + symbol-drift (do cited paths/symbols still exist — near-free weekly check) + 14-day grace for newborn artifacts (dosu + mem0); (3) importance tiers with `critical` = archival-immune + "owner-authored is never auto-archived" (Hermes); (4) judge hardening: known-negative probes (plausible-but-empty diffs the judge MUST fail) — frozen weights alone are gameable under repeated optimization (0.72→0.94 judge-pass at flat 0.20 true quality); our one-shot fresh verifier is the right shape; (5) close the validity window instead of DELETE (`invalid_at`) — "what did we believe on date X" stays queryable (Zep); (6) 30 days without recurrence → journal entry auto-closes as `holding` (Datadog flaky-test pattern); (7) delta edits only, never blind rewrite (ACE).
From the SkillOpt deep read: (8) sandboxed verifier invocation — `claude -p --disallowedTools '*' --disable-slash-commands`, isolated cwd, hard timeout, cheap model; (9) self-recursion filters — the miner/checker NEVER trains on its own repair/verifier session transcripts; (10) per-edit applied/skipped accounting — a silently-skipped edit is a FAILURE, not "applied"; (11) budget contract "stop cleanly and report what was skipped — no silent truncation"; (12) concurrency lock on scheduled runs (they lack one — documented gap); (13) real token usage counted in the journal, never len/4 estimates.
Added on owner's challenge: (14) **the repair prompt's WORDING is itself a safety lever** (Anthropic inoculation result) — one line in the recipe.

**Deliberately deferred (kept in `others/research/` with sources):** GEPA Pareto candidate sets (would fit a future night-CODE effort — OUT of this design's scope per D30) · SkillOps typed dependency graph (YAGNI at our estate size — registry links suffice) · hookify output format (until the hooks door opens).

**Key SkillOpt verdict:** their own data legitimizes our auto-apply-behind-doors: the catastrophic collapse (0.554→0.026 in 5 nights) occurred ONLY with the verification gate off; gated mode stayed stable. Safety comes from the GATE, not from the human button — and our per-repair fresh verifier is stronger than their score-only gate. Their human-adopt-everything flow is the conservative envelope; our doors + post-factum review sit inside the proven-safe zone. NO greedy/gateless mode may ever exist in our machine.

### D21. Runtime mechanics — when a working session interrupts for a repair (owner-confirmed 2026-07-20)
Prior-art sweep (`others/research/mid-task-repair-interruption-2026-07-20.md`): NOBODY has a mature inline-fix story (the skills-lifecycle survey flags it as under-documented — our design fills a real gap); mid-task self-interruption measurably degrades the main trajectory (InterruptBench) — hence the parallel-helper tier.
- **Front door — classify the failure BEFORE picking a tier:** transient (network blinked → just retry, nothing to repair) · broken-but-avoidable (work around now + journal) · broken-and-blocking (the only class that justifies pausing). Repair attempts capped at 1–2, then forced demotion to workaround+journal (blind-retry dominates failed agent trajectories, 44–76%).
- **Tier 1 — fix on the spot** (same session): ONLY when the breakage blocks continuing, or the fix is trivial — **≤5 min AND ≤3 files AND only artifacts already in hand** (three independent sources converge on these numbers; same wording as testing.md §22 quick-fix). Finish the current step cleanly → run the D20 cycle → own commit → return.
- **Tier 2 — fix in the background** (main work never stops): defect does not block, door open, fix clear (≤~30 min), no file overlap with the main session's edits. A background helper agent works in ITS OWN worktree, runs the full D20 cycle itself, reports by notification. GATE: the helper must have a machine-checkable done-condition (test/probe goes green) — otherwise it is Tier 3.
- **Tier 3 — journal for later:** everything big, cross-cutting, door-closed, or over budget → journal row "awaiting its own effort"; picked up by Saturday or a free session. **Session-start maintenance step:** a free session sees "ready-to-take" repairs from the journal at entry and may take one before its main work. Promotion by evidence: one anecdote journals; accumulated evidence schedules.
- **Interruption budget:** max 1 on-the-spot + 1 background repair per session; everything beyond → journal. The session was sent to build a feature, not to become a janitor.
- **Resume safety:** BOOKMARK before touching anything — "what I was doing, what's next" into the ledger/journal (journal-then-fix, NEVER fix-then-remember); journal entries are two-state (NEEDS_FIX → RESOLVED) so a crash mid-repair leaves an open entry the next session sees; after the repair, explicitly re-read the bookmark and restate the next step (models measurably lose the thread otherwise).
- **Provisional flag:** an artifact fixed on the spot is marked provisional until N clean subsequent uses; only then its passport restamps as verified.
- **Model policy (owner):** repairs run on **Sonnet** by default — repairs are mostly mechanical, and safety comes from the pipeline, not the fixer's brilliance. The verifier is a SEPARATE fresh Sonnet session with zero context — same model, two independent heads — but it is NEVER dispatched by the fixer (D29-C3 supersedes the earlier wording): the conductor dispatches it (Saturday), or it pulls its brief from the DB-registered probe (in-the-moment); sandboxed: no write tools, isolated cwd, timeout; known-negative decoys guard against rubber-stamping. Escalation ladder on demonstrated failure only (final form: D26 advisor policy): attempt 1 = Sonnet fixer, hard repairs with an Opus advisor attached; attempt 2 after a verifier rejection = Fable as the MAIN model, no advisor; then forced demotion to the DB. Never escalate preemptively.

### D22. Saturday + the engine + the home (owner-confirmed 2026-07-20)
→ SUPERSEDED for D22.4 (the report) by the f5a design (closed at Post-work 2026-07-29; git log `861d99207`, shipped state `docs/system/tooling/selfheal.md`) §4.8: the report is no longer pull-only
DB rows — `finish_run` raises `state.report_pending_run`, `session-start.sh` prints the
pending numbers line, and a run left unreported for 7 days becomes a repair.

- **Home + name:** the engine lives at **`tooling/selfheal/`** (scripts, conductor, systemd units, checker; `backups/` subfolder, gitignored, for DB dumps). The root `optimizer/` folder (interim retro timer + script) is absorbed here and dies as a name — "optimizer" was the stale June name for a different, bigger thing (Axis A). **One name everywhere: `selfheal`** — the rule (`selfheal.md`), the engine (`tooling/selfheal/`), and the DATABASE (renamed from the working title `selfopt` → **`selfheal`**).
- **The Saturday bundle** (one nightly chain, starting **03:00 Europe/Kyiv** — schedule details in D25):
  1. **Alarm:** systemd timer wakes the conductor script (spends no tokens itself).
  2. **Interlocks before start:** owner switch on? · $200-pool budget available? · LOCK against a second concurrent run (SkillOpt's documented gap) · no live owner work in progress.
  3. **Works, in order:** rot checker (computable formula: age + TTL + symbol-drift over cited paths; 14-day newborn grace) → package/plugin update pass (D23) → transcript miner (stage timings, repeated lookups, invocation counts → DB) → retro (outcome stamps holding/recurred, 30-days-clean auto-close, veto patterns, proposals) → DB dump to `tooling/selfheal/backups/`.
  4. **Report = DB rows only — NO Telegram delivery** (owner 2026-07-21: infrastructure not built and not wanted; he asks himself): "show me Saturday's report" in any session → one SELECT (repairs + verdicts · diffs awaiting buttons · deletion candidates · spend). A tripped circuit breaker is visible via the session-start numbers line.
  5. **Survivability** (= the run is unkillable, not a quality check): hard timeout · max-turns cap · on crash, RESUME the same session by its id (work not lost) · full transcript archived.
- **Conductor loop (owner-confirmed):** timer → conductor script → the **Saturday head session (Opus — weekly deep thinking: retro patterns, repair ordering)** reads the DB queue and loops: per repair, a fresh **Sonnet fixer** in its own worktree → the head dispatches a fresh **Sonnet verifier** with the DB-registered probe (sandboxed; never handed anything by the fixer — D29-C3) → verdict to DB → next. Until: queue empty OR budget OR time — whichever first. The remainder stays honestly "waiting" in the DB (no silent "did everything").
- **Big repairs from the DB** are taken as their OWN efforts later: medium ones by a free session (session-start maintenance step), architectural ones through a full Design → Plan → Execute cycle. Terminology: the journal IS the database — say "the DB".
- **Parallelism model (owner-confirmed):** never one-by-one, never all-at-once — BATCHES with a ceiling. The head groups the queue by NON-OVERLAP (different artifacts → parallel; same file/skill → strictly sequential); as one fixer finishes, the next non-overlapping item takes its slot. Order by DB priority: blocking/urgent first, then cheap fast wins, then the rest. Every repair stays atomic (own worktree, own verifier, own commit, own DB row) — one crashed fixer never touches the others.
- **LIMITS (owner-set 2026-07-20; one config in `tooling/selfheal/`, FROZEN — changed only via an evidenced retro, never ad-hoc — the SkillOpt recipe-brittleness lesson):**
  1. Concurrent fixers: **4** (hard ceiling 6, never above — each fixer = worktree + tests + its verifier).
  2. Repairs per Saturday run: **12** — the rest stays honestly "waiting" in the DB.
  3. Attempts per repair: **2**, then forced demotion to the DB (D21).
  4. Whole Saturday bundle wall-clock: **3 h** hard timeout — overrun → clean stop + "done/skipped" report.
  5. Saturday spend: **$10** cap (~5% of the shared $200/mo pool) — exhausted → no new launches, report.
  6. Max turns per session: **150** (as in the working interim retro).
  7. In-the-moment (normal session): **1 micro + 1 background** repair per session (D21).
- **File accumulators DIE into the DB** (data in the DB; files only for instructions): `docs/development/process-observations.md` · `docs/development/retro-reports/` · `docs/development/skill-scoreboard.md` · miner stats in `others/retro/`. Everything that triggers/reads them (CLAUDE.md "Propose improvements", dev-post-work, /process-retro, the retro script) is repointed in the same phases (ф4 Saturday + ф5 CLAUDE.md, final D30 numbering) under a zero-broken-links guard.
- **Web-search freshness rule** (baked into every recipe with an internet step — harden, checker, research): put TODAY'S DATE into the query, filter for newest, accept only primary-source-verified claims. Live proof of need: our own June design cited a nonexistent env var (`CLAUDE_CODE_UNATTENDED_RETRY` — verified absent from official docs 2026-07-20; fix that June line in the phase).
- **Native-features check (2026-07-20, official docs):** Claude Code's native scheduling is CLOUD-only (cannot reach our Postgres/repo) → systemd stays for local runs; native task lists are session-scoped/7-day → the Postgres queue is confirmed as the only durable substrate; usable out of the box: `--resume <session-id>`, `--output-format json` (session id + cost), background agents in headless mode (10-min wait cap, env-adjustable), fast-start mode, systemd `Restart=on-failure`.

### D23. Package/plugin update + deletion mechanism (owner-confirmed 2026-07-20; = П17 absorbed)
Memory precedent: П17 (retro 2026-07-18 §17, owner-agreed design) — weekly plugin-update automation; proven case: natively auto-updated-in-theory superpowers sat pinned-stale for 12 days. Prior-art sweep: `others/research/plugin-update-cleanup-2026-07-20.md`.
- **Why the checker must exist:** Claude Code bug #52218 (closed "not planned") — plugin auto-update leaves HOOK-CARRYING plugins (hookify, claude-mem, superpowers) with hooks pinned to stale install paths; they need an explicit `claude plugin update`. Native auto-update is broken exactly for our most important plugins.
- **Objects:** installed plugins (Anthropic official + community) and skill-package dependencies. Our OWN skills are NOT here — after consolidation they are repo files maintained by the repair machine, not by version updates.
- **Storage:** a registry row per package (kind=package: name · source · installed version+sha · pin? · last checked · latest available) + a separate **updates-history table** (when · from→to · verified by what · outcome held/rolled-back). Inventory fills itself: `installed_plugins.json` + `claude plugin list --json`; drift = `git rev-list --count` against the marketplace clones.
- **Update policy (Renovate/Dependabot model):** marketplace catalog refresh = always auto, logged · Anthropic-official patch/minor, release ≥3 days old ("baked"), SMOKE BATTERY green (plugin validates + one skill answers + hooks fire) = auto-apply with auto-rollback to the previous sha on red · community plugins / major bumps / anything touching hooks, settings or MCP config = owner-review row in the Saturday report (old→new, commits-behind, changelog link) · security-flagged = immediate lane, bypasses the schedule, still smoke-gated, pages the owner.
- **Usage tracking + deletion (extends D7/D19 to ALL kinds):** usage columns (invocations · last used) on every registry row; the miner fills them — skills/commands from transcripts, hooks from their fire logs, plugins via their skills. Thresholds copied from Claude Code's native heuristic: unused **≥2 weeks AND ≥10 sessions** → candidate. **Per-kind signals for passive components** (a hook is measured by fires, a theme is not "invoked" at all — never judge passive value by invocation counts). Deletion is TWO-step and never automatic for owner-authored artifacts: candidate → owner yes → `disable` for one cycle (cheap reversal) → uninstall only after a second unused cycle. Owner-pinned rows are never proposed. Nobody in published practice does transcript-mined usage deletion — this part is ours.

### D24. The optimization goal function + the machine improves the process itself (owner-confirmed 2026-07-20)
- **Dev-process skills (dev-design/plan/execute/post-work) DO change** — open skills door, with the process particular (preserve ledgers/gates; GREEN = zero-context probe) PLUS a counterweight: a process edit is dearer than a knowledge edit (a bad dev-execute edit degrades every future session) → **process-skill edits enter WITH a metric proof** ("step X eats 30% of Execute time — measurement attached") and are **verified by trend**: 2 weeks later the retro checks the metric moved; didn't → revert-proposal (§15.7 rule, now with DB numbers).
- **Full right to invent metrics:** the machine adds ANY measurement without asking — cheap and reversible (JSONB key, no migration). Automatic counterweight: a metric that influenced no decision for N weeks = auto-archive candidate like any dead artifact.
- **Goal function (homes: 3-4 lines in `selfheal.md`; code hypotheses seed the code skill, deliverable I):**
  - FASTER: same work in fewer tokens and minutes, per cycle stage, trend week over week.
  - NEVER WORSE: speed is never bought with quality — the judges (lint, mypy, tests, gates) are untouchable; "faster" counts only with green judges.
  - MECHANISM: metrics find the most expensive spot → the machine improves (rule / skill / structural change) → the trend confirms or reverts.
  - Seed hypotheses (owner's first look; the machine extends): first-pass-clean code (pre-submit lint+mypy discipline or a pre-write check rule) · targeted test groups in seconds during the edit loop (the test container already delivers), full suite only on "done" · parallelize independent Execute tasks.
- **Changing the CYCLE itself (add/split phases, automate owner-finger steps): propose — anything; change the constitution — via the owner.** The cycle is higher-order rules with no mechanical guard. Flow: evidence accumulates as DB proposal rows → Saturday shapes a complete proposal when the rule-of-three is met → ONE owner yes → it becomes the standard and the machine maintains it as a normal skill. The owner's "run everything live like on dev without my fingers" goes STRAIGHT into the phase map as a candidate phase (live-run stage) — not waiting for the machine to mature it.
- **Mock Telegram server joins the estate:** a registry row with a passport whose rot clock is tied to aiogram/Bot API versions; the Saturday head dispatches a Sonnet agent to run `/mock-sync` (drift vs current aiogram/Bot API + parity locks) → findings to the DB: small → fixer via the normal pipeline, large → proposal. The `/mock-sync` command itself is an ordinary open-door artifact (first repair already known: its scope text is stale per the estate audit). New mock methods for easier testing arrive via the goal function (metrics show tests suffering without method X → proposal).
- **Table principle confirmed:** stable core columns + flexible JSONB; extension = a new key without migration; NARROWING = the key stops being written and dies by itself (dead metrics auto-archive).

### D25. The `selfheal` database — final schema (owner-confirmed 2026-07-20)
→ SUPERSEDED for the repairs STATUS SET by the f5a design (closed at Post-work 2026-07-29; git log `861d99207`, shipped state `docs/system/tooling/selfheal.md`) §4.1 (migrations 002+003):
`owner_reviewed` is removed; `closed` + `close_label` + a mandatory `close_reason` replace it,
and `action`/`result_summary` split the prescription from the fixer's summary. Three CHECK
laws now bind every writer.

Separate database on the native Postgres (never inside `bots_dev`; repo tests hit only the :5433 container; own migration namespace; Saturday dump to `tooling/selfheal/backups/`). **All time UTC end-to-end** (`timestamptz`; machine reports stay UTC — this is machine-facing work; timezone.md registry gains the row in the same change). **Six tables**, all on the formula "stable core columns + JSONB `meta`, extension = new key without migration, narrowing = key stops being written and auto-archives":
1. **`artifacts`** — the estate registry, one row per unit: path · world (dev|prod) · kind (brain|rule|skill|command|hook|package) · category (skills) · subject | passport: verified_version · verified_at · truth sources · rot_speed/ttl | protection: guard? battery? probe-bank? · importance (critical = archival-immune) · owner pin | usage: invocations · last_used_at (per-kind signal; hooks = fires) | validity window: valid_from · invalid_at (supersede closes the window, never DELETE) | `meta` JSONB.
2. **`repairs`** — findings-and-repairs journal, ONE row lives from "noticed" to "holding": finding (found_at · found_by collision|self_review|checker|owner · class (for veto patterns) · red_evidence · `source_session` per D26: session id + record archive path + excerpt quote) | repair (action · commit sha · per-edit applied/skipped · attempts) | verification (verifier model · verdict · provisional-until-N-uses) | status CLOSED enum: open → fixed → owner_reviewed / reverted / waiting / proposal (closed-door findings AND cycle-change proposals live here — no second table) | outcome: holding/recurred (30 days clean → auto-holding) | cost tokens/$ (real usage, never estimates) | `run_id` FK.
3. **`package_updates`** — version history: when · from→to version/sha · verified by (smoke battery) · outcome held/rolled_back · `run_id` FK.
4. **`metrics`** — measurements: at · scope (stage/session/artifact) · name (FREE — a new metric is a new name, zero migrations) · value · `meta`. Stage timings, repeated lookups, invocation counters, rot scores all land here; dead names auto-archive.
5. **`runs`** — every engine run: id · run_type (saturday|background_fix|checker|manual — open set) · trigger (timer|session|owner) · started_at/finished_at · status (running|completed|failed|timeout|budget_stop) · session_id (Claude session, for resume) · planned/done/skipped (honest remainder) · limit_hit (time|budget|attempts|null) · tokens · cost_usd · transcript_path · `meta`. `repairs` and `package_updates` carry `run_id` — "show me everything last Saturday did" is one SELECT.
6. **`state`** — the machine's tiny key→value state (added at the finalization self-review; D27's circuit-breaker flag needs a declared home): `doors` (open|closed) · close reason · who/when changed · `meta`. A handful of rows, read before every repair.
- Deliberately rejected: splitting findings/repairs into two tables (the one-row lifecycle IS the recurrence tracker; JOINs without benefit at our scale) · artifact dependency links (YAGNI; `meta` can hold links without migration).
- **Schedule (owner):** the run starts at **03:00 Europe/Kyiv** (deep night — one more conflict-safety layer on top of the interlocks; systemd OnCalendar with the Kyiv timezone so DST is handled), 3-hour cap → finished by 06:00 Kyiv; the results are in the DB by wake-up (no Telegram — D29). The interim retro timer's hour is re-set to this at absorption.

### D26. Final batch (owner-confirmed 2026-07-20)
- **Advisor — ALIVE via the native flag; policy finalized after a dedicated docs+prior-art sweep** (`others/research/advisor-mechanics-2026-07-21.md`; the 2026-07-20 probe had killed only the slash-command path). Verified facts: the advisor is a SERVER-SIDE tool — the fixer's own model decides when to consult it, and the docs bless steering that frequency from the prompt; every consult is observable (transcript blocks + separate advisor token accounting); constraint "advisor ≥ main" is documented; it pays on exactly our task class (Anthropic: Sonnet+Opus-advisor = +2.7pp at −11.9% cost on SWE-bench-class work); field data: ~76% of high-value consults fire BEFORE substantive work. **Policy (owner-liked, research-refined):**
  - **Attempt 1 of a hard repair:** Sonnet fixer launched with `--advisor claude-opus-4-8`. The fixer prompt carries the consult criteria, biased BEFORE committing to an approach (two equal options · ambiguous rule · unfamiliar area); NOT before-declaring-done — completion belongs to the verifier (which also covers the advisor's documented blind spot: it cannot read files). Routine mechanical repairs: no consult. The verifier NEVER gets an advisor (must stay simple and one-shot).
  - **Attempt 2 (verifier rejected attempt 1):** the MAIN model switches to Fable, NO advisor. (Research blocker: Fable-as-advisor is currently unavailable, and even when restored its advice returns ENCRYPTED — unloggable; a stronger main is the cleaner, literature-standard cascade rung.)
  - **Evaluation (Saturday, from the DB — every consult logged: topic, cost, advisor tokens):** headline = COST PER SUCCESSFUL REPAIR; plus escalation rate (share of repairs reaching attempt 2) · pass-rate with/without advisor on comparable repairs · holding rate · per-consult material-change class (HIGH/MID/LOW). The advisor is a registry artifact: sustained "doesn't help" numbers → disable candidate (kill switch exists: `CLAUDE_CODE_DISABLE_ADVISOR_TOOL=1`).
  - **ф3 probes before wiring:** `--advisor` in headless `-p` · advisor key in the CLI JSON `modelUsage` map · the JSONL shape of consults · how advisor tokens itemize on the $200/mo line. Path А (direct API) stays rejected (no API key infra).
- **`repairs.source_session`:** the DB stores three light things — session id + transcript archive path + the excerpt quote around the error; the transcript itself stays a file on disk. Normal repairs use the excerpt; investigations (recurrence, dispute) open the needed fragment of the archived transcript by id — never the whole session into context.
- **Per-step self-check in the Execute ledger** (owner-supported; ships at ф2): every ledger step gains a mandatory "look back: what did I do, did I call everything, what did I miss" line — the existing ledger gate rejects an empty one, same as it rejects a step without evidence. Catches the "forgot to call X" class in the minute, not at session end.
- **Agent model policy moves to a rule:** `.claude/rules/agent-models.md` (auto-loads every session like all rules — never "invoked"): default Sonnet · Opus for genuinely heavy reasoning · session model for the hardest · escalation only on demonstrated failure · every dispatch carries the model tag (hook-enforced) · advisor rung as above. CLAUDE.md drops its copy (ф5, final D30 numbering).

### D27. Claude's gap review — five additions (owner-confirmed 2026-07-20)
→ D27.2 (the trial) was PROMISED here and never built; the f5a design (closed at Post-work 2026-07-29; git log `861d99207`, shipped state `docs/system/tooling/selfheal.md`) §4.7 implements it —
`state.trial_runs_left=2`, one `selfheal/trial-run-<id>` worktree per run branched from
CURRENT master, the branch kept for review at close-out.

Terminology (owner correction — write plainly, never assume shorthand is understood): "session records" = the full logs Claude Code automatically saves to disk for every session (every message, every command), already lying in the service folder for all past weeks. No special term.
1. **Circuit breaker — the machine stops ITSELF.** A `doors: open|closed` flag lives in the DB state table. Before EVERY repair the session runs one query: how many of the machine's repairs in the trailing 7 days were reverted or recurred? **≥3 → the machine sets doors=closed on itself**: from that second it only journals findings as proposals — as if every door were shut. Second, instant trigger: the verifier PASSES a decoy (a deliberately empty repair planted to test vigilance) → doors close immediately (the controller itself is broken). **Reopening — ONLY the owner**, by saying so in any session (flag back to open, who/when recorded). The owner learns via the session-start numbers line ("machine stopped: 3 reverts") — NO Telegram delivery (owner 2026-07-21: he asks in-session himself).
2. **Trial period (supersedes "rehearsal"; owner 2026-07-21: the machine runs ONLY after ALL construction phases are fully built — nothing autonomous operates mid-construction).** After construction completes: the first two Saturday runs commit every repair to a dedicated branch (`selfheal/trial`), master untouched; the owner reviews the branch diff as "what the machine would have done"; clean → normal mode. **Normal mode = repairs go straight to master behind open doors**: a repair only takes effect once it is in master — parking everything in a branch forever would mean sessions keep tripping over the broken instruction all week. Risk covered three ways: one-commit revert, the circuit breaker, Saturday veto. (The earlier "micro repairs open from day one" exception is DROPPED — moot, since nothing runs before construction ends.)
3. **Session-start line shows NUMBERS AND IDS ONLY — never text from the DB.** The DB fills with text from session records and foreign files; leaked into the startup prompt it becomes an injection channel (hostile text starts commanding the session). Finding text is read only when a session explicitly opens the record.
4. **Metrics backfill at ф1:** a one-time script reads the EXISTING weeks of session records on disk, computes per-stage token/time numbers, and inserts them into `metrics` with the original dates. The DB is born with a baseline — the first improvement is provable against last month immediately, not after a month of waiting.
5. **selfheal gets its own system spec** — `docs/system/tooling/selfheal.md` (ships at ф4 Saturday; migrates into the specs skill at ф8 like every spec — final D30 numbering): how the machine is built (tables, doors, cycle, limits, schedule) + a **"For the owner" section**: how to read the Saturday report, how to veto, how to reopen the doors. Reason: this design doc is deleted at Post-work (ephemerality rule) — the machine's construction knowledge needs a permanent home or future sessions reconstruct it from code.

### D28. Compaction-survival hooks (owner-confirmed 2026-07-21)
Context: when a long session's history is auto-compressed ("compaction"), details are lost. Ready drafts found in `others/hooks-proposal/` (PreCompact snapshot + SessionStart(compact) briefing); prior-art sweep: `others/research/` (compaction hooks file). Decisions:
- **Two hooks, adopted:** (1) PreCompact — copies the session's full record to a snapshot file `<session_id>-<timestamp>.jsonl` just before compression (per-session+timestamp names: parallel sessions never collide, repeated compactions of one session all survive); (2) SessionStart(matcher=compact) — injects a POINTER-ONLY briefing (~5 lines): snapshot path, "grep/read selectively, never whole", re-open the phase hand-off. Never inject content (context refill; the claude-mem plugin already injects its own memory block on the same event — verified: it has NO PreCompact snapshot, so our hooks complement it, not duplicate).
- **Purpose is narrow (owner challenge accepted):** the snapshot serves THE SAME session minutes after its compaction — recovering exact error texts, rejected approaches, mid-flight decisions the summary dropped. It is NOT an investigation archive: full session records already persist independently (~30 days) and `source_session` (D26) points at those. No DB cards for snapshots, no "migrate to DB later" — dropped as overreach.
- **Home (owner decision): `docs/compact-snapshots/`, gitignored.** Owner prefers docs; gitignore removes the leak risk (session records carry .env values, tokens, patient PII). Residual risk (a future edit silently dropping the gitignore line → auto-commits leak secrets) is closed by a GUARD: a drift-lock test asserts the folder is gitignored and contains no tracked files — the line's removal goes red before anything commits.
- **Cleanup is automatic, no human, PER SESSION** (fixed after the adversarial review): each session keeps its own 2–3 newest snapshots and deletes only its OWN older ones — a global keep-10 would let two chatty parallel sessions evict a third session's snapshot inside its recovery window. Saturday housekeeping may additionally sweep by age.
- **Free native lever (bonus from research):** CLAUDE.md gains a "# Compact instructions" section (official mechanism steering what the compressor preserves: current stage/task, open owner questions, file paths, exact error texts) — ships with the CLAUDE.md rewrite at ф5 (final D30 numbering).
- Facts checked: PreCompact CANNOT shape the compaction summary (no such path in the hook contract); community stores snapshots outside tracked git without exception; single-rolling-file rejected (parallel clobber + repeated compactions).
- **Install at ф1 by the owner's click** (hooks door, D18), draft in `others/hooks-proposal/` — NOTE: the draft's hardcoded paths still point at `others/compaction-snapshots`; they are updated to the new home at install (the earlier "paths updated" claim was wrong — adversarial review M9).

### D29. Adversarial-review fixes (fresh Fable session, 8 independent web streams; owner-triaged 2026-07-21)
Full report: `others/research/fable-adversarial-review.md` ($22.7, every external claim re-verified at primary sources; the "gate-not-human" safety core SURVIVED — SkillOpt numbers exact). Accepted fixes:

**C1 — doors become IRON (they were prose).** Verified locally: the current write-gate is ONE shared marker that opens skills+rules+hooks+settings at once, AND it never fires inside worktrees — exactly where all machine fixers work; Anthropic ships no native protection (open issues: "Claude can rewrite its own hooks"). Fixes: (1) fixers/verifiers launch with explicit DENY rules — writing `settings*` and `.claude/hooks/**` is impossible at the launch level, not bypassable from inside; (2) a per-repair write gate inside fixer sessions: writes allowed ONLY to the artifact path declared in the repair's DB row; (3) the worktree exemption is removed for machine sessions; (4) a drift-lock watchman compares settings.json + hooks against the last owner-approved sha — any unapproved change goes loud-red immediately, hung on the native **ConfigChange** hook event (shipped in recent Claude Code — fires the moment a config file changes, no waiting for Saturday).

**C2 — poisoned-text defense (the big injection channel, not just the session-start line).** `red_evidence` excerpts contain THIRD-PARTY text (bot users, web pages) and the privileged Saturday head was going to read them while planning — the documented poison-then-privileged-read attack class (>80% success rates in the literature; invisible-Unicode payloads reproduced against Claude Code). Fixes: (1) a `provenance` column on repairs rows (owner / own-session / contains-third-party-text); the head plans from NUMBERS AND IDS ONLY, never opens excerpts; only the write-restricted fixer reads foreign text (principle: who reads foreign text has no rights; who has rights reads no foreign text); (2) invisible/trick-Unicode stripping on any text entering the estate + a drift-lock scanning `.claude/**` and `ai/**` for invisible codepoints; (3) secret/PII redaction at the DB-write choke point.

**C3 — verifier independence made real + decoys specified.** The fixer was authoring the probe AND handing it to its own verifier (weak-probe risk); LLM-opinion GREEN is the weaker construction per our own cited paper (even 3-family judge panels accepted 55% of manufactured errors). Fixes: (1) the probe is registered in the DB AT TRIP TIME, BEFORE any fix exists — the fixer receives it as a given; (2) the verifier is dispatched by the conductor (Saturday) or pulls its brief from the DB row (in-the-moment) — never from the fixer's hand; (3) GREEN comes in two declared tiers: FACT (deterministic re-run: command/test) vs MODEL-OPINION (prose-only artifacts) — the latter always `provisional` until N clean uses; (4) decoys specified: conductor-injected, K per Saturday run, drawn from a held-back set stored with the frozen probe banks, decoy rows carry a hidden mark checked only post-hoc.

**Citation sweep (M1) — the design must meet its own "evidence or it didn't happen" bar:** deletion thresholds "≥2 weeks AND ≥10 sessions" stay as the OWNER'S numbers (the "native heuristic" provenance was false — the real native feature is `/checkup` with no published thresholds); the "44–76% blind-retry" statistic is DELETED (no source; the 1–2 attempt cap stays as a choice); "native scheduling is cloud-only" corrected (Desktop scheduling and `/loop` run locally; systemd stays right for a headless server, for THOSE reasons); InterruptBench citation corrected (it studies user-initiated interruptions; the parallel-helper choice stands on its own logic); SkillOpt steal #10 re-attributed (their edits are silently skipped — per-edit accounting is OUR fix of their gap), steal #1 sharpened (they replay a general task pool; re-running the SPECIFIC failing operation is our own tightening), steal #2 re-attributed (rot math is dosu's docs-freshness CI — actually the closer analog; mem0 has no native decay; the 14-day grace is an owner choice, no external source), steal #3 corrected (Hermes has binary pin/unpin on agent-created skills; our importance tiers + owner-carve-out are our own policy); Renovate/Dependabot: cooldown confirmed and now the DEFAULT (2026-07-14 changelog) but auto-rollback is OUR addition, not theirs; task-lists "7-day" conflation fixed (belongs to /loop/cron, not TaskCreate; Postgres conclusion unaffected); #52218 confirmed exactly but the three plugin names are OUR local inference (locally true), marked as such; inoculation-wording is a training-time result — applying it to repair prompts is labeled a HYPOTHESIS.

**Mechanics filled in (M2–M9):** merge = the conductor merges each repair into master ONE AT A TIME right after its verdict (background helpers: the main session merges at a natural pause, never mid-edit); an OPEN repair row on an artifact is a LEASE — no second session may repair the same artifact concurrently · parallel fixers each export their own test-DB namespace (`PG_TEST_NS=<run>-<n>` — mechanism already in the repo, tests/conftest.py) so Saturday verdicts can't go falsely red and trip the breaker · in-the-moment sessions stamp reverts/recurrences IMMEDIATELY (the breaker must not lag a week); "owner is working" interlock = the existing session-claim files · session records referenced by OPEN repairs are copied by Saturday into the machine's archive (Claude Code deletes records at ~30 days — `cleanupPeriodDays`; without the copy, `source_session` pointers and recurrence checks silently die) · **the Claude Code CLI itself becomes a `kind=package` registry row** (version, pin, Saturday check — the machine's own substrate was ungoverned; CLI updates change the very hook events and flags the machine depends on) · **memory files** (`~/.claude/projects/**/memory/*.md` — load into every session, rot like everything, currently invisible) get `kind=memory` registry rows: passport + rot checker, door = propose-only · `/checkup` (native unused-artifact detector) joins the auto-archive as a second signal source · D4's "throwaway only in others/" principle gains the explicit owner exception for `docs/compact-snapshots/` (guarded by the gitignore drift-lock) so the machine's own ruler does not flag the owner's decision · command count corrected: 10, not 11.

**Owner-rejected from the review (recorded so it never resurfaces silently):** off-LAB backup copy of DB dumps (overkill — dumps stay on LAB only) · DB-unreachable handling (Postgres on this server does not fall — no emergency branch designed) · Telegram delivery of anything (owner asks in-session himself).

### D30. The phase map — FINAL (owner-locked 2026-07-21)
**What this design is about, restated (owner):** the self-repair machine for INSTRUCTIONS — skills, rules, commands, hooks, CLAUDE.md — plus putting that estate in order (merges, specs-as-skills, passports, package updates). Nothing else. Explicitly THROWN OUT of scope (owner, after they crept in from the old backlog row): night CODE-improvement runs and the live-run auto-acceptance idea — neither is part of this design. Prod brains are NOT repaired in this construction (their door is closed = propose-only; D16/D17 stay as recorded future mechanics; the probe-bank-home question is therefore DROPPED from this design and settles if/when that door ever opens).

| # | Phase | Scope (one line; details in D-blocks) | Who |
|---|---|---|---|
| ф1 | Core | `selfheal` DB (6 tables + estate seed + K-remainder seed rows + metrics backfill from old session records) · rules `selfheal.md` + `agent-models.md` · CLAUDE.md order block · ONE owner-click hook batch (session-start numbers line, hand-off self-review section, compaction pair + gitignore guard, ConfigChange watchman, worktree-exemption removal) · text sanitization/redaction at DB write | by hand |
| ф2 | Harden reform | inserts per the hierarchy + gradations table + 3 templates · D20 repair cycle with C3 fixes (probe-before-fix, two-tier GREEN, inoculation line) · rules-gate (opens the rules door) · per-repair "own file only" write gate · ledger per-step self-check | by hand |
| ф3 | Engine | `tooling/selfheal/`: conductor, limits config, lock, merge-one-at-a-time, artifact leases, test-DB namespaces, fixer launches with deny rules + `--advisor`, decoy injection | by hand |
| ф4 | Saturday | rot checker + package mechanism (incl. the CLI itself + memory files) + `/mock-sync` agent + `/checkup` · miner → DB (self-recursion filters) · file-accumulators die + repointing · archive of records referenced by open repairs · dumps · 03:00 Kyiv | by hand |
| ф5 | CLAUDE.md rewrite | principles + "where to find things" map + compact-instructions section + offload to rules (pure moves = open door) | by hand + machine |
| — | TRIAL | first 2 Saturday runs — everything to a dedicated branch → owner reviews the diff → "ok" → normal mode | — |
| ф6 | Passports | the 27 global skills, fastest-rotting first — the machine's FIRST autonomous work, live test on the safest job | autonomous |
| ф7 | Skills merge | → python/telegram/webapp/infra/dev (250 cap, zero-broken-links) | autonomous |
| ф8 | Specs → skills | docs/system → specs/ | autonomous |
| ф9 | User-behavior reform | EN prose + verbatim tables RU\|UZ + coverage guard | autonomous |

**Cycle policy (owner):** this ONE design serves all nine phases — no further designs are written. ф1–ф5 each run Plan → Execute → Post-work against this design (the conveyor-2 pattern; the design lives until the last phase's Post-work). ф6–ф9 do NOT run the human cycle — the built machine executes them through its own pipeline (fixers + verifiers + DB), and the owner's acceptance is the Saturday results review. "By hand" = built in normal working sessions with the owner; "autonomous" = done by the finished machine after the trial period.

### D31. Session-end owner report (owner-confirmed 2026-07-21, ф2 Plan session — appended per the mid-cycle append rule)
- **Channel law:** the owner reads ONLY the chat — never hand-off / design / proposals files (owner verbatim: «я эти файлы никогда не открываю и не читаю»; those blocks stay machine-to-machine copies). Anything that needs the owner appears in the FINAL chat message of EVERY session — all cycle stages AND any ad-hoc work session where something was noticed.
- **Format:** the findings table closes the final report, printed only when findings exist; none → the single line "⚪ no findings". Columns: category · finding · when. Sort: 🔴 🟡 on top (the only rows the owner must read), then 🔵 🟢 ⚪.
- **The 5 categories** (each maps to a real queue that remembers itself — nothing relies on the owner's memory):

| emoji | name | who | when / how it is remembered |
|---|---|---|---|
| 🔴 | click-now | owner | in this chat — work is blocked without the click |
| 🟡 | decision-by-word | owner | yes/veto whenever convenient; recorded, the next session applies the answer |
| 🔵 | saturday | Saturday run | a selfheal DB row; Saturday sorts it and batches any needed owner clicks |
| 🟢 | in-cycle | the cycle | already planned; the slot is NAMED (task @ stage/phase); next stage reads the hand-off itself |
| ⚪ | fyi | nobody | fact only; no action, nothing stored |

- **Row style (one standard, owner-set):** plain English, 1–3 sentences per finding: WHAT happened/was decided → WHERE — name every affected file/skill/rule/hook in **bold**, stating created / changed / deleted → WHY the change → what the owner should do and by when. Only REAL names (selfheal, harden-skill, exact paths) — invented metaphors forbidden; jargon minimized to words the owner uses himself.
- **Home:** `.claude/rules/owner-report.md` (auto-loads every session, incl. non-cycle ones — that is why a rule, not a stage skill). Created at ф2 Execute (plan Task 18; the owner's authorization for this specific rule file is THIS block). Honest ceiling: chat-output behaviour has no mechanical guard — the rule is guidance enforced by owner feedback, and it must say so.

## 3. Build inventory — every artifact this design creates or changes (consolidated; the zero-context builder's checklist)

**A. Database `selfheal`** (native Postgres, own migration namespace; ф1) — six tables per D25 (+`state`), UTC end-to-end, JSONB `meta` on every table. Seeds at birth: estate inventory rows (`others/audit/2026-07-18-estate.md`) · deliverable-K remainder as first `repairs` rows · metrics backfill from existing session records (D27.4). Isolation per D19; dumps to `tooling/selfheal/backups/` (gitignored), LAB-only (owner).

**B. Rule `.claude/rules/selfheal.md`** (~30 lines; ф1) — contents, complete list: the order (trip = estate defect → repair through an open door or journal, never silently) · the 10-principle ruler (D2) · the doors map short form (D18) + circuit-breaker duty (query `state.doors` before any repair; ≥3 reverts/recurrences in 7 days or a passed decoy → close doors yourself; reopen = owner only) · in-the-moment tiers + budgets (D21: classify first; ≤5min/≤3files on the spot; background helper; journal; 1+1 per session; bookmark-then-fix; explicit re-anchor) · goal function 3 lines (D24) · session-start line = numbers and ids only (D27.3) · "this ruler is itself an artifact — improve via the pipeline".

**C. Rule `.claude/rules/agent-models.md`** (ф1) — the model policy verbatim from CLAUDE.md + the advisor rung (`--advisor`, D26); CLAUDE.md drops its copy at ф5.

**D. CLAUDE.md** — ф1: the 3-line self-heal order block ONLY; ф5: the full rewrite (D4 blocks · D13 "where to find things" map · D28 "# Compact instructions" section · the D4 principles incl. the `docs/compact-snapshots/` exception; everything else moves to rules/skills or dies).

**E. Hook batch, ONE owner click at ф1** (all diffs prepared + batteries green before the click): session-start extension (unreviewed-repairs count + doors state, numbers only) · hand-off gate self-review section (D3) · PreCompact + SessionStart(compact) pair (per-session keep 2–3, home `docs/compact-snapshots/`; D28 — update the draft's hardcoded paths at install) · ConfigChange watchman (settings.json + hooks vs last owner-approved sha → loud red; D29-C1) · worktree-exemption removal for machine sessions (D29-C1). Second, smaller click at ф2: the per-repair "own declared file only" write gate.

**F. Harden skill** (ф2) — file inventory per D8 (canonical): SKILL.md spine (world×kind routing + the D20 11-step cycle amended by D29-C3: probe registered at trip time; verifier dispatched by conductor/DB, never by the fixer; two-tier GREEN fact|model-opinion; delta-only edits; inoculation line in the repair prompt) · inserts `skills.md` (family + D12 gradations table) / `rules.md` / `brains.md` (new; future-door mechanics only) / `commands.md` / `hooks.md` / `gates.md` / `claude-md.md` · templates `spec-template.md` / `user-template.md` / `brain-template.md` (absorb dev-system-spec, dev-manager-skill, dev-ai-brain) · `self-check.md`. DELETE `skills-global.md`. Plus the **rules-gate** (opens the rules door: a promise-carrying edit must carry/keep a green guard test).

**G. Engine `tooling/selfheal/`** (ф3) — conductor script (absorbs `optimizer/scripts/process_retro_weekly.sh`; `optimizer/` dies) · frozen limits config (D22 numbers) · run lock · merge-one-at-a-time after each verdict + artifact leases (open repair row = lease) · fixer launcher: deny rules on `settings*`/`.claude/hooks/**`, `--advisor claude-opus-4-8` on attempt 1 / Fable MAIN on attempt 2 (D26 policy), `PG_TEST_NS=<run>-<n>`, worktree per fixer · sandboxed verifier launcher (`claude -p --disallowedTools '*' --disable-slash-commands`, isolated cwd, timeout, Sonnet) · decoy injector (K per run, held-back set OUTSIDE git, hidden post-hoc mark).

**H. Saturday works** (ф4) — rot checker (age+TTL+symbol-drift, 14-day grace) · package mechanism per D23 (+ the Claude Code CLI row + `kind=memory` rows; `/checkup` as second unused-signal) · `/mock-sync` via a Sonnet agent · transcript miner → `metrics` (self-recursion filters per D20-9; usage counters; repeated non-doc lookups) · retro absorption: outcome stamps, 30-days-clean auto-holding, veto-pattern demotion (owner button until the rules door opens — then self-serve) · records archive for OPEN repairs (30-day `cleanupPeriodDays` guard, D29) · DB dump · systemd timer at 03:00 Europe/Kyiv · report = DB rows only.

**I. File deaths + repointing** (ф4+ф5, zero-broken-links guard): `process-observations.md` · `retro-reports/` · `skill-scoreboard.md` · `others/retro/` stats → DB; repoint CLAUDE.md "Propose improvements", dev-post-work, `/process-retro`, the retro script.

**J. New guards (drift-locks) promised by this design, with their phases:** gitignore guard for `docs/compact-snapshots/` (ф1) · ConfigChange watchman (ф1) · settings/hooks owner-sha lock (ф1) · invisible-Unicode scanner over `.claude/**` + `ai/**` (ф1, D29-C2) · rules-gate (ф2) · per-repair write gate (ф2) · size lock 500→250 (ф7, with the splits) · zero-broken-links repoint guards (ф4/ф7/ф8) · user-behavior coverage guard (ф9). Plus text sanitization + secret/PII redaction at the DB-write choke point (ф1, code not test).

**K. Spec** `docs/system/tooling/selfheal.md` (ф4) — machine construction + "For the owner" section (read Saturday results via SELECT, veto, reopen doors).

## New components/concepts
(§4 of this doc; the reuse-probe report — mandatory gate section.)
Probe run 2026-07-21 in the worktree: `uv run python -m tooling.dry.probe.reuse_probe "selfheal artifact registry table, repair journal table, rot checker, saturday conductor script, verifier sandbox session, transcript metrics miner, package plugin updater, circuit breaker doors flag, session-start status line hook, compaction snapshot hook, drift-lock guard settings hooks, harden templates"` — full output kept at `others/research/reuse-probe-2026-07-21.txt` (208 lines); summary (SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows):
- **similar symbols:** nearest hits are `libs.core.config` (`Settings`/`get_settings`) and `libs/models/enums.py` — configuration/enum machinery, NOT estate-maintenance; 1334 raw matches, none in this domain.
- **similar FEATURES:** nearest are the logging-events registries and spec-pair docs (`docs/system/apps/*/logging-events.md`) — registry-shaped documents, not a repair machine.
- **duplicate families:** 35 repo-wide, ALL in `apps/potential` handler/render Python bodies — unrelated to this design's bash/SQL/markdown artifacts; no family gains an instance from this design.
Conclusion: the estate-maintenance domain has NO catalog neighbour; the real reuse is of concrete existing MECHANISMS (next section), not of catalog components.

## 5. Reuse verdict
Reuse verdict: compose existing mechanisms + build new where no neighbour exists — EXTEND `optimizer/scripts/process_retro_weekly.sh` + `others/retro_speed_mine.py` (absorbed into `tooling/selfheal/` as the conductor seed and the miner seed) · REUSE `.claude/hooks/lib-checkout-claim.sh` (owner-working interlock), `tests/conftest.py::worker_db_url` `PG_TEST_NS` (fixer test isolation), the `harden-skill` pipeline (the repair recipes' home), `skill-creator` + `superpowers:writing-skills` (the skills-family engine), `/mock-sync` + `/checkup` + `--advisor` + `ConfigChange` (native/existing tools as checker parts), `libs.core.config` NOT reused (engine config is a frozen file in `tooling/selfheal/`, not bot Settings — different lifecycle) · BUILD NEW (no catalog neighbour — the probe found none in the estate-maintenance domain): the `selfheal` DB schema, the conductor loop, the rot checker, the circuit breaker.

## 6. Grill results (adversarial pressure-test)
Performed as TWO independent passes instead of a self-run pre-mortem (stronger construction, matches §15.5's "refuter > self-review"): (1) author self-review 2026-07-21 — 9 internal contradictions found and fixed (naming sweep, thresholds, stale numbering, missing fields); (2) **zero-context Fable session with 8 independent Sonnet web-verification streams** (`others/research/fable-adversarial-review.md`, $22.7) — 3 CRITICAL + 9 MAJOR + 7 minor findings; every external claim re-verified at primary sources; owner triaged ALL of them 2026-07-21 → fixes recorded as D29 (iron doors, poisoned-text defense, verifier independence, citation sweep, mechanics fill-ins) + owner rejections recorded explicitly. The review's overall verdict pre-fixes: "conceptual architecture genuinely strong; the gate-not-human safety argument survives adversarial re-verification"; the buildability blockers it named are all closed by D29/D30 + this finalization.

## 7. Self-review (finalization record, 2026-07-21)
- Stale phase numbers after the D30 renumbering: swept (`grep "ф[0-9]"` — 7 sites fixed, conveyor-2 references disambiguated).
- D25↔D27 inconsistency caught: the circuit-breaker flag had no declared home → `state` table added (six tables now, all mentions updated).
- SECOND full re-read (owner's reputation challenge) caught 9 more: D21+D22 still said "the fixer dispatches its own verifier" (contradicted D29-C3 — fixed to conductor/DB dispatch) · D25 still promised a Telegram report at wake-up (owner rejected Telegram — fixed) · D19 carried the old 4–8-week deletion threshold (→ D23 numbers) · D15 command count 11→10 · D17 probe-bank line updated to the D30 drop · D1/D6/D19 stale "discussed later/addendum" pointers closed · D3 ruler size aligned with §3-B (~30 lines) · D30 table ф6–ф9 rows had a missing column — realigned.
- selfopt→selfheal naming, backup path, Saturday hour, deletion thresholds, manager-skills insert, specs granularity, harden file inventory: reconciled earlier same day (first self-review pass).
- Gate sections present: `## 4. New components/concepts` (non-empty probe report) + literal `Reuse verdict:` line (§5).
- Language: doc is English-only; owner conversations were Russian (allowed — artifacts English).
- Scope check: nine phases, each ≤16-task-sized by construction (ф3/ф4 split was made for exactly this).

## 8. To close the stage (after the owner's final yes)
Step ledger → the per-phase selfheal hand-off (EPHEMERAL — deleted at each phase's Post-work; the ф1–ф5 hand-offs are in git log) → commit → `/clear`.
