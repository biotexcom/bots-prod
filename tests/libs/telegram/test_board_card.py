"""libs.telegram.board_card — the ONE card-geometry core (f8c Task 13), extracted
byte-identical from the lab + doctor board renders. Divergences (force_uz/force_ru,
glyphs, captions, program_emoji fallback) STAY per surface."""

from hypothesis import given, settings
from hypothesis import strategies as st

from libs.telegram.board_card import (
    PROGRAM_EMOJI,
    PROGRAM_TOPIC_ICON,
    SUPERGROUP_OFFSET,
    TITLE_MAX,
    card_button_rows,
    compose_topic_title,
    jump_link,
    short_name,
    topic_jump_button,
)


def test_constants() -> None:
    assert SUPERGROUP_OFFSET == 10**12
    assert TITLE_MAX == 128


def test_jump_link_strips_the_supergroup_offset() -> None:
    assert jump_link(-1_000_000_000_042, 7) == "https://t.me/c/42/7"


def test_short_name_surname_plus_initials() -> None:
    assert short_name("Rahmonova Oygul Anvarovna") == "Rahmonova O.A."


def test_short_name_single_token_is_returned_as_is() -> None:
    assert short_name("Rahmonova") == "Rahmonova"


def test_compose_topic_title_with_and_without_manager() -> None:
    with_mgr = compose_topic_title("🔵", "Rahmonova O.", "Aziza")
    assert with_mgr == "🔵 Rahmonova O. (Aziza)"
    assert compose_topic_title("⏳", "Rahmonova O.", None) == "⏳ Rahmonova O."


def test_compose_topic_title_clamps_at_128() -> None:
    title = compose_topic_title("🔵", "X" * 200, None)
    assert len(title) == 128


def test_topic_jump_button_url_is_green_callback_is_blue() -> None:
    url_btn = topic_jump_button("📂", jump_url="https://t.me/c/1/2", callback_data="cb")
    assert url_btn.url == "https://t.me/c/1/2"
    cb_btn = topic_jump_button("📂", jump_url=None, callback_data="cb")
    assert cb_btn.callback_data == "cb" and cb_btn.url is None


def test_card_button_rows_per_place() -> None:
    from aiogram.types import InlineKeyboardButton

    toggle = InlineKeyboardButton(text="📋", callback_data="t")
    topic = InlineKeyboardButton(text="📂", callback_data="p")
    assert card_button_rows(toggle, topic, place="topic") == [[toggle]]
    assert card_button_rows(toggle, topic, place="board") == [[toggle, topic]]
    assert card_button_rows(toggle, None, place="board") == [[toggle]]


def test_program_maps_exact_ids_and_emoji() -> None:
    assert PROGRAM_TOPIC_ICON == {
        "surrogate": "5386609083400856174",
        "surrogate_donor": "5357107601584693888",
        "donor": "5377675010259297233",
    }
    assert PROGRAM_EMOJI == {"surrogate": "🤰", "surrogate_donor": "👑", "donor": "👶"}


@settings(max_examples=100)
@given(
    glyph=st.sampled_from(["🔵", "🟢", "⏳", "🧿"]),
    name=st.text(min_size=0, max_size=300),
    manager=st.none() | st.text(min_size=0, max_size=200),
)
def test_compose_topic_title_never_exceeds_the_forum_limit(
    glyph: str, name: str, manager: str | None
) -> None:
    # Property: for ANY name/manager (unicode included) the title respects the
    # createForumTopic 128-char cap and always starts with the glyph.
    title = compose_topic_title(glyph, name, manager)
    assert len(title) <= TITLE_MAX
    assert title.startswith(glyph)
