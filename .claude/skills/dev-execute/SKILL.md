---
name: dev-execute
description: Run the Execute stage — implement the approved plan task-by-task with TDD, verify every change, commit each green task. Invoke when the phase hand-off's NEXT says Execute.
---

# Execute — implement the plan task-by-task, TDD, verified

Runs in ONE main-context session. Subagents FORBIDDEN at Execute (house rule); all work on
`master` (no feature branches / worktrees).
**HARD RULE — if you are EVER unsure, STOP and ASK the owner. NEVER invent or guess** a fact,
file, name, behaviour, or decision. Ground every line in the plan + design + the actual code +
the relevant skill — never model memory.
**MANDATORY skills — INVOKE them, do NOT deliberate or skip** (the only judgement is WHEN each
fires per the steps, never WHETHER): `superpowers:executing-plans` (once — §1) ·
`superpowers:test-driven-development` (every task — §2) · `superpowers:verification-before-completion`
(every completion gate — §3) · `superpowers:systematic-debugging` (every failure/surprise — §3) ·
`/tighten-types` + `/try-except` (end self-audit — §6) ·
`context7` (any unfamiliar library / API — §2). Plus the domain skill for each file touched (the plan's skill list).

## 1. Start — `superpowers:executing-plans`
Load the plan, review it critically, build one todo per task. Check `git log` + the plan for
already-done tasks — NEVER redo completed work (the §4 checkpoint commits are your resume point).
Skip that skill's worktree / subagent / merge sub-steps — house rules.

## 2. Each task — TDD (`superpowers:test-driven-development`)
- RED: write ONE failing test for the behaviour; run it; confirm it fails for the RIGHT reason.
- GREEN: the MINIMAL code to pass (YAGNI — no extra features). Run the test → pass; run the
  suite (the plan's test-scope) → still green.
- REFACTOR: clean up while green; no new behaviour.
- DRY in-flow: NEVER write the 3rd duplicate — extract on the spot in its OWN commit (separate
  from feature commits), add the ast-grep rule + rule-test in the SAME commit (`tooling/dry/
  ast-grep/RULE_TEMPLATE.md`), and update/add the component's `dry`-skill card in that commit
  (autonomous per CLAUDE.md exception 3).
- TWIN CHECK — the 2nd copy, extracted BEFORE the task's commit. The bullet above catches the
  3rd duplicate; a twin BORN INSIDE this phase never reaches it, and the Design/Plan reuse probe
  cannot catch it either — BY CONSTRUCTION that probe searched only the code that EXISTED when it
  ran, so a sibling written by a LATER task of the SAME phase is invisible to it. TRIGGER —
  UNCONDITIONAL: ANY task that writes a new private helper (`def _name` / `class _Name`) runs
  this check, right then, before that task's commit — never gated on the plan's wording saying
  «mirror / copy / same as», and never deferred to phase end. A twin is only VISIBLE once two
  tasks exist, so a check scoped to «this task's own diff» sees only its own half and passes
  clean: `_sha256` and `_sha256_of` (selfheal-hook-shadow) sat across FOUR separate commits before
  extraction because each task's own diff held only one of them. CHECK — compare against the
  PHASE'S ACCUMULATED symbols, not the task's own diff: `$base` = the pre-phase commit (the same
  anchor §4's checkpoint radar uses), then for the helper just written run
  `grep -rn "def <name>\|class <name>" $(git diff --name-only --diff-filter=d "$base" -- 'apps/*' 'libs/*')`
  — `git diff "$base"` with no second ref diffs the base against the WORKING TREE, so the file
  list already spans every earlier task's checkpoint commit of this phase AND this task's own
  not-yet-committed files, in one range — never only the files this task itself touched. A hit
  outside the file this task itself just wrote is a SIBLING. Run it for private `_names` too —
  not only public ones: the Design/Plan reuse probe's symbols index is public-only, so a private
  twin gets no earlier-stage check at all. Then extract the shared part into its common home
  (in-project `common/`, cross-project `libs/`) and have BOTH sites call it, in the task's OWN
  commit — NEVER commit the twin «to be cleaned at Post-work». Genuinely divergent beyond their
  shape → keep both and say so in the ledger (`twin check: <name> vs <sibling> — divergent
  because …`). Live cases: byte-identical `_is_direct_address` written into two conductor
  adapters by tasks T6 and T10 of ONE phase (`5fe5534c2` + `b3cfa1291`) · a lab feature-setup wiring
  block copied across three tasks · `on_arrive`/`on_no_show` grown into 14-line twins by a
  post-merge mirror (since extracted to `_offer_confirm_row` — the shape this check reaches on the
  spot instead of two phases later) · `_sha256`/`_sha256_of` (selfheal-hook-shadow) — the case
  that forced this trigger to stop being scoped to one task's diff.
- New public symbol → its name encodes the concept, checked against the `dry` skill's naming
  glossary (record `name checked against glossary` in the ledger evidence) + a one-line EN
  docstring in the SAME commit (the W4 ratchet reds the suite/gate otherwise).
- Repo-wide ratchet after symbol/provider/complexity-adding tasks — after any task that
  ADDS/renames a public symbol or provider, or bumps a function over a complexity threshold, run
  the repo-wide gates IN ADDITION to the task's own subset: `pytest tests/tooling/dry
  tests/test_rule_guards_drift.py -q` (seconds, not the full suite) — catches the regression at
  the task that caused it, not 10 tasks later at Post-work's first full run.
Write strict-typed / narrow-except / logged code AS YOU GO — per the plan's per-task shift-left
spec; read the relevant domain skill for the file you touch (the plan's skill list says which:
postgres / async / fastapi / structured-logging …). Unfamiliar library / API → `context7`
(current signatures, not memory).

## 3. Verify before claiming "done" (`superpowers:verification-before-completion`)
The completion GATE (distinct from the TDD loop's iterative runs):
- Run the task's proving command FRESH + FULL; read output + exit code — claim done ONLY on that
  evidence, never "should pass". (TDD's RED step already proved the test catches the behaviour.)
- NEVER read a proving command through a pipe (`| tail`, `| head`, `| grep`) — the pipe reports
  ITS OWN exit code, not the command's (`false | tail` → 0; a broken state was committed behind
  one, fixed forward `bb03c631`). Run it unpiped, or `set -o pipefail` and read the command's
  own code.
- Any failure / surprise → `superpowers:systematic-debugging` (root cause FIRST; NEVER edit the
  test to go green; never guess-patch).

## 4. Checkpoint commit (pre-authorized — do NOT ask)
Commit each green task as a small, single-purpose commit. `git log` is the durable progress
ledger — it (plus the plan) is what you trust after a context compaction; re-running done tasks
is the costliest failure.
Commit ONLY via an explicit pathspec of the task's own files (`git commit <path> <path> ...`) —
NEVER `git add -u`, `git commit -a`, or a bare `git commit` after any foreign staging; name the
dry gate's auto-staged artifacts in that same pathspec. After committing, read `git show --stat`
and `git reset --soft HEAD^` if any file outside the declared set rode along (repair 152 — three
commits carried unrelated dirty files past a no-pathspec commit).
**Checkpoint radar — jscpd over THIS phase's own files, at EVERY checkpoint.** The per-task DoD
gates do not run jscpd and Post-work's `tooling/dry/check.sh` is the first thing that does — too
late: three phases each shipped their clone to it (the `_AnketaFields` field block and two lab
pairs). So after each checkpoint commit (the task's files are tracked by then) run the radar over
what this phase created or changed, and resolve every NEW pair HERE, not at Post-work:
```bash
base=<pre-phase commit>; tmp="$(mktemp -d)"
mapfile -t f < <(git diff --name-only --diff-filter=d "$base" -- 'apps/*' 'libs/*')
v=$(sed -n 's/^JSCPD_VERSION="\([^"]*\)".*/\1/p' tooling/dry/check.sh)  # the ONE pin — never a 2nd
[ ${#f[@]} -eq 0 ] || npx -y "jscpd@$v" "${f[@]}" --absolute \
  --config tooling/dry/jscpd/config.json --reporters json --silent --no-tips --output "$tmp"
uv run python - "$tmp/jscpd-report.json" <<'PY'
import json, sys
pairs = json.load(open(sys.argv[1]))["duplicates"]
print(f"radar: {len(pairs)} pair(s)")
for p in pairs:
    print(f"  {p['firstFile']['name']}:{p['firstFile']['start']} <-> {p['secondFile']['name']}:{p['secondFile']['start']}")
PY
```
Measured 0.9 s over a 97-file set, so it belongs at every checkpoint, not once at the end. NEVER
let the file list go empty — a bare `jscpd` scans the whole CWD instead. Each pair printed is
extracted NOW (own commit, per §2's twin check), or — if this phase merely MOVED pre-existing debt
— named in the ledger with why it stays. Two blind spots, both owned elsewhere, so a green radar
is never «no duplication»: a pair whose other half is untouched code is out of this scope
(Post-work's full-tree gate owns it), and `minTokens: 100` cannot see a SHORT twin at all — that
half is §2's grep trigger, not this radar (the 14-line `on_arrive`/`on_no_show` pair scores 0 here).

## 5. Divergence / scope
- Plan step wrong, or reality differs → STOP. Amend the PLAN first (say so, commit it), then the
  code — never drift silently. If the DESIGN itself is wrong → STOP, return to Design.
- Touching files the plan did NOT name (esp. config / deploy / deps / security) → STOP, confirm
  scope with the owner.

## 6. Pre-hand-off self-audit (once, on the whole diff)
Run the per-file audit tools over everything you changed: `/tighten-types`, then `/try-except`.
Re-run the suite → green; commit the cleanups. This is the shift-left pass so Post-work's
`/lint` → `/test-quality` → `/audit` CONFIRM rather than repair.
Bug-hunting review of the whole diff is NOT an Execute step — Post-work's reviewer fan-out
owns it (owner 2026-07-08).
If this phase is a PURE MECHANICAL MOVE (git mv + import rewrite, zero intended logic change),
ALSO run `/prove-pure-move <pre-phase commit>` and confirm only expected-noise differences
(path-strings in docstrings/patch literals · cosmetic line-wraps · intended shim/re-export
deletions). This guard is mandatory ONLY for mechanical-move phases — on a normal logic-changing
phase the diff is large BY DESIGN, so a big diff there is expected, not a signal.
For a phase that moves NON-`.py` files (markdown/brain/SQL relocation), pass the extensions as a
2nd arg, e.g. `/prove-pure-move <pre-phase commit> md` (default is `py`). If the phase also COPIES
files rather than only moving them, the copies show as added (`>`) lines — not a violation; eyeball
that every `>` is an intended copy.
**Finalize the feature's docs — read each applicable harden template IN FULL via the Read tool
and run its self-review gate; never sync docs from memory.** Read each that applies —
`spec-template.md` · `user-template.md` · `brain-template.md` (`.claude/skills/harden-skill/`)
— follow its rules and run its self-review gate; finalize the docs to 100% match shipped code
(proven fix-3 `3bce22c0`: docs synced from memory, the templates never read — Russian leaked
into a brain, bare-RU quotes into specs, one manager skill left stale); the ledger names each
template read.
**Retired-behaviour sweep — runs whenever the phase retired or replaced a behaviour:**
(1) build the marker-phrase list MECHANICALLY from the phase's OWN diff — no reader dispatch and
no judgment call gates the list: every user-facing string, button label, symbol name and enum
value the phase's commits REMOVED or RENAMED (the `-` side of `git diff <pre-phase commit>..HEAD`)
is a phrase, and each enters the list together with its singular/plural form and its RU/UZ
counterpart (a removed `_t(ru, uz)` contributes BOTH sides), every one searched
case-insensitively — that is how «deleted at the press», «✏️/◀» and retired event/method names
reach the list without anyone judging what belongs on it; (2) grep EACH across the whole
diff, `docs/system/`, and every touched file's comments/docstrings; (3) rewrite every hit to
the new truth or mark it RETIRED, in this phase; (4) the ledger records the phrase list + hit
count. The templates' symbol re-grep checks that NAMES exist, not what prose CLAIMS — only
this sweep catches a docstring still describing the old world (proven fix-2: 16
delete-at-press-era comments passed T15's symbol gate, caught only by a Post-work reviewer,
fixed `56935109`).

## 7. Finish
All tasks done and the suite green (from §6). **Step ledger (BLOCKING) — write `docs/development/ledger.md`:**
a `## Step ledger`, one line per step §1–§7 — `- [x] Step N: DONE — <evidence>` or
`- [skip] Step N: SKIPPED — <reason>` (no `- [ ]` left); `git add docs/development/ledger.md`.
Every step line ALSO carries `look-back: <what did I re-check — did I call everything, what
did I miss>` (D26; the ledger gate blocks a step without it). Step 6's line MUST name each
doc-skill invoked (skill · file synced) — or state why none applies; a Step 6 line without
them is incomplete. Step 4's line MUST carry the LAST checkpoint radar — `radar: N pair(s)` —
plus how each pair was resolved (extracted here / pre-existing debt this phase only moved), and
the twin-check verdict for every task that tripped §2's triggers (extracted, or divergent + why).
THEN update
the phase hand-off (`dev-hand-off`) `NEXT: Post-work` + the backlog row, commit them
(pre-authorized) — the commit is blocked until the ledger is complete (a hook enforces it —
accountability, not truthfulness) — `/clear`. Do NOT merge / PR — the Post-work chain owns that.
