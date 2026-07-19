# Global skills repair reference (`~/.claude/skills/*` — knowledge skills outside the repo)

Loaded from harden-skill when the TARGET lives under `~/.claude/skills/`. MAP, not territory —
re-verify every mechanic against the §0 fetch before relying on it.
Scope difference that drives EVERYTHING below: no git lives there. No revert, no history, no
blame, and the repo's drift-locks (`tests/test_skill_size_drift.py`, the wiring locks) cannot
see these files. Every repair is therefore owner-gated per case AND leaves its own paper trail,
because the filesystem keeps none.

## What a global skill is here (and is not)

- A KNOWLEDGE skill: it teaches a SUBJECT — a library (aiogram, asyncpg), a platform surface
  (Telegram Bot API, Mini Apps), a discipline (error handling, testing strategy). Its value
  decays exactly as fast as the subject moves.
- It is NOT a workflow skill: no ledger, no choke-point gate, no commit at the end. §3/§4 of
  the spine do not apply; §2 (reality audit) is the whole game.
- It is shared across ALL projects on this machine — a wrong claim here misleads every
  session in every repo, which is why the bar is higher, not lower, than for project skills.

## The passport — every global skill carries one (standard)

HOME (owner decision 2026-07-19): the passport lives as a ROW in the `artifacts` registry
table (`selfopt` DB — built by the autonomy phase; seed data = the audit estate doc), NOT in
the skill file: re-stamping a verification is an UPDATE, staleness queries are a SELECT, and
no file edit ceremony is spent on an unchanged skill. The `auto_repairs` journal references
the same row. UNTIL that table exists, the interim form is a fenced block at the TOP of
SKILL.md, immediately after the frontmatter:

```
PASSPORT
subject:         aiogram 3.x + Telegram Bot API
verified-version: aiogram 3.27 · Bot API 9.6
verified-date:   2026-07-18
primary-sources: https://docs.aiogram.dev/ · https://core.telegram.org/bots/api-changelog
verify-recipe:   context7 aiogram pinned to installed version · changelog diff since verified-date
```

Field rules:
- `subject` — one line, what the skill teaches. If you cannot name it in one line the skill
  is two skills.
- `verified-version` — the EXACT subject version(s) the body's claims were checked against.
  Never "latest"; "latest" is not a version, it is an expiry date you refuse to read.
- `verified-date` — when the check ran. This is a DATED SNAPSHOT (allowed by the §0 mirror
  rule: passports and reports may carry dated numbers; instruction prose may not).
- `primary-sources` — where re-verification happens: official docs + changelog URLs. Community
  posts are never a passport source.
- `verify-recipe` — the one command/lookup a future repair runs first (usually `context7`
  pinned to the version installed in the consuming project, plus the changelog since
  `verified-date`).
A skill with no passport is a skill whose every claim is of unknown age — that absence is
itself a RED (see below).

## RED definitions for this type (prove BEFORE editing)

- **No passport / stale passport**: missing block, or `verified-date` older than the
  staleness clock (below), or `verified-version` older than the version installed in the
  project that triggered the repair. Proof: the passport itself + `context7`/changelog diff.
- **Version drift**: the body teaches an API shape the pinned-version docs contradict
  (removed method, renamed param, changed default). Proof: the doc quote + the skill line.
- **Untraceable claim**: a numeric limit / behaviour claim with no primary source reachable
  from the passport. Proof: the failed lookup.
- **Cold / trigger-happy**: same as project skills — description vs the situations
  (skills.md RED set applies unchanged; triggering mechanics do not care where the file lives).
- **Project bleed**: repo-specific facts (paths, service names, house rules) inside a global
  skill — they belong in the project's own skills/rules; a global file must stay portable.

## Staleness check — the clock that replaces git history

Because there is no commit log, staleness is computed from the passport alone:
- fast-moving subject (SDK/API with monthly releases — aiogram, Bot API, Claude API):
  `verified-date` older than ~90 days → STALE, re-verify before trusting any claim.
- slow-moving subject (language idioms, SQL patterns, design principles): older than
  ~1 year → STALE.
- ALWAYS stale regardless of date: the consuming project installed a NEWER subject version
  than `verified-version` (read the project's lockfile — that is the real clock).
The weekly update automation (retro §17, when built) should surface passports past their
window; until then the check runs at every repair intake and at retro.

## Repair recipe — no-git, owner-gated, in THIS order

1. OWNER GO first, per case. Global repairs are never autonomous (owner decision, recorded in
   the skills part): without git there is no revert — the owner's go is the undo mechanism.
   Diagnose freely; touch nothing before the explicit go for THIS skill.
2. §0 marker + live fetch — unchanged. Note: the write-gate hook only guards the repo's
   `.claude/`; nothing mechanical guards `~/.claude/skills/` — the marker discipline is the
   only trail, so keep it honest.
3. BACKUP before edit (the poor man's git): copy the current SKILL.md (+ parts) to
   `others/harden/backup-<skill>-<date>/` in the repo. The backup is the revert path; a
   global repair without a backup is an unrecoverable edit.
4. Reality audit against the passport's `verify-recipe`: `context7` pinned to the INSTALLED
   version of the consuming project, official changelog since `verified-date`, primary docs
   for each claim the diff will touch. Fix what is wrong; leave what is right.
5. Update the PASSPORT in the same edit: new `verified-version`, today's `verified-date`.
   An edit that does not refresh the passport is half a repair.
6. GREEN by a SEPARATE fresh agent (unchanged): executability probe + a spot-check of 2–3
   corrected claims against the fetched sources.
7. Close: SHOW the full diff to the owner (there is no commit to review — the shown diff IS
   the review artifact) · journal the repair (process-observations row naming skill, versions
   before/after, sources) · delete the backup only after the owner acknowledges, or keep the
   last backup until the next repair replaces it.

## Migration plan — getting the estate onto this standard

1. Inventory pass (one session, read-only): every `~/.claude/skills/*` gets a row — subject ·
   version taught · passport present? · rot risk (fast/slow subject). Output to the owner;
   no edits.
2. Passport backfill, riskiest first (owner batch-go acceptable here — adding a passport
   changes no teaching content): fast-moving subjects first (Telegram/aiogram, Claude API,
   webapp SDK), slow-moving last. Each backfill runs the verify-recipe once, honestly — a
   passport stamped without the check is worse than no passport.
3. Content re-verification happens lazily AFTER backfill: at the first repair intake, or when
   the staleness clock fires — never as one big rewrite (a mass rewrite without RED proofs is
   exactly the repair-without-defect the spine forbids).
4. THE VERSION-CONTROL QUESTION (owner decision, recommended first): put `~/.claude/skills`
   under git — either `git init` there or a symlink into a dotfiles repo. Everything in this
   file is a workaround for its absence; with git, the backup step collapses into the commit
   and history replaces the backup shuffle (passports stay — they date the CONTENT check,
   which git cannot do), and the owner-gate could later relax to post-hoc review, matching
   the project-skills trajectory. Until decided: this recipe, unabridged.

## Routing reminders

- The subject's OWN teaching quality (structure, examples, description triggering) →
  skills.md recipe applies on top; this file only adds the no-git + passport mechanics.
- A brand-new global skill → birth pipeline in skills.md, PLUS the passport from birth.
- Plugin skills (`~/.claude/plugins/**`) are NOT this file: read-only, propose upstream.
