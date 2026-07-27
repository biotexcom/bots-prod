"""fix-4 post-work test-quality: property tests over `panel_filename`.

The example tests pin the owner's clarify #7/#8/#9 wordings; these properties
pin the CONTRACT for any checklist label: the extension always follows the
file's TRUE kind, no filesystem-unsafe character survives, whitespace is
collapsed, and distinct (index, paged) slots never collide inside one album.
Labels are drawn with at least one safe character — `label_ru` comes from the
panel checklist's own labels, which are never unsafe-only.
"""

from __future__ import annotations

from hypothesis import given
from hypothesis import strategies as st

from apps.doctor.services.delivery import (
    _FILE_EXT,
    _UNSAFE_FILENAME_CHARS,
    panel_filename,
)

_KINDS = st.sampled_from(["document", "photo", "video"])
_LABELS = st.text(min_size=1, max_size=80).filter(
    lambda s: any(c not in _UNSAFE_FILENAME_CHARS and not c.isspace() for c in s)
)


@given(label=_LABELS, kind=_KINDS, index=st.integers(1, 4), paged=st.booleans())
def test_extension_always_matches_the_true_kind(
    label: str, kind: str, index: int, paged: bool
) -> None:
    name = panel_filename(label, kind, index=index, paged=paged)
    assert name.endswith(_FILE_EXT[kind])


@given(label=_LABELS, kind=_KINDS, index=st.integers(1, 4), paged=st.booleans())
def test_no_unsafe_character_survives(
    label: str, kind: str, index: int, paged: bool
) -> None:
    name = panel_filename(label, kind, index=index, paged=paged)
    assert not set(name) & set(_UNSAFE_FILENAME_CHARS)


@given(label=_LABELS, kind=_KINDS)
def test_whitespace_is_collapsed_and_stripped(label: str, kind: str) -> None:
    stem = panel_filename(label, kind).removesuffix(_FILE_EXT[kind])
    assert "  " not in stem
    assert stem == stem.strip()


@given(label=_LABELS, kind=_KINDS)
def test_distinct_slots_never_collide_inside_one_album(
    label: str, kind: str
) -> None:
    """clarify #9: names must stay unique inside one album — every (index,
    paged) slot form of ONE label yields a distinct filename."""
    names = [
        panel_filename(label, kind, index=i, paged=paged)
        for i in (1, 2, 3)
        for paged in (False, True)
    ]
    assert len(set(names)) == len(names)
