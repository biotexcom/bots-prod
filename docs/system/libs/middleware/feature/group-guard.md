# TopicGroupGuard — generic group-surface guard (MED0 D6)

System reference for the outer middleware that gates a forum-group surface (lab
now, doctor later). A fusion of `ManagerAccessMiddleware` (toast-on-deny + access
log) and `ContentFilterMiddleware` (delete junk + self-deleting hint) — but for a
forum group, not a DM/FSM flow.

## Files
- `libs/middleware/feature/topic_group_guard.py` — `TopicGroupGuard`.
- `libs/templates/topic_group.py` — `TopicGroupTemplates` (bilingual texts).

## Construction
`TopicGroupGuard(is_allowed: Callable[[int, int], Awaitable[bool]], *,
board_topic_id: int)`. The feature supplies `is_allowed(chat_id, user_id)` (e.g.
`lab_surface_allowed` wired to the lab) and the permanent board topic id.

## Deny / delete matrix
| Event | allowed | location | action |
|---|---|---|---|
| button | no | any | toast `no_access`, stop handler, log `group_access_denied` |
| button | yes | any | pass through to handler |
| text | — | board topic | delete + self-deleting hint (`use_buttons` if allowed, else `no_access`), stop, log `group_text_deleted` |
| text | no | non-board | delete + `no_access` hint, stop, log `group_text_deleted` |
| text | yes | non-board | pass through to handler |

The board topic is bot-cards only, so every text there is deleted (personal-topic
content is agent-classified elsewhere — not this guard's job). The offending
message + the hint are both removed after 3 s via `schedule_delete`
(fire-and-forget, error-suppressed).

## Board is NOT a closed topic
The board is deliberately NOT a Telegram-closed forum topic: a closed topic cannot
exempt the answering employee. NEVER "improve" it to a closed topic.

## Bilingual texts
`TopicGroupTemplates.no_access()` / `.use_buttons()` return `_t(ru, uz)` pairs (the
lab surface is UZ). The RU/UZ strings are the canonical source; a UZ-branch test
guards them.

## MED0 boundary
The guard is built + unit-tested; no real group attaches it (LAB1).

## Tests
`tests/libs/middleware/test_topic_group_guard.py` (denied button toasts + stops,
allowed button passes, board text deleted for outsider),
`tests/libs/templates/test_topic_group.py` (RU + UZ branches).
