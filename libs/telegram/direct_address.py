"""Direct-address detection for group topic dialogs (ф5а §4.18-A2).

Shared by every conductor consumer (doctor + lab) so the bypass rule never
drifts: a reply to the BOT, or the bot's @username / first-name token in the
text, flushes the topic batch immediately instead of waiting out the debounce.
"""

from __future__ import annotations

from aiogram.types import Message


async def is_direct_address(msg: Message) -> bool:
    """A reply to the BOT or the bot's @username / name token in the text."""
    assert msg.bot is not None
    reply = msg.reply_to_message
    if (
        reply is not None
        and reply.from_user is not None
        and reply.from_user.id == msg.bot.id
    ):
        return True
    me = await msg.bot.me()  # cached by aiogram after the first call
    text = (msg.text or "").casefold()
    if me.username and f"@{me.username.casefold()}" in text:
        return True
    first = (me.first_name or "").casefold()
    return bool(first) and first in text.split()
