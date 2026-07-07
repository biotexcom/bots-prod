"""Drift-lock (design grill §5.10): keeping ANY direct bot.send/edit call into
the lab group would guarantee the F-C7/F-C4 class returns. Every group send /
edit / pin / topic call in apps/lab must ride the GroupSender."""

import re
from pathlib import Path

LAB_SRC = Path("apps/lab")

# Direct-transport calls forbidden outside the sender. get_file/download are
# file API (no group budget); delete_message/schedule_delete are out of the
# send+edit budget scope (design §4.1).
_FORBIDDEN = re.compile(
    r"(?:_bot|\bbot|message|msg|cb\.bot|callback\.bot)\s*\.\s*"
    r"(send_message|send_photo|send_document|send_video|edit_message_text|"
    r"edit_message_caption|edit_message_reply_markup|pin_chat_message|"
    r"create_forum_topic|edit_forum_topic|reply|answer)\s*\("
)

_ALLOWED_SUBSTRINGS = (
    "self._sender.",  # the rewired call sites
    "sender.",
)


def test_no_direct_group_io_outside_group_sender() -> None:
    offenders: list[str] = []
    for path in LAB_SRC.rglob("*.py"):
        for lineno, line in enumerate(path.read_text().splitlines(), start=1):
            stripped = line.lstrip()
            if stripped.startswith(("#", '"', "'")):
                continue  # comments/docstrings may cite old call shapes
            if any(s in line for s in _ALLOWED_SUBSTRINGS):
                continue
            if _FORBIDDEN.search(line):
                offenders.append(f"{path}:{lineno}: {line.strip()}")
    assert not offenders, "\n".join(offenders)
