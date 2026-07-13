"""The brain corpus itself is a shipped artefact — guard it like one.

`_read_brain` concatenates raw file CONTENT (no filenames, no separators), so
two whole classes of damage are invisible at runtime and were invisible to the
suite until ф1's Post-work:

* a fragment gutted to 0 bytes still assembles — the prompt stays non-empty
  because `CLAUDE.md` alone carries it, and every path-level assert still passes
  (measured: 11 brain files could be emptied with the suite green);
* a `common/rules/*.md` wired into NO provider tuple is a dead letter — the file
  exists, tests that check its existence pass, and no model ever reads a word of
  it (§4.23-E2).

Both locks are source-greps over the provider tuples, not aiogram/Dishka
introspection (`testing.md` §27): they survive a provider refactor and read the
same literal a human greps for.
"""

from __future__ import annotations

import re
from pathlib import Path

_REPO = Path(__file__).resolve().parents[4]
_COMMON_DIR = _REPO / "ai" / "common" / "rules"
_SURFACES_DIR = _REPO / "ai" / "surfaces"

# A common rule may be deliberately unwired only with a reason recorded here.
# Keeping the decision IN CODE is the point: the previous state was a file that
# nobody loaded and nobody could see was unloaded.
_INTENTIONALLY_UNWIRED = {
    # §B7/B8 home for the treatment-money rules. Wiring it changes behaviour on
    # a surface whose money flow is not built yet — it ships with Конвейер-3.
    "purchase-control.md",
}

_FRAGMENT_RE = re.compile(r"common/rules/([\w-]+\.md)")


def _wired_fragments() -> set[str]:
    """Every `common/rules/<x>.md` named in a provider's include tuple."""
    wired: set[str] = set()
    for src in (_REPO / "apps").rglob("providers/*.py"):
        wired |= set(_FRAGMENT_RE.findall(src.read_text(encoding="utf-8")))
    return wired


def _loadable_brain_files() -> list[Path]:
    """Every file `_read_brain` can assemble into a system prompt."""
    files = sorted(_COMMON_DIR.glob("*.md"))
    files += sorted(_SURFACES_DIR.glob("*/CLAUDE.md"))
    files += sorted(_SURFACES_DIR.glob("*/.claude/rules/*.md"))
    return files


def test_no_common_rule_is_a_dead_letter() -> None:
    on_disk = {p.name for p in _COMMON_DIR.glob("*.md")}
    assert on_disk, "the shared-rules dir cannot be empty"
    orphans = on_disk - _wired_fragments() - _INTENTIONALLY_UNWIRED
    assert not orphans, (
        f"common rules wired into no provider tuple: {sorted(orphans)} — "
        "a rule outside the build list reaches no model (§4.23-E2). Wire it, "
        "or record it in _INTENTIONALLY_UNWIRED with the reason."
    )


def test_unwired_allowlist_has_no_stale_entries() -> None:
    # The allow-list must not outlive the file it excuses, nor the decision:
    # once a fragment IS wired, its excuse has to go.
    on_disk = {p.name for p in _COMMON_DIR.glob("*.md")}
    assert on_disk >= _INTENTIONALLY_UNWIRED
    assert not (_INTENTIONALLY_UNWIRED & _wired_fragments())


def test_every_loadable_brain_file_carries_content() -> None:
    # A gutted fragment is a silent no-op: the surface simply runs on a shorter
    # prompt, with no exception, no log line and no failing test.
    for f in _loadable_brain_files():
        text = f.read_text(encoding="utf-8")
        rel = f.relative_to(_REPO)
        assert text.strip(), f"{rel} is blank — it would assemble as nothing"
        assert text.lstrip().startswith("#"), f"{rel} has no heading"
