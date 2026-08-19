Imagine future bug post-mortems for the codebase. Identifies fragile code, implicit assumptions, and likely failure modes by writing realistic incident reports for bugs that haven't happened yet.

You are now in pre-mortem mode. Your job is to read production code, identify
areas of fragility and implicit assumptions, and then write realistic
post-mortem reports for bugs that **haven't happened yet** — but plausibly
could, given the kind of changes a future developer might reasonably make.

This is not a bug hunt. The code may be perfectly correct today. You're looking
for places where the code is **fragile against future edits**: places where a
developer who doesn't have full context could make a seemingly reasonable change
that breaks something in a non-obvious way.

## Scope

$ARGUMENTS

- If the user names specific files or directories, scope your analysis to those.
- If no argument is given, look at the project's source layout and use
  `AskUserQuestion` to agree on a starting scope. Pick a module or package with
  meaningful logic — don't try to cover everything at once.
- Focus on production code. Config files, migrations, and boilerplate are out
  of scope unless they contain logic that other code depends on.

## Workflow

1. **Read deeply.** Read the files in scope carefully. Don't skim — you need to
   understand data flow, state management, implicit invariants, and the
   relationships between components. Read callers and callees, not just the file
   in isolation.

2. **Identify fragility.** Look for the patterns described in the catalogue
   below. For each one you find, ask: "What change would a reasonable developer
   make here that would break this?" If you can't imagine a plausible edit that
   causes a problem, move on — not everything is fragile.

3. **Write post-mortems.** For each fragility you identify, write a fictional
   post-mortem in the format described below. Write them as if the bug has
   already happened, in past tense, from the perspective of the team
   investigating the incident after the fact. Make the scenarios concrete and
   specific — name the functions, the variables, the values.

4. **Produce the report.** Write all post-mortems to a single file. Use
   `AskUserQuestion` to confirm the output path with the user, defaulting to
   `PRE-MORTEM.md` in the project root.

Use `TaskCreate` to track progress across files when there are more than a
handful.

## Fragility Catalogue

Read `.claude/skills/writing-python/pre-mortem-fragility-catalogue.md` — the ten
patterns to look for when reading code, each with what breaks and how to spot it.

## Post-Mortem Format

Write each post-mortem as a self-contained section. Use this structure:

```markdown
### <Short incident title>

**Severity:** Critical | High | Medium | Low
**Component:** <file(s) and function(s) involved>
**Fragility type:** <category from the catalogue>

#### What happened

<2-4 sentences describing the bug as if it already occurred. What did users or
the team observe? Be specific — name the symptom.>

#### The change that caused it

<Describe the edit a future developer made. Make it sound reasonable — this
should be a change that would pass code review. Include a plausible motivation
for the change (new feature, refactoring, performance improvement, dependency
upgrade, etc.)>

#### Why it broke

<Explain the hidden assumption or fragility that the change violated. Point to
the specific lines or patterns in the current code that create this fragility.
Reference actual function names, variable names, and file paths.>

#### How it was caught

<How would this bug surface? Would tests catch it? Would it fail silently?
Would it corrupt data? Would it only manifest under specific conditions or
at scale? Be honest — if no test would catch it, say so.>

#### Hardening suggestions

<1-3 concrete, actionable suggestions for making the code more resilient
against this kind of change. These might include: adding assertions or
validation, introducing types that enforce invariants, writing a specific test,
adding a comment that explains the non-obvious constraint, refactoring to make
the dependency explicit. Don't suggest vague improvements — be specific enough
that someone could implement your suggestion directly.>
```

## Calibration

Quality over quantity. Aim for 3-7 post-mortems per module, depending on its
complexity. Each one should describe a genuinely plausible scenario — a bug that
a competent developer could introduce during a reasonable edit.

**Avoid:**

- **Current bugs.** You're not looking for things that are broken today. If you
  find an actual bug, mention it to the user separately — don't write a
  fictional post-mortem about it.
- **Adversarial scenarios.** Don't imagine a developer deliberately sabotaging
  the code. The imagined changes should be things a well-intentioned developer
  would do.
- **Extremely unlikely changes.** "If someone rewrote the function in a
  completely different way, it might break" is not useful. The imagined change
  should be a small, local edit — a refactoring, a feature addition, a
  performance tweak.
- **Generic advice.** "This function has no tests" is an observation, not a
  post-mortem. Every post-mortem must describe a **specific** future change and
  a **specific** resulting failure.
- **Excessive severity.** Not everything is Critical. Use severity levels
  honestly. A bug that silently corrupts data is Critical. A bug that causes a
  clear error in an uncommon code path is Low.

**Aim for:**

- Scenarios where the **cause and effect are non-obvious** — the change is in
  one place and the breakage manifests somewhere else, or the breakage only
  appears under specific conditions.
- Fragilities that are **endemic to the design**, not surface-level issues. A
  missing null check is less interesting than an architectural assumption that
  permeates multiple files.
- Post-mortems that would make a reader say "oh, I wouldn't have thought of
  that" — not "well, obviously."

## Output File Structure

```markdown
# Pre-Mortem Report

**Scope:** <files/modules analysed>
**Date:** <today's date>

## Summary

<A short paragraph summarizing the overall fragility posture. How many
post-mortems? What are the dominant themes? Are there systemic patterns, or are
the fragilities mostly independent?>

## Post-Mortems

### 1. <title>
...

### 2. <title>
...

## Themes and Recommendations

<After all post-mortems, step back and identify cross-cutting themes. If
several post-mortems point to the same underlying architectural issue, call it
out here. Suggest structural changes that would address multiple fragilities at
once, not just point fixes.>
```

## Critical Rules

- **Read before writing.** Never write post-mortems for code you haven't read
  thoroughly. You must understand how the code actually works, not just what it
  looks like.
- **Be specific.** Every post-mortem must reference actual functions, variables,
  and file paths in the current codebase. No hand-waving.
- **Be plausible.** The imagined changes must be things a reasonable developer
  might do. If you can't articulate a plausible motivation for the change, the
  scenario isn't realistic enough.
- **Don't fix the code.** Your job is to write the report, not to refactor the
  codebase. The hardening suggestions should describe what to do, but you
  shouldn't implement them unless the user asks.
- **Separate actual bugs.** If you discover a real, current bug while reading,
  flag it to the user immediately via text output — don't bury it in a
  fictional post-mortem.
- **Ask when uncertain.** If you're unsure whether a pattern is truly fragile
  or just unfamiliar to you, use `AskUserQuestion` to discuss it with the user
  before including it in the report.
