"""File markers — the brain-facing glance line for a captured bare file
(f8b design §4.9). A clinic member dropping a bare (uncaptioned) file into a
doctor topic becomes ONE observed INPUT line: `[file f{id}] {category}`, so the
observer can derive where it goes and deep-read it by its files-row id."""

from __future__ import annotations

from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from libs.models.enums import FileCategory

# The brain-facing marker prefix — pinned byte-identical in the doctor brain
# contract test (Task 11): the observer keys on it to recognise a bare file.
FILE_MARKER_PREFIX = "[file"


def file_marker_line(record_id: int | None, category: FileCategory) -> str:
    """The English glance marker for a captured bare file: `[file f{id}]
    {category}`. A capture failure (no row id) degrades to `[file]
    unclassified` — the thread stays observed, the file just cannot be
    deep-read by id."""
    if record_id is None:
        return f"{FILE_MARKER_PREFIX}] unclassified"
    return f"{FILE_MARKER_PREFIX} f{record_id}] {category.value}"
