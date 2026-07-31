"""fix-1 F2-63 — the ONE brain→human formatting boundary (registry drift-lock).

Every send/edit of BRAIN-AUTHORED text routes through `md_to_telegram_html`
(directly or via `send_llm_text`). This registry enumerates every known
brain-text send site; a site that loses its converter goes red here.
LIVING REGISTRY (rider R3 discipline): every later phase that adds a
brain-text send site adds its row IN THE SAME COMMIT. Documented-pending:
the lab outcome-reply + card verdict-line sites flip to HTML at fix-3
(F2-50) and join then — they are listed, not asserted.
"""

from pathlib import Path

_BRAIN_TEXT_SITES: tuple[tuple[str, str, int], ...] = (
    # (repo-relative file, converter-proof substring, minimum occurrences)
    # vision-speed T10: the SENDING half moved out of brain_dialog into its own
    # module when the album dispatch pushed the engine past the file cap.
    ("libs/flows/brain_reply_send.py", "send_llm_text(", 1),
    ("libs/flows/brain_reply_send.py", "md_to_telegram_html(body)", 1),
    ("apps/doctor/services/board_service.py", "md_to_telegram_html(verdict_text)", 1),
    # _repost_round_verdict + _heal_verdict both post cv.text:
    ("apps/doctor/services/board_service.py", "md_to_telegram_html(cv.text)", 2),
    ("apps/potential/services/doctor_dispatch.py", "md_to_telegram_html(", 1),
    # fix-2: the group confirm poster converts the brain body for captions.
    ("libs/flows/group_confirm.py", "md_to_telegram_html(", 1),
)

_PENDING_FIX3 = (
    "apps/lab outcome replies + _STATUS_LINES verdict rows — join at fix-3 (F2-50)",
)


def test_brain_text_sites_keep_their_converter() -> None:
    for rel, marker, min_count in _BRAIN_TEXT_SITES:
        src = Path(rel).read_text(encoding="utf-8")
        assert src.count(marker) >= min_count, (
            f"{rel} lost its brain-text converter ({marker!r} ×{min_count}) — "
            "F2-63: raw brain markdown must never reach a person"
        )
