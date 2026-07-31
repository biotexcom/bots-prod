# Surface registry — surface = data (MED0 D2)

System reference for the `Surface` enum + `SurfaceConfig` registry that lets a new
Claude-driven partner group ship as *config + a brain file*, not a new
`ClaudeProcessManager` subclass.

## Files
- `libs/models/enums.py` — the `Surface` StrEnum (next to `ManagerRole`, so
  `libs/mcp` can import it without crossing the import boundary).
- `libs/llm/engine/normalizer_surface.py` — `SurfaceConfig`, the `SURFACES`
  registry, `register_surface`, `surface_config`, `build_document_reader_config`,
  `build_lab_operator_config`, `build_normalizer_config`.
- `scripts/setup_surface.sh` — generic per-surface brain-bundle builder.

## Surface enum
`MANAGER_ANALYSES`, `TREATMENT`, `LAB_OPERATOR`, `DOCTOR_OPERATOR`,
`DOCUMENT_READER`, `QA`. A surface names WHICH BRAIN is running. It is the MCP
gate's second axis (see `../mcp/surface-gate.md`) and the `SurfaceConfig`
registry key. Conduit tools are gated by surface, not by the human's role.

## SurfaceConfig
Frozen, slotted row: `surface`, `bundle_dir` (cwd = the brain bundle the
setup-script built), `output_language` (`"uz"` lab · `"ru"` doctor · `None` = per
UI language), `tools` (SDK built-in preset: `""` none · `"default"` all ·
`"WebSearch"`), `pool` (default vs lab), `memory` (session_store on?),
`memory_namespace` (the `RedisSessionStore` namespace when `memory=True` — the
store's own `Literal["qa","norm"]`; `None` for memory-less surfaces, so a typo
can't split a manager's memory).

## Registry
`SURFACES: dict[Surface, SurfaceConfig]`. `register_surface(cfg)` raises on a
duplicate; `surface_config(s)` raises `KeyError` for an unregistered surface.

## Registered surfaces
- `DOCUMENT_READER` — `build_document_reader_config(brain_dir, lab_pool)`:
  Opus 5 (`MODEL_OPUS`, owner 2026-07-27 — Opus 5 everywhere, superseding the
  fix-2b §4.1 Sonnet split; since vision-speed this eye is the FALLBACK on every
  route — the MRZ contract that argued for frontier vision on passports is gone),
  `output_language=None`, `tools="default"` (SDK built-in vision so the reader
  brain reads the image/PDF directly), `pool=lab_pool`, `memory=False` (one-shot
  per file). Registered inside `VisionProvider` (idempotent guard).
- `LAB_OPERATOR` — `build_lab_operator_config(brain_dir, operator_pool,
  common_paths)`: Opus 5 (`MODEL_OPUS`, owner 2026-07-27 — Opus 5 everywhere),
  `output_language="uz"`,
  `tools=""`, `memory=False`, `DENY_ALL_FS`. `common_paths` = (`messaging.md`,
  `conductor.md`, `dialog-output.md`, `uzbek-latin.md`; the DIALOG provider
  `apps/lab/providers/dialog.py` adds `self-report.md` — fix-6 post-Execute, the
  self-report duty's one home; the intake provider keeps the four) — the shared
  `ai/common/rules/*` fragments (1c §4.11; `uzbek-latin.md` added by Conveyor-2 ф1
  §4.23-B1 — the Latin-script rule's ONE home, wired into `apps/lab/providers/
  intake.py` AND `apps/lab/providers/dialog.py`).
- `MANAGER_ANALYSES` + `TREATMENT` (**Conveyor-1b**) — BOTH built by
  `build_normalizer_config(surface, brain_dir, claude_pool, common)`: one brain, two
  surfaces; Opus 5 (`MODEL_OPUS`, owner 2026-07-27 — Opus 5 everywhere; the
  fix-2b §4.1 Sonnet-with-QA-on-Opus split is superseded),
  `output_language=None` (per UI language),
  `tools=""`, `DENY_ALL_FS`, `memory=True` with `memory_namespace="norm"` (one
  memory per manager-person). Registered idempotently inside `NormalizerProvider`
  / `TreatmentNormalizerProvider` on first resolve. The two normalizer Dishka keys
  (`NormalizerProcessManager` / `TreatmentNormalizerProcessManager`) and the ≈20
  flow injections + `NormalizerKillMiddleware` are UNCHANGED — only *how the
  provider builds the manager* moved onto the registry. This replaces the earlier
  "not migrated" carve-out. **1c:** both providers attach
  `common=(conductor.md, dialog-output.md, uzbek-latin.md)` and FORWARD it into the
  manager ctor (pinned on the resolved prompt); `MANAGER_ANALYSES` additionally
  attaches `refusal-tone.md`. **vision-speed:** `passport-authenticity.md` was
  DELETED with the anti-fraud contract (owner 2026-07-31) — the analyses bundle is
  four fragments now, pinned by EQUALITY in
  `tests/apps/potential/providers/test_normalizer_brain.py`. `uzbek-latin.md` is the Conveyor-2 ф1 §4.23-B1 home of the
  Latin-script rule — every surface that writes Uzbek includes it, as a PROMPT
  instruction. The prompt is not the guarantee: ф1а measured the brain slipping a
  Cyrillic character into its Uzbek line ≈1/3 of runs even after the rule names
  the exact failing case verbatim. The guarantee is CODE, at the two seams where
  Uzbek text is stored or shown to a person — `libs/core/uzbek_latin.py::
  guard_uzbek_latin`, wired into (a) `LabIntakeService.record()` for the
  operator's stored `seen_description`, and (b) `libs/flows/brain_dialog.py`
  for the dialog's `body` + `[[TOAST:]]` whenever the turn's resolved
  OUTPUT-LANGUAGE is `uz`. `[[FACTS:]]` is deliberately NOT guarded — it is
  machine JSON cross-checked against the DB and carries the girl's own Russian
  name. What is still prose-only: the QA assistant (no dialog engine — it answers
  through its own surface) and any normalizer text that reaches a manager outside
  `brain_dialog`.
  `read_file`'s registered surface set includes
  `MANAGER_ANALYSES` (passport reads — C1 pin in `test_read_file_tool.py`), and
  the four producer tools (`apps/potential/mcp_producer_tools.py`) are gated to
  `MANAGER_ANALYSES` only.

## The QA assistant — the one surface outside the registry
`apps/qa/providers/qa_provider.py::QAProvider.process_manager` builds its
`ClaudeProcessManager` directly, with no `SurfaceConfig` row: Opus
(`MODEL_OPUS`), `tools="Skill"`, `skills_roots` = the six manager-skill plugins,
`DENY_ALL_FS`, `max_turns=None`, `RedisSessionStore(surface="qa")`. Conveyor-2
ф1а (§4.23-H item 2) added `common=(uzbek-latin.md,)` to that ctor call: the
assistant answers an Uzbek manager in Uzbek (`ai/surfaces/qa-assistant/CLAUDE.md`
§Language — non-negotiable), so it now ships the Latin-script rule like every
other Uzbek-writing surface. Prompt-level only — QA has no code guard and the
ф1а belt does not cover it. Pinned by tuple EQUALITY +
a prompt-content needle in `tests/apps/qa/providers/test_qa_provider_common.py`;
the dead-letter lock (`test_brain_corpus_integrity.py::_wired_fragments`) scans
`apps/**/providers/*.py`, so this include site registers there automatically. The
builder/StrEnum refactor that would fold QA into the registry is parked until
right before ф5 (design §4.23-H item 6).

## setup_surface.sh
`setup_surface.sh <surface>` clones the brain bundle (copies the brain markdown to
`<dir>/CLAUDE.md`, writes a deny-Edit/Write/Bash `settings.json`). MED0 wires only
`document_reader` (cwd = the universal vision reader brain at
`ai/mcp/document-reader/CLAUDE.md`, authored at LAB2). MED0 does NOT change any
deploy config file — the script exists but is not wired into the deploy build
until the path goes live at LAB2.

## Tests
`tests/libs/llm/engine/test_normalizer_surface.py` — config shape, registry
resolve, unregistered-raises, `build_normalizer_config` shape + `memory_namespace`.
`tests/apps/qa/providers/test_qa_provider_common.py` — the QA exception above:
its `common` tuple equals `(uzbek-latin.md,)` and the rule's text is in the
assembled `_system_prompt`.


## Engine facts every surface inherits (fix-1)

Cross-surface behaviour of `libs/flows/brain_dialog.py` + `libs/llm/engine/
claude_runner.py`, changed in fix-1 and true for doctor, lab and producer alike.

| Fact | Where | Why |
|---|---|---|
| Whole-line markers parse FIRST, `[[CONFIRM]]` is checked LAST | `libs/flows/brain_markers.py::parse_reply_markers` | F2-16/F2-46 — a confirm sitting ABOVE `[[TOAST:]]`/`[[FACTS:]]` is still a confirm; three live confirms were lost to the old CONFIRM-first order |
| ANY residual `[[NAME…]]` line is stripped from the human text | `brain_markers.py::scrub_marker_fragments` keyed on `MARKER_LINE_RE` (`[[UPPERCASE` + `:` or `]]`) | F2-46 — unknown markers leaked too; a human line opening `[[«quote»` does NOT match (over-strip guard) |
| `[[SELF: {"rests_on": […], "travels_out": […]}]]` is split off every reply and never reaches a person | `brain_markers.py::split_self_line` → `ParsedReply.self_report`; the duty is taught in `ai/common/rules/self-report.md` | fix-6 post-Execute (owner 2026-07-28) — the brain states two FACTS about its INPUT; the Stop-time belt `libs/llm/hooks/claim_guard.py::SelfReportCheck` compares them with what the turn actually did. Wired by the two GROUP surfaces (doctor + lab); the producer is not |
| The DM thinking placeholder carries NO keyboard | `claude_runner.py::_open_placeholder` sends with no `reply_markup`; `SessionRoute` has no `placeholder_markup` field (`grep -rn placeholder_markup --include=*.py` → the guard assertion only) | fix-2 ledger 2 (owner «на бегающем тексте с тремя точками кнопка отмены не нужна там») — reverses fix-5 F2-44. A way OUT belongs only on a screen that WAITS for the manager: `build_confirm_keyboard` / `build_question_keyboard` keep their ◀ (F2-37) |
| A GROUP turn posts NO thinking placeholder | `claude_runner.py::_open_placeholder` returns `(None, None)` for `chat_id < 0` | F2-47 «в группе… думает тихо под капотом» — the group turn's ONLY messages are the engine's replies |
| GROUP replies/photos/banners ride the flood-aware gateway | `BrainTurnDeps.group_sender` → `brain_reply_send.send_reply`/`send_photo`/`send_album`, `brain_dialog._send_plain` and `libs/telegram/llm_message.py::send_llm_text(sender=…)` | F2-21 — no raw `bot.send_*` into a forum group. DM surfaces leave it `None` and are byte-identical |
| The inbound path never blocks and never goes silent | `brain_dialog.feed_input` wraps `_feed_input_body`; the keyboard strip counts failures (`brain_dialog_keyboard_strip_failed`), a total failure shows `FlowPrompts.brain_input_failed()` + ◀ and logs `brain_dialog_input_failed` | F2-38 — a connection reset on a COSMETIC edit killed a whole intake live |
| Every idempotent `bot.*` call retries transient failures | `libs/telegram/transient_retry.py` session middleware, registered once in `libs/providers/infra.py` | F2-38 — edits/deletes/pins/reads retry 3× (0.5→2 s); SEND-class methods deliberately do NOT (double-post hazard) |

Group runners pinned by `tests/libs/flows/test_brain_dialog_group_sender_drift.py`.
Residual: the ✅ CONFIRM path in `apps/doctor/features/dialog/handlers.py` builds
its deps WITHOUT `group_sender` (the handler is at the handlers.md §2 five-dep
cap and at its `container.get` pin) — its only group send is the rare
«saved but the screen is stale» fallback; closing it is fix-4 work.

## Turn ceiling + resume policy (vision-speed §4.10)

`SurfaceConfig` carries two more fields, so both are SURFACE data and the provider
only forwards them (`apps/potential/providers/normalizer.py`):

| Field | Default | `MANAGER_ANALYSES` | Why |
|---|---|---|---|
| `max_turns: int \| None` | `3` | `10` | A rich compose turn is `read_file` + `search_identity` + `record_identity_answer` + `link_by_passport` + `set_switch_program` + `send_to_lab` + the reply — about 8 assistant turns. 10 bounds a runaway without truncating a legal ladder. `None` drops the cap (the QA assistant's Skills flow). The vision manager's own `max_turns=3` is untouched (owner 2026-07-09 «не подымаем»). |
| `resume_fallback: ResumeFallback` | `"retry_bare"` | `"fail_and_clear"` | What a TRUE resume failure does. `retry_bare` silently re-asks on a fresh session — fine for a one-shot surface, amnesia for a stateful dialog. `fail_and_clear` drops the dead pointer + mirror (`claude_session_lost`) so the NEXT message rebuilds a full preamble. |

`TREATMENT` keeps both defaults — it is a short one-shot flow.

### A turn limit is not a broken resume
`claude_process_manager.TURN_ERROR_SUBTYPES` (= `{"error_max_turns"}`) is checked
BEFORE the resume-failure branch. A subtype in that set is a TURN problem, not a
session one: no retry, no `set_pointer`, `claude_turn_limit` at WARNING, and the
surface's standard banner. The manager's next message resumes the SAME healthy
session with its full memory. The set is deliberately one member —
`error_during_execution` can be a corrupt-resume crash and stays in the retry
class. Every error result now logs its `subtype`, which is how an upstream rename
becomes visible in prod on its first hit (grill G2's strong half; the weak half is
`tests/libs/llm/engine/test_sdk_error_subtypes.py`, honest about only proving the
SDK still documents the literal).
