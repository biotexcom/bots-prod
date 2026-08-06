"""Drift-lock (queue §7): a card REPAINT goes through the both-copies seam.

The owner asked the fix session to sweep QUALITATIVELY, not just patch the four
known sites: «any change to a girl repaints BOTH lab cards AT ONCE». A repaint
written straight against `card_ops` is that bug waiting to come back by
copy-paste, so this walks every `apps/lab` module and flags each card write that
is neither the seam, nor the write primitive itself, nor a site recorded below
with the reason it is legitimately single-copy.

The allowlist is SHRINK-ONLY and every entry is a JUDGEMENT, not a suppression:
a create is not a repaint (there is no second copy yet), and a toggle acts on the
message the operator pressed. A stale entry — a module that no longer writes a
card — reds too, the `test_file_send_guard` precedent: scaffolding that blesses a
future violation is worse than none.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_CARD_WRITES = frozenset(
    {"edit_card_caption", "edit_card_caption_raw", "post_card_photo"}
)

# The seam and the primitive — not allowlist entries, they ARE the mechanism.
_SEAM = "apps/lab/features/board/card_sync.py"
_PRIMITIVE = "apps/lab/features/board/card_ops.py"

# module → why this write is legitimately single-copy. SHRINK-ONLY.
_SINGLE_COPY_ALLOWLIST: dict[str, str] = {
    "apps/lab/features/board/handlers.py": (
        "the precomputed list toggle acts on the message the operator PRESSED; "
        "the twin's own expand state is its own"
    ),
    "apps/lab/services/board_service.py": (
        "post_topic_anchor CREATES the topic copy — there is no second copy to "
        "repaint yet, and the board copy is already current"
    ),
    "apps/lab/services/send_service.py": (
        "ensure_send_surface CREATES the board copy, and cancel_send writes the "
        "board card's TOMBSTONE (the topic copy's fate belongs to the topic)"
    ),
}


def _card_write_lines(path: Path) -> list[int]:
    """Line numbers of card-write CALLS in one module (imports do not count)."""
    tree = ast.parse(path.read_text(encoding="utf-8"))
    hits: list[int] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        name = (
            func.id
            if isinstance(func, ast.Name)
            else func.attr
            if isinstance(func, ast.Attribute)
            else None
        )
        if name in _CARD_WRITES:
            hits.append(node.lineno)
    return hits


def _lab_modules() -> list[tuple[str, Path]]:
    out: list[tuple[str, Path]] = []
    for path in iter_repo_files(suffix=".py"):
        rel = str(path.relative_to(Path.cwd()))
        if rel.startswith("apps/lab/"):
            out.append((rel, path))
    return out


def test_every_card_write_is_in_the_seam_or_the_allowlist() -> None:
    offenders: list[str] = []
    for rel, path in _lab_modules():
        if rel in (_SEAM, _PRIMITIVE) or rel in _SINGLE_COPY_ALLOWLIST:
            continue
        offenders.extend(f"{rel}:{line}" for line in _card_write_lines(path))
    assert not offenders, (
        "a lab card write outside the both-copies seam — route the REPAINT "
        "through apps.lab.features.board.card_sync.sync_card_copies, or record "
        "the site in _SINGLE_COPY_ALLOWLIST with the reason it is legitimately "
        "single-copy:\n" + "\n".join(offenders)
    )


def test_the_allowlist_has_no_stale_entries() -> None:
    """An entry whose module no longer writes a card is scaffolding that would
    silently bless the next violation."""
    stale = [
        rel
        for rel in _SINGLE_COPY_ALLOWLIST
        if not (p := Path(rel)).is_file() or not _card_write_lines(p)
    ]
    assert not stale, f"stale card-edit allowlist entries: {stale}"


def test_the_allowlist_never_grows() -> None:
    """SHRINK-ONLY: a new single-copy site is a design decision the owner's rule
    says should be rare, so it costs an explicit edit here."""
    assert len(_SINGLE_COPY_ALLOWLIST) <= 3


def test_the_seam_itself_still_writes_cards() -> None:
    """The lock is worthless if the seam stops being the thing that writes."""
    assert _card_write_lines(Path(_SEAM))
