"""Mock parity for Bot API 10.2 rich messages (`testing.md` §Mock parity).

The mock has to serve `sendRichMessage` and `editMessageText(rich_message=…)`
before any production code may call them, otherwise the E2E suite would pass
against a mock that 404s in production. These tests drive the REAL aiogram 3.30
client against the mock, so a signature drift in either half goes red here.

The three block features the accepted layouts depend on are all exercised:
`InputRichBlockDetails(is_open=False)` (a collapsed group),
`InputRichBlockListItem(has_checkbox=…, is_checked=…)` (a native checkbox) and
`RichTextBold` as a NODE inside a paragraph's text list.
"""

from __future__ import annotations

from aiogram.types import (
    InlineKeyboardButton,
    InlineKeyboardMarkup,
    InputRichBlockDetails,
    InputRichBlockList,
    InputRichBlockListItem,
    InputRichBlockParagraph,
    InputRichMessage,
    ReplyParameters,
    RichTextBold,
)

from tests.mock_server import MockBot

CHAT_ID = -1001234567890

_KB = InlineKeyboardMarkup(
    inline_keyboard=[[InlineKeyboardButton(text="✅ Keldi", callback_data="came")]]
)


def _rich(*, checked: bool) -> InputRichMessage:
    """A card-shaped payload: a bold counter plus one collapsed group holding a
    native checkbox."""
    return InputRichMessage(
        blocks=[
            InputRichBlockParagraph(text=["Yig'ilgan: ", RichTextBold(text="4 / 35")]),
            InputRichBlockDetails(
                summary="Tahlillar",
                is_open=False,
                blocks=[
                    InputRichBlockList(
                        items=[
                            InputRichBlockListItem(
                                blocks=[InputRichBlockParagraph(text="Qon guruhi")],
                                has_checkbox=True,
                                is_checked=checked,
                            )
                        ]
                    )
                ],
            ),
        ]
    )


def _first_item(stored_rich: dict[str, object]) -> dict[str, object]:
    blocks = stored_rich["blocks"]
    assert isinstance(blocks, list)
    details = blocks[1]
    inner = details["blocks"][0]
    item: dict[str, object] = inner["items"][0]
    return item


async def test_send_rich_message_stores_its_blocks() -> None:
    async with MockBot() as mock:
        msg = await mock.bot.send_rich_message(
            chat_id=CHAT_ID, rich_message=_rich(checked=False)
        )

        stored = mock.chat_state.get_message(CHAT_ID, msg.message_id)
        assert stored is not None
        assert stored.text is None  # a rich message's words live in its blocks
        assert stored.rich_message is not None
        blocks = stored.rich_message["blocks"]
        assert blocks[1]["type"] == "details"
        assert blocks[1]["is_open"] is False
        item = _first_item(stored.rich_message)
        assert item["has_checkbox"] is True
        assert item["is_checked"] is False


async def test_edit_message_text_with_rich_message_replaces_the_blocks() -> None:
    async with MockBot() as mock:
        msg = await mock.bot.send_rich_message(
            chat_id=CHAT_ID, rich_message=_rich(checked=False)
        )

        await mock.bot.edit_message_text(
            chat_id=CHAT_ID,
            message_id=msg.message_id,
            rich_message=_rich(checked=True),
            reply_markup=_KB,
        )

        stored = mock.chat_state.get_message(CHAT_ID, msg.message_id)
        assert stored is not None
        assert stored.rich_message is not None
        assert _first_item(stored.rich_message)["is_checked"] is True
        assert stored.has_inline_keyboard()


async def test_a_rich_message_carries_its_reply_markup_and_reply_parameters() -> None:
    async with MockBot() as mock:
        subject = await mock.bot.send_message(chat_id=CHAT_ID, text="паспорт")

        msg = await mock.bot.send_rich_message(
            chat_id=CHAT_ID,
            rich_message=_rich(checked=False),
            reply_markup=_KB,
            reply_parameters=ReplyParameters(message_id=subject.message_id),
        )

        stored = mock.chat_state.get_message(CHAT_ID, msg.message_id)
        assert stored is not None
        assert stored.reply_to_message == subject.message_id
        assert stored.has_inline_keyboard()


async def test_a_rich_message_into_a_topic_keeps_its_thread() -> None:
    async with MockBot() as mock:
        msg = await mock.bot.send_rich_message(
            chat_id=CHAT_ID, rich_message=_rich(checked=False), message_thread_id=77
        )

        stored = mock.chat_state.get_message(CHAT_ID, msg.message_id)
        assert stored is not None
        assert stored.message_thread_id == 77


async def test_a_send_response_is_not_a_mirror_of_the_block_tree_sent() -> None:
    """/mock-sync finding, 2026-08-06 — the reason this mock answers WITHOUT a
    `rich_message`.

    aiogram 3.30's `Message` does carry the field, but the OUTPUT
    `RichBlockListItem` REQUIRES a `label` (Telegram's own rendered bullet) that
    the INPUT item does not have, so echoing the request payload back fails
    aiogram's own validation. Rather than invent Telegram's rendering, the mock
    omits the field and `ChatState` keeps exactly what was sent. This test pins
    BOTH halves so nobody "fixes" the omission back into a crash.
    """
    from aiogram.types import RichMessage
    from pydantic import ValidationError

    async with MockBot() as mock:
        msg = await mock.bot.send_rich_message(
            chat_id=CHAT_ID, rich_message=_rich(checked=True)
        )
        assert msg.rich_message is None

        stored = mock.chat_state.get_message(CHAT_ID, msg.message_id)
        assert stored is not None and stored.rich_message is not None

    try:
        RichMessage.model_validate({"blocks": stored.rich_message["blocks"]})
    except ValidationError as exc:
        assert "label" in str(exc)
    else:  # pragma: no cover — would mean aiogram relaxed the output type
        raise AssertionError(
            "the output RichMessage now accepts an input tree — the mock may "
            "echo it again, and this test should be replaced by that assertion"
        )
