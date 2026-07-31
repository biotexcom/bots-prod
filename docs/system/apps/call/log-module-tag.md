# Log Module Tag

Every structured log line carries a `module` field naming the business surface it came from. One bot process serves three surfaces, so the tag lets an operator filter the log stream — and the Telegram error topic — by surface without inferring it from raw logger names.

## Mapping

The tag is derived from the originating logger name (the Python module path passed to `structlog.get_logger(__name__)`).

| Logger name | `module` value | Surface |
|---|---|---|
| starts with `call_bot` | `obzvon` | Trainee dialing flow |
| starts with `potential` | `potential` | the potential pipeline pipeline |
| starts with `qa`, or name contains `claude` | `assistant` | Claude-backed Q&A + normalization |
| anything else (`libs.*`, third-party) | *(no `module` field)* | Cross-cutting / infrastructure |

Precedence is top-to-bottom: a `call_bot` or `potential` logger keeps its own surface tag even when its name also contains `claude`. The `claude`-substring rule exists so the shared Claude CLI services under `libs/llm/engine/claude_*` — used by both assistant-backed surfaces — are still attributed to `assistant`. Lines that match no surface are emitted untagged rather than with an empty or placeholder value, so infrastructure noise stays visibly distinct from business surfaces.

## Where it runs

The tag is applied by the `_add_module` processor (`libs/core/logging_config.py`), inserted first in the stdlib `ProcessorFormatter` processor chain. It must live there — not in the structlog `shared_processors` chain — because the logger name only reaches the event as a stdlib `LogRecord` after `wrap_for_formatter` hands the event from structlog to the stdlib formatter. In `shared_processors` the record is not yet attached, so the name would be unavailable. It also runs before `remove_processors_meta`, which strips that record from the event.

## Examples

Dev (console):
```
2026-05-28 16:00:00 [info] card_rendered  module=obzvon    user_id=123 contact_id=456
2026-05-28 16:00:01 [info] list_loaded    module=potential user_id=123 count=12
2026-05-28 16:00:02 [info] claude_stream  module=assistant user_id=123
2026-05-28 16:00:03 [info] request_started                 user_id=123
```

Prod (JSON):
```json
{"event": "card_rendered", "module": "obzvon", "user_id": 123, "contact_id": 456}
{"event": "list_loaded", "module": "potential", "user_id": 123, "count": 12}
{"event": "claude_stream", "module": "assistant", "user_id": 123}
{"event": "request_started", "user_id": 123}
```
