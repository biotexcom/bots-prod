"""F2-45 — the ONE relayed-speech format: role icon + bold real name + blank
line + the human's words, HTML-escaped at the boundary (templates.md §10)."""

import pytest

from libs.models.enums import SpeakerRole
from libs.telegram.speech import SPEAKER_ICONS, compose_relayed_speech


def test_owner_format_verbatim() -> None:
    # The owner's worked example (ledger F2-53 ДОП-2, «брак УЗИ-видео»):
    # 🥼 **Natalya Nikolayevna** / blank line / the doctor's words.
    out = compose_relayed_speech(
        SpeakerRole.DOCTOR,
        "Natalya Nikolayevna",
        "Video ma'lumotsiz — bunday olmang, qayta oling.",
    )
    assert out == (
        "🥼 <b>Natalya Nikolayevna</b>\n\n"
        "Video ma'lumotsiz — bunday olmang, qayta oling."
    )


@pytest.mark.parametrize(
    ("role", "icon"),
    [
        (SpeakerRole.MANAGER, "👩‍💼"),
        (SpeakerRole.DOCTOR, "🥼"),
        (SpeakerRole.CHIEF_DOCTOR, "⚕️"),
        (SpeakerRole.NURSE, "💉"),
        (SpeakerRole.LAB_OPERATOR, "🔬"),
        (SpeakerRole.OWNER, "🎩"),
    ],
)
def test_icons_pinned_forever(role: SpeakerRole, icon: str) -> None:
    # Ledger F2-45: «Иконки ролей — закреплены навсегда».
    assert SPEAKER_ICONS[role] == icon
    assert compose_relayed_speech(role, "X", "y").startswith(f"{icon} ")


def test_every_role_has_an_icon() -> None:
    assert set(SPEAKER_ICONS) == set(SpeakerRole)


def test_html_escaped_at_the_boundary() -> None:
    out = compose_relayed_speech(SpeakerRole.MANAGER, "R <o>&", "a < b & c")
    assert out == "👩‍💼 <b>R &lt;o&gt;&amp;</b>\n\na &lt; b &amp; c"


def test_relayed_speech_converts_the_brains_markdown() -> None:
    """fix-2 ledger 10 (owner, live): the manager saw «Yaxshi, u kelganda
    **bu tahlilni ham topshiradi**.» — raw asterisks. Relay text is written
    by a brain, so the words half converts Markdown, never just escapes it."""
    out = compose_relayed_speech(
        SpeakerRole.LAB_OPERATOR, "ACC Lab", "Yaxshi, **topshiradi**."
    )
    assert "<b>topshiradi</b>" in out
    assert "**" not in out


def test_relayed_speech_still_escapes_html_in_the_words() -> None:
    out = compose_relayed_speech(SpeakerRole.DOCTOR, "Наталья", "a < b & c")
    assert "a &lt; b &amp; c" in out


def test_relayed_speech_keeps_uzbek_apostrophes_raw() -> None:
    out = compose_relayed_speech(SpeakerRole.LAB_OPERATOR, "Lab", "ma'lumot")
    assert "ma'lumot" in out


def test_relayed_speech_still_escapes_the_name() -> None:
    out = compose_relayed_speech(SpeakerRole.NURSE, "A<b>B", "x")
    assert "<b>A&lt;b&gt;B</b>" in out
