# Hand-off — libs/ reorganization (layout A)

**Backlog row:** `docs/development/backlog.md` → §infra → "REPO-ARCH: libs/ reorg".
**Design:** `docs/development/plans/2026-06-29-libs-reorg-design.md` (READ FIRST — complete spec).
**Plan:** `docs/development/plans/2026-06-29-libs-reorg.md` (READ — 7 batch-tasks + 3 Execute divergence notes).

## 4-stage checklist
- [x] **Design** — `docs/development/plans/2026-06-29-libs-reorg-design.md` · commit `411c3fe1`
- [x] **Plan** — `docs/development/plans/2026-06-29-libs-reorg.md` · commit `25ca216c`
- [x] **Execute** — Tasks 1–7 done · final work commit `705dad5c` (range `a4430ce7..705dad5c`)
- [ ] **Post-work** — `/lint` → `/test-quality` → `/audit` → `/pr-review-toolkit:review-pr` → `/commit`

## WHAT this phase is
Pure refactor-move of `libs/` into pragmatic layout **A**. **Zero behaviour change** (proven — see
GOTCHAS). First slice of the broader repo restructure (apps/ · ai/ · scripts/ · docs/ are separate
later phases — OUT of scope here).

## LOCKED decisions
- Layout **A**: flat names kept (`models/ templates/ providers/ scheduler/ repositories/ middleware/
  flows/ api/`); new groupings **`core/`** · **`telegram/`** (absorbed bot_info + 4 helpers) ·
  **`topics/`** (topic_service) · **`llm/{engine,mcp}`** · **`reporting/`**.
- `common/`, `services/`, `excel/` packages **deleted**. **No compat shims** — every import site rewritten.
- `i18n.py → core/i18n.py` (229 sites). `reporting/` stays in `libs/` (potential + QA consumers).
- `libs/llm/mcp/__init__.py` KEEPS its re-exports (package API, not a shim). All other new `__init__.py`
  empty; `libs/telegram/__init__.py` stayed bare.

## WHAT EXECUTE ACTUALLY DID (verified)
All 7 tasks committed, each gated on a green FULL `pytest tests/` + `grep==0` + `import main`:
1. `core/` (a4430ce7) · 2. `telegram/` (ed25686b) · 3. `topics/` (c5968c33) · 4. `llm/engine/`
(63fbf0c7) · 5. `llm/mcp/` (47485e5f) · 6. `reporting/` + `channel_icons→templates/` (f11dd718) ·
7. delete empty pkgs + 4 rule files (705dad5c). Plus 2 plan-amend commits for divergences (e1bc3722,
00083f3e). **Final state:** 5332 passed (= baseline), ruff clean, `import main` OK.

## SCOPE of next step (Post-work)
Run the strict sequential quality gate via `dev-post-work`: `/lint` → `/test-quality` → `/audit` →
`/pr-review-toolkit:review-pr` → `/commit`. Then DELETE this hand-off + plan + design + backlog row,
run the orphan sweep, seed nothing new (this is the only phase of this design). Do NOT deploy.

## READ-FIRST (Post-work session)
1. `docs/development/plans/2026-06-29-libs-reorg.md` — the 3 **DIVERGENCE** blocks (Task 4 slash-path
   drift-lock, Task 6 channel_icons, Task 7 mypy-baseline) explain every non-obvious edit.
2. This hand-off's GOTCHAS — the mypy-baseline + zero-behaviour-change proofs the audits will re-confirm.

## GOTCHAS (discovered this Execute session — TRUST THESE)
- **3 pre-existing qa failures are the GREEN baseline, NOT regressions.**
  `tests/qa/scenarios/test_owner_report_e2e.py` (happy_path / empty_window / build_failure) fail at the
  pre-phase commit too — unrelated to this move. Target = **5332 passed, those 3 failed, 1 xfailed**.
- **`mypy .` is NOT absolute-clean — and that is fine.** Whole-repo mypy reports **45 pre-existing errors
  in 4 test files** (`tests/lab/services/test_lab_intake_service.py`, `.../test_slotting.py`,
  `tests/libs/llm/engine/test_claude_pools_di.py`, `tests/libs/test_config.py`) — all `no-untyped-def` /
  `await object` (AsyncMock) typing debt on NON-import lines. Verified IDENTICAL (same 45, same 4 files)
  at pre-phase `c96391da` via a throwaway worktree → **this move introduced ZERO new mypy errors.** The
  project `/lint` checks CHANGED files only, so Post-work's `/lint` on the touched test files WILL surface
  some of these 45 — they are PRE-EXISTING, do NOT "fix" them as part of this phase (out of scope: files
  the plan never named; fixing AsyncMock typing is unrelated debt). Acceptance = "0 NEW mypy errors", met.
- **Zero-behaviour-change is PROVEN, not assumed.** A path-independent multiset diff of all 118,804
  non-import code lines (baseline vs HEAD) differs in only 57 entries, EVERY one being: a path-string
  rewrite inside a docstring/patch-literal (`"libs.common.timezone…"`→`"libs.core…"`,
  `importlib.reload(libs.mcp…)`→`libs.llm.mcp…`), or the 2 cosmetic line-wraps (+2 parens), or the intended
  deletion of `excel/__init__.py`'s re-export `__all__`. No condition / assertion-value / function body
  changed. The §6 self-audit (`tighten-types`, `try-except`) therefore had ZERO new surface — no cleanup
  commit was needed.
- **TWO plan gaps were found at Execute + fixed (plan amended first, then code — commits e1bc3722,
  00083f3e):**
  (a) A **2nd source-path drift-lock** the recipe's dotted grep can't see: `test_send_emits_only_status_
  and_terminal_kinds` reads source via a SLASH path string `Path("libs/services/claude_process_manager.py")`.
  Hand-edited → `libs/llm/engine/...`. A repo-wide audit confirmed it was the ONLY *executable* slash-path
  site (the rest are comments/docstrings, left untouched per scope). A `Path("libs/…")` grep is now in Task 7
  acceptance.
  (b) **`channel_icons.py → templates/`** (design §5 line 90) was missed by all 7 task file-lists. Folded
  into Task 6 (common/ had to be emptied before Task 7's delete). Its drift-lock
  `tests/libs/test_channel_icons_drift.py` does NOT import the module → stayed in place, unedited.
- **Move-induced lint, all handled:** every batch reintroduced `ruff I001` (import re-sort, because
  `libs.common.X`→`libs.core.X` changes alphabetical order) — fixed with `ruff check --fix --select I`
  (verified all flagged files were touched-by-move + all codes were I001, never a stray autofix). Two
  `E501`s appeared where a lengthened path-string overran 88 chars (`test_text_step.py`,
  `test_logging_config.py`) — wrapped the call (behaviour-neutral).
- **Logging tag stayed `assistant`** for `libs.llm.engine.claude_*` (the `"claude"` substring survives) —
  the `test_add_module_tags_claude_substring_as_assistant` assert still passes. No `logging_config.py` edit.
- **CLAUDE.md NOT edited** (owner-governed) — `CLAUDE.md:30` still cites stale `libs.i18n._t`; recorded as
  an owner PROPOSAL (below), not applied. Only the 4 rule files (timezone/templates/testing/database.md)
  were edited (owner-authorized).

## OPEN PROPOSALS for the owner (NOT applied — surface at Post-work hand-off)
1. **`CLAUDE.md:30`** cites `libs.i18n._t(ru, uz)` → correct path is now `libs.core.i18n._t`. Propose the
   1-line update (owner-governed file; deferred).
2. **45 pre-existing mypy errors** in 4 test files (AsyncMock / missing-return-type debt, see GOTCHAS) —
   pre-date this phase; propose a separate typing-cleanup phase if desired.
3. **Design §7 inaccuracy** (informational): claims a `report_builder` test moves to `tests/libs/reporting/`,
   but none exists. Harmless; noted in plan Clarify-log #2.

## OWNER-AUTHORIZED FOLLOW-UP — do AFTER the Post-work gate, in THIS SAME Post-work session
Owner (Ruslan) EXPLICITLY authorized (2026-06-29, this conversation) editing `.claude/commands/` AND
`.claude/skills/dev-execute/SKILL.md` for THIS specific change. Do it RIGHT AFTER the `/lint →
/test-quality → /audit → /pr-review-toolkit:review-pr → /commit` gate passes, BEFORE deleting the phase
artifacts. Three items, each its own commit (master only, NO deploy):

1. **Create `.claude/commands/prove-pure-move.md`** — a slash command holding the multiset purity-proof
   recipe inline (NO separate `.sh` — owner chose command-not-script). Takes the pre-phase baseline commit
   as `$ARGUMENTS`. Canonical recipe (POSIX-portable; `[[:space:]]` not `\s`):
   ```bash
   set -euo pipefail
   BASE="${ARGUMENTS:?usage: /prove-pure-move <baseline-commit-ref>}"
   SP="$(mktemp -d)"; WT="$SP/wt"
   git worktree add -q --detach "$WT" "$BASE"
   extract() { find "$1" -name '*.py' -not -path '*/.venv/*' -not -path '*/__pycache__/*' -not -path '*/.git/*' -print0 \
     | xargs -0 grep -hE '.' 2>/dev/null \
     | grep -vE '^[[:space:]]*(from|import)[[:space:]]' \
     | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//' | grep -vE '^$' | LC_ALL=C sort; }
   extract "$WT" > "$SP/base.txt"; extract "$PWD" > "$SP/head.txt"
   echo "baseline=$(wc -l <"$SP/base.txt")  head=$(wc -l <"$SP/head.txt")"
   diff <(LC_ALL=C uniq -c "$SP/base.txt") <(LC_ALL=C uniq -c "$SP/head.txt") | grep -E '^[<>]' \
     || echo "IDENTICAL — provably zero logic change"
   git worktree remove --force "$WT"; git worktree prune; rm -rf "$SP"
   ```
   The command's prose MUST carry: (i) **only for pure mechanical-move phases** (git mv + import rewrite,
   zero intended logic change) — useless elsewhere; (ii) **complement, NOT replacement** for tests+lint
   (catches silent logic edits on untested lines that both miss); (iii) **blind spots** — ignores indent
   LEVEL (trim) + line ORDER (multiset); (iv) **expected non-violations** to eyeball-pass: path-strings in
   docstrings/`patch(...)` literals, cosmetic line-wraps (extra `)`), intended re-export/shim deletions.
2. **Add a guarded line to `dev-execute` §6 self-audit:** "If this phase is a pure mechanical move (git
   mv + import rewrite, zero intended logic change), ALSO run `/prove-pure-move <pre-phase commit>` and
   confirm only expected-noise differences (path-strings / line-wraps / intended shim deletions)." The
   guard is mandatory — on a normal logic-changing phase the diff is large by design, not a signal.
3. **Write a `reference` memory** (+ `MEMORY.md` pointer) recording the technique + that the command now
   exists + when to invoke it. (Update/replace the placeholder memory if one was seeded this session.)

## NEXT
**Post-work** — fresh `/clear`'d session, invoke `dev-post-work`, run the quality-gate chain, THEN execute
the OWNER-AUTHORIZED FOLLOW-UP above. This is the ONLY phase of this design → at completion DELETE plan +
design + hand-off + backlog row + orphan-sweep. Do NOT deploy (master only).

## OUT of scope
Any behaviour change · fixing the 45 pre-existing mypy errors · `apps/` move · repo-root `ai/` brain
bundles + `ai/skills/` · `docs/` reorg · `scripts/` reorg · renaming `models/`→`domain/` /
`templates/`→`presentation/` · editing `CLAUDE.md`.
