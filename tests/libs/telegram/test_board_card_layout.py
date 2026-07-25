from __future__ import annotations

from libs.telegram.board_card import bold_card_header, compose_card_body


def test_bold_card_header_escapes_and_bolds_name() -> None:
    assert bold_card_header("Sartbayeva U.A.", "22 iyul") == (
        "<b>Sartbayeva U.A. 22 iyul</b>"
    )


def test_bold_card_header_escapes_html_specials() -> None:
    # A free-text short-name field must never break the caption's HTML.
    assert bold_card_header("A & B", "1 iyul") == "<b>A &amp; B 1 iyul</b>"


def test_compose_card_body_blank_lines_between_all_parts() -> None:
    body = compose_card_body(
        header="<b>Sartbayeva U.A. 22 iyul</b>",
        status="🟡 Yig'yapman 3/34",
        blocks=("✅ Item A", "⬜ Item B\n⬜ Item C", "⬜ Anketa"),
    )
    assert body == (
        "<b>Sartbayeva U.A. 22 iyul</b>\n"
        "\n"
        "🟡 Yig'yapman 3/34\n"
        "\n"
        "✅ Item A\n"
        "\n"
        "⬜ Item B\n⬜ Item C\n"
        "\n"
        "⬜ Anketa"
    )


def test_compose_card_body_collapsed_omits_blocks() -> None:
    body = compose_card_body(
        header="<b>Sartbayeva U.A. 22 iyul</b>",
        status="⏳ Kutyapmiz",
        blocks=(),
    )
    assert body == "<b>Sartbayeva U.A. 22 iyul</b>\n\n⏳ Kutyapmiz"
