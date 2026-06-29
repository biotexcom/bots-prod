Prove a refactor is a PURE MECHANICAL MOVE — zero logic change — via a path-independent line-multiset diff.

## Scope

`$ARGUMENTS` — the pre-phase baseline commit ref (the commit JUST BEFORE the move's first commit).
Usage: `/prove-pure-move <baseline-commit-ref>` (e.g. `/prove-pure-move c96391da`).

## When to use (and when NOT)

- **(i) ONLY for pure mechanical-move phases** — `git mv` + import-path rewrite with ZERO intended
  logic change. On any normal logic-changing phase the diff is large BY DESIGN, so this proof is
  useless there — do not run it.
- **(ii) Complement, NOT a replacement for tests + lint.** Tests and lint can BOTH pass while a
  silent logic edit hides on an untested line; this multiset diff catches exactly that (it compares
  every non-import code line, tested or not). Run it IN ADDITION to the suite + `/lint`, never instead.
- **(iii) Blind spots — know them.** The proof TRIMS leading/trailing whitespace (ignores indent
  LEVEL — a wrongly-indented line that changes a block's meaning is invisible) and compares a MULTISET
  (ignores line ORDER — two swapped lines look identical). It also ignores `import`/`from` lines by
  design. So a green result means "same bag of non-import code lines", not "byte-identical".

## The proof

The baseline ref is `$ARGUMENTS`. Run this from the repo root (POSIX-portable):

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
# Capture-then-test (NOT `diff | grep || echo`): under `set -o pipefail` a differing
# `diff` exits 1, which would fire the `|| echo IDENTICAL` even when grep matched —
# printing real diff lines AND a contradictory "IDENTICAL". Capturing first avoids that.
DIFFS="$(diff <(LC_ALL=C uniq -c "$SP/base.txt") <(LC_ALL=C uniq -c "$SP/head.txt") | grep -E '^[<>]' || true)"
if [ -n "$DIFFS" ]; then printf '%s\n' "$DIFFS"; else echo "IDENTICAL — provably zero logic change"; fi
git worktree remove --force "$WT"; git worktree prune; rm -rf "$SP"
```

(If your shell has not exported `ARGUMENTS`, run the block with the ref in front: `ARGUMENTS=<ref> bash -c '...'`,
or just substitute the baseline ref for `$ARGUMENTS` on the `BASE=` line.)

## Reading the result

`IDENTICAL` → done, zero logic change proven. Otherwise EYEBALL every `<`/`>` line and confirm each is
**expected move-noise**, NOT a logic edit:

- **(iv) Expected non-violations** (eyeball-pass — these are fine):
  - a path-STRING rewritten inside a docstring, comment, or `patch(...)` / `monkeypatch.setattr("...")`
    / `Path("libs/...")` literal (e.g. `"libs.common.timezone"` → `"libs.core.timezone"`);
  - a cosmetic line-wrap that adds/removes a bare `)` / `(` (a call re-flowed by `ruff format` because
    a shortened/lengthened path crossed the line-length limit);
  - the INTENDED deletion of a re-export / compat-shim `__all__` (a package the move removed).
- **A real violation** is anything else: a changed condition, a different assertion value, an altered
  function body, a flipped comparison. ANY such entry means the move is NOT pure — STOP and investigate.
