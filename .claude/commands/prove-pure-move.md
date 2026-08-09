Prove a refactor is a PURE MECHANICAL MOVE — zero logic change — via a path-independent line-multiset diff.

## Scope

`$ARGUMENTS` — `<baseline-commit-ref> [exts]`:
- `<baseline-commit-ref>` — the pre-phase baseline (the commit JUST BEFORE the move's first commit).
- `[exts]` — OPTIONAL comma-separated file extensions to compare, default `py`. Use `md` for a
  documentation/brain relocation, `py,md` for a mixed move, etc.
- Usage: `/prove-pure-move c96391da` (Python move) · `/prove-pure-move 053f3170 md` (markdown/brain
  move) · `/prove-pure-move <ref> py,sql`.

## When to use (and when NOT)

- **(i) ONLY for pure mechanical-move phases** — `git mv` + (for `py`) import-path rewrite, with ZERO
  intended logic/content change. On any normal logic-changing phase the diff is large BY DESIGN, so
  this proof is useless there — do not run it. For a phase that mostly moves files but ALSO has a
  few intended edits (e.g. a brain relocation with one sanctioned wording change), run it over the
  moved EXTS and EYEBALL that the only `<`/`>` lines are the intended edits.
- **(ii) Complement, NOT a replacement for tests + lint.** Tests and lint can BOTH pass while a
  silent edit hides on an untested line; this multiset diff catches exactly that (it compares every
  significant line, tested or not). Run it IN ADDITION to the suite + `/lint`, never instead.
- **(iii) Blind spots — know them.** The proof TRIMS leading/trailing whitespace (ignores indent
  LEVEL — a wrongly-indented line that changes a block's meaning is invisible) and compares a MULTISET
  (ignores line ORDER — two swapped lines look identical). In `py` mode it ALSO ignores `import`/`from`
  lines (the move's expected path rewrites); in any non-`py` mode it keeps EVERY non-blank line
  (markdown prose can legitimately start with "from"/"import", so import-stripping is disabled there).
  A green result means "same bag of significant lines", not "byte-identical".
- **(iv) Copies are NOT moves.** A pure move leaves the multiset unchanged (same lines, different
  paths). If the phase COPIES a file (the content now exists twice), the copy's lines show as added
  (`>`) — that is correct, not a violation, but it means the result will not be a bare `IDENTICAL`;
  eyeball that every `>` is an intended copy.

## The proof

Run this from the repo root (POSIX-portable, needs bash):

```bash
set -euo pipefail
read -r BASE EXTS _ <<<"${ARGUMENTS:-}"
: "${BASE:?usage: /prove-pure-move <baseline-commit-ref> [exts=py]}"
EXTS="${EXTS:-py}"
SP="$(mktemp -d)"; WT="$SP/wt"
git worktree add -q --detach "$WT" "$BASE"
# Build a git pathspec list from the comma-separated extension list (quoted, so
# the shell never glob-expands "*.py" against the CWD before git sees it).
IFS=',' read -ra EXTARR <<<"$EXTS"
PATHSPECS=()
for e in "${EXTARR[@]}"; do PATHSPECS+=("*.$e"); done
# Strip Python import lines ONLY in pure-`py` mode (the move's expected path
# rewrites). For any other ext set, every non-blank line is significant.
filter_imports() {
  if [ "$EXTS" = "py" ]; then grep -vE '^[[:space:]]*(from|import)[[:space:]]'; else cat; fi
}
# NB: pass the root via $ROOT, NOT a positional $1 — Claude Code substitutes the
# slash-command placeholders $1..$9 into this script BEFORE bash runs, so a literal
# `$1` here would be overwritten by the first command arg (e.g. become `git -C "md"`)
# and silently scan a nonexistent dir → false IDENTICAL. $ROOT is never substituted.
# git ls-files / git grep, NOT `find` — `find` walks the whole filesystem tree,
# including untracked/gitignored paths (e.g. `others/` scratch) that exist at head
# but were never present in the pristine baseline worktree, producing phantom line
# deltas that read as a violated pure move (proven twice: md, then py — 208232 vs
# 222519 falling to 208232 vs 208232 once scoped to tracked files). `git grep`
# (default, no `--untracked`) enumerates and matches TRACKED files ONLY — at BOTH
# refs ($WT the baseline worktree, $PWD the head worktree) and in BOTH modes (the
# default py mode and the md mode) — so an untracked scratch file never enters
# either side's diff.
extract() { git -C "$ROOT" grep -hE '.' -- "${PATHSPECS[@]}" 2>/dev/null \
  | filter_imports \
  | sed -E 's/^[[:space:]]+//; s/[[:space:]]+$//' | grep -vE '^$' | LC_ALL=C sort; }
ROOT="$WT"; extract > "$SP/base.txt"
ROOT="$PWD"; extract > "$SP/head.txt"
echo "exts=$EXTS  baseline=$(wc -l <"$SP/base.txt")  head=$(wc -l <"$SP/head.txt")"
# Capture-then-test (NOT `diff | grep || echo`): under `set -o pipefail` a differing
# `diff` exits 1, which would fire the `|| echo IDENTICAL` even when grep matched —
# printing real diff lines AND a contradictory "IDENTICAL". Capturing first avoids that.
DIFFS="$(diff <(LC_ALL=C uniq -c "$SP/base.txt") <(LC_ALL=C uniq -c "$SP/head.txt") | grep -E '^[<>]' || true)"
if [ -n "$DIFFS" ]; then printf '%s\n' "$DIFFS"; else echo "IDENTICAL — provably zero significant-line change"; fi
git worktree remove --force "$WT"; git worktree prune; rm -rf "$SP"
```

(If your shell has not exported `ARGUMENTS`, run the block with the args in front:
`ARGUMENTS="<ref> [exts]" bash -c '...'`, or substitute the values on the `read`/`EXTS=` lines.)

## Reading the result

`IDENTICAL` → done, zero significant-line change proven. Otherwise EYEBALL every `<`/`>` line and
confirm each is **expected move-noise / intended edit**, NOT an accidental logic change:

- **Expected non-violations** (eyeball-pass — these are fine):
  - (py) a path-STRING rewritten inside a docstring, comment, or `patch(...)` /
    `monkeypatch.setattr("...")` / `Path("libs/...")` literal (e.g. `"libs.common.timezone"` →
    `"libs.core.timezone"`);
  - (py) a cosmetic line-wrap that adds/removes a bare `)` / `(` (a call re-flowed by `ruff format`
    because a shortened/lengthened path crossed the line-length limit);
  - (py) the INTENDED deletion of a re-export / compat-shim `__all__` (a package the move removed);
  - (any) a line the phase INTENDED to change (a sanctioned wording edit) or COPY (per (iv)) — but
    ONLY the lines the plan named.
- **A real violation** is anything else: a changed condition, a different assertion value, an altered
  function body, a flipped comparison, an unplanned wording change. ANY such entry means the move is
  NOT pure — STOP and investigate.
