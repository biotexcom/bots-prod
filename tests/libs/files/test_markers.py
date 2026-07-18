"""File markers — the brain-facing glance line for a captured bare file
(f8b design §4.9)."""

from __future__ import annotations

from libs.files.markers import FILE_MARKER_PREFIX, file_marker_line
from libs.models.enums import FileCategory


def test_file_marker_line_with_id() -> None:
    line = file_marker_line(7, FileCategory.ANALYSIS_FORM)
    assert line == "[file f7] analysis_form"
    assert line.startswith(FILE_MARKER_PREFIX)


def test_file_marker_line_without_id_is_unclassified() -> None:
    # Capture failure degrades to a bare, id-less marker.
    line = file_marker_line(None, FileCategory.UNCLASSIFIED)
    assert line == "[file] unclassified"
    assert line.startswith(FILE_MARKER_PREFIX)
