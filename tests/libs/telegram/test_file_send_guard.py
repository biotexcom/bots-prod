"""Drift-lock (fix-3 §4.4): a STORED file id may only be posted through the ONE
type-aware sender.

The 2026-07-30 live crash was a hardcoded `sendPhoto` for a passport that rode a
DOCUMENT file_id («can't use file of type Document as Photo»). A hardcoded
single-kind send of a stored/relayed id is that bug waiting to happen, so this
walks production source and flags every one outside `libs/telegram/file_send.py`
and the homes allowed below.

Fresh uploads (`BufferedInputFile` / `FSInputFile` built in the same call) are
exempt STRUCTURALLY — the bytes are ours, so no id type can disagree.
"""

from __future__ import annotations

import ast
from pathlib import Path

from tests.boundary_helpers import iter_repo_files

_SEND_METHODS = frozenset({"send_photo", "send_video", "send_document"})
_FRESH_UPLOAD = frozenset({"BufferedInputFile", "FSInputFile", "URLInputFile"})
_FILE_ARG_POS = 1  # send_x(chat_id, FILE, ...)

# Every allowed home is a libs module that OWNS a kind dispatch (or is the
# transport itself). An apps/ module has no business here — it routes through
# `file_send` instead.
_ALLOWED: dict[str, str] = {
    "libs/telegram/file_send.py": "the ONE dispatcher",
    "libs/telegram/group_sender.py": "the paced transport itself",
    "libs/telegram/media_albums.py": "the album table (its own concept)",
    "libs/telegram/dm_files.py": "DM caption/album rules differ (tripwire)",
    "libs/topics/topic_service.py": "clean 3-way over GroupApi (plan Clarify 15)",
    "libs/flows/group_confirm.py": "clean 3-way, sender + bot halves",
    "libs/flows/brain_reply_send.py": (
        "the [[PHOTO:]] ids are whitelisted from in-dialog photo captures, and the "
        "DM branch carries no thread id — the group-shaped send_file does not fit "
        "(moved out of brain_dialog.py at vision-speed T10)"
    ),
}


def _file_argument(call: ast.Call) -> ast.expr | None:
    """The file being sent: the 2nd positional arg, or the photo/video/document
    keyword."""
    if len(call.args) >= _FILE_ARG_POS + 1:
        return call.args[_FILE_ARG_POS]
    for kw in call.keywords:
        if kw.arg in ("photo", "video", "document"):
            return kw.value
    return None


def _is_fresh_upload(node: ast.expr | None) -> bool:
    return (
        isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id in _FRESH_UPLOAD
    )


def _offenders_in(path: Path, rel: str) -> list[str]:
    tree = ast.parse(path.read_text())
    hits: list[str] = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not isinstance(node.func, ast.Attribute):
            continue
        if node.func.attr not in _SEND_METHODS:
            continue
        if _is_fresh_upload(_file_argument(node)):
            continue
        hits.append(f"{rel}:{node.lineno}: {node.func.attr}(...) of a stored file id")
    return hits


def test_stored_file_ids_are_sent_only_through_file_send() -> None:
    offenders: list[str] = []
    for path in iter_repo_files(suffix=".py"):
        rel = str(path.relative_to(Path.cwd()))
        if not rel.startswith(("apps/", "libs/")) or rel in _ALLOWED:
            continue
        offenders.extend(_offenders_in(path, rel))
    assert not offenders, (
        "hardcoded single-kind send of a stored file id — route it through "
        "libs.telegram.file_send.send_file / send_as_photo_or_document:\n"
        + "\n".join(offenders)
    )


def test_every_allowed_home_still_exists_and_still_sends() -> None:
    """An allowlist entry that no longer sends anything is stale scaffolding —
    it must be deleted, not left to bless a future violation."""
    stale = [
        rel
        for rel in _ALLOWED
        if not (p := Path(rel)).is_file() or not _offenders_in(p, rel)
    ]
    assert not stale, f"stale file_send allowlist entries: {stale}"
