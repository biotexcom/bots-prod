"""fix-1 T9 drift-lock: the producer surface stashes the TRANSPORT kind.

Passport normalization (F2-28) can only see a document if the handler records
which transport carried the file and threads it into ToolContext."""

from pathlib import Path

_PRODUCER = (
    "apps/potential/features/potential_pipeline/handlers/track_b/producer_dialog.py"
)


def test_producer_stashes_the_transport_kind() -> None:
    src = Path(_PRODUCER).read_text(encoding="utf-8")
    assert "last_file_kind" in src, (
        "producer no longer stashes the transport kind — passport "
        "normalization (F2-28) cannot see documents"
    )
    assert "file_kind=" in src  # threaded into ToolContext
