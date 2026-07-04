# DocumentReaderService + read_file tool — the one shared vision adapter (MED0 D3)

System reference for the single document-reading port every surface uses (manager
passports/receipts, lab forms, doctor documents) so there is ONE document-reader
brain, never a per-surface copy.

## Files
- `libs/llm/engine/document_reader.py` — `DocumentFacts`, `parse_document_reply`,
  `DocumentReaderService`.
- `libs/llm/mcp/tools/read_file.py` — the `read_file` MCP tool (self-registers).
- `libs/providers/vision.py` — `VisionProvider` (builds the reader + service).

## DocumentFacts
Frozen: `doc_type: str`, `fields: dict[str, str]`, `structured: dict` (the full
parsed object — forms need nested `analyses[]`), `parse_ok: bool`, `raw: str`.

## Defensive parse (`parse_document_reply`)
Opus JSON is NOT guaranteed, so the parser is defensive: strip a ```json … ```
(or bare ```) fence, take the outermost `{...}` span, `json.loads`. On ANY failure
(empty, non-JSON, broken, a non-object like `[]`/`null`) it returns a structured
`DocumentFacts(doc_type="unreadable", fields={}, parse_ok=False, raw=text)` — it
never crashes and never returns a silent empty success. A present-but-non-dict
`fields` degrades to `{}`; a missing `doc_type` becomes `"unknown"`.

## DocumentReaderService.read
`read(*, telegram_id, prompt, file_id, surface: Surface) -> DocumentFacts`. The
`surface` parameter is the `Surface` enum end-to-end (Conveyor-1b — it was `str`;
now threaded unchanged from `read_file` through the service to the reader
adapters). Streams the DOCUMENT_READER
manager with `remember=False` (memory-less one-shot — each file read in a FRESH
isolated session, so no cross-file value mix-ups), captures the `end` text, and
parses it. A stream `error` with no answer → `unreadable`. Logs
`document_read_started` / `document_read_completed` (doc_type + parse_ok +
field_count) and `document_read_parse_failed` on a bad parse — NEVER the raw bytes
(logging.md §2: a file is logged as type+size+id, never content).

## The read_file MCP tool
`name="read_file"`, `roles=frozenset()` (NOT role-gated), `surfaces={LAB_OPERATOR,
DOCTOR_OPERATOR, MANAGER_ANALYSES}` — the CALLER surfaces that read documents, NOT
DOCUMENT_READER itself (that is the spawn TARGET; it does not call the tool). Its
`run` resolves `DocumentReaderService` from `ctx.container` (the APP parent
container — NEVER the closed REQUEST sub-container, the MCP1 lesson) and returns
`{doc_type, fields, parse_ok}` as a JSON text block.

## Liveness boundary
MED0 ships the service + tool fully built but UNREACHABLE in prod: none of the
caller surfaces ship, and nothing imports `read_file` at app boot, so the tool is
never registered live. LAB2's `lab_operator` is the first caller (it imports the
tool module and runs the surface). The service is unit-tested directly; the gate
is tested via the synthetic surface set (see `../mcp/surface-gate.md`).

## Tests
`tests/libs/llm/engine/test_document_reader.py` (fenced/malformed/empty parse,
primary→fallback→dead-letter, missing/unknown file_id → error),
`tests/libs/llm/mcp/test_read_file_tool.py` (registration surfaces, container
resolution, `surface` enum forwarding).
