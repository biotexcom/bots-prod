# TopicService — forum-topic lifecycle engine (MED0 D6)

System reference for the ONE generic forum-topic engine (lab now, doctor later,
future groups). DB is the source of truth; the Telegram topic is a disposable
rendering rebuilt 1:1 from `file_id` on demand.

## Files
- `libs/services/topic_service.py` — `FileRef`, `OverdueTopic`,
  `OverdueTopicSource` (Protocol), `TopicService`.

## Construction
`TopicService(bot, redis, *, lock_ttl=10)`. Redis holds the thread cache
(`topic:thread:{group}:{key}` → thread id), the create lock
(`topic:lock:{group}:{key}`), and the delete timer (`topic:dueat:{group}:{key}`).

## Lifecycle methods
- `bootstrap_board(*, group_id, board_name) -> int` — hide the General topic, then
  create the permanent board topic; returns its thread id. Logs `topic_created`
  (`kind="board"`).
- `ensure_personal_topic(*, group_id, key, name) -> int` — return the cached
  thread if present; otherwise take a Redis `SET … NX EX` create-lock (serializes
  create-vs-create/delete races), create the forum topic, cache + return its
  thread id. A lost lock re-reads the cache; a still-missing cache logs
  `topic_create_race_lost` and proceeds. Logs `topic_created`.
- `delete_topic(*, group_id, thread_id) -> bool` — `True` = deleted OR already
  gone (a `TelegramBadRequest` whose message matches `thread not found` /
  `message thread not found` / `THREAD_NOT_FOUND` is treated as already-deleted,
  logged `topic_deleted already_gone=True`); `False` = a REAL delete failure
  (kicked / lost rights), logged `topic_delete_failed` at ERROR → the caller KEEPS
  the mark and retries next sweep.
- `rebuild_from_files(*, group_id, thread_id, files: list[FileRef]) -> None` —
  re-post each file by `file_id` (photo/video/document). A stale id raises
  `TelegramBadRequest`; the rebuild logs `topic_restore_file_unavailable` and
  posts a bilingual "файл недоступен / fayl mavjud emas" placeholder, NEVER
  crashing the rebuild. Logs `topic_restored`.

## Sweep (DB-fallback safety net)
- `arm_delete_timer(*, group_id, key, seconds)` — Redis fast-path marker.
- `sweep(source: OverdueTopicSource, *, now) -> int` — delete every overdue +
  deletable topic, clear its thread cache, count deletions. A non-deletable topic
  (round open / unanswered question) is skipped; a topic whose delete FAILED keeps
  its mark. Logs `topic_sweep_run`.

## Ports (no cross-project import)
`OverdueTopicSource` is a Protocol: `async overdue(now) -> list[OverdueTopic]`
where `OverdueTopic(group_id, thread_id, key, is_deletable)` already has the
caller's gating applied (round closed AND no unanswered question AND 24 h since
last activity). The asyncpg-backed adapter + the live sweep job registration land
at LAB1; MED0 tests with an in-memory fake. DB is the truth, Redis only
accelerates.

## MED0 boundary
The engine is built + isolation-tested against the mock Telegram server; NO real
group is wired (LAB1). Mock parity for `deleteForumTopic` +
`hideGeneralForumTopic` shipped in the same phase.

## Tests
`tests/libs/services/test_topic_service.py` — ensure-once, delete-already-gone,
bootstrap, rebuild-skips-stale, sweep-deletes-only-deletable.
