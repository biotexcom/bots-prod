# dry cards — libs/llm/capture zone

## Contents
- `libs.llm.capture.model` — brain-dialog capture value types + vocabularies
- `libs.llm.capture.repo` — raw asyncpg layer under the dialog recorder
- `libs.llm.capture.recorder` — the ONE brain-conversation writer

### libs.llm.capture.model
`libs/llm/capture/model.py`
**Card scope:** paths `libs/llm/capture/model.py` · verified `5542e6e2`
- **Use when:** you need the brain-dialog capture vocabularies (`TurnKind`,
  `DialogOutcome`, `TurnActor`), the per-dialog `DialogMeta`, the `TurnRow`
  insert bundle, or `party_for_surface(surface)` — the conveyor-2 phase-2 append-only store's
  shared value types.
- **Extension points:** a new surface/party/outcome/kind is a NEW enum member
  (stored as text, no db enum); reserved §4.20 kinds join `TurnKind` additively.
  `registry_key` is the operator-scoped triple `(surface, dialog_key, initiator_id)`
  (phase-3 Variant A — two operators in one topic get distinct dialogs).
- **NOT for / do not merge with:** `libs.models.enums.Surface` (the brain axis,
  imported here); the LLM ACCOUNTING vocabulary (`libs.llm.usage` — per-call
  cost, a different concept).
- **Example:** `DialogMeta(surface=Surface.QA, party="manager", flow_run_id=fid,
  initiator_id=tid).registry_key`.

### libs.llm.capture.repo
`libs/llm/capture/repo.py`
**Card scope:** paths `libs/llm/capture/repo.py` · verified `17995685`
- **Use when:** you need raw asyncpg writes for `call_bot.brain_dialogs`
  (find-or-create, merge_context, idempotent close) + `brain_dialog_turns`
  (insert_turn, amend_turn_payload) — the SQL layer under the recorder.
- **Extension points:** `find_or_create` upserts on `flow_run_id`; `close` is
  first-wins (`outcome IS NULL` guard); `amend_turn_payload` is the ONE
  write-once payload merge (O1 `shown`).
- **NOT for / do not merge with:** `libs.files.repo` (the files table),
  `libs.llm.usage` (accounting). This repo RAISES; the recorder owns the
  drop-on-failure policy — do not add catches here.
- **Example:** `dialog_id, max_seq = await BrainDialogsRepo(pool).find_or_create(meta)`.

### libs.llm.capture.recorder
`libs/llm/capture/recorder.py`
**Card scope:** paths `libs/llm/capture/recorder.py` · verified `d35b2cb9`
- **Use when:** any surface must RECORD a brain conversation — `DialogRecorder`
  is the ONE writer. `open()` (find-or-create, awaited ≈1 ms) returns a
  `DialogHandle`; on the reply path use `try_open()` (degrades to None on a DB
  failure — capture never breaks the answer). `record_turn` assigns seq
  synchronously and enqueues; every DB write is fire-and-forget and DROPPED on
  failure. `close_for(surface, dialog_key, initiator_id, outcome)` /
  `close_meta(meta, outcome)` (single-source close from `meta.registry_key`) /
  `drain` end dialogs.
- **Extension points:** `open(register=False)` for self-owned handles (engine
  automint, lab-intake per-file); the registry keys on the operator-scoped triple
  `(surface, dialog_key, initiator_id)` (phase-3 Variant A).
- **NOT for / do not merge with:** `libs.llm.usage.LlmUsageRecorder` (accounting,
  not conversations — the swallow-failure PATTERN is shared, the home is not).
- **Example:** `h = await recorder.open(meta); h.record_turn(TurnActor.BRAIN,
  TurnKind.BRAIN_REPLY, {"text": ans}); h.close(DialogOutcome.ANSWERED)`.
