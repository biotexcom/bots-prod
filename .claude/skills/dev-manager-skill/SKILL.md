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
```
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
```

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
