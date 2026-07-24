"""Property tests for album partitioning (Post-work test-quality gate, fix-1).

`partition_for_albums` guards three Telegram wire laws for ANY file mix:
album size 1..10, kind homogeneity (documents never share an album with
photo/video), and no file lost, duplicated, or reordered within its class.
"""

from __future__ import annotations

from hypothesis import given, settings
from hypothesis import strategies as st

from libs.telegram.media_albums import _ALBUM_MAX, FilePair, partition_for_albums

_pairs = st.lists(
    st.tuples(
        st.text(min_size=1, max_size=8),
        st.sampled_from(["photo", "video", "document"]),
    ),
    max_size=35,
)


@given(files=_pairs)
@settings(max_examples=100)
def test_partition_respects_telegram_wire_laws(files: list[FilePair]) -> None:
    parts = partition_for_albums(files)
    for part in parts:
        assert 1 <= len(part) <= _ALBUM_MAX
        kinds = {"document" if k == "document" else "visual" for _, k in part}
        assert len(kinds) == 1  # homogeneity: documents ride alone
    # No file lost/duplicated; order preserved inside each kind-class.
    flat = [f for part in parts for f in part]
    visual = [f for f in files if f[1] in ("photo", "video")]
    documents = [f for f in files if f[1] == "document"]
    assert flat == visual + documents
