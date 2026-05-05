"""S10 drift-lock — PotCard dispatch must not read contact_id from FSM.
Future regressions (someone adds a new CardAction and copy-pastes the
old `data = await state.get_data()` pattern) fail this source-grep test
instead of the manual UAT.

Strategy: the scoped files have ZERO legitimate `state.get_data()` use
cases as of S10 — every prior consumer was a contact_id read. So we ban
`state.get_data()` outright in these files plus the two narrow
`*.get("contact_id")` / `*["contact_id"]` patterns (in case someone
fetches FSM via a different name like `fsm_data`).

Adding a new dispatcher (e.g. hypothetical `track_d/dispatcher.py`)
requires adding it to the `_SCOPE` tuple here — auto-discovery would
mask the maintenance signal. PR review enforces this. See
`.claude/rules/handlers.md §38` for the full rule.

S14 Phase 6: `history.py` removed from _SCOPE — the per-card История
feature was deleted (handler + sub-card + service + provider). FSM-read
contract no longer applies because the handler no longer exists.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

# Resolve relative to the project root (this test file lives 5 dirs deep).
_REPO_ROOT = Path(__file__).resolve().parents[5]

_SCOPE: tuple[Path, ...] = (
    _REPO_ROOT / "potential/features/potential_pipeline/handlers/card.py",
    _REPO_ROOT / "potential/features/potential_pipeline/handlers/track_a/dispatcher.py",
    _REPO_ROOT / "potential/features/potential_pipeline/handlers/track_b/dispatcher.py",
    _REPO_ROOT / "potential/features/potential_pipeline/handlers/track_c/dispatcher.py",
)

# Per-line patterns. Three independent alternatives. Each pattern is
# fully-formed on a single line in real source (no DOTALL needed):
#   1. `state.get_data()` -- broad ban; these 5 files have no legitimate
#       FSM-data reads as of S10.
#   2. `.get("contact_id")` -- catches `data.get("contact_id")` /
#       `fsm_data.get("contact_id")` / etc.
#   3. `["contact_id"]` -- catches `data["contact_id"]` style subscripts.
_PATTERN = re.compile(
    r"state\.get_data\(\)"
    r'|\.get\(["\']contact_id["\']\)'
    r'|\[["\']contact_id["\']\]',
)


@pytest.mark.parametrize("path", _SCOPE)
def test_no_fsm_contact_id_read_in_dispatch(path: Path) -> None:
    assert path.exists(), f"_SCOPE references missing file: {path}"
    text = path.read_text(encoding="utf-8")
    matches = _PATTERN.findall(text)
    assert not matches, (
        f"{path.relative_to(_REPO_ROOT)} reads contact_id from FSM — "
        f"Phase S10 forbids this in PotCard dispatch + history handlers. "
        f"Read from `session.get_ui_state(tid)['opened_contact_id']` "
        f"instead. Matched: {matches}"
    )
