"""T28: the ROOM decides the language, not the surface.

A lab holds a UZ room and a RU room, and the SAME card is painted into both. What
used to be one pinned `force_uz()` is now a language that travels with the room
an update came from, or with the room a copy is being posted into.
"""

from __future__ import annotations

from datetime import UTC, datetime

import pytest
from aiogram.types import CallbackQuery, Chat, Message, User

from apps.lab.config import LabConfig, room_language_of
from apps.lab.features.board.handlers import _press_language
from apps.lab.features.board.render import (
    OPERATOR_ROOM_LANGUAGE,
    confirm_keyboard,
    force_lang,
    topic_title,
)
from apps.lab.models.enums import LabSendStatus
from libs.core.i18n import _lang_var
from tests.apps.lab.conftest import one_room, two_rooms

_UZ_GROUP = -1_001_000_000_001
_RU_GROUP = -1_001_000_000_002
_STAMP = datetime(2026, 8, 6, tzinfo=UTC)

_PAIR = {7: LabConfig(lab_id=7, name="Lab", rooms=two_rooms(_UZ_GROUP, _RU_GROUP))}


def _press(chat_id: int) -> CallbackQuery:
    return CallbackQuery(
        id="1",
        from_user=User(id=555, is_bot=False, first_name="X"),
        chat_instance="c",
        message=Message(
            message_id=10, date=_STAMP, chat=Chat(id=chat_id, type="supergroup")
        ),
        data="x",
    )


def test_a_press_in_the_uz_room_renders_uz() -> None:
    assert _press_language(_press(_UZ_GROUP), _PAIR) == "uz"


def test_a_press_in_the_ru_room_renders_ru() -> None:
    assert _press_language(_press(_RU_GROUP), _PAIR) == "ru"


def test_a_press_from_a_chat_we_do_not_own_falls_back_to_the_operator_language() -> (
    None
):
    assert _press_language(_press(-999), _PAIR) == OPERATOR_ROOM_LANGUAGE


def test_room_language_of_reads_the_labs_own_room() -> None:
    uz_lab = {7: LabConfig(lab_id=7, name="L", rooms=two_rooms(_UZ_GROUP, _RU_GROUP))}
    ru_lab = {
        8: LabConfig(
            lab_id=8, name="L", rooms=two_rooms(_UZ_GROUP, _RU_GROUP), language="ru"
        )
    }
    assert room_language_of(uz_lab, 7) == "uz"
    assert room_language_of(ru_lab, 8) == "ru"


def test_an_unknown_lab_degrades_to_the_old_behaviour() -> None:
    # Never raise inside a render: an unknown id gets what every lab surface
    # rendered in before rooms existed.
    assert room_language_of({}, 99) == "uz"
    assert room_language_of({}, None) == "uz"


@pytest.mark.parametrize("language", ["uz", "ru"])
def test_a_toast_follows_the_room_the_press_came_from(language: str) -> None:
    force_lang(language)  # type: ignore[arg-type]
    assert _lang_var.get() == language


def test_the_confirm_row_renders_in_each_room_language() -> None:
    force_lang("uz")
    uz = confirm_keyboard(1, "came").inline_keyboard[0][0].text
    force_lang("ru")
    ru = confirm_keyboard(1, "came").inline_keyboard[0][0].text
    assert uz != ru, "the confirm row must not be the same text in both rooms"


def test_the_topic_title_renders_in_each_room_language(
    make_lab_send: object,
) -> None:
    send = make_lab_send(status=LabSendStatus.ANNOUNCED)  # type: ignore[operator]
    force_lang("uz")
    uz = topic_title(send, passport_name=None, manager=None, collected=False)
    force_lang("ru")
    ru = topic_title(send, passport_name=None, manager=None, collected=False)
    # The dated fallback name is month-named, so the two languages differ.
    assert uz != ru


def test_a_leaf_render_never_re_pins_the_language() -> None:
    # The entrypoint sets it; a leaf that pinned its own would overrule the room
    # it is being painted into. This is the regression T28 exists to prevent.
    force_lang("ru")
    confirm_keyboard(1, "came")
    assert _lang_var.get() == "ru"


def test_a_single_room_lab_still_renders_its_own_language() -> None:
    ru_only = {
        9: LabConfig(
            lab_id=9,
            name="L",
            rooms=one_room(_RU_GROUP, language="ru"),
            language="ru",
        )
    }
    assert room_language_of(ru_only, 9) == "ru"
    assert _press_language(_press(_RU_GROUP), ru_only) == "ru"
