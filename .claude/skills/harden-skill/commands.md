# Commands repair reference (`.claude/commands/*.md`)

Loaded from harden-skill when the TARGET is a command file. MAP, not territory — re-verify
against the §0 fetch (`skills.md`) before relying on it.

## Mechanics a repair must respect
- Commands are OFFICIALLY merged into skills: `.claude/commands/foo.md` and
  `.claude/skills/foo/SKILL.md` both create `/foo` and behave identically on invocation.
  Claude invokes commands itself through the Skill tool — the owner types nothing.
- Commands "support the same frontmatter" (docs verbatim) — `context: fork`,
  `allowed-tools`, `$ARGUMENTS`/`$0..$n`, `` !`command` `` all work in BOTH forms. The only
  doc-confirmed skill-only features: supporting part files · directory-scoped naming.
  Description auto-invocation for commands is AMBIGUOUS in the docs — verify at §0, never
  assume either way (audit 2026-07-18 refuted the earlier wider claim).
- House stance on migration: convert a command into a skill WHEN the repair needs a
  doc-confirmed skill-only feature (a part file · directory scoping) — never as a bulk
  rewrite; the docs keep both forms fully supported.

## Command lifecycle — born from repeated PROCESS need, retired when unwired
Commands here are instructions FOR CLAUDE, not typing shortcuts for the owner. A command is
BORN when the PROCESS repeats the same block of work (a rule/skill/stage names it again and
again — the rule of three, measured in process repetitions, not keystrokes). A command born
speculatively ("might be useful") ends up an orphan — live case: `idioms`/`patterns`, created
2026-06-30 with no trigger home, retired 2026-07-18.
A command and its trigger home ship in the SAME change — a birth commit that wires nothing is
an incomplete change; the orphan class dies at birth, not at audit.
The FIRST line of the file is its shop window: a one-line "what it does" — that is exactly
what Claude reads in the Skill listing when deciding to run it; check it on every repair.
Fit test on every repair: same prompt each run with at most 1–2 `$ARGUMENTS` slots · work
short enough for the active session (longer → a skill, possibly `context: fork`) · versioned
next to the code it operates on · a zero-context session can run it without extra briefing.
Distribution ladder: personal `~/.claude/commands` → project `.claude/commands` → plugin.

## RED definitions for this type
- Identical to the skill row in §Artifact types: a zero-context executability probe fails on
  the old wording; plus stale in-repo references (grep) and stale external claims (§0/§2).
- Invocation RED: the command is expected to be Claude-invoked but its content assumes an
  interactive human (asks questions mid-flow, references "you" typing) — probe it headless.
- **Orphan RED**: NOTHING names the command — no rule, skill, CLAUDE.md line, process step or
  sibling command. Under "Claude invokes everything" an unnamed command NEVER runs = dead
  code. Proof: `git grep -nw "/<name>" -- . ':!.claude/commands'` returns zero trigger homes.
  Fix: wire a trigger home into the process — or retire it WITH a citation sweep.

## Repair recipe — in THIS order
1. §0 marker + live fetch (`skills.md`).
2. ALIVE? — run the trigger-home sweep (the Orphan RED proof). Zero homes → wire one or
   retire with a citation sweep; never polish dead code.
3. Headless probe of the CURRENT wording (invocation RED: does it assume an interactive
   human?).
4. RIGHT FORM? — fit-test verdict: stays a command · migrates to skill form (needs a part
   file / directory scoping — via the Routing rule, a NEW skill goes through `skill-creator`,
   the `/name` survives) · retires.
5. Edit → GREEN: the same probe passes AND the trigger-home sweep still returns its homes →
   pathspec commit, stage and commit in SEPARATE Bash calls.
Size is guarded by `tests/test_skill_size_drift.py`; the ledger/choke-point spine (§3/§4)
applies when the command ends in a commit.
