"""fix-2 ledger 10 — the display law: brain-authored text reaches a human
ONLY through `md_to_telegram_html` (+ `scrub_marker_fragments`). Naked `**`
must never reach a screen, on ANY surface.

Every composer that prints brain-authored text is listed in `_COMPOSERS`; a
new one joins in the task that creates it.
"""

from __future__ import annotations

import asyncio
from collections.abc import Callable
from datetime import UTC, datetime

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.render.inbox_items import (
    build_inbox_items,
)
from apps.potential.features.potential_pipeline.render.thread_message import (
    build_thread_view,
)
from apps.potential.models.candidate_event import CandidateEvent
from apps.potential.models.enums import EventType
from apps.potential.services.track_state.conversation_state import (
    Conversation,
    ConversationItem,
    ConversationPerformer,
)
from libs.files.link_tokens import LinkTokenService
from libs.models.enums import SpeakerRole
from libs.telegram.markdown_html import md_to_telegram_html
from libs.telegram.speech import compose_relayed_speech
from tests.boundary_helpers import _REPO_ROOT

_PROBE = "Yaxshi, **topshiradi** va *ehtiyot* bo'ling."


def _lab_message(*, text_ru: str) -> CandidateEvent:
    return CandidateEvent(
        id=1,
        contact_id=101,
        event_type=EventType.LAB_MESSAGE,
        payload={
            "direction": "lab",
            "section": "analyses",
            "text_ru": text_ru,
            "sender_name": "Айнура",
            "group_key": 1,
        },
        created_at=datetime(2026, 7, 29, tzinfo=UTC),
        created_by=1,
    )


def _thread_body(text: str) -> str:
    """The thread renderer's line body (fix-2 T14) — async, so it is driven
    here and its rendered text handed to the same probe."""
    links = LinkTokenService(FakeRedis(server=FakeServer(), decode_responses=True))
    view = asyncio.run(
        build_thread_view(
            Conversation(
                items=(
                    ConversationItem(
                        event_id=1,
                        incoming=True,
                        author_name="Айнура",
                        text=text,
                        file_ids=(),
                        file_kinds=(),
                    ),
                )
            ),
            performer=ConversationPerformer.LAB,
            header_name="Айнура",
            role_label="лаборатория",
            links=links,
            conversation_key="1:1:lab",
            contact_id=1,
            domain="example.test",
        )
    )
    return view.text


_COMPOSERS: tuple[tuple[str, Callable[[str], str]], ...] = (
    (
        "compose_relayed_speech",
        lambda t: compose_relayed_speech(SpeakerRole.LAB_OPERATOR, "Lab", t),
    ),
    (
        "inbox_item",
        lambda t: build_inbox_items([_lab_message(text_ru=t)], section="analyses")[
            0
        ].text,
    ),
    ("send_llm_text_body", md_to_telegram_html),
    ("thread_message", _thread_body),
)


@pytest.mark.parametrize(
    ("name", "compose"), _COMPOSERS, ids=[c[0] for c in _COMPOSERS]
)
def test_no_naked_markdown_reaches_a_human(
    name: str, compose: Callable[[str], str]
) -> None:
    out = compose(_PROBE)
    assert "**" not in out, name
    assert "<b>topshiradi</b>" in out, name
    assert "<i>ehtiyot</i>" in out, name


_SEND_SITES = (
    "libs/telegram/dm_files.py",
    "apps/potential/features/potential_pipeline/handlers/track_b/submenu_handler.py",
)


def test_send_sites_never_compose_their_own_body() -> None:
    """These modules SEND brain text but must never build it — the body
    arrives already converted from a composer above. A new f-string body
    here is exactly how ledger 10 happened."""
    for rel in _SEND_SITES:
        src = (_REPO_ROOT / rel).read_text(encoding="utf-8")
        assert "md_to_telegram_html" not in src, (
            f"{rel} converts inline — convert at the COMPOSER instead "
            "(libs.telegram.speech / render.inbox_items)"
        )
