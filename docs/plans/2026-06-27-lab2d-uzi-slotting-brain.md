# LAB2d — УЗИ slotting brain (video routing) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make a raw УЗИ **video** clip route to the correct specific ultrasound slot as reliably as a УЗИ **document** already does — routing only, no values/deviations.

**Architecture:** Three locked fixes (design `docs/plans/2026-06-27-lab2d-uzi-slotting-brain-design.md` §"The fixes"). (1) BRAIN: teach `read_file` to report the УЗИ **region(s)** for a video (today only yes/no) so the operator — which is denied `Read` and so never sees frames — can pick `us_*`. (2) CODE belt: make `is_ultrasound` a REQUIRED field of `record_analysis`. (3) CODE suspenders: thread the real `file_kind` (known by CODE at the seam, NOT supplied by the model) from intake → the MCP tool → `record()` → the pure `apply_slotting` authority, which then (a) rejects a video unless `is_ultrasound is True` (covers `False` AND a still-omitted `None`) and (b) skips the `is_form` gate for a raw video (a clip is not a paper form). The pure authority stays the determinism guarantee; the model only proposes `is_ultrasound`/slot, CODE decides the verdict.

**Tech Stack:** Python 3.13, pytest + pytest-asyncio (strict markers via `@pytest.mark.asyncio`), Hypothesis (property tests), Dishka DI, aiogram 3.x, structlog, the Claude Agent-SDK MCP surface (`libs/mcp`), the file-assembled brain bundles (`scripts/setup_surface.sh`).

## Global Constraints

- **No deploy `master`→`main` this phase** (treatment/analyses brains are changed-but-unwired; the prod `logOut` transport migration is a separate owner-gated step). Work happens on `master`.
- **Routing ONLY** — which УЗИ → which slot. NO values/deviations/conclusion reading (that is Tier-B, a separate initiative). Do not add parameter/deviation logic.
- **Documents already work — do NOT regress the photo/PDF path.** `is_ultrasound is None` + non-video MUST behave byte-for-byte as today.
- **CODE stays the authority** — the deterministic gate lives in the pure `lab/services/slotting.py`; the model never decides a verdict. `file_kind` is CODE-supplied (the Telegram message type at the seam), never a model arg.
- **Never silently mis-slot** — region-unclear → the operator does NOT guess (re-ask / reject), per the existing operator brain (NOT re-taught here).
- **Test scope:** `pytest tests/lab tests/libs tests/call_bot tests/potential` (~15s). Real-Opus vision is opt-in `@pytest.mark.vision` (excluded by default; needs the owner's montage fixture).
- **Hand-off is auto-committed** (pre-authorized by `CLAUDE.md` §"Hand-off file"); spec/plan/code commits in this plan are normal phase commits.
- **Markdown style** (specs): no blank lines between bullets; one blank line before tables/headings only.

---

## Read before executing — MANDATORY skill audit trail

Per `.claude/rules/development-plan.md` §"Skill checklist". Skills were read IN MAIN CONTEXT during planning (subagents forbidden — they summarize).

### Skills READ (with why)
- **python-layered-architecture** — the phase threads a new value across layers (MCP tool → service → pure authority) and touches the shared `libs/mcp` `ToolContext`; read to confirm the gate (a business rule) belongs in the pure domain authority (`slotting.py`), dependencies point downward, and the libs boundary is respected. Confirmed.
- **python-idioms** — editing the gate + arg parsing; read for `is True` / `is not True` / `is None` singleton-identity discipline (the gate hinges on distinguishing `False` from `None`), guard clauses, and `None`-sentinel optional params. Applied in Task 1/3.
- **python-testing-strategies** — the phase adds unit (services) + an MCP-tool test + a service-record test; read to keep the testing pyramid right (mock at the repo boundary with `AsyncMock`, `@pytest.mark.asyncio`, AAA, one concept per test).
- **test-quality** — the design mandates a property test + a "gate is decisive" test; read for Hypothesis strategy/`@settings(max_examples=...)` patterns and mutation-resistant boundary coverage (the gate must be killed by mutating `is True`→`is not None`, etc.).
- **structured-logging** — `record()` emits events on the new reject path; read to confirm event-name discipline and that NO new silent path is introduced. Conclusion: the video-gate reject reuses the EXISTING `analysis_rejected` event + the `lab_analysis_recorded` INFO line (NOT_AN_ULTRASOUND is already a non-accept verdict) — no new event, no `logging-events.md` change, no drift-lock change.

### Skills SKIPPED (with proof)
- **python-design-patterns** — no new abstraction/class hierarchy; the change adds one kwarg + one guard branch to existing pure functions and a frozen-dataclass field.
- **python-performance** — no perf-sensitive code; the gate is an in-memory branch on an already-iterated snapshot, no new loops/data structures on a hot path.
- **postgres-patterns** — no SQL, no migration, no query change; `record()` reuses the existing `apply_to_snapshot` locked transaction unchanged.
- **python-async-patterns / async-python-patterns** — no new task/concurrency/cancellation; the change only threads a value through an existing async path (`_run_operator`/`record`); no `create_task`/`gather`/timeout added.
- **error-handling-patterns** — no new `except`/`raise`; the new reject returns via the existing `reject()` → `FileVerdict` path; no exception handling added.
- **fastapi-patterns** — no FastAPI route/endpoint/response_model touched.
- **docker-patterns / docker-networking-images** — no Dockerfile/compose/network/healthcheck change.
- **redis-patterns** — the `record()` path does not touch Redis; no Redis code changed.
- **telegram-features** — no new aiogram handler/FSM/keyboard/Bot-API method; the intake seam (`on_premature_file`) and `_extract_file` already classify video — unchanged. (Mock parity unaffected: no new Telegram method/update type.)

---

## File structure (what each touched file is responsible for)

- `lab/services/slotting.py` — the pure CODE authority. Gains `file_kind` param + the deterministic УЗИ gate + the is_form-skip-for-video branch. (Core fix.)
- `lab/mcp_tools.py` — the `record_analysis` MCP tool. `is_ultrasound` becomes REQUIRED in `_RECORD_SCHEMA`; `_run_record` forwards the CODE-supplied `ctx.file_kind` to `record()`.
- `libs/mcp/registry.py` — `ToolContext` gains `file_kind: str | None = None`, the deterministic carrier from the seam to the tool. (Shared libs; additive, default-None — other surfaces unaffected.)
- `lab/services/lab_intake_service.py` — `record()` accepts + forwards `file_kind` to `apply_slotting`; `_run_operator` stamps `file_kind` onto the `ToolContext` it builds.
- `docs/libs/vision/document-reader.md` — the vision brain; the video line reports УЗИ region(s) (or "region unclear"), not just yes/no. Rebuilt into the bundle via `setup_surface.sh document_reader`.
- `docs/lab/intake.md` + `docs/lab/system/intake.md` — the manager + system spec pair, refreshed to the shipped video-slotting behaviour (FINAL task).
- Tests: `tests/lab/services/test_slotting.py`, `tests/lab/test_mcp_tools.py`, `tests/lab/services/test_lab_intake_service.py`, `tests/libs/mcp/test_registry.py`.

---

## Task 1: Deterministic УЗИ gate + is_form-skip-for-video in the pure authority

**Files:**
- Modify: `lab/services/slotting.py` (`apply_slotting` signature + the gate block, ~lines 86-117)
- Test: `tests/lab/services/test_slotting.py`

**Interfaces:**
- Consumes: `SlottingInput` (existing — `is_ultrasound: bool | None`), `FileVerdict.NOT_AN_ULTRASOUND`, `FileVerdict.NOT_A_FORM` (existing).
- Produces: `apply_slotting(snapshot, inp, *, today, operator_id, now, file_kind: str | None = None) -> tuple[LabSnapshot, FileVerdict]`. New behaviour: for `file_kind == "video"`, reject `NOT_AN_ULTRASOUND` when `is_ultrasound is not True`, and skip the `is_form` gate. For non-video, reject `NOT_AN_ULTRASOUND` only on explicit `is_ultrasound is False` (unchanged), and keep the `is_form` gate (unchanged).

- [ ] **Step 1: Write the failing tests**

Add to `tests/lab/services/test_slotting.py` (the `_input`/`_snap`/`T`/`NOW` helpers already exist at the top of the file):

```python
def test_video_with_omitted_is_ultrasound_rejected() -> None:
    # The core fix: a video whose is_ultrasound the model OMITTED (None) is
    # rejected — file_kind tells CODE it is a video that must be positively a УЗИ.
    snap, verdict = apply_slotting(
        _snap(),
        _input(is_ultrasound=None, form_date=None),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert snap.trail[-1].verdict is FileVerdict.NOT_AN_ULTRASOUND
    assert all(not s.filled for s in snap.slots)


def test_video_is_form_false_still_accepted() -> None:
    # is_form does NOT gate a raw video clip (it is not a paper form). A УЗИ video
    # with is_form=False is accepted once the УЗИ gate passes.
    item = next(s.panel_item for s in _snap().slots)
    _, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=True,
            is_form=False,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="US", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    assert verdict is FileVerdict.ACCEPTED


def test_document_is_form_false_still_rejected() -> None:
    # DOCUMENTS keep the is_form gate — a PDF заключение IS a form.
    _, verdict = apply_slotting(
        _snap(),
        _input(is_form=False),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="document",
    )
    assert verdict is FileVerdict.NOT_A_FORM


@settings(max_examples=60)
@given(is_us=st.sampled_from([True, False, None]))
def test_video_gate_accepts_iff_ultrasound(is_us: bool | None) -> None:
    item = next(s.panel_item for s in _snap().slots)
    snap, verdict = apply_slotting(
        _snap(),
        _input(
            is_ultrasound=is_us,
            form_date=None,
            decisions=[
                SlotDecision(panel_item=item, analysis_name="US", parameters=[])
            ],
        ),
        today=T,
        operator_id=1,
        now=NOW,
        file_kind="video",
    )
    if is_us is True:
        assert verdict is FileVerdict.ACCEPTED
    else:
        assert verdict is FileVerdict.NOT_AN_ULTRASOUND
        assert all(not s.filled for s in snap.slots)
```

- [ ] **Step 2: Run the new tests to verify they fail**

Run: `pytest tests/lab/services/test_slotting.py -k "video_with_omitted or video_is_form_false or document_is_form_false or accepts_iff_ultrasound" -v`
Expected: FAIL — `apply_slotting() got an unexpected keyword argument 'file_kind'`.

- [ ] **Step 3: Add the `file_kind` param + the new gate to `apply_slotting`**

In `lab/services/slotting.py`, change the signature (add `file_kind`):

```python
def apply_slotting(
    snapshot: LabSnapshot,
    inp: SlottingInput,
    *,
    today: date,
    operator_id: int,
    now: datetime,
    file_kind: str | None = None,
) -> tuple[LabSnapshot, FileVerdict]:
```

Replace the current gate (the two lines `if inp.is_ultrasound is not None and not inp.is_ultrasound: return reject(...)` and `if not inp.is_form: return reject(FileVerdict.NOT_A_FORM)`) with:

```python
    is_video = file_kind == "video"
    # УЗИ gate (design §"The fixes" #2, deterministic): an explicitly non-ultrasound
    # file is always rejected; a VIDEO must POSITIVELY be a УЗИ — a still-omitted
    # is_ultrasound (None) on a video is rejected too, closing the model-omission
    # bypass. Photo/PDF (is_ultrasound None, not a video) skip this branch unchanged.
    if inp.is_ultrasound is False or (is_video and inp.is_ultrasound is None):
        return reject(FileVerdict.NOT_AN_ULTRASOUND)
    # is_form does NOT gate a raw video clip — a clip is not a paper form (#3).
    # DOCUMENTS keep the is_form gate (a PDF заключение IS a form).
    if not is_video and not inp.is_form:
        return reject(FileVerdict.NOT_A_FORM)
```

(The `name_match` / `in_panel` / freshness / dedup logic below it stays exactly as-is.)

- [ ] **Step 4: Run the slotting suite to verify pass + no regression**

Run: `pytest tests/lab/services/test_slotting.py -v`
Expected: PASS — the 4 new tests pass AND every pre-existing test (incl. `test_video_not_an_ultrasound_rejected_kept_in_trail` with `is_ultrasound=False` and no `file_kind`, `test_photo_path_unaffected_when_is_ultrasound_none`, `test_not_a_form_rejected`, `test_video_gate_is_decisive`) still passes.

- [ ] **Step 5: Commit**

```bash
git add lab/services/slotting.py tests/lab/services/test_slotting.py
git commit -m "feat(lab): LAB2d — deterministic video УЗИ gate + skip is_form for raw video"
```

---

## Task 2: `is_ultrasound` REQUIRED in `record_analysis` schema

**Files:**
- Modify: `lab/mcp_tools.py` (`_RECORD_SCHEMA` — `required` list + the `is_ultrasound` description)
- Test: `tests/lab/test_mcp_tools.py`

**Interfaces:**
- Consumes: `_RECORD_SCHEMA` (existing).
- Produces: `_RECORD_SCHEMA["required"]` now contains `"is_ultrasound"`; the tool's input contract requires the operator to answer it for EVERY file (belt). The `_run_record` parse already tolerates a missing key (→ `None`), so the CODE gate (Task 1) remains the authority.

- [ ] **Step 1: Write the failing test**

Add to `tests/lab/test_mcp_tools.py`:

```python
def test_record_schema_requires_is_ultrasound() -> None:
    import importlib

    import lab.mcp_tools

    importlib.reload(lab.mcp_tools)
    assert "is_ultrasound" in lab.mcp_tools._RECORD_SCHEMA["required"]
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/lab/test_mcp_tools.py::test_record_schema_requires_is_ultrasound -v`
Expected: FAIL — `"is_ultrasound"` not in `required`.

- [ ] **Step 3: Make `is_ultrasound` required + update its description**

In `lab/mcp_tools.py`, update the `is_ultrasound` property description (it is no longer video-only) and add it to `required`:

```python
        "is_ultrasound": {
            "type": "boolean",
            "description": (
                "Is this file an ultrasound (УЗИ)? true for a УЗИ photo/PDF/video, "
                "false otherwise (e.g. a blood test or a non-ultrasound video)."
            ),
        },
```

```python
    "required": [
        "send_id",
        "file_id",
        "name_match",
        "is_form",
        "in_panel",
        "is_ultrasound",
        "seen_description",
        "slots",
    ],
```

- [ ] **Step 4: Keep the existing contract test honest**

In `tests/lab/test_mcp_tools.py::test_record_analysis_calls_service_and_returns_verdict`, add `"is_ultrasound": False` to the args dict (an AMH blood test answers false) so the test reflects the now-required field:

```python
            "in_panel": True,
            "is_ultrasound": False,
            "form_date": "2026-06-20",
```

- [ ] **Step 5: Run the mcp-tools suite**

Run: `pytest tests/lab/test_mcp_tools.py -v`
Expected: PASS (all, including the unchanged `test_record_analysis_threads_is_ultrasound`).

- [ ] **Step 6: Commit**

```bash
git add lab/mcp_tools.py tests/lab/test_mcp_tools.py
git commit -m "feat(lab): LAB2d — make is_ultrasound a required record_analysis field"
```

---

## Task 3: Thread the CODE-supplied `file_kind` end-to-end

**Files:**
- Modify: `libs/mcp/registry.py` (`ToolContext` — new field)
- Modify: `lab/services/lab_intake_service.py` (`record()` param + `_run_operator` stamps `ctx.file_kind`)
- Modify: `lab/mcp_tools.py` (`_run_record` forwards `ctx.file_kind`)
- Test: `tests/libs/mcp/test_registry.py`, `tests/lab/test_mcp_tools.py`, `tests/lab/services/test_lab_intake_service.py`

**Interfaces:**
- Consumes: `apply_slotting(..., file_kind=...)` (Task 1), `ToolContext` (existing), `record_analysis` `_run_record` (Task 2).
- Produces: `ToolContext.file_kind: str | None = None`; `LabIntakeService.record(*, send_id, inp, operator_id, file_kind: str | None = None)`; `_run_operator` builds `ToolContext(..., file_kind=file_kind)`; `_run_record` calls `service.record(..., file_kind=ctx.file_kind)`. End-to-end: the Telegram message type at the seam (`"video"`/`"photo"`/`"document"`) reaches `apply_slotting` deterministically, no model arg involved.

- [ ] **Step 1: Write the failing `ToolContext` field test**

Add to `tests/libs/mcp/test_registry.py` (use the same construction args the file's existing tests use; `ToolContext` needs `telegram_id`, `role`, `bot`, `container`):

```python
def test_tool_context_file_kind_defaults_none_and_is_settable() -> None:
    from unittest.mock import AsyncMock

    from libs.mcp.registry import ToolContext
    from libs.models.enums import ManagerRole, Surface

    base = dict(
        telegram_id=1,
        role=ManagerRole.LABORATORY,
        bot=AsyncMock(),
        container=AsyncMock(),
        surface=Surface.LAB_OPERATOR,
    )
    assert ToolContext(**base).file_kind is None
    assert ToolContext(**base, file_kind="video").file_kind == "video"
```

- [ ] **Step 2: Run it to verify it fails**

Run: `pytest tests/libs/mcp/test_registry.py::test_tool_context_file_kind_defaults_none_and_is_settable -v`
Expected: FAIL — `ToolContext.__init__() got an unexpected keyword argument 'file_kind'`.

- [ ] **Step 3: Add the `file_kind` field to `ToolContext`**

In `libs/mcp/registry.py`, add the field at the end of the `ToolContext` dataclass (after `surface`), keeping it additive with a default so other surfaces (qa) are unaffected:

```python
    surface: Surface | None = None
    # The CODE-supplied file kind ("video"/"photo"/"document") set by the conduit
    # orchestrator at the seam — deterministic, never a model arg. The lab video
    # УЗИ gate (slotting.py) keys on it; other surfaces leave it None.
    file_kind: str | None = None
```

- [ ] **Step 4: Run the registry + boundary tests to verify pass**

Run: `pytest tests/libs/mcp/ -v`
Expected: PASS (incl. `test_no_project_import` — `str` is not a feature import, the libs boundary holds).

- [ ] **Step 5: Write the failing `record()` + `_run_record` threading tests**

Add to `tests/lab/test_mcp_tools.py` (mirrors the existing `test_record_analysis_threads_is_ultrasound`, but asserts `file_kind` flows from the ctx):

```python
@pytest.mark.asyncio
async def test_record_analysis_threads_file_kind_from_ctx() -> None:
    clear_registry()
    import lab.mcp_tools

    importlib.reload(lab.mcp_tools)
    tool = next(t for t in all_tools() if t.name == "record_analysis")

    captured: dict[str, object] = {}

    async def fake_record(
        *, send_id: int, inp: object, operator_id: int, file_kind: str | None
    ) -> dict[str, object]:
        captured["file_kind"] = file_kind
        return {"verdict": "accepted", "filled": 1, "total": 5}

    svc = AsyncMock()
    svc.record.side_effect = fake_record
    container = AsyncMock()
    container.get.return_value = svc
    ctx = ToolContext(
        telegram_id=5,
        role=ManagerRole.LABORATORY,
        bot=AsyncMock(),
        container=container,
        surface=Surface.LAB_OPERATOR,
        file_kind="video",
    )

    await tool.run(
        {
            "send_id": 1,
            "file_id": "v1",
            "name_match": True,
            "is_form": False,
            "in_panel": True,
            "is_ultrasound": True,
            "seen_description": "uzi",
            "slots": [{"panel_item": "us_breast", "analysis_name": "US"}],
        },
        ctx,
    )
    assert captured["file_kind"] == "video"
```

- [ ] **Step 6: Run it to verify it fails**

Run: `pytest tests/lab/test_mcp_tools.py::test_record_analysis_threads_file_kind_from_ctx -v`
Expected: FAIL — `record()` got an unexpected keyword argument `file_kind` (the tool does not yet pass it; the real `record` has no such param).

- [ ] **Step 7: Forward `ctx.file_kind` in `_run_record` and add the `file_kind` param to `record()`**

In `lab/mcp_tools.py::_run_record`, pass `file_kind`:

```python
    out = await service.record(
        send_id=int(args["send_id"]),
        inp=inp,
        operator_id=ctx.telegram_id,
        file_kind=ctx.file_kind,
    )
```

In `lab/services/lab_intake_service.py::record`, add the param and forward it into the gate:

```python
    async def record(
        self, *, send_id: int, inp: SlottingInput, operator_id: int,
        file_kind: str | None = None,
    ) -> dict[str, Any]:
```

and inside its `mutate` closure, pass `file_kind` to `apply_slotting`:

```python
            new_snap, verdict = apply_slotting(
                snapshot,
                inp,
                today=business_today(),
                operator_id=operator_id,
                now=now_tashkent(),
                file_kind=file_kind,
            )
```

- [ ] **Step 8: Stamp `file_kind` onto the operator's `ToolContext`**

In `lab/services/lab_intake_service.py::_run_operator`, add `file_kind=file_kind` to the `ToolContext(...)` it builds (the method already receives `file_kind`):

```python
        ctx = ToolContext(
            telegram_id=operator_id,
            role=ManagerRole.LABORATORY,
            bot=self._bot,
            container=self._container,
            surface=Surface.LAB_OPERATOR,
            file_kind=file_kind,
        )
```

- [ ] **Step 9: Write the failing `record()`-forwards-file_kind service test**

Add to `tests/lab/services/test_lab_intake_service.py` (follow the file's existing `record` test pattern for building the service + faking `apply_to_snapshot`; the repo's `apply_to_snapshot(send_id, mutate)` invokes `mutate(snapshot)` and returns the new snapshot). The assertion: a video record with an omitted `is_ultrasound` yields the NOT_AN_ULTRASOUND verdict — proving `file_kind="video"` reached `apply_slotting`:

```python
@pytest.mark.asyncio
async def test_record_video_omitted_is_ultrasound_rejected_via_file_kind(
    make_intake_service,  # the file's existing fixture/helper that builds the service
) -> None:
    service, repo = make_intake_service()  # adapt to the file's actual constructor helper

    async def apply(send_id: int, mutate):
        snap = build_initial_snapshot(LabProgram.DONOR, passport_name="X")
        new_snap, _events = mutate(snap)
        return new_snap

    repo.apply_to_snapshot.side_effect = apply
    out = await service.record(
        send_id=1,
        inp=SlottingInput(
            file_id="v1", name_match=True, is_form=False, in_panel=True,
            form_date=None, decisions=[], seen_description="uzi", is_ultrasound=None,
        ),
        operator_id=7,
        file_kind="video",
    )
    assert out["verdict"] == FileVerdict.NOT_AN_ULTRASOUND.value
```

Note for the implementer: open `tests/lab/services/test_lab_intake_service.py` first and reuse its existing service-build helper / imports (`build_initial_snapshot`, `LabProgram`, `SlottingInput`, `FileVerdict`); match the real fixture names rather than inventing `make_intake_service` if the file already constructs the service differently.

- [ ] **Step 10: Run the threading tests + full lab/libs suites**

Run: `pytest tests/lab/test_mcp_tools.py tests/lab/services/test_lab_intake_service.py tests/libs/mcp/ -v`
Expected: PASS.
Then full regression: `pytest tests/lab tests/libs tests/call_bot tests/potential`
Expected: PASS (no regression in qa/other ToolContext consumers).

- [ ] **Step 11: Commit**

```bash
git add libs/mcp/registry.py lab/mcp_tools.py lab/services/lab_intake_service.py \
        tests/libs/mcp/test_registry.py tests/lab/test_mcp_tools.py \
        tests/lab/services/test_lab_intake_service.py
git commit -m "feat(lab): LAB2d — thread CODE-supplied file_kind into the video УЗИ gate"
```

---

## Task 4: Brain — `read_file` reports the УЗИ region for a video; rebuild the bundle

**Files:**
- Modify: `docs/libs/vision/document-reader.md` (the `ultrasound video` line, ~line 25)
- Rebuild: run `scripts/setup_surface.sh document_reader` (regenerates `document-reader/CLAUDE.md`)

**Interfaces:**
- Consumes: nothing in code (prose brain).
- Produces: for an ultrasound video the reader returns the **region(s)** it shows (pelvis / abdomen / kidneys + bladder / thyroid / breast) or "ultrasound, region unclear" — the input the operator (denied `Read`, already mandated to slot the SPECIFIC type) needs to pick a `us_*` slot. The rebuilt `document-reader/CLAUDE.md` carries the same wording.

- [ ] **Step 1: Edit the brain's video line**

In `docs/libs/vision/document-reader.md`, replace the `ultrasound video` bullet (currently `→ answer only "is this an ultrasound?" (yes / no).`) with region reporting that matches the panel's specific ultrasound types and keeps the read-only "report, not verdict" discipline:

```markdown
- **ultrasound video** → first, is this an ultrasound at all? (yes / no). If yes, report
  the **region(s) it shows** — pelvis · abdomen · kidneys + bladder · thyroid · breast
  (one clip may show several). If the frames do not reveal the region, say
  "ultrasound, region unclear" — never guess a region. You report what the frames show;
  the operator decides the slot.
```

(Keep every other line of the brain unchanged — the `## Rules` "observations not verdicts" / "identify by content" discipline still applies.)

- [ ] **Step 2: Rebuild the bundle**

Run: `scripts/setup_surface.sh document_reader`
Expected: `Done. document_reader bundle at <repo>/document-reader`.

- [ ] **Step 3: Verify the rebuilt bundle carries the new wording**

Run: `grep -n "region" document-reader/CLAUDE.md`
Expected: the new region line is present (the source `.md` was copied to `document-reader/CLAUDE.md`).

- [ ] **Step 4: (Acceptance, opt-in) note + run if the owner's montage fixture exists**

The default suite mocks the reader; real region accuracy is validated opt-in. If `tests/lab/fixtures/video/ultrasound_montage.jpg` exists and `DOCUMENT_READER_PROJECT_PATH` is set, run the real-Opus bank (costs the $200/mo Agent-SDK pool — owner-gated):

Run: `pytest -m vision tests/lab/test_video_vision_bank.py -v`
Expected: the real Opus recognises the ultrasound (the bank prompt already asks "Is this an ultrasound, and which region?"). If the fixture is absent the test SKIPS — that is the expected default.

**Acceptance decision (record at acceptance, per design pre-mortem):** if region-from-raw-clip proves too unreliable on real clips, the fallback is "video УЗИ accepted as generic, manager assigns the slot" — decide here, NEVER silently mis-slot. The reject-if-unclear path needs no new code: the existing operator brain ("genuinely unsure → ask ONE short question; never deliver a wrong verdict") handles "region unclear" by re-asking, and is documented in the spec refresh (Task 5). Do NOT re-teach the operator brain (`lab-operator.md`) — it already mandates video→specific slot.

- [ ] **Step 5: Commit**

```bash
git add docs/libs/vision/document-reader.md document-reader/
git commit -m "feat(lab): LAB2d — teach read_file to report the УЗИ region for a video"
```

(If `document-reader/` is gitignored, commit only the source `.md`; the bundle is regenerated on deploy. Check `git status` and stage accordingly.)

---

## Task 5 (FINAL): Spec re-review + refresh the manager/system pair

**Files:**
- Modify: `docs/lab/intake.md` (MANAGER spec — clean prose + RU/UZ table)
- Modify: `docs/lab/system/intake.md` (SYSTEM spec — technical twin)
- Test: `pytest tests/libs/docs` (the English-only + RU/UZ drift-lock) + the full suite

**Interfaces:**
- Consumes: the shipped behaviour from Tasks 1-4.
- Produces: both specs match shipped code 100%, covering every video-slotting outcome.

### Spec re-review — "what slotting result did we miss?" (MANDATORY)

Walk every video-path outcome and confirm BOTH specs cover it:
1. **УЗИ video → specific region slot** — the current manager spec (§1/§3) says a video "files it into the ultrasound slot exactly like a photo" but does NOT say it routes to the **specific** sub-slot (pelvis/abdomen/…). **Gap → fix:** state that an accepted УЗИ video is filed into the specific ultrasound slot(s) for the region(s) it shows (one clip may fill several), never a generic ultrasound.
2. **Ultrasound but region unclear** — NOT covered by any current status line. **Gap → fix:** document that an ultrasound whose specific region the frames don't reveal is NOT slotted into a guessed slot; the operator asks for a clearer clip / which region (re-ask), never mis-files. (No new on-screen status string — it reuses the operator's clarifying-question / "resend a clearer one" behaviour. If acceptance (Task 4) chooses the generic-slot fallback instead, document THAT outcome here to match shipped code.)
3. **Not an ultrasound video** — already covered (`⚠️ Bu UZI videosi emas` / NOT_AN_ULTRASOUND). Confirm wording unchanged.
4. **`is_form` irrelevant for video** — system spec only: note CODE skips the `is_form` gate for `file_kind == "video"` (a clip is not a paper form); documents keep it.
5. **`is_ultrasound` required + deterministic gate** — system spec only: note `is_ultrasound` is now a REQUIRED `record_analysis` field (belt) and `apply_slotting` rejects a video unless `is_ultrasound is True` via the CODE-supplied `file_kind` (suspenders); the photo/PDF path is unchanged.
6. **Events** — confirm NO new event: the not-an-ultrasound / region-rejected outcome reuses `analysis_rejected`. Do NOT add to `logging-events.md`.

- [ ] **Step 1: Refresh `docs/lab/system/intake.md`**

Update §9b (and §2/§4 as needed) to describe: `is_ultrasound` REQUIRED in `_RECORD_SCHEMA`; the CODE-supplied `file_kind` threaded `intake → ToolContext → record() → apply_slotting`; the video gate `is_ultrasound is not True → NOT_AN_ULTRASOUND` (covers `False` and omitted `None`); the `is_form` gate skipped for video (kept for documents); region-routing to specific `us_*` slots; region-unclear → re-ask (no new verdict). English-only.

- [ ] **Step 2: Refresh `docs/lab/intake.md` (manager spec)**

Update §1/§3 (and §5 "one form may fill several slots") to state specific-region routing for an accepted УЗИ video and the region-unclear re-ask outcome. Keep it clean manager prose (no code/variable/DB terms); keep the STRICT-RULE banner; every on-screen Russian/Uzbek string stays ONLY in the `## All strings (RU / UZ)` table (no new string needed unless acceptance added one — if so, add its RU/UZ pair with the Uzbek taken VERBATIM from the rendering `templates/*.py`). Do NOT duplicate any existing-table string in prose.

- [ ] **Step 3: Run the spec drift-lock + full suite**

Run: `pytest tests/libs/docs -v`
Expected: PASS — no Cyrillic outside the RU/UZ tables, STRICT-RULE banner present, no body-table string duplicated in "All strings".
Run: `pytest tests/lab tests/libs tests/call_bot tests/potential`
Expected: PASS (full green before post-work).

- [ ] **Step 4: Commit**

```bash
git add docs/lab/intake.md docs/lab/system/intake.md
git commit -m "docs(lab): LAB2d — sync intake spec pair to video region-slotting behaviour"
```

---

## Self-review (run after writing — completed during planning)

- **Spec coverage vs the design's 3 fixes:** Fix #1 (brain region) → Task 4. Fix #2 (is_ultrasound required + file_kind gate) → Task 2 + Task 3 + Task 1. Fix #3 (is_form skip for video) → Task 1. File map fully covered (`document-reader.md`, `mcp_tools.py`, `slotting.py`, `lab_intake_service.py`, tests, spec pair). The one file beyond the design's literal file map — `libs/mcp/registry.py` — is the necessary deterministic carrier the design's fix #2 mandates ("so CODE knows it is a video"): `ToolContext` is the only path from the seam (which knows the real Telegram file kind) to the MCP tool; additive + default-None so no other surface is affected. Called out explicitly here.
- **Placeholder scan:** every code step shows the exact edit; the one adaptation note (Task 3 Step 9) tells the implementer to reuse the test file's real service-build helper rather than inventing one — grounded, not a placeholder.
- **Type consistency:** `file_kind: str | None` is the same name/type across `ToolContext`, `record()`, `_run_operator`, `_run_record`, and `apply_slotting`; `is_ultrasound: bool | None` matches `SlottingInput`; verdicts are the existing `FileVerdict` members.
- **No regression risk:** the photo/PDF path is exercised by retained tests (`test_photo_path_unaffected_when_is_ultrasound_none`, `test_not_a_form_rejected`); the existing `is_ultrasound=False` video test still passes via the `is False` clause.

## Execution handoff

Per the medtrack cycle (`CLAUDE.md` §"Development cycle"), this plan executes in a fresh `/clear`'d session via **superpowers:executing-plans** (Execute step, main context, subagents forbidden). At end of Execute: tick Execute in the hand-off + commit, set `NEXT: Post-work`, `/clear`.
