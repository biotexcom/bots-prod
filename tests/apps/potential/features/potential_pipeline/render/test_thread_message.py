"""fix-2 §4.5 — the thread message: real names, «— Ты:», word-links, buttons."""

from __future__ import annotations

import pytest
from fakeredis import FakeServer
from fakeredis.aioredis import FakeRedis

from apps.potential.features.potential_pipeline.render.thread_message import (
    ThreadCb,
    ThreadView,
    build_thread_view,
    fallback_name_for,
    role_label_for,
)
from apps.potential.services.track_state.conversation_state import (
    Conversation,
    ConversationItem,
    ConversationPerformer,
)
from libs.core.i18n import _lang_var
from libs.files.link_tokens import LinkTokenService

pytestmark = [pytest.mark.asyncio(loop_scope="session")]

_KEY = "8600100901:101:lab"
_DOMAIN = "46-62-224-67.sslip.io"


@pytest.fixture
def links() -> LinkTokenService:
    return LinkTokenService(FakeRedis(server=FakeServer(), decode_responses=True))


@pytest.fixture(autouse=True)
def _ru() -> None:
    _lang_var.set("ru")


def _item(
    ev_id: int,
    *,
    incoming: bool = True,
    author: str = "Айнура",
    text: str = "ok",
    files: tuple[str, ...] = (),
    kinds: tuple[str, ...] = (),
) -> ConversationItem:
    return ConversationItem(
        event_id=ev_id,
        incoming=incoming,
        author_name=author,
        text=text,
        file_ids=files,
        file_kinds=kinds,
    )


async def _view(
    items: list[ConversationItem], links: LinkTokenService, **over: object
) -> ThreadView:
    kwargs: dict[str, object] = {
        "performer": ConversationPerformer.LAB,
        "header_name": "Айнура",
        "role_label": role_label_for(ConversationPerformer.LAB),
        "links": links,
        "conversation_key": _KEY,
        "contact_id": 101,
        "domain": _DOMAIN,
    }
    kwargs.update(over)
    return await build_thread_view(Conversation(items=tuple(items)), **kwargs)  # type: ignore[arg-type]


async def test_the_header_names_the_real_counterpart(
    links: LinkTokenService,
) -> None:
    view = await _view([], links)
    assert view.text == "💬 <b>Айнура</b> (лаборатория)"


async def test_the_header_falls_back_when_the_registry_has_no_name(
    links: LinkTokenService,
) -> None:
    """Never invent a name (§4.5)."""
    view = await _view(
        [], links, header_name=fallback_name_for(ConversationPerformer.LAB)
    )
    assert "💬 <b>Лаборатория</b> (лаборатория)" in view.text


async def test_a_doctor_thread_wears_the_doctor_role(
    links: LinkTokenService,
) -> None:
    view = await _view(
        [],
        links,
        performer=ConversationPerformer.DOCTOR_1ST,
        header_name="Наталья Николаевна",
        role_label=role_label_for(ConversationPerformer.DOCTOR_1ST),
    )
    assert view.text == "💬 <b>Наталья Николаевна</b> (врач)"


async def test_the_managers_own_lines_are_signed_you(
    links: LinkTokenService,
) -> None:
    view = await _view([_item(1, incoming=False, text="глянь")], links)
    assert "— Ты: глянь" in view.text


async def test_a_counterpart_line_is_signed_by_its_real_author(
    links: LinkTokenService,
) -> None:
    """«— Гульнора (медсестра): …» arrives as sender_name on the event."""
    view = await _view([_item(1, author="Гульнора", text="приняла")], links)
    assert "— Гульнора: приняла" in view.text


async def test_an_unsigned_counterpart_line_falls_back_to_the_header_name(
    links: LinkTokenService,
) -> None:
    view = await _view([_item(1, author="", text="ok")], links)
    assert "— Айнура: ok" in view.text


async def test_lines_render_in_chronological_order(
    links: LinkTokenService,
) -> None:
    view = await _view(
        [
            _item(1, incoming=False, text="раз"),
            _item(2, text="два"),
            _item(3, text="три"),
        ],
        links,
    )
    body = view.text.splitlines()
    assert [line.split(": ", 1)[1] for line in body[1:]] == ["раз", "два", "три"]


async def test_brain_markdown_converts_in_a_thread_line(
    links: LinkTokenService,
) -> None:
    """The T8 display law reaches the thread renderer too."""
    view = await _view([_item(1, text="Yaxshi, **topshiradi**.")], links)
    assert "<b>topshiradi</b>" in view.text
    assert "**" not in view.text


async def test_html_in_a_thread_line_is_escaped(links: LinkTokenService) -> None:
    view = await _view([_item(1, author="A<b>B", text="a < b")], links)
    assert "a &lt; b" in view.text
    assert "A&lt;b&gt;B" in view.text


async def test_a_single_file_is_an_unnumbered_word_link(
    links: LinkTokenService,
) -> None:
    view = await _view(
        [_item(1, text="вот", files=("f1",), kinds=("document",))], links
    )
    assert ">📎 документ</a>" in view.text
    assert "документ 1" not in view.text


async def test_a_repeated_kind_is_numbered_and_spaced(
    links: LinkTokenService,
) -> None:
    """Owner: «📎 фото 1  📎 фото 2  🎥 видео» — SPACES only, no dots."""
    view = await _view(
        [
            _item(
                1,
                text="вот два её старых бланка, глянь",
                files=("a", "b", "c"),
                kinds=("photo", "photo", "video"),
            )
        ],
        links,
    )
    assert ">📎 фото</a>" in view.text
    assert ">📎 фото 2</a>" in view.text
    assert ">🎥 видео</a>" in view.text
    assert "</a>.  <a" not in view.text
    assert "</a>  <a" in view.text  # two spaces, nothing else


async def test_a_link_carries_a_live_token_on_our_domain(
    links: LinkTokenService,
) -> None:
    view = await _view([_item(1, files=("AgAC",), kinds=("photo",))], links)
    token = view.text.split(f"https://{_DOMAIN}/files/")[1].split('"')[0]
    resolved = await links.resolve(token)
    assert resolved is not None and resolved.file_id == "AgAC"


async def test_a_legacy_kindless_file_renders_as_a_document(
    links: LinkTokenService,
) -> None:
    view = await _view([_item(1, files=("f",), kinds=("document",))], links)
    assert ">📎 документ</a>" in view.text


async def test_the_keyboard_is_reply_and_read(links: LinkTokenService) -> None:
    view = await _view([], links)
    [row] = view.keyboard.inline_keyboard
    assert [b.text for b in row] == ["Ответить", "Прочитано"]
    unpacked = [ThreadCb.unpack(b.callback_data or "") for b in row]
    assert [c.act for c in unpacked] == ["r", "k"]
    assert {c.cid for c in unpacked} == {101}
    assert {c.perf for c in unpacked} == {"lab"}


async def test_the_callback_data_fits_the_budget(links: LinkTokenService) -> None:
    packed = ThreadCb(act="r", cid=9999999, perf="doctor_2nd", up_to=99999999).pack()
    assert len(packed.encode()) <= 64


async def test_the_read_button_carries_the_rendered_watermark(
    links: LinkTokenService,
) -> None:
    """[Прочитано] closes what THIS render showed — a stale-screen press must
    not watermark a reply that arrived mid-debounce (post-work fix)."""
    view = await _view([_item(4), _item(7)], links)
    [row] = view.keyboard.inline_keyboard
    unpacked = [ThreadCb.unpack(b.callback_data or "") for b in row]
    assert {c.up_to for c in unpacked} == {7}


async def test_the_uz_branch(links: LinkTokenService) -> None:
    _lang_var.set("uz")
    view = await _view(
        [_item(1, incoming=False, text="x"), _item(2, files=("f",), kinds=("video",))],
        links,
        role_label=role_label_for(ConversationPerformer.LAB),
    )
    assert "(laboratoriya)" in view.text
    assert "— Sen: x" in view.text
    assert ">🎥 video</a>" in view.text
    assert [b.text for b in view.keyboard.inline_keyboard[0]] == [
        "Javob berish",
        "O'qildi",
    ]
