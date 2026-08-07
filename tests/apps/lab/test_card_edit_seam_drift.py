"""Drift-lock (queue §7): a card REPAINT goes through the both-copies seam.

The owner asked the fix session to sweep QUALITATIVELY, not just patch the four
known sites: «any change to a girl repaints BOTH lab cards AT ONCE». A repaint
written straight against `card_ops` is that bug waiting to come back by
copy-paste, so this walks every `apps/lab` module and flags each card write that
is neither the seam, nor the write primitive itself, nor a site recorded below
with the reason it is legitimately single-copy.

The allowlist is SHRINK-ONLY and every entry is a JUDGEMENT, not a suppression:
a create is not a repaint — there is no second copy yet. A stale entry — a module
that no longer writes a card — reds too, the `test_file_send_guard` precedent:
scaffolding that blesses a future violation is worse than none.

It SHRANK at queue №10 (3 → 2): `handlers.py` held the third entry for the [📋]
toggle, which repainted only the message the operator pressed. The card is a rich
message now and the client does the expanding, so that write does not exist.

T31 GENERALISED the seam from one pair to N rooms rather than building a second
one, so this stays ONE lock: `sync_card_copies` enumerates `room_send_surfaces`
and repaints every copy in its own room's language. The allowlist did not grow —
the two entries are still CREATES, and a create has no second copy to repaint.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_CARD_WRITES = frozenset({"edit_card_caption", "edit_card_rich_raw", "post_card_photo"})

# The seam and the primitive — not allowlist entries, they ARE the mechanism.
_SEAM = "apps/lab/features/board/card_sync.py"
_PRIMITIVE = "apps/lab/features/board/card_ops.py"

# module → why this write is legitimately single-copy. SHRINK-ONLY.
_SINGLE_COPY_ALLOWLIST: dict[str, str] = {
    "apps/lab/services/board_service.py": (
        "post_topic_anchor CREATES the topic copy — there is no second copy to "
        "repaint yet, and the board copy is already current"
    ),
    "apps/lab/services/send_service.py": (
        "ensure_send_surface CREATES the board copy — there is no second copy to "
        "repaint yet. The cancel TOMBSTONE used to sit here too, excused by «the "
        "topic copy's fate belongs to the topic (the sweep removes it)»; T43 "
        "deleted that sweep and the excuse died with it, so cancel_send now "
        "repaints every copy through the seam like every other terminal state"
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
    assert len(_SINGLE_COPY_ALLOWLIST) <= 2


def test_the_seam_itself_still_writes_cards() -> None:
    """The lock is worthless if the seam stops being the thing that writes."""
    assert _card_write_lines(Path(_SEAM))


def test_the_allowlist_is_still_shrink_only() -> None:
    """T31: generalising the seam to N rooms must not have bought an exemption.

    The number is the point, not the names: every widening of what the seam
    covers is a chance to quietly excuse one more single-copy write, and the two
    that remain are CREATES — `ensure_send_surface` and `post_topic_anchor`
    bring a copy into existence, which is not a repaint.
    """
    assert len(_SINGLE_COPY_ALLOWLIST) <= 2
