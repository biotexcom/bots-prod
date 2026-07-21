# obzvon-1 — Implementation Plan

> **For the executor:** follow `dev-execute` (TDD, one task = one commit, main context, no
> subagents). Steps use checkbox syntax for tracking. Design of record:
> `docs/development/plans/2026-07-07-obzvon-1-design.md` (READ FIRST). Hand-off:
> `docs/development/handoff/obzvon-1.md`.

**Goal:** Fix the обзвон not-reached card: state-aware result text (no more «Неизвестная
ошибка» for ordinary un-reached calls; auto-trash text only for `FAIL/1`), merge the 7
not-reached buttons to 4 (reuse `no_answer`), bold state headers, and a restart-safe confirm
step before EVERY итог is applied (pending итог lives on the Redis `ContactState` blob).

**Architecture:** Pure presentation + one handler split inside `apps/call_bot/`, plus a
2-line LEGACY comment in `libs/models/enums.py`. No migration, no LLM, no external API.
The confirm mechanism is design §2.4 Option B (LOCKED): `pending_disposition` is a new field
on the Redis `ContactState` blob; render re-derives the confirm card from the blob, so it
survives duplicate-webhook re-renders AND bot restarts. The ✅ button re-uses the EXISTING
`action="disposition"` apply path unchanged; itog buttons switch to `action="disp_ask"`.

**Tech Stack:** Python 3.13 (`copy.replace`), aiogram 3.29.1 (installed; Bot API 10.1 —
`InlineKeyboardButton.style` verified present), redis-py via existing `RedisCallState`,
fakeredis for tests, structlog, pytest-asyncio auto mode.

## Global Constraints

- **Deploy = partial cherry-pick (owner 2026-07-07, MANDATORY).** Diff stays inside
  `apps/call_bot/` + its tests + `docs/system/apps/call/` + the manager skill. The ONLY
  `libs/` touch is a comment in `libs/models/enums.py` (Task 3) — it is FLAGGED in the
  hand-off as a cherry-pick conflict candidate (that file carries 57 undeployed
  `main..master` lines). `git add` ONLY the files named in each task's commit step — NEVER
  `git add -A` / `git commit -a` (конвейер sessions share this working tree).
- **Do not rely on undeployed code:** every file this plan touches already exists on `main`
  in an older form; no task may import a symbol that exists only on `master` outside
  `apps/call_bot/`. (Checked: all consumed symbols — `RedisCallState`, `CardFlags`,
  `TraineeAction`, `fire_and_forget_render`, `_t` — exist in the touched files themselves.)
- **Bilingual UI:** every new trainee-facing string via `_t(ru, uz)` + a UZ-branch test
  (`templates.md` §11). Card renders are HTML (`libs/providers/infra.py` bot default
  `parse_mode=HTML`; `libs/telegram/edit_message.py:31` default `"HTML"`) → bold = `<b>…</b>`.
- **Callback budget:** `callback_data` ≤ 64 UTF-8 bytes. Verified live:
  `trainee:disp_ask:99999999:wrong_number` = 38 bytes (probe, 2026-07-07).
- **No migration in this phase.** Snooze/`other`/migration belong to Обзвон-2.
- **OUT of scope:** `assign_batch` / `STREAK_DISPOSITIONS` / `noanswer_streak` /
  `_CALL_AFTER_DISPOSITIONS` / `_NO_CALL_COMBOS` — NO change (drift-locked by Task 3 test).
- **Test command (testing.md §1):** targeted file per step; per-project subset
  `pytest tests/apps/call_bot/ tests/libs/` at Task 8. Test-PG container must be up
  (`docker compose -f deployment/dev/compose.test.yaml up -d` — usually already running).
- **Line length ≤ 88 cols** in every snippet below (ruff).

## Skill audit trail (dev-plan §2)

| Skill | Read/Skip | Why / proof |
|---|---|---|
| `python-idioms` | READ | frozenset for `_NOT_REACHED_STATES`; guard clauses in handlers; EAFP enum parse; no mutable defaults |
| `error-handling-patterns` | READ | handler matrix applied: `disp_ask`/`disp_back` catch ONLY `ContactNotFoundError` via `except*` (mirrors `_on_disposition`); Redis errors propagate to `TelegramErrorMiddleware` (bug/infra → middleware) |
| `structured-logging` | READ | new events `disposition_confirm_shown` / `disposition_confirm_cancelled` / `call_state_pending_disposition` at INFO; kwargs not f-strings; raw button capture stays central (`BehaviourLogMiddleware`, logging.md §10 — handlers emit business events only) |
| `python-testing-strategies` | READ | AsyncMock at service boundary; factory helpers reused; fakeredis per-test; capture_logs for event asserts. Project override: asyncio auto mode, no markers (testing.md §1) |
| `telegram-features` | READ | colored `style="primary"` (9.4+, installed aiogram 3.29.1 OK); 64-byte callback limit; `CallbackAnswerMiddleware(pre=True)` already answers — new handlers need no `callback.answer()`; edit-only updates |
| `redis-patterns` | READ | Hash blob mutate pattern; fakeredis fixtures; NOTE: skill's "stamina on every op" is overridden by project `error-handling.md` §4 — local Redis repos carry NO stamina (matches existing `RedisCallState`) |
| `python-layered-architecture` | SKIP | no new module/layer: all edits in existing files; the two new handlers live in the existing `handlers/disposition.py` |
| `python-design-patterns` | SKIP | no new abstraction/class hierarchy: one dataclass field, template staticmethods, one private keyboard builder |
| `async-python-patterns` | SKIP | reuses `fire_and_forget_render` unchanged (strong-ref set + done-callback already there); no new task machinery |
| `postgres-patterns` | SKIP | zero SQL/migration in this phase (design §1 "No migration") |
| `fastapi-patterns` | SKIP | `call_end.py` change is a frozenset literal only — no route/DI/schema change |
| `redis`/`docker`/`perf`/`test-quality` | SKIP | no deployment change; no hot path (1 extra Redis write per confirm tap); logic is thin state mirror + templates (test-quality's own "when NOT" excludes thin handlers/CRUD) |
| `mock-telegram-server` | SKIP | E2E task copies the exact live pattern from `tests/apps/call_bot/scenarios/test_pipeline_entry_e2e.py` (read in full); no new mock-server method needed — Mock parity N/A: no new Telegram API method, no new update type |
| `context7` | SKIP | no library API is used that is not already exercised in the very files being edited; installed-package probes below are the ground truth |

## External-API verification ledger (dev-plan §3)

No NEW external dependency. Facts proven against the INSTALLED packages / live code
(probe run 2026-07-07, this session):

- [x] aiogram version: `3.29.1`, Bot API `10.1` (`import aiogram; aiogram.__version__`).
- [x] `InlineKeyboardButton.style` exists: `"style" in InlineKeyboardButton.model_fields`
  → `True` (colored buttons supported; already used repo-wide, e.g. `render_card.py:153`).
- [x] `TraineeAction(...).pack()` round-trip: probe emitted
  `trainee:disp_ask:99999999:wrong_number` (38 bytes ≤ 64). Errors: oversize raises
  aiogram `ValueError` at pack time — not reachable here (38 < 64, longest enum value).
- [x] `copy.replace` (Python 3.13): already imported and used at
  `apps/call_bot/features/trainee/handlers/disposition.py:5`.
- [x] fakeredis: `fakeredis.aioredis.FakeRedis` — exact import already used at
  `tests/apps/call_bot/repositories/test_redis_call_state.py:4`.
- [x] structlog `capture_logs`: used at `test_disposition_handler.py:11`.
- [x] Retry semantics: none added — `edit_message` path keeps its own stamina retry inside
  `render_card` (§11.7, read); Redis repo carries no stamina per `error-handling.md` §4.
- [x] Nothing deferred to Execute — no unverifiable-at-Plan facts.

## Reuse & rewrite-for-extension register (dev-plan §3 — owner-visible)

| # | Existing code | Old use | Rewrite | New use |
|---|---|---|---|---|
| R1 | `RedisCallState.set_answered` (:166) + `set_disposition` (:177) — two copies of "read blob → mutate field(s) → save" | answered flag; итог mirror | extract private `_mutate_fields(tid, cid, fields)`; both methods rewritten to call it (behaviour + their log events unchanged) | `set_pending_disposition` becomes the 3rd consumer (Rule of Three satisfied — no 3rd copy) |
| R2 | `call_state_view.selected_disposition` (:25) — inline defensive `Disposition(raw)` parse | итог accessor | extract module-level `_parse_disposition(raw)` (keeps the `unknown_disposition` warning); `selected_disposition` rewritten to delegate | new `pending_confirm_disposition(state)` reuses the same guard (corrupt blob self-heals) |
| R3 | `DispositionTemplates._SELECTED_TEXT` / `selected_text` | «Выбранный статус:» text | none (pure reuse) | `confirm_question` derives the «label»? text from it; relabelling `btn_no_answer` updates State-2 text AND confirm text for free |
| R4 | `_on_disposition` handler + `apply_disposition` service | direct apply | none (pure reuse) | becomes the confirm-✅ path unchanged; sole production emitter of `action="disposition"` verified = `render_card.py:224` (grep 2026-07-07) |
| R5 | `fire_and_forget_render` + patched-`replace` render pattern (`disposition.py:82`) | post-итог instant render | none (pure reuse) | `disp_ask`/`disp_back` instant confirm/cancel renders |

## Norms & Safeguards

- **Blob-clear discipline is THE correctness-critical invariant** (design §4.5):
  `set_calling` / `set_result` / `set_error` → `pending_disposition: None` (explicit key in
  their dicts); `set_disposition` clears it too (confirm consumed). Task 5 pins every row
  with a test.
- **Sole-emitter invariant:** after Task 6 the ONLY production emitter of
  `action="disposition"` is the confirm-✅ button. Task 6 keeps a source-grep drift test.
- **Never delete** `Disposition.BUSY/PHONE_OFF/UNAVAILABLE` — LEGACY, backward-read
  (old rows, stale keyboards). Task 3 adds the comment + a keep-alive test.
- **Logging:** every new event name is snake_case, carries `telegram_id` + `contact_id` (+
  `disposition`); INFO level (prod-visible). No PII beyond the standing exception.
- **Error surfacing:** new handlers catch ONLY `ContactNotFoundError` (return, no reply —
  same as `_on_disposition`); any Redis/render error propagates →
  `TelegramErrorMiddleware` → error topic. `fire_and_forget_render` already logs
  `background_render_failed`. No new silent path.
- **Naming:** `pending_disposition` (blob/JSON key + dataclass field),
  `confirm_disposition` (render flag), actions `disp_ask` / `disp_back`.

## Clarify log (all resolved — nothing open)

1. **`_RESULT_BY_COMBO` shape.** Design §4.1 said "remap `(NOANSWER,16)`/`(BUSY,17)` →
   not_reached"; since the new state-aware fallback returns the SAME text for those states,
   the entries are redundant → the dict keeps only the 4 genuinely special combos
   (`ANSWER/16`, `FAIL/1`, `NOMONEY/16`, `BUSYOUT/16`). Observable behaviour identical to
   the design table for every (state, cause). Bonus: `cause=None` (e.g. NOANSWER without
   cause) now falls to the state branch → «Не дозвонилась» instead of «Неизвестная ошибка»
   (matches seed §A intent), and `call_result_text` gains the honest `cause: int | None`
   signature (removes the `type: ignore[arg-type]` at `render_card.py:71`).
2. **Unused templates.** `call_result_busy` / `call_result_no_answer` / `call_result_dropped`
   lose their last production caller. Design deferred the caller-grep to Execute; the grep is
   DONE at Plan (2026-07-07): callers = combo map + their own direct tests ONLY → Task 1
   deletes the 3 methods and their direct tests (dead code; State-2 text for old blobs goes
   through `call_result_text`, which stays correct).
3. **`CallResult.UNKNOWN` header.** An unknown state string with a result still shows the
   disposition buttons today; after Task 4 its header is the not-reached bold header
   (`is_answer=False`). Accepted — state-aware philosophy, buttons unchanged.
4. **`disp_ask` on an empty/reset blob** (stale keyboard after `/start` reset): pending is
   written into a minimal blob; card renders INITIAL/CALLING state (pending invisible);
   next `set_calling`/`set_result` clears it. Harmless, self-heals — accepted (same class
   as the design §5 stale-keyboard verdicts). No guard added (KISS).
5. **Duplicate/late `CALL_END` during confirm** drops the confirm back to the buttons card
   (`set_result` clears pending) — ACCEPTED per design §5; do NOT carry pending forward.
6. **Pipeline итог confirm:** ✅ runs the existing atomic `_apply_pipeline_disposition`;
   confirm only gates the trigger; `PipelineEntryWriteError` popup path untouched.
7. **`SipCause` enum** lacks 31/65 — NOT extended: `_KNOWN_COMBOS` uses raw ints and
   `SipCause` has no consumer on this path (grep). Adding members is out of scope.
8. **E2E stale-keyboard path** (`test_pipeline_entry_e2e.py` clicks `action="disposition"`
   directly) — stays AS IS on purpose: it now doubles as the stale-cached-keyboard
   regression test (applies without confirm, by design).

## Task graph

| Task | What | Depends on |
|---|---|---|
| 1 | State-aware result text (`contact_card.py`) + test flips | — |
| 2 `[P]` | `_KNOWN_COMBOS` widen (`call_end.py`) + tests | — (independent of 1) |
| 3 | 7→4 merge + relabel + LEGACY comment + tests | — |
| 4 | Bold headers (templates + buttons branch) + tests | 1 (uses same file) |
| 5 | Blob field + `set_pending_disposition` + clear discipline + view parse (R1, R2) | — |
| 6 | Confirm render: `CardFlags.confirm_disposition` + confirm kb + `disp_ask` emission + confirm templates | 3, 4, 5 |
| 7 | Handlers `disp_ask` / `disp_back` + logging + tests | 5, 6 |
| 8 | E2E confirm flow + full per-project suite gate | 7 |
| 9 | Knowledge-sync docs + manager skill | 8 |

`[P]`: Task 2 is the only truly independent task (different file, different tests).

---

### Task 1: State-aware result text

**Files:**
- Modify: `apps/call_bot/features/trainee/templates/contact_card.py` (add
  `call_result_not_reached`; rewrite `call_result_text`; slim `_RESULT_BY_COMBO`; DELETE
  `call_result_busy`, `call_result_no_answer`, `call_result_dropped`)
- Test: `tests/apps/call_bot/features/trainee/test_templates.py`

**Interfaces:**
- Produces: `ContactCardTemplates.call_result_not_reached() -> str`;
  `call_result_text(*, unitalk_state: str, seconds_talk: int, cause: int | None) -> str`
  (cause widened to `| None` — Task 4 removes the caller's `type: ignore`).

- [ ] **Step 1: Write the failing tests** — in `test_templates.py`: REPLACE
  `test_call_result_text_fail_41_shows_dropped` (line ~176), `test_noanswer_16` (~280),
  `test_noanswer_16_expanded_text` (~289), `test_busy_17` (~294), `test_fail_41` (~303),
  and DELETE `test_call_result_busy` (~164), `test_call_result_no_answer` (~168),
  `test_call_result_dropped` (~172), `test_call_result_busy_uses_muted_icon` (~365).
  Add this class:

```python
class TestStateAwareResultText:
    """obzvon-1 §4.1: unlisted not-reached combos → «Не дозвонилась», not unknown."""

    @pytest.mark.parametrize(
        ("state", "cause"),
        [
            ("NOANSWER", 16),
            ("NOANSWER", None),
            ("BUSY", 17),
            ("FAIL", 41),
            ("FAIL", 99),
            ("FAIL", None),
        ],
    )
    def test_not_reached_states_show_not_reached(
        self, state: str, cause: int | None
    ) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state=state, seconds_talk=0, cause=cause
        )
        assert "📞" in text
        assert "Не дозвонилась" in text

    def test_fail_1_still_dead_number(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="FAIL", seconds_talk=0, cause=1
        )
        assert "❌" in text
        assert "не существует" in text

    def test_answer_off_cause_still_reached(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="ANSWER", seconds_talk=7, cause=31
        )
        assert "✅" in text
        assert "7" in text

    def test_unknown_state_still_unknown(self) -> None:
        text = ContactCardTemplates.call_result_text(
            unitalk_state="XYZZY", seconds_talk=0, cause=999
        )
        assert "Неизвестная" in text

    def test_not_reached_uz_branch(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.call_result_not_reached()
        finally:
            _lang_var.reset(token)
        assert text == "📞 Bog'lana olmadi"
```

  (`_lang_var` is already imported in this test file; `pytest` too.)

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/features/trainee/test_templates.py -x -q`
  Expected: FAIL — `AttributeError: ... has no attribute 'call_result_not_reached'` and/or
  assertion `"Не дозвонилась" in "⚠️ Неизвестная ошибка..."`. (Probe 2026-07-07 proved
  FAIL/99 and NOANSWER/None currently return the unknown text.)

- [ ] **Step 3: Implement** — in `contact_card.py`:

```python
    @staticmethod
    def call_result_not_reached() -> str:
        return _t(
            ru="📞 Не дозвонилась",
            uz="📞 Bog'lana olmadi",
        )
```

  Delete `call_result_busy`, `call_result_no_answer`, `call_result_dropped` (grep-proven
  test-only callers, Clarify #2). Rewrite the mapper (bottom of file):

```python
# Special combos only; every other NOANSWER/BUSY/FAIL falls to the state-aware
# fallback in call_result_text (obzvon-1 §4.1). FAIL/1 is the ONLY auto-trash text.
_RESULT_BY_COMBO: dict[tuple[str, int | None], _ResultFn] = {
    ("ANSWER", 16): lambda sec: ContactCardTemplates.call_result_reached(
        seconds_talk=sec,
    ),
    ("FAIL", 1): lambda _: ContactCardTemplates.call_result_dead_number(),
    ("NOMONEY", 16): lambda _: ContactCardTemplates.call_result_nomoney(),
    ("BUSYOUT", 16): lambda _: ContactCardTemplates.call_result_busyout(),
}

_NOT_REACHED_STATES: frozenset[str] = frozenset({"NOANSWER", "BUSY", "FAIL"})
```

  and `call_result_text`:

```python
    @staticmethod
    def call_result_text(
        *,
        unitalk_state: str,
        seconds_talk: int,
        cause: int | None,
    ) -> str:
        """Map (state, cause) to result text; state-aware fallback for the rest."""
        fn = _RESULT_BY_COMBO.get((unitalk_state, cause))
        if fn:
            return fn(seconds_talk)
        # FAIL/1 was caught by the dict above — the rest of FAIL is not-reached.
        if unitalk_state in _NOT_REACHED_STATES:
            return ContactCardTemplates.call_result_not_reached()
        if unitalk_state == "ANSWER":
            return ContactCardTemplates.call_result_reached(
                seconds_talk=seconds_talk,
            )
        return ContactCardTemplates.call_result_unknown()
```

- [ ] **Step 4: Run to verify PASS** —
  `pytest tests/apps/call_bot/features/trainee/test_templates.py tests/apps/call_bot/templates/test_manager_templates.py -q`
  Expected: PASS (manager-template tests assert `len > 0` only — survive).

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/features/trainee/templates/contact_card.py \
  tests/apps/call_bot/features/trainee/test_templates.py
git commit -m "feat(obzvon-1): state-aware call result text — unlisted combos read as not-reached (T1)"
```

**DoD:** `call_result_text(unitalk_state="FAIL", seconds_talk=0, cause=99)` returns
`"📞 Не дозвонилась"`; `("FAIL", 1)` returns the dead-number text; `("XYZZY", 999)` returns
the unknown text. **Risk/rollback:** presentation-only; `git revert` the commit.

---

### Task 2 `[P]`: Widen `_KNOWN_COMBOS`

**Files:**
- Modify: `apps/call_bot/api/routes/call_end.py:19-29`
- Test: `tests/apps/call_bot/api/test_unitalk.py` (class `TestKnownCombos`)

**Interfaces:** none (frozenset literal; `_check_alerts` logic untouched).

- [ ] **Step 1: Write the failing test** — add to `TestKnownCombos` in `test_unitalk.py`
  (copy the style of `test_known_combo_no_error_log`, same helpers):

```python
    @pytest.mark.parametrize("cause", [18, 27, 28, 31, 65])
    def test_seen_fail_causes_are_known(self, cause: int) -> None:
        """obzvon-1 §4.2: FAIL causes seen in the 741-recording corpus are known."""
        cs = AsyncMock(spec=RedisCallState)
        payload = {
            **VALID_PAYLOAD,
            "call": {**VALID_PAYLOAD["call"], "state": "FAIL", "cause": cause},
        }
        app, _ = _make_app(call_state=cs)
        with TestClient(app, raise_server_exceptions=False) as client:
            with patch("apps.call_bot.api.routes.call_end.logger") as mock_logger:
                client.post(
                    "/webhook/unitalk",
                    json=payload,
                    headers={"X-Webhook-Secret": SECRET},
                )
            error_calls = [
                c
                for c in mock_logger.error.call_args_list
                if c.args[0] == "unknown_call_combo"
            ]
            assert len(error_calls) == 0
```

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/api/test_unitalk.py::TestKnownCombos -q`
  Expected: 5 new params FAIL (`unknown_call_combo` fired), existing tests PASS.

- [ ] **Step 3: Implement** — extend the frozenset in `call_end.py`:

```python
_KNOWN_COMBOS: frozenset[tuple[str, int]] = frozenset(
    {
        ("ANSWER", 16),
        ("NOANSWER", 16),
        ("BUSY", 17),
        ("FAIL", 41),
        ("FAIL", 1),
        ("NOMONEY", 16),
        ("BUSYOUT", 16),
        # obzvon-1 §4.2: FAIL causes seen in the 741-recording corpus —
        # ordinary not-reached, not novel. A truly new combo still logs (belt).
        ("FAIL", 18),
        ("FAIL", 27),
        ("FAIL", 28),
        ("FAIL", 31),
        ("FAIL", 65),
    }
)
```

- [ ] **Step 4: Run to verify PASS** —
  `pytest tests/apps/call_bot/api/test_unitalk.py -q` — all PASS (novel-combo test
  `XYZZY/999` still logs — belt intact).

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/api/routes/call_end.py tests/apps/call_bot/api/test_unitalk.py
git commit -m "feat(obzvon-1): widen _KNOWN_COMBOS with seen FAIL causes 18/27/28/31/65 (T2)"
```

**DoD:** POST CALL_END with `FAIL/65` → no `unknown_call_combo`; with `XYZZY/999` → exactly
one. **Risk/rollback:** observability-only; revert.

---

### Task 3: 7→4 merge + relabel + LEGACY comment

**Files:**
- Modify: `apps/call_bot/features/trainee/render_card.py:202-210` (`_NOT_REACHED_BUTTONS`)
- Modify: `apps/call_bot/features/trainee/templates/disposition.py:41-43` (`btn_no_answer`)
- Modify: `libs/models/enums.py:127-130` (comment ONLY — ⚠️ cherry-pick-flagged libs touch)
- Test: `tests/apps/call_bot/features/trainee/test_render_disposition.py`,
  `tests/apps/call_bot/features/trainee/templates/test_disposition_templates.py`

**Interfaces:**
- Produces: `_NOT_REACHED_BUTTONS` = 4 entries ordered
  `[NO_ANSWER, BLOCKED, NOT_EXISTS, WRONG_NUMBER]`; `btn_no_answer()` =
  `"📵 Не дозвонилась"` / `"📵 Bog'lana olmadi"`. Enum members unchanged.

- [ ] **Step 1: Write the failing tests** — in `test_render_disposition.py` REPLACE
  `test_build_disposition_keyboard_not_reached` (line ~102):

```python
    def test_build_disposition_keyboard_not_reached(self) -> None:
        """obzvon-1 §4.3: not-reached type -> exactly 4 buttons, merged order."""
        kb = build_disposition_keyboard(42, "not_reached")
        assert len(kb.inline_keyboard) == 4
        values = [
            row[0].callback_data.split(":")[-1] for row in kb.inline_keyboard
        ]
        assert values == ["no_answer", "blocked", "not_exists", "wrong_number"]

    def test_legacy_dispositions_survive_in_enum(self) -> None:
        """LEGACY busy/phone_off/unavailable stay readable (old rows, stale kb)."""
        for legacy in (
            Disposition.BUSY,
            Disposition.PHONE_OFF,
            Disposition.UNAVAILABLE,
        ):
            assert legacy in NOT_REACHED_DISPOSITIONS
            assert legacy in STREAK_DISPOSITIONS
```

  (add `NOT_REACHED_DISPOSITIONS, STREAK_DISPOSITIONS` to the existing
  `apps.call_bot.models.enums` import in that file). In
  `templates/test_disposition_templates.py` add:

```python
    def test_btn_no_answer_merged_label_ru(self) -> None:
        token = _lang_var.set("ru")
        try:
            assert DispositionTemplates.btn_no_answer() == "📵 Не дозвонилась"
        finally:
            _lang_var.reset(token)

    def test_btn_no_answer_merged_label_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            assert DispositionTemplates.btn_no_answer() == "📵 Bog'lana olmadi"
        finally:
            _lang_var.reset(token)
```

  (`from libs.core.i18n import _lang_var` is already imported there.)

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/features/trainee/test_render_disposition.py tests/apps/call_bot/features/trainee/templates/test_disposition_templates.py -q`
  Expected: FAIL — 7 rows ≠ 4 (probe 2026-07-07: 7 rows) and old label
  `"🔔 Гудки, не берёт"`.

- [ ] **Step 3: Implement.** `render_card.py`:

```python
# obzvon-1 §4.3: 7→4 merge — busy/phone_off/unavailable are LEGACY (enum keeps
# them for old rows + stale keyboards; see libs/models/enums.py).
_NOT_REACHED_BUTTONS: list[tuple[Disposition, Callable[[], str]]] = [
    (Disposition.NO_ANSWER, DispositionTemplates.btn_no_answer),
    (Disposition.BLOCKED, DispositionTemplates.btn_blocked),
    (Disposition.NOT_EXISTS, DispositionTemplates.btn_not_exists),
    (Disposition.WRONG_NUMBER, DispositionTemplates.btn_wrong_number),
]
```

  `disposition.py` — relabel (comment: also the «Выбранный статус:» text via
  `_SELECTED_TEXT`):

```python
    @staticmethod
    def btn_no_answer() -> str:
        return _t(ru="📵 Не дозвонилась", uz="📵 Bog'lana olmadi")
```

  `libs/models/enums.py` — insert ABOVE the three members inside `Disposition`:

```python
    # LEGACY (since 2026-07, obzvon-1): busy/phone_off/unavailable are no longer
    # written from the UI after the «Не дозвонилась» merge. DO NOT DELETE — old
    # DB rows/analytics carry them; assign_batch/STREAK still classify them.
```

  Keep `btn_busy`/`btn_phone_off`/`btn_unavailable` template methods and the full
  `_SELECTED_TEXT` map — old rows still render «Выбранный статус:» through them.

- [ ] **Step 4: Run to verify PASS** —
  `pytest tests/apps/call_bot/features/trainee/ tests/libs/ -q` — expect PASS (drift-locks
  `test_disposition_templates.py::test_selected_text_covers_all` iterates the FULL enum —
  must stay green).

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/features/trainee/render_card.py \
  apps/call_bot/features/trainee/templates/disposition.py \
  libs/models/enums.py \
  tests/apps/call_bot/features/trainee/test_render_disposition.py \
  tests/apps/call_bot/features/trainee/templates/test_disposition_templates.py
git commit -m "feat(obzvon-1): merge not-reached buttons 7→4, relabel no_answer, LEGACY-mark retired enum members (T3)"
```

**DoD:** not-reached keyboard = 4 rows in the pinned order; `btn_no_answer()` = new label
both langs; `Disposition.BUSY/PHONE_OFF/UNAVAILABLE` still exist and classify.
**Risk/rollback:** ⚠️ the `libs/models/enums.py` hunk is the phase's ONLY libs touch —
comment-only, but listed in the hand-off deploy manifest as a cherry-pick candidate; revert
restores 7 buttons.

---

### Task 4: Bold state headers

**Files:**
- Modify: `apps/call_bot/features/trainee/templates/contact_card.py` (add
  `header_not_reached`, `header_answered`)
- Modify: `apps/call_bot/features/trainee/render_card.py:87-96` (buttons branch)
- Test: `tests/apps/call_bot/features/trainee/test_templates.py`,
  `tests/apps/call_bot/features/trainee/test_render.py`

**Interfaces:**
- Produces: `ContactCardTemplates.header_not_reached() -> str`,
  `header_answered(seconds_talk: int) -> str` (both wrapped in `<b>…</b>`); buttons-shown
  branch sets `result_text` to the header (design §2.3: header REPLACES the plain line in
  State-1; State-2 keeps `section_call_result` + combo text).

- [ ] **Step 1: Write the failing tests.** `test_templates.py`:

```python
class TestBoldStateHeaders:
    """obzvon-1 §4.4: bold header above the buttons (HTML card)."""

    def test_header_not_reached_ru(self) -> None:
        text = ContactCardTemplates.header_not_reached()
        assert text == "<b>📞 Не дозвонилась — выберите причину</b>"

    def test_header_not_reached_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.header_not_reached()
        finally:
            _lang_var.reset(token)
        assert text == "<b>📞 Bog'lana olmadi — sababni tanlang</b>"

    def test_header_answered_ru(self) -> None:
        assert (
            ContactCardTemplates.header_answered(143)
            == "<b>✅ Дозвонилась (143 сек)</b>"
        )

    def test_header_answered_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = ContactCardTemplates.header_answered(143)
        finally:
            _lang_var.reset(token)
        assert text == "<b>✅ Javob berdi (143 sek)</b>"
```

  `test_render.py` — add to `TestFormatCardText` (imports at top of file already include
  `ContactCardTemplates` inside two tests; follow that local-import style):

```python
    def test_buttons_state_shows_bold_not_reached_header(self) -> None:
        from apps.call_bot.features.trainee.templates import ContactCardTemplates

        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOANSWER, cause=16),
        )
        assert flags.result_text == ContactCardTemplates.header_not_reached()

    def test_buttons_state_shows_bold_answered_header(self) -> None:
        from apps.call_bot.features.trainee.templates import ContactCardTemplates

        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.ANSWER, seconds_talk=30, cause=16),
        )
        assert flags.result_text == ContactCardTemplates.header_answered(30)

    def test_state2_keeps_plain_combo_text(self) -> None:
        from apps.call_bot.features.trainee.templates import ContactCardTemplates

        _, flags = format_card_text(
            _make_contact(),
            ContactState(result=CallResult.NOANSWER, cause=16),
            disposition=Disposition.NO_ANSWER,
        )
        assert flags.result_text is not None
        assert flags.result_text.startswith(
            ContactCardTemplates.section_call_result()
        )
        assert "Не дозвонилась" in flags.result_text
```

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/features/trainee/test_templates.py tests/apps/call_bot/features/trainee/test_render.py -q`
  Expected: FAIL — `AttributeError: header_not_reached`.

- [ ] **Step 3: Implement.** Templates (next to `section_call_result`):

```python
    @staticmethod
    def header_not_reached() -> str:
        return _t(
            ru="<b>📞 Не дозвонилась — выберите причину</b>",
            uz="<b>📞 Bog'lana olmadi — sababni tanlang</b>",
        )

    @staticmethod
    def header_answered(seconds_talk: int) -> str:
        return _t(
            ru=f"<b>✅ Дозвонилась ({seconds_talk} сек)</b>",
            uz=f"<b>✅ Javob berdi ({seconds_talk} sek)</b>",
        )
```

  `render_card.py` buttons branch — replace the body of
  `if call_state.result not in SYSTEM_ERRORS:` (State-1) so `result_text` is the header
  (the plain combo `result_text` computed at the top of the function stays for State-2 and
  the system-error branch); also update the `cause=` call site: the widened
  `cause: int | None` signature makes the `# type: ignore[arg-type]` at line ~71 obsolete —
  REMOVE it:

```python
        # Non-system result, no disposition yet -> bold header + buttons
        if call_state.result not in SYSTEM_ERRORS:
            is_answer = call_state.result == CallResult.ANSWER
            return card_text, CardFlags(
                has_result=True,
                result_text=(
                    ContactCardTemplates.header_answered(call_state.seconds_talk)
                    if is_answer
                    else ContactCardTemplates.header_not_reached()
                ),
                show_disposition=True,
                disposition_type="answer" if is_answer else "not_reached",
                show_back=False,
            )
```

- [ ] **Step 4: Run to verify PASS** —
  `pytest tests/apps/call_bot/features/trainee/ -q` (note: `test_render.py::
  test_no_headers_when_disposition_not_selected` asserts the buttons-state text does not
  start with `section_call_result()` — the bold header keeps it green).

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/features/trainee/templates/contact_card.py \
  apps/call_bot/features/trainee/render_card.py \
  tests/apps/call_bot/features/trainee/test_templates.py \
  tests/apps/call_bot/features/trainee/test_render.py
git commit -m "feat(obzvon-1): bold state header replaces plain result line in buttons state (T4)"
```

**DoD:** State-1 `result_text` == the bold header (both variants); State-2 unchanged
(`section_call_result` + state-aware combo text). **Risk/rollback:** presentation-only;
revert.

---

### Task 5: `pending_disposition` blob field + discipline (R1 + R2)

**Files:**
- Modify: `apps/call_bot/models/call_state.py` (field)
- Modify: `apps/call_bot/repositories/redis_call_state.py` (R1 `_mutate_fields`;
  `set_pending_disposition`; clear rows in `set_calling`/`set_result`/`set_error`/
  `set_disposition`; reads in `get_state`/`get_batch_states`)
- Modify: `apps/call_bot/features/trainee/call_state_view.py` (R2 `_parse_disposition` +
  `pending_confirm_disposition`)
- Test: `tests/apps/call_bot/repositories/test_redis_call_state.py`,
  `tests/apps/call_bot/features/trainee/test_call_state_view.py`

**Interfaces:**
- Produces: `ContactState.pending_disposition: str | None = None`;
  `RedisCallState.set_pending_disposition(telegram_id: int, contact_id: int,
  disposition: str | None) -> None`;
  `call_state_view.pending_confirm_disposition(state: ContactState) -> Disposition | None`.
- Consumed by Tasks 6–7.

- [ ] **Step 1: Write the failing tests.** `test_redis_call_state.py`:

```python
class TestPendingDisposition:
    """obzvon-1 §4.5 blob-clear discipline — the correctness-critical table."""

    async def test_set_and_read(self, store: RedisCallState) -> None:
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0, cause=16)
        await store.set_pending_disposition(TID, CID, "no_answer")
        state = await store.get_state(TID, CID)
        assert state.pending_disposition == "no_answer"
        assert state.result is CallResult.NOANSWER  # blob fields preserved

    async def test_clear_with_none(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_pending_disposition(TID, CID, None)
        state = await store.get_state(TID, CID)
        assert state.pending_disposition is None

    async def test_set_calling_clears_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_calling(TID, CID, phone="+998901112233", started_at=1.0)
        assert (await store.get_state(TID, CID)).pending_disposition is None

    async def test_set_result_clears_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_result(TID, CID, result="NOANSWER", seconds_talk=0, cause=16)
        assert (await store.get_state(TID, CID)).pending_disposition is None

    async def test_set_error_clears_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_error(TID, CID, CallError.API_DOWN)
        assert (await store.get_state(TID, CID)).pending_disposition is None

    async def test_set_disposition_clears_pending(
        self, store: RedisCallState
    ) -> None:
        await store.set_pending_disposition(TID, CID, "no_answer")
        await store.set_disposition(TID, CID, "no_answer")
        state = await store.get_state(TID, CID)
        assert state.pending_disposition is None
        assert state.disposition == "no_answer"

    async def test_pending_survives_restart(self, redis: FakeRedis) -> None:
        """Restart-safety: a FRESH RedisCallState over the same Redis re-reads it."""
        store_before = RedisCallState(redis)
        await store_before.set_result(
            TID, CID, result="NOANSWER", seconds_talk=0, cause=16
        )
        await store_before.set_pending_disposition(TID, CID, "not_exists")
        store_after = RedisCallState(redis)  # "restarted" process
        state = await store_after.get_state(TID, CID)
        assert state.pending_disposition == "not_exists"

    async def test_batch_states_read_pending(self, store: RedisCallState) -> None:
        await store.set_pending_disposition(TID, 10, "blocked")
        states = await store.get_batch_states(TID, [10, 11])
        assert states[10].pending_disposition == "blocked"
        assert states[11].pending_disposition is None

    async def test_mutate_preserves_answered_and_disposition(
        self, store: RedisCallState
    ) -> None:
        """R1 regression: the extracted _mutate_fields keeps sibling fields."""
        await store.set_calling(TID, CID, phone="+7900", started_at=1.0, lang="uz")
        await store.set_answered(TID, CID)
        await store.set_pending_disposition(TID, CID, "no_answer")
        state = await store.get_state(TID, CID)
        assert state.answered is True
        assert state.lang == "uz"
        assert state.pending_disposition == "no_answer"
```

  `test_call_state_view.py` — add:

```python
class TestPendingConfirmDisposition:
    def test_valid_value(self) -> None:
        state = ContactState(pending_disposition="not_exists")
        assert pending_confirm_disposition(state) is Disposition.NOT_EXISTS

    def test_none(self) -> None:
        assert pending_confirm_disposition(ContactState()) is None

    def test_corrupt_value_self_heals(self) -> None:
        state = ContactState(pending_disposition="garbage_value")
        assert pending_confirm_disposition(state) is None
```

  (import `pending_confirm_disposition` next to the existing `call_state_view` imports.)

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/repositories/test_redis_call_state.py tests/apps/call_bot/features/trainee/test_call_state_view.py -q`
  Expected: FAIL — `AttributeError: set_pending_disposition` / `TypeError: unexpected
  keyword 'pending_disposition'` (probe 2026-07-07: `ContactState` has no such field) /
  `ImportError: pending_confirm_disposition`.

- [ ] **Step 3: Implement.** `call_state.py` — append field + docstring line:

```python
    disposition: str | None = None  # итог mirror (None = not chosen yet → "не готово")
    # obzvon-1 §G: итог awaiting confirm (None = no confirm card up). Cleared by
    # set_calling/set_result/set_error/set_disposition — see redis_call_state.py.
    pending_disposition: str | None = None
```

  `redis_call_state.py` — R1: add the private helper AFTER `_save_raw`; rewrite
  `set_answered` and `set_disposition` to use it (their log calls stay VERBATIM); add the
  new setter:

```python
    async def _mutate_fields(
        self,
        telegram_id: int,
        contact_id: int,
        fields: dict[str, Any],
    ) -> None:
        """Read blob → update the given fields → save. Mutate-pattern core

        shared by set_answered / set_disposition / set_pending_disposition;
        preserves every sibling field, no calling-flag change.
        """
        existing = await self._get_raw(telegram_id, contact_id)
        existing.update(fields)
        await self._save_raw(telegram_id, contact_id, existing)
```

```python
    async def set_answered(self, telegram_id: int, contact_id: int) -> None:
        """Mark that the contact answered the call (CALL_ANSWER received)."""
        await self._mutate_fields(telegram_id, contact_id, {"answered": True})
        logger.info(
            "call_state_answered",
            telegram_id=telegram_id,
            contact_id=contact_id,
        )
```

```python
    async def set_disposition(
        self, telegram_id: int, contact_id: int, disposition: str
    ) -> None:
        """Mirror the chosen итог into the call-state blob.

        Mutate-pattern (via _mutate_fields): preserves result/before_call_error/
        phone/etc. The batch list reads готово/colour from this field only — no
        DB read in render. No calling-flag change. Also consumes the pending
        confirm (obzvon-1 §4.5).
        """
        await self._mutate_fields(
            telegram_id,
            contact_id,
            {"disposition": disposition, "pending_disposition": None},
        )
        logger.info(
            "call_state_disposition",
            telegram_id=telegram_id,
            contact_id=contact_id,
            disposition=disposition,
        )

    async def set_pending_disposition(
        self,
        telegram_id: int,
        contact_id: int,
        disposition: str | None,
    ) -> None:
        """Stage (or clear, with None) the итог awaiting confirm (obzvon-1 §G)."""
        await self._mutate_fields(
            telegram_id,
            contact_id,
            {"pending_disposition": disposition},
        )
        logger.info(
            "call_state_pending_disposition",
            telegram_id=telegram_id,
            contact_id=contact_id,
            pending_disposition=disposition,
        )
```

  Clear discipline — add `"pending_disposition": None,` to the literal dicts in
  `set_calling` (after `"disposition": None,`), `set_result` and `set_error` (after their
  `"disposition": existing.get("disposition"),` lines). Reads — add
  `pending_disposition=data.get("pending_disposition"),` to the `ContactState(...)`
  constructions in `get_state` AND `get_batch_states`.

  `call_state_view.py` — R2:

```python
def _parse_disposition(raw: str | None) -> Disposition | None:
    """Defensive Disposition parse — corrupt/unknown blob value → None, never raises."""
    if not raw:
        return None
    try:
        return Disposition(raw)
    except ValueError:
        logger.warning("unknown_disposition", raw_disposition=raw)
        return None
```

  `selected_disposition` body becomes `return _parse_disposition(state.disposition)`
  (docstring kept). Add:

```python
def pending_confirm_disposition(state: ContactState) -> Disposition | None:
    """The итог awaiting confirm (obzvon-1 §G), from the Redis blob ONLY.

    Same defensive parse as ``selected_disposition`` — a corrupt
    ``pending_disposition`` self-heals to the buttons card, never crashes.
    """
    return _parse_disposition(state.pending_disposition)
```

- [ ] **Step 4: Run to verify PASS** —
  `pytest tests/apps/call_bot/repositories/test_redis_call_state.py tests/apps/call_bot/features/trainee/test_call_state_view.py tests/apps/call_bot/features/trainee/test_disposition_handler.py -q`
  Expected: PASS incl. every pre-existing `TestDisposition`/`TestSetAnswered` test (R1
  behaviour-preserving proof).

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/models/call_state.py \
  apps/call_bot/repositories/redis_call_state.py \
  apps/call_bot/features/trainee/call_state_view.py \
  tests/apps/call_bot/repositories/test_redis_call_state.py \
  tests/apps/call_bot/features/trainee/test_call_state_view.py
git commit -m "feat(obzvon-1): pending_disposition on the ContactState blob + clear discipline (T5, R1+R2)"
```

**DoD:** the §4.5 discipline table is fully pinned by tests (set/clear on every writer,
restart survival via a fresh `RedisCallState`, batch read, corrupt-value self-heal).
**Risk/rollback:** R1 rewrite is behaviour-preserving (old tests prove it); revert restores
the clones. Old blobs without the key read as `None` (`.get` default) — backward-safe.

---

### Task 6: Confirm render branch + keyboard + templates

**Files:**
- Modify: `apps/call_bot/models/render_flags.py` (`confirm_disposition` flag)
- Modify: `apps/call_bot/features/trainee/templates/disposition.py` (confirm templates)
- Modify: `apps/call_bot/features/trainee/render_card.py` (confirm branch in
  `format_card_text`; `_build_confirm_keyboard`; `build_card_keyboard` dispatch;
  `build_disposition_keyboard` emits `disp_ask`)
- Test: `tests/apps/call_bot/features/trainee/test_render_disposition.py`,
  `tests/apps/call_bot/features/trainee/templates/test_disposition_templates.py`

**Interfaces:**
- Consumes: `pending_confirm_disposition` (Task 5), `TRASH_DISPOSITIONS` (existing).
- Produces: `CardFlags.confirm_disposition: Disposition | None = None`;
  `DispositionTemplates.confirm_question(disposition: str) -> str`,
  `btn_confirm_yes() -> str`, `btn_confirm_yes_trash() -> str`, `btn_confirm_no() -> str`;
  itog buttons emit `action="disp_ask"`; confirm kb: row1 ✅/🗑 emits the EXISTING
  `action="disposition"`, row2 ◀ emits `action="disp_back"`.

- [ ] **Step 1: Write the failing tests.** `templates/test_disposition_templates.py`:

```python
class TestConfirmTemplates:
    def test_confirm_question_embeds_button_label(self) -> None:
        text = DispositionTemplates.confirm_question("not_exists")
        assert text == "<b>«🚫 Номер не существует»?</b>"

    def test_confirm_question_uz(self) -> None:
        token = _lang_var.set("uz")
        try:
            text = DispositionTemplates.confirm_question("no_answer")
        finally:
            _lang_var.reset(token)
        assert text == "<b>«📵 Bog'lana olmadi»?</b>"

    @pytest.mark.parametrize(
        ("method", "ru", "uz"),
        [
            ("btn_confirm_yes", "✅ Да", "✅ Ha"),
            ("btn_confirm_yes_trash", "🗑 Да, в корзину", "🗑 Ha, savatga"),
            ("btn_confirm_no", "◀ Нет", "◀ Yo'q"),
        ],
    )
    def test_confirm_buttons_bilingual(self, method: str, ru: str, uz: str) -> None:
        assert getattr(DispositionTemplates, method)() == ru
        token = _lang_var.set("uz")
        try:
            assert getattr(DispositionTemplates, method)() == uz
        finally:
            _lang_var.reset(token)
```

  `test_render_disposition.py` — FLIP the three `"disposition" in callback_data` asserts
  (lines ~97-100, ~108-109, ~128-129) to `"disp_ask"` and add:

```python
class TestConfirmRender:
    """obzvon-1 §4.6: pending set -> confirm card derived from the blob."""

    def test_pending_renders_confirm_flags(self) -> None:
        state = ContactState(
            result=CallResult.NOANSWER, cause=16, pending_disposition="not_exists"
        )
        _, flags = format_card_text(_make_contact(), state, None)
        assert flags.confirm_disposition is Disposition.NOT_EXISTS
        assert flags.result_text == DispositionTemplates.confirm_question(
            "not_exists"
        )
        assert flags.show_disposition is False
        assert flags.show_back is False

    def test_rerender_from_same_state_still_confirm(self) -> None:
        """D4: a duplicate render from the same blob redraws the confirm."""
        state = ContactState(
            result=CallResult.NOANSWER, cause=16, pending_disposition="no_answer"
        )
        _, first = format_card_text(_make_contact(), state, None)
        _, second = format_card_text(_make_contact(), state, None)
        assert first.confirm_disposition == second.confirm_disposition

    def test_corrupt_pending_falls_back_to_buttons(self) -> None:
        state = ContactState(
            result=CallResult.NOANSWER, cause=16, pending_disposition="garbage"
        )
        _, flags = format_card_text(_make_contact(), state, None)
        assert flags.confirm_disposition is None
        assert flags.show_disposition is True

    def test_applied_disposition_wins_over_stale_pending(self) -> None:
        state = ContactState(
            result=CallResult.NOANSWER, cause=16, pending_disposition="no_answer"
        )
        _, flags = format_card_text(
            _make_contact(), state, Disposition.NO_ANSWER
        )
        assert flags.confirm_disposition is None
        assert flags.selected_disposition is not None

    def test_system_error_ignores_pending(self) -> None:
        state = ContactState(
            result=CallResult.NOMONEY, cause=16, pending_disposition="no_answer"
        )
        _, flags = format_card_text(_make_contact(), state, None)
        assert flags.confirm_disposition is None
        assert flags.show_call is True


class TestConfirmKeyboard:
    def test_non_trash_yes_and_no(self) -> None:
        flags = CardFlags(
            has_result=True, confirm_disposition=Disposition.NO_ANSWER
        )
        kb = build_card_keyboard(42, flags)
        assert len(kb.inline_keyboard) == 2
        yes, no = kb.inline_keyboard[0][0], kb.inline_keyboard[1][0]
        assert yes.text == DispositionTemplates.btn_confirm_yes()
        assert yes.callback_data == "trainee:disposition:42:no_answer"
        assert no.text == DispositionTemplates.btn_confirm_no()
        assert no.callback_data == "trainee:disp_back:42:"

    def test_trash_shows_trash_yes(self) -> None:
        flags = CardFlags(
            has_result=True, confirm_disposition=Disposition.NOT_EXISTS
        )
        kb = build_card_keyboard(42, flags)
        yes = kb.inline_keyboard[0][0]
        assert yes.text == DispositionTemplates.btn_confirm_yes_trash()
        assert yes.callback_data == "trainee:disposition:42:not_exists"

    def test_all_confirm_buttons_primary(self) -> None:
        flags = CardFlags(
            has_result=True, confirm_disposition=Disposition.NOT_EXISTS
        )
        kb = build_card_keyboard(42, flags)
        assert all(b.style == "primary" for row in kb.inline_keyboard for b in row)
```

  (`DispositionTemplates` is already imported in `test_render_disposition.py`. The
  `"trainee:disp_back:42:"` literal is PROVEN: live probe 2026-07-07 —
  `TraineeAction(action="disp_back", contact_id=42).pack()` → `'trainee:disp_back:42:'`;
  aiogram packs a `None` value as the empty segment.)

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/features/trainee/test_render_disposition.py tests/apps/call_bot/features/trainee/templates/test_disposition_templates.py -q`
  Expected: FAIL — no `confirm_question`, no `confirm_disposition` field, itog buttons
  still emit `disposition` (probe: `trainee:disposition:42:no_answer`).

- [ ] **Step 3: Implement.**
  `render_flags.py` — add to `CardFlags` (+ import):

```python
from apps.call_bot.models.enums import Disposition
...
    confirm_disposition: Disposition | None = None
```

  `disposition.py` templates:

```python
    # --- Confirm step (obzvon-1 §G) ---

    @staticmethod
    def confirm_question(disposition: str) -> str:
        """Bold «label»? — label re-uses the itog button text (one source)."""
        label = DispositionTemplates.selected_text(disposition)
        return f"<b>«{label}»?</b>"

    @staticmethod
    def btn_confirm_yes() -> str:
        return _t(ru="✅ Да", uz="✅ Ha")

    @staticmethod
    def btn_confirm_yes_trash() -> str:
        return _t(ru="🗑 Да, в корзину", uz="🗑 Ha, savatga")

    @staticmethod
    def btn_confirm_no() -> str:
        return _t(ru="◀ Нет", uz="◀ Yo'q")
```

  `render_card.py` — import `pending_confirm_disposition` from `call_state_view`;
  inside `format_card_text`, at the TOP of the `not in SYSTEM_ERRORS` branch (before the
  Task-4 header return):

```python
        if call_state.result not in SYSTEM_ERRORS:
            pending = pending_confirm_disposition(call_state)
            if pending is not None:
                # Confirm card (obzvon-1 §4.6) — derived from the blob, so any
                # re-render (duplicate webhook, /start, restart) redraws it.
                return card_text, CardFlags(
                    has_result=True,
                    result_text=DispositionTemplates.confirm_question(pending),
                    confirm_disposition=pending,
                    show_back=False,
                )
            is_answer = call_state.result == CallResult.ANSWER
            ...  # Task-4 header return, unchanged
```

  keyboard builder + dispatch:

```python
def _build_confirm_keyboard(
    contact_id: int,
    disposition: Disposition,
) -> InlineKeyboardMarkup:
    """[✅ Да | 🗑 Да, в корзину] over [◀ Нет] — ✅ re-uses the apply action."""
    yes_text = (
        DispositionTemplates.btn_confirm_yes_trash()
        if disposition in TRASH_DISPOSITIONS
        else DispositionTemplates.btn_confirm_yes()
    )
    return InlineKeyboardMarkup(
        inline_keyboard=[
            [
                InlineKeyboardButton(
                    text=yes_text,
                    callback_data=TraineeAction(
                        action="disposition",
                        contact_id=contact_id,
                        value=disposition,
                    ).pack(),
                    style="primary",
                )
            ],
            [
                InlineKeyboardButton(
                    text=DispositionTemplates.btn_confirm_no(),
                    callback_data=TraineeAction(
                        action="disp_back",
                        contact_id=contact_id,
                    ).pack(),
                    style="primary",
                )
            ],
        ]
    )
```

  `build_card_keyboard` — FIRST dispatch line:

```python
    if flags.confirm_disposition is not None:
        return _build_confirm_keyboard(contact_id, flags.confirm_disposition)
```

  `build_disposition_keyboard` — itog buttons now ASK, not apply:

```python
                callback_data=TraineeAction(
                    action="disp_ask",
                    contact_id=contact_id,
                    value=disp,
                ).pack(),
```

- [ ] **Step 4: Run to verify PASS + sole-emitter grep** —
  `pytest tests/apps/call_bot/features/trainee/ -q` then
  `grep -rn 'action="disposition"' apps/ | grep -v __pycache__`
  Expected: tests PASS; grep shows EXACTLY ONE production hit — `_build_confirm_keyboard`
  in `render_card.py` (the design GOTCHA invariant).

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/models/render_flags.py \
  apps/call_bot/features/trainee/templates/disposition.py \
  apps/call_bot/features/trainee/render_card.py \
  tests/apps/call_bot/features/trainee/test_render_disposition.py \
  tests/apps/call_bot/features/trainee/templates/test_disposition_templates.py
git commit -m "feat(obzvon-1): confirm card render — pending итог draws «label»? + ✅/🗑/◀ keyboard, itog buttons emit disp_ask (T6)"
```

  (`test_render_card_primary.py` needs NO edit — its existing tests stay green and the
  confirm-primary check lives in `TestConfirmKeyboard.test_all_confirm_buttons_primary`.)

**DoD:** pending in blob → confirm card text + 2-row primary keyboard; ✅ carries the
existing apply action; corrupt pending → buttons card; itog buttons emit `disp_ask`; grep
proves the sole-emitter invariant. **Risk/rollback:** revert restores direct-apply buttons;
no data change.

---

### Task 7: `disp_ask` / `disp_back` handlers

**Files:**
- Modify: `apps/call_bot/features/trainee/handlers/disposition.py`
- Test: `tests/apps/call_bot/features/trainee/test_disposition_handler.py`

**Interfaces:**
- Consumes: `RedisCallState.set_pending_disposition` (Task 5), `fire_and_forget_render`,
  `CardDataFetcher` (existing protocols), `TraineeAction`.
- Produces: module-level `_on_disp_ask` / `_on_disp_back` (direct-test-invocable, like
  `_on_disposition`); router handlers for `F.action == "disp_ask"` / `"disp_back"`.
  Existing `on_disposition` (`F.action == "disposition"`) UNCHANGED = the confirm-✅ path.

- [ ] **Step 1: Write the failing tests** — add to `test_disposition_handler.py`
  (reuse `_make_card_data` and the `_callback`/`_settings` helpers already in the file):

```python
class TestDispAsk:
    """obzvon-1 §4.7: tap итог -> pending written + confirm rendered, ZERO DB."""

    @staticmethod
    def _callback(telegram_id: int = 100) -> AsyncMock:
        callback = AsyncMock()
        callback.bot = AsyncMock()
        callback.from_user = MagicMock()
        callback.from_user.id = telegram_id
        return callback

    @staticmethod
    def _settings() -> MagicMock:
        settings = MagicMock()
        settings.call.webapp_url = "https://example.test/webapp"
        return settings

    async def test_writes_pending_and_renders_confirm(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, CardData] = {}

        def _capture(
            bot: object, telegram_id: int, data: CardData, *, webapp_url: str = ""
        ) -> None:
            captured["data"] = data

        monkeypatch.setattr(
            "apps.call_bot.features.trainee.handlers.disposition."
            "fire_and_forget_render",
            _capture,
        )
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(
            contact_id=10, result=CallResult.NOANSWER, seconds_talk=0
        )
        call_state = AsyncMock()

        with capture_logs() as logs:
            await _on_disp_ask(
                self._callback(),
                TraineeAction(
                    action="disp_ask", contact_id=10, value=Disposition.NOT_EXISTS
                ),
                card_fetcher,
                call_state,
                self._settings(),
            )

        call_state.set_pending_disposition.assert_awaited_once_with(
            100, 10, "not_exists"
        )
        assert captured["data"].call_state.pending_disposition == "not_exists"
        assert any(e["event"] == "disposition_confirm_shown" for e in logs)

    async def test_no_db_apply_on_ask(self) -> None:
        """Partial-flow safety: disp_ask never touches DispositionApplier."""
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        call_state = AsyncMock()
        await _on_disp_ask(
            self._callback(),
            TraineeAction(
                action="disp_ask", contact_id=10, value=Disposition.NO_ANSWER
            ),
            card_fetcher,
            call_state,
            self._settings(),
        )
        # signature has no DispositionApplier at all — assert pending only
        call_state.set_pending_disposition.assert_awaited_once()
        call_state.set_disposition.assert_not_awaited()

    async def test_contact_not_found_returns_early(self) -> None:
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.side_effect = ContactNotFoundError(
            contact_id=10
        )
        call_state = AsyncMock()
        await _on_disp_ask(
            self._callback(),
            TraineeAction(
                action="disp_ask", contact_id=10, value=Disposition.NO_ANSWER
            ),
            card_fetcher,
            call_state,
            self._settings(),
        )
        call_state.set_pending_disposition.assert_not_awaited()


class TestDispBack:
    """obzvon-1 §4.7: ◀ Нет -> pending cleared + buttons card re-rendered."""

    async def test_clears_pending_and_rerenders(
        self, monkeypatch: pytest.MonkeyPatch
    ) -> None:
        captured: dict[str, CardData] = {}

        def _capture(
            bot: object, telegram_id: int, data: CardData, *, webapp_url: str = ""
        ) -> None:
            captured["data"] = data

        monkeypatch.setattr(
            "apps.call_bot.features.trainee.handlers.disposition."
            "fire_and_forget_render",
            _capture,
        )
        card_fetcher = AsyncMock()
        card_fetcher.get_card_data.return_value = _make_card_data(contact_id=10)
        call_state = AsyncMock()

        with capture_logs() as logs:
            await _on_disp_back(
                TestDispAsk._callback(),
                TraineeAction(action="disp_back", contact_id=10),
                card_fetcher,
                call_state,
                TestDispAsk._settings(),
            )

        call_state.set_pending_disposition.assert_awaited_once_with(100, 10, None)
        assert captured["data"].call_state.pending_disposition is None
        assert any(
            e["event"] == "disposition_confirm_cancelled" for e in logs
        )
```

- [ ] **Step 2: Run to verify FAIL** —
  `pytest tests/apps/call_bot/features/trainee/test_disposition_handler.py -q`
  Expected: FAIL — `ImportError: cannot import name '_on_disp_ask'`.
  (Add `_on_disp_ask, _on_disp_back` to the existing import from
  `apps.call_bot.features.trainee.handlers.disposition`.)

- [ ] **Step 3: Implement** — in `handlers/disposition.py`, after `_on_disposition`:

```python
async def _on_disp_ask(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    card_fetcher: CardDataFetcher,
    call_state: RedisCallState,
    settings: Settings,
) -> None:
    """Itog tap → stage pending + redraw as confirm card. ZERO DB writes."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None
    assert callback_data.value is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id
    disposition = callback_data.value

    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        return

    await call_state.set_pending_disposition(
        telegram_id, contact_id, disposition.value
    )
    logger.info(
        "disposition_confirm_shown",
        telegram_id=telegram_id,
        contact_id=contact_id,
        disposition=disposition.value,
    )

    # Instant confirm render — patch the blob copy (same pattern as post-итог).
    patched_state = replace(data.call_state, pending_disposition=disposition.value)
    fire_and_forget_render(
        callback.bot,
        telegram_id,
        replace(data, call_state=patched_state),
        webapp_url=settings.call.webapp_url,
    )


async def _on_disp_back(
    callback: CallbackQuery,
    callback_data: TraineeAction,
    card_fetcher: CardDataFetcher,
    call_state: RedisCallState,
    settings: Settings,
) -> None:
    """◀ Нет on the confirm card → clear pending + redraw the buttons card."""
    assert callback.bot is not None
    assert callback_data.contact_id is not None

    telegram_id = callback.from_user.id
    contact_id = callback_data.contact_id

    _not_found = False
    try:
        data = await card_fetcher.get_card_data(telegram_id, contact_id)
    except* ContactNotFoundError:
        _not_found = True
    if _not_found:
        return

    await call_state.set_pending_disposition(telegram_id, contact_id, None)
    logger.info(
        "disposition_confirm_cancelled",
        telegram_id=telegram_id,
        contact_id=contact_id,
    )

    patched_state = replace(data.call_state, pending_disposition=None)
    fire_and_forget_render(
        callback.bot,
        telegram_id,
        replace(data, call_state=patched_state),
        webapp_url=settings.call.webapp_url,
    )
```

  and register both in `create_disposition_router()` (after `on_disposition`):

```python
    @router.callback_query(TraineeAction.filter(F.action == "disp_ask"))
    @inject
    async def on_disp_ask(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        await _on_disp_ask(callback, callback_data, card_fetcher, call_state, settings)

    @router.callback_query(TraineeAction.filter(F.action == "disp_back"))
    @inject
    async def on_disp_back(
        callback: CallbackQuery,
        callback_data: TraineeAction,
        card_fetcher: FromDishka[CardDataFetcher],
        call_state: FromDishka[RedisCallState],
        settings: FromDishka[Settings],
    ) -> None:
        await _on_disp_back(
            callback, callback_data, card_fetcher, call_state, settings
        )
```

  (No `@flags.callback_answer` — no dynamic popup text; `CallbackAnswerMiddleware(pre=True)`
  answers. 3 DI deps ≤ 5, handlers.md §2. Update the class docstring in `callbacks.py`
  action list: add `disp_ask, disp_back` to the enumerated actions comment.)

- [ ] **Step 4: Run to verify PASS** —
  `pytest tests/apps/call_bot/features/trainee/test_disposition_handler.py -q`

- [ ] **Step 5: Commit**

```bash
git add apps/call_bot/features/trainee/handlers/disposition.py \
  apps/call_bot/features/trainee/callbacks.py \
  tests/apps/call_bot/features/trainee/test_disposition_handler.py
git commit -m "feat(obzvon-1): disp_ask/disp_back confirm handlers — pending staged in Redis, ✅ reuses apply path (T7)"
```

**DoD:** `disp_ask` → `set_pending_disposition(tid, cid, value)` + instant confirm render +
`disposition_confirm_shown`; `disp_back` → clear + buttons render +
`disposition_confirm_cancelled`; contact-gone → early return, nothing written; NO
`DispositionApplier` in either signature. **Risk/rollback:** revert removes the two
handlers; stale `disp_ask` clicks then fall through unhandled (harmless — aiogram logs
"not handled" at debug).

---

### Task 8: E2E confirm flow + full suite gate

**Files:**
- Create: `tests/apps/call_bot/scenarios/test_disposition_confirm_e2e.py`
- (Existing `test_pipeline_entry_e2e.py` intentionally UNCHANGED — Clarify #8.)

**Interfaces:** consumes `e2e_bot` / `seeded_trainee` / `test_pool` fixtures from
`tests/apps/call_bot/scenarios/conftest.py` (same as `test_pipeline_entry_e2e.py`).

- [ ] **Step 1: Write the E2E tests** (they are new-file red by definition; the flow is
  the REAL dispatcher — outer middleware, Dishka, real services, fakeredis, real PG):

```python
"""E2E: obzvon-1 confirm gate — итог applies only on the ✅ tap."""

from __future__ import annotations

import asyncpg
import pytest

from apps.call_bot.features.trainee.callbacks import TraineeAction
from apps.call_bot.models.enums import Disposition

pytestmark = [
    pytest.mark.asyncio(loop_scope="session"),
    pytest.mark.timeout(30),
]

_TG = 70_007  # matches e2e_bot user_id + seeded_trainee


async def _seed_contact(pool: asyncpg.Pool, *, status: str = "called") -> int:
    contact_id: int = await pool.fetchval(
        """INSERT INTO call_bot.contacts
               (name, status, assigned_to, noanswer_streak)
           VALUES ('Кандидатка', $1, $2, 0) RETURNING id""",
        status,
        _TG,
    )
    return contact_id


def _cd(action: str, contact_id: int, value: Disposition | None = None) -> str:
    return TraineeAction(
        action=action, contact_id=contact_id, value=value
    ).pack()


class TestConfirmGate:
    async def test_ask_writes_nothing_yes_applies(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        # Tap 1: ask — NOTHING lands in the DB (partial-flow safety)
        await e2e_bot.click_button(
            _cd("disp_ask", contact_id, Disposition.WANTS_PROGRAM)
        )
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert status == "called"
        disposition = await test_pool.fetchval(
            "SELECT disposition FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert disposition is None

        # Tap 2: ✅ (the existing apply action) — итог lands
        await e2e_bot.click_button(
            _cd("disposition", contact_id, Disposition.WANTS_PROGRAM)
        )
        status = await test_pool.fetchval(
            "SELECT status FROM call_bot.contacts WHERE id = $1", contact_id
        )
        assert status == "hot"

    async def test_back_cancels_without_write(  # type: ignore[no-untyped-def]
        self, e2e_bot, seeded_trainee, test_pool: asyncpg.Pool
    ) -> None:
        del seeded_trainee
        await e2e_bot.send_message("/start")
        contact_id = await _seed_contact(test_pool)

        await e2e_bot.click_button(
            _cd("disp_ask", contact_id, Disposition.NOT_EXISTS)
        )
        await e2e_bot.click_button(_cd("disp_back", contact_id))

        # Contact NOT trashed, no итог written
        row = await test_pool.fetchrow(
            "SELECT status, disposition FROM call_bot.contacts WHERE id = $1",
            contact_id,
        )
        assert row is not None
        assert row["status"] == "called"
        assert row["disposition"] is None
```

- [ ] **Step 2: Run the new file** —
  `pytest tests/apps/call_bot/scenarios/test_disposition_confirm_e2e.py -q`
  Expected: PASS (Tasks 5–7 shipped). If red — fix forward within this task.

- [ ] **Step 3: Full per-project gate** —
  `pytest tests/apps/call_bot/ tests/libs/ -q`
  Expected: ALL PASS (~15s). Then `/lint` scope check on the touched files (ruff + mypy
  clean; the removed `type: ignore[arg-type]` must not resurface).

- [ ] **Step 4: Commit**

```bash
git add tests/apps/call_bot/scenarios/test_disposition_confirm_e2e.py
git commit -m "test(obzvon-1): E2E confirm gate — ask writes nothing, ✅ applies, ◀ cancels (T8)"
```

**DoD:** both E2E tests green through the real dispatcher; full per-project subset green.
**Risk/rollback:** test-only commit.

---

### Task 9: Knowledge-sync (docs of the SHIPPED code)

**Files (all exist — verified 2026-07-07):**
- Modify: `docs/system/apps/call/disposition.md` — not-reached layout = 4 buttons + merged
  `no_answer` label; LEGACY trio note (kept in enum, still classify); NEW confirm step
  section: `disp_ask` → pending on blob → confirm card («label»? + ✅/🗑/◀, all primary) →
  ✅ = old `disposition` action / ◀ = `disp_back`; accepted edges (duplicate CALL_END drops
  confirm; stale keyboard applies directly, one-time).
- Modify: `docs/system/apps/call/sip-cause-codes.md` — state-aware default text table
  (NOANSWER/BUSY/FAIL\{1} → «Не дозвонилась»; FAIL/1 → dead number, only auto-trash;
  ANSWER/\* → reached; else unknown); `_KNOWN_COMBOS` now lists FAIL 18/27/28/31/65;
  novel-combo belt unchanged.
- Modify: `docs/system/apps/call/redis-keys.md` — the `call:state` blob field registry
  line gains `pending_disposition` (`str | None`; set by `set_pending_disposition`;
  cleared by `set_calling`/`set_result`/`set_error`/`set_disposition`; read by
  `get_state`/`get_batch_states`). This file is a registry — same-change sync duty.
- Modify: `ai/surfaces/qa-assistant/call/skills/call-disposition/SKILL.md` — manager-facing
  behaviour: 4 not-reached buttons (UZ labels verbatim from `disposition.py`), the confirm
  question + buttons, trash confirm wording.

- [ ] **Step 1:** Edit the four files to match the SHIPPED code (quote UI strings verbatim
  from `templates/disposition.py` / `contact_card.py` — `feedback_only_from_code`).
- [ ] **Step 2:** Self-check: every claim in the docs must be pointable at a line in the
  shipped diff (dev-system-spec rule; now: harden-skill spec-template.md).
- [ ] **Step 3: Commit**

```bash
git add docs/system/apps/call/disposition.md \
  docs/system/apps/call/sip-cause-codes.md \
  docs/system/apps/call/redis-keys.md \
  ai/surfaces/qa-assistant/call/skills/call-disposition/SKILL.md
git commit -m "docs(obzvon-1): sync disposition/sip-cause/redis-keys specs + call-disposition skill to shipped confirm flow (T9)"
```

**DoD:** all four docs describe the shipped state (4 buttons, state-aware text, confirm
step, blob field). **Risk/rollback:** docs-only.

---

## Spec-coverage map (design §3 table → tasks)

| Design № | Requirement | Task(s) |
|---|---|---|
| 1 | State-aware fallback + remap + FAIL/41 no longer «оборвался» | T1 |
| 2 | `_KNOWN_COMBOS` widen, belt kept | T2 |
| 3 | `_NOT_REACHED_BUTTONS` → 4 | T3 |
| 4 | Relabel `btn_no_answer` | T3 |
| 5 | LEGACY comment on enum trio | T3 |
| 6 | Bold state headers | T4 |
| 7 | `ContactState.pending_disposition` | T5 |
| 8 | Setter + clear discipline + reads | T5 |
| 9 | Confirm render branch + flags + kb + `disp_ask` emission | T6 |
| 10 | `disp_ask` / `disp_back` handlers, ✅ reuses apply | T7 |
| 11 | Confirm templates | T6 |
| 12 | Tests + drift-lock flips + confirm/restart/UZ tests | T1–T8 (each task carries its tests; restart = T5, re-render = T6, E2E = T8) |
| 13 | Knowledge-sync | T9 |

No orphan requirement; no orphan task. Design success criteria → probes: unseen combo text
(T1 DoD), FAIL/1-only auto-trash text (T1), 4 buttons + bold headers (T3/T4), confirm on
every итог with ✅-only write (T6/T7/T8), pending survives re-render + restart (T5/T6),
LEGACY readable (T3), suite green (T8).

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design §3 row maps to a task (table above); terminology
  (`pending_disposition` / `confirm_disposition` / `disp_ask` / `disp_back`) matches design
  §4 and existing code idioms (`selected_disposition`, mutate-pattern).
- [x] COMPLETENESS: PASS — coverage map has no orphans; error paths covered (corrupt
  pending T5/T6, contact-gone T7, pipeline-write failure untouched+tested in existing
  suite, system-error-ignores-pending T6); Clarify log has 8 entries, all RESOLVED.
- [x] GRANULARITY: PASS — 9 tasks, each independently testable + committable; no
  placeholder text (grep for TBD/TODO/etc. clean); every code step shows the code.
- [x] DEPENDENCY: PASS — graph 1→4, 3/4/5→6→7→8→9; the single `[P]` (T2) touches disjoint
  files/tests; no migrations (two-deploy rule N/A).
- [x] TESTABILITY: PASS — every task names exact test files, run commands and expected
  FAIL/PASS output; drift-lock flips enumerated with line anchors.
- [x] FRESH-EXECUTOR: PASS — full code for every new/changed block, exact paths, exact
  commit commands with pinned file lists (cherry-pick discipline).
- [x] SAFETY: PASS — per-task risk/rollback lines; no irreversible action (no migration,
  no data-op, no deploy); libs touch is comment-only and flagged.
- [x] RELOCATIONS: N/A — no file is moved or renamed in this phase.
- [x] OBSERVABILITY: PASS — new events `disposition_confirm_shown` /
  `disposition_confirm_cancelled` (handlers, INFO, telegram_id+contact_id+disposition),
  `call_state_pending_disposition` (repo, INFO); raw taps captured centrally by
  `BehaviourLogMiddleware` (`button_pressed` with the new callback_data) — a dev can
  reconstruct ask→confirm/cancel per contact on prod.
- [x] ERROR-SURFACING: PASS — new handlers catch ONLY `ContactNotFoundError`; Redis/render
  errors propagate to `TelegramErrorMiddleware` → error topic; render failures logged by
  `background_render_failed`; pipeline-error popup path (bilingual + logger.exception)
  untouched. No user-waiting path goes silent (confirm render is the reply).
- [x] GROUND-TRUTH: PASS — External-API ledger filled; all facts proven against installed
  packages/live code this session (aiogram 3.29.1 + `style` field probe; `.pack()` byte
  probe 38≤64; `copy.replace` in prod code; fakeredis/capture_logs imports in existing
  tests; HTML parse mode read at `infra.py`/`edit_message.py`). Nothing deferred.
- [x] CROSS-REFS: PASS — grepped the finished doc for `Task N`/`T\d`/`§`/Clarify refs:
  tasks are 1–9 and every internal pointer (T1–T9, design §2.3/§2.4/§4.x/§5, Clarify #2/#8,
  R1–R5) targets what it names.
- [x] RED-FIXTURES: PASS — live probes 2026-07-07: `call_result_text(FAIL,99)` and
  `(NOANSWER, None)` return «Неизвестная ошибка» (T1 red); `build_disposition_keyboard`
  returns 7 rows emitting `trainee:disposition:...` (T3/T6 red); `ContactState` lacks
  `pending_disposition` (T5 red). New-module/new-method AttributeError/ImportError cases
  (T4 headers, T5 setter, T6 templates, T7 handlers, T8 new file) are trivially red.
- [x] PATH-PIN: PASS — every cited source/test/doc path verified to exist via reads/`ls`
  this session; the ONLY new path is `tests/apps/call_bot/scenarios/
  test_disposition_confirm_e2e.py`, explicitly marked «Create» in Task 8.
- [x] BLAST-GREP: N/A — no DI provider added/changed, no container-graph edit (new handlers
  inject the ALREADY-PROVIDED `CardDataFetcher`/`RedisCallState`/`Settings` via the existing
  router's `@inject`); grep `make_async_container` sites therefore unaffected.
- [N/A] REUSE-CATALOG: N/A — this plan was authored 2026-07-07, before the dry reuse-catalog
  gate existed (added 2026-07-08); no catalog check was required or performed at authorship
  time. Line added 2026-07-21 solely to satisfy `require-selfverify.sh`'s REQUIRED_GATES
  presence scan, triggered incidentally by a same-day citation repoint elsewhere in this file
  (selfheal-ф2 T7) — no retroactive reuse audit performed or claimed.
