# Design — MED0 Foundation (medtrack conduit, libs/infra only)

> **Phase:** medtrack/MED0 — the shared `libs/` foundation every later conduit phase (LAB1 → LAB2 → LAB3
> → MED-DOC → MED-TREAT → MED-OTHER) rides on. **Ships NO manager-facing behaviour** — pure `libs/` +
> one DB migration. Cited by later phase-plans for the engine/registry/topic/role machinery.
>
> **Authoritative parents (this doc extracts the MED0 slice, never re-decides):**
> `docs/plans/2026-06-18-lab-system-unified-design.md` (§0a decisions log OVERRIDES body) +
> `docs/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (the build spine — §1/§2/§6/§7.1/§0c/§0d).
> Where this doc and the parents conflict, the parents win; this doc only sharpens the MED0 deliverables
> and closes the two opens the spine left to Plan (lab scoping shape · read_file liveness).

## 0. Owner decisions locked this session (2026-06-25)

1. **Lab scoping = 1 lab now, schema multi-ready.** `managers` gains a nullable `lab_id`; the lab registry
   is CONFIG (key = `lab_id`), not a table — matches design "adding a lab = a config row" (§3.11). Adding a
   2nd lab later = a config row + a manager row, no migration.
2. **The lab operator lives in the EXISTING `managers` table**, role `laboratory` + `lab_id`. The table is
   "who is authorized on the bot", not "our staff"; the operator's external status is fully expressed by the
   ROLE (zero manager powers) + `TopicGroupGuard`. Staff-only columns (email/unitalk/sip) stay NULL for him.
   A separate table was rejected — it would duplicate the whole access/lookup/deactivation machinery already
   keyed on `managers`.
3. **`read_file` is FULLY LIVE in MED0** (resolves the §7.1↔§7.2 spine tension toward §0d): MED0 builds the
   `DOCUMENT_READER` surface end-to-end (setup-script bundle = `document-reader.md` + built-in vision + lab
   pool) and the acceptance test reads a real test document → facts. It ships no manager behaviour: no prod
   surface invokes the tool yet (LAB2 is the first caller); it is a self-contained, isolation-tested libs
   unit.
4. **The existing live normalizer is NOT refactored in MED0.** The new `SurfaceConfig` registry is added
   ALONGSIDE the two existing empty subclasses (`NormalizerProcessManager` / `TreatmentNormalizerProcessManager`)
   — they keep running unchanged. Migrating them onto the registry is a later, behaviour-preserving cleanup,
   deliberately kept out of the foundation to avoid touching live wiring. (This narrows reuse-plan §1.3,
   which proposed replacing the subclasses; owner chose the safe path.)
5. **No real lab operator is enrolled.** MED0 ships only the CAPABILITY (role value + field + scoping check).
   Enrolling a concrete `telegram_id` is a manual data op done as a LAB1 prerequisite (design §3.1).
6. **System docs for the foundation follow the existing `docs/libs/` by-topic layout** (no `system/`
   subfolder — `docs/libs/` already organizes by topic: `normalizer/`, `vision/`). Final tech docs are
   written as the LAST task of Execute, grouped by topic (`docs/libs/claude/`, `docs/libs/topics/`,
   `docs/libs/mcp/`, `docs/libs/vision/read-file-service.md`, `docs/libs/access/`); the history-scoping doc
   lives under `docs/potential/system/` because its code lives in `potential/`.

## 1. Goal & non-goals

**Goal:** stand up the cross-surface machinery the conduit needs so that adding a partner group (lab,
doctor, …) later is *config + a brain file*, not new infrastructure. Eight deliverables, all in `libs/`
(+ one `call_bot` migration):

1. Per-pool Claude concurrency (`ClaudePool`) — stop bulk lab reads starving the manager normalizer.
2. `Surface`/`SurfaceConfig` registry + a generic per-surface setup-script; `DOCUMENT_READER` wired live.
3. `read_file` MCP tool + `DocumentReaderService` (the one shared vision adapter), live & isolation-tested.
4. MCP registry second gate axis (surface), keeping the existing role axis intact.
5. Role-scoped advisor history (`HistoryScope`) — manager (today's behaviour) / doctor / lab slices.
6. `libs/services/topic_service.py` (forum-topic lifecycle engine) + `TopicGroupGuard` middleware.
7. `ManagerRole.LABORATORY` + `managers.lab_id` migration + scoping resolver.
8. Mock-server parity: `deleteForumTopic` + `hideGeneralForumTopic`.

**Non-goals (explicit):**
- No board, no card, no manager UI, no lab/doctor project — those are LAB1+/MED-DOC.
- No real lab group bootstrap (manual, LAB1) and no enrolled lab operator (manual, LAB1 prerequisite).
- No new `candidate_events` types (those land with lab milestones in LAB1+). MED0 adds NO event.
- No refactor of the live normalizer onto the registry (decision §0.4).
- No `SKILL_PROJECTS` change, no manager skill — MED0 has no manager surface (deviation, §9).

## 2. Deliverable 1 — `ClaudePool` (per-pool concurrency)

**Problem.** `libs/services/claude_process_manager.py:44-45` holds a **module-global**
`_QUERY_SEMAPHORE = asyncio.Semaphore(2)` shared by every `ClaudeProcessManager` instance. The lab/doctor
surfaces fire bulk parallel `read_file` sessions; on one global semaphore they would starve the
manager-facing normalizer.

**Design.** Lift the semaphore into an injected value object:
```python
# libs/services/claude_pool.py
@dataclass(frozen=True, slots=True)
class ClaudePool:
    name: str               # "default" | "lab" — log field + DI key discriminator
    _sem: asyncio.Semaphore # one per pool, constructed in the provider
```
- `ClaudeProcessManager.__init__` gains `pool: ClaudePool = DEFAULT_POOL`, where `DEFAULT_POOL` is a single
  module-level `ClaudePool("default", asyncio.Semaphore(2))`. Default keeps every existing direct
  construction (tests, qa, normalizer providers) behaviour-identical: same cap, same shared semaphore for
  the default pool.
- `send()` swaps `async with _QUERY_SEMAPHORE:` → `async with self._pool._sem:`.
- DI provisions two pools (APP scope): **`default` (=2)** for manager normalizer + treatment + QA;
  **`lab` (=2)** for `DOCUMENT_READER` (and later lab/doctor operators). The `DOCUMENT_READER` surface's
  manager is constructed with the `lab` pool.

**Why a per-instance dependency, not a global** (async-python-patterns): a bounded semaphore is the right
primitive; making it injected (not module-global) is the isolation + testability win — a test constructs a
pool with cap 1 to assert serialization without touching module state.

**Acceptance:** two managers on different pools run concurrently up to each pool's cap; two on the same pool
serialize at the cap. Unit test with a cap-1 pool + a barrier.

## 3. Deliverable 2 — `Surface` / `SurfaceConfig` registry + setup scripts

**Problem.** Surfaces today are modeled as empty `ClaudeProcessManager` subclasses that exist only as
distinct Dishka keys. The conduit adds several surfaces; N empty subclasses is the wrong axis.

**Design (surface = data, config-driven Strategy — python-design-patterns):**
```python
# libs/models/enums.py  — the Surface ENUM lives here (next to ManagerRole) so libs/mcp can
# import it without breaking its "only aiogram/dishka/libs.models" boundary (deliverable 4).
class Surface(StrEnum):
    MANAGER_ANALYSES = "manager_analyses"
    TREATMENT        = "treatment"
    LAB_OPERATOR     = "lab_operator"
    DOCTOR_OPERATOR  = "doctor_operator"   # 1st & 2nd — same brain, role in STATE
    DOCUMENT_READER  = "document_reader"   # the read_file spawn TARGET — LIVE in MED0
    QA               = "qa"

# libs/services/normalizer_surface.py — SurfaceConfig (needs ClaudePool) + the SURFACES registry
@dataclass(frozen=True, slots=True)
class SurfaceConfig:
    surface: Surface
    bundle_dir: str             # cwd = the brain bundle the setup-script built
    output_language: str | None # "uz" lab · "ru" doctor · None = OUTPUT-LANGUAGE per UI lang
    tools: str                  # SDK built-in preset: "" none · "default" all · "WebSearch"
    pool: ClaudePool            # default vs lab
    memory: bool                # session_store on? (read_file = memory-less one-shot)
```
- A `SURFACES: dict[Surface, SurfaceConfig]` registry (one row per surface). A single provider builds one
  `ClaudeProcessManager` per row it needs. **MED0 registers only `DOCUMENT_READER` live**; the other rows
  are added by their owning phases (so the registry exists and is exercised, but MED0 ships exactly one new
  surface).
- **Distinct DI keys stay ONLY where a middleware must enumerate managers** — `NormalizerKillMiddleware`
  enumerates the manager-facing managers. `DOCUMENT_READER` is memory-less and is never cancelled by the
  Cancel button, so it is NOT in the kill tuple.
- **Existing subclasses untouched** (decision §0.4): `NormalizerProcessManager` /
  `TreatmentNormalizerProcessManager` and their providers keep running. The registry is additive.

**Per-surface setup script.** A generic `scripts/setup_surface.sh <surface>` (clone of
`setup_potential_normalizer.sh`): wipes + rebuilds `bundle_dir`, copies the shared brains
(`messaging.md` · `document-reader.md` · `purchase-control.md` as applicable) + the surface's operator
brain, and writes `settings.json`. MED0 wires the **`DOCUMENT_READER`** bundle: cwd =
`document-reader.md`, `settings.json` allowing the SDK built-in vision (file read), `tools` per its config.
Idempotent, rebuilt each deploy (same contract as the existing script). Hooked into the deploy build the
same way `setup_potential_normalizer.sh` / `setup_qa_assistant.sh` are.

**Acceptance:** `SURFACES[DOCUMENT_READER]` resolves a working manager on the `lab` pool, memory-less; the
setup script produces the bundle idempotently; the existing two normalizer managers resolve and behave
unchanged (covered by the existing normalizer E2E running green).

## 4. Deliverable 3 — `read_file` MCP tool + `DocumentReaderService`

**The one shared vision adapter (ports & adapters).** Every surface (manager passport/receipts, lab forms,
doctor documents) reads documents through ONE tool → one document-reader brain, never a per-surface copy.

```python
# libs/services/document_reader.py  (APP scope)
class DocumentReaderService:
    # per file: ClaudeProcessManager.send(remember=False) on DOCUMENT_READER (lab pool,
    # vision on) → defensive JSON parse (strip ```json fences + json.loads + one retry)
    # → structured facts (type + fields). Memory-less, parallel-safe, history-free.
    async def read(self, *, telegram_id: int, file_ref: ...) -> DocumentFacts: ...
```
```python
# libs/mcp/tools/read_file.py  — self-registers at import; lives in libs/ (≥2 projects use it)
register_tool(AssistantTool(
    name="read_file",
    # gated to the CALLER surfaces — the operators that read documents. NOT document_reader
    # itself (that is the spawn TARGET, it does not call the tool). In MED0 none of these
    # surfaces ship → the tool is registered + gated but UNREACHABLE in prod; the service is
    # tested directly (§4 acceptance), the gate logic via a synthetic surface set (§5).
    surfaces=frozenset({Surface.LAB_OPERATOR, Surface.DOCTOR_OPERATOR, Surface.MANAGER_ANALYSES}),
    roles=frozenset(),                          # not role-gated
    run=...,  # resolves DocumentReaderService from ctx.container (APP parent, never the
              # closed REQUEST sub-container — the MCP1 lesson), reads each file, returns facts
))
```
- **Defensive parse** is mandatory — Opus JSON is not guaranteed (design §3.6). Strip fences → `json.loads`
  → one retry → on failure return a structured "could not read" fact, never crash.
- **`remember=False`** (one-shot, no session store, no pointer) — a fresh isolated session per file: cheap
  (each image read exactly once) and accurate (no cross-file value mix-ups).
- **Liveness boundary (decision §0.3):** the SERVICE is real and tested against a sample document in MED0;
  the TOOL is registered + surface-gated but no prod surface lists it yet → nothing reaches a manager. First
  prod caller = LAB2's `lab_operator`.

**Acceptance (§0d "read_file returns facts"):** an integration test calls `DocumentReaderService.read` on a
bundled sample image (a synthetic analysis form / passport) and asserts the extracted type + a couple of
fields; a unit test asserts the defensive parser survives a fenced / malformed / empty Opus reply.

## 5. Deliverable 4 — MCP registry second gate axis (surface)

**Problem.** Conduit tools are gated by WHICH BRAIN runs (surface), not by the human's role.

**Design (extend, don't fork — keep the one registry + assembler + double-lock + crash-guard):**
- `AssistantTool` gains `surfaces: frozenset[Surface] = frozenset()` (empty = not surface-gated).
- `ToolContext` gains `surface: Surface | None = None`.
- Visibility predicate in `build_assistant_server` AND the call-time double lock:
  `(ctx.surface in tool.surfaces) OR (ctx.surface is None and ctx.role in tool.roles)`.
- The existing role-gated tools (`report_potential`, `potential_counts`) keep `surfaces=∅` and are reached
  with `ctx.surface=None` → unchanged. New conduit tools set `surfaces=…` and are reached with a `surface`.

The boundary discipline holds: `libs/mcp` imports only aiogram/dishka/libs.models — so the `Surface` enum
lives in `libs/models/enums.py` (next to `ManagerRole`), NOT in `libs/services` (which would make
`libs/mcp` import `libs/services` and break the registry's documented boundary + risk an import cycle with
`claude_process_manager → libs.mcp`). `SurfaceConfig` (which needs `ClaudePool`) stays in `libs/services`
and imports `Surface` from `libs/models/enums.py`. The feature-project drift-lock
(`tests/libs/mcp/test_no_project_import.py`) forbids only `call_bot|potential|qa|ad_telegram|visa` imports
— `libs.models` is allowed, so this stays green.

**Acceptance:** a tool with `surfaces={DOCUMENT_READER}` is visible iff `ctx.surface==DOCUMENT_READER`;
invisible to a role-only `ctx`; a role-gated tool with `surfaces=∅` stays visible to its role with
`surface=None` and invisible under a foreign surface. Double-lock denies a forged call. (Extends the
existing `tests/libs/mcp/` suite.)

## 6. Deliverable 5 — role-scoped advisor history

**Problem.** `AdvisorContextBuilder.build_advisor_context` returns the FULL HISTORY+STATE. The conduit needs
ROLE-SCOPED slices off the SAME source (`candidate_events`, current cycle).

**Design.**
```python
class HistoryScope(StrEnum):
    MANAGER = "manager"   # everything — today's behaviour (default → zero change for callers)
    DOCTOR  = "doctor"    # medical only: analyses values/deviations, verdicts/rounds, treatment, his Q&A
    LAB     = "lab"       # ONLY its own part: its uploads + its Q&A; NEVER onward routing / doctor decisions
```
- `build_advisor_context(..., scope: HistoryScope = HistoryScope.MANAGER)`. A per-scope event-type
  allow-list filters the existing `_EVENT_RENDERERS` output; the per-scope STATE block renders only that
  role's permitted stages. The READER (document_reader) gets NO history (one file, clean session) — it
  simply never calls the builder.
- MED0 ships the `scope` parameter + the three allow-lists + the manager default. The DOCTOR/LAB slices are
  defined and unit-tested here but are CONSUMED only when their surfaces ship (LAB2 / MED-DOC) — so MED0
  proves the slicing without wiring a partner surface.
- This is a `potential/` change (the builder lives in `potential/services/advisor_context.py`), reused by
  lab/doctor later via the cross-project seam — NOT a cross-project import.

**Why now (not at LAB2):** it is a pure, isolated, testable slicing change with no behaviour shift for the
manager (default scope), and the partner surfaces depend on it existing. Building it in the foundation keeps
LAB2/MED-DOC to "set scope=LAB/DOCTOR" rather than re-plumbing the builder under feature pressure.

**Acceptance:** `MANAGER` scope output is byte-identical to today; `LAB` scope drops every doctor-decision /
onward-routing line and keeps only uploads + lab Q&A; `DOCTOR` scope keeps medical history + verdicts and
drops the manager's internal reasons/money. Table-driven unit tests over a crafted event list.

## 7. Deliverable 6 — `topic_service` + `TopicGroupGuard`

### 7.1 `libs/services/topic_service.py` (forum-topic lifecycle engine)
Generic engine, lab now / doctor later / future groups — one source. Capabilities (design §3.4 / §3.12 /
§0a #12):
- **Group bootstrap helpers:** `hideGeneralForumTopic`, `createForumTopic` (board), `pinChatMessage`,
  `setChatPermissions` — invoked by a feature's bootstrap, not by MED0 in prod.
- **Personal-topic lifecycle:** create on demand; **delete 24 h after last activity**, but NOT while a round
  is open and NOT while a manager question is unanswered (the timer is gated by these predicates supplied by
  the caller); **rebuild 1:1 from the DB by `file_id`** on demand (`📂 Топик` / a new girl-specific message).
- **Reliability:** Redis timer (fast path) + **DB-fallback sweep** (overdue rounds) + **startup sweep**
  (came due while down) — APScheduler, Tashkent cron, restart-survivable (reuse `libs/scheduler`).
- **Race guard:** per-send Redis `SET … NX EX` lock serializes create-vs-delete; the sweep re-checks "any
  fresh activity?" before deleting.
- **Delete-fail handling:** `deleteForumTopic` error (kicked / lost rights) → catch, log to the error topic
  (throttled), KEEP the to-delete mark, retry next sweep; "thread not found" = treat as already-deleted +
  clear the mark (no crash). Stale `file_id` on rebuild → "файл недоступен" placeholder + log, never crash.

MED0 builds the engine + its Redis/DB/sweep plumbing as a libs unit, **tested in isolation against the mock
server** (no real lab group wired). The actual board/topic wiring is LAB1.

### 7.2 `libs/middleware/feature/topic_group_guard.py` + `libs/templates/topic_group.py`
A NEW generic group-surface guard — fusion of `ManagerAccessMiddleware` (toast-on-deny + denied-cache +
`access_denied` log) and `ContentFilterMiddleware` (delete junk + self-deleting hint), but for a forum
group, not DM/FSM. Constructed by the feature with `is_allowed(chat_id, user_id) -> bool` + bilingual texts.

| Event | Whitelisted (laboratory) | Anyone else |
|---|---|---|
| Button press | pass to handler | toast `no_access`, stop |
| Text in board topic | delete + self-deleting `use_buttons` hint | delete + self-deleting `no_access` hint |

- The board is deliberately NOT a Telegram-closed topic (a closed topic can't exempt the answering
  employee). **Never "improve" to a closed topic.**
- Texts (`🔴 У вас нет доступа` / `Пользуйтесь кнопками 👇`) are bilingual `_t(ru, uz)` in
  `libs/templates/topic_group.py`. (Per CLAUDE.md these RU/UZ strings are the canonical source; the lab
  surface is UZ.)

**Acceptance:** guard denies a non-`laboratory` button with a toast; deletes a non-whitelisted text +
posts a self-deleting hint; passes a `laboratory` button to the handler; logs `access_denied`. Handler-level
tests via `MockTelegramBot`.

## 8. Deliverable 7 — `ManagerRole.LABORATORY` + `lab_id` migration

- **Enum:** add `LABORATORY = "laboratory"` to `libs/models/enums.py::ManagerRole`. The `managers.role`
  column is `text` → the VALUE needs no DDL; only the Python enum changes.
- **Migration `db/migrations/call_bot/017_managers_lab_id.sql`:** `ALTER TABLE call_bot.managers ADD COLUMN
  lab_id bigint` (nullable) + a partial index `(lab_id) WHERE lab_id IS NOT NULL`. Backwards-read compatible
  (database.md #19): a nullable add — the still-deployed code reads the new schema fine (it ignores the
  column). `Manager` Pydantic model gains `lab_id: int | None = None`.
- **Lab registry = config** (decision §0.1): a `LAB_REGISTRY: dict[int, LabConfig]` (key = `lab_id`) in
  `libs/config` (or `lab/config` at LAB1) — name + forum group id + board topic id + panel. Adding a lab =
  a config row, no schema change.
- **Scoping resolver:** `is_allowed` for the lab surface = `manager.role == LABORATORY and manager.lab_id ==
  <this lab's id>`; owner bypasses. Lives where `TopicGroupGuard` is constructed by the lab feature; MED0
  provides the role + field + a tested resolver helper, no live lab bound.

**Acceptance:** the migration applies idempotently; a `laboratory`+`lab_id` row resolves as allowed for its
lab and denied for another; a `manager` row is denied the lab surface; `Manager.model_validate` round-trips
`lab_id` (incl. NULL).

## 9. Deviation needing record — no spec pair / no `SKILL_PROJECTS`

CLAUDE.md mandates a manager+system spec PAIR per feature and a manager Skill. **MED0 has no manager-facing
surface**, so:
- **No manager spec, no manager Skill, no `SKILL_PROJECTS` change.** The QA assistant gains nothing — there
  is nothing a manager can be told about MED0. Manager specs + `SKILL_PROJECTS += lab/doctor` start at the
  phases that ship manager behaviour (LAB1 board spec, LAB3 manager-wiring spec, MED-DOC, …) per reuse-plan
  §0b audit #5.
- **System docs only**, written as the FINAL Execute task, by topic under `docs/libs/` (decision §0.6):
  `claude/pool.md` · `claude/surfaces.md` · `vision/read-file-service.md` · `mcp/surface-gate.md` ·
  `topics/topic-service.md` · `topics/group-guard.md` · `access/laboratory-role.md`; the history-scoping
  doc under `docs/potential/system/` (its code is in `potential/`).
- **logging-events:** new structlog events (below) are registered in the relevant logging-events registry as
  the final task (drift-locked per logging.md §13).

This deviation is deliberate and bounded to foundation phases; it is NOT a licence to skip specs on any
phase that ships behaviour.

## 10. Logging (per `.claude/rules/logging.md`)

New structlog events (snake_case, stable; INFO unless noted), `module` tag inherited:
- `claude_pool` discriminator added to existing `claude_process_*` events (which pool ran).
- `document_read_started` / `document_read_completed` (file ref type+size+id, NEVER raw bytes — logging.md
  §2; facts summary, parse_ok flag) / `document_read_parse_failed` (WARNING).
- `topic_created` / `topic_deleted` / `topic_restored` / `topic_sweep_run` / `topic_delete_failed` (ERROR →
  error topic, throttled) / `topic_create_race_lost`.
- `group_access_denied` (guard deny — mirrors `access_denied`) / `group_text_deleted`.
No PII rules unchanged; no secrets. New behavioural events for partner surfaces arrive with those surfaces.

## 11. File map (MED0 slice; refined at Plan)

| Path | What | New/Edit |
|---|---|---|
| `libs/services/claude_pool.py` | `ClaudePool` + `DEFAULT_POOL` | new |
| `libs/services/claude_process_manager.py` | take `pool`, drop module-global semaphore | edit |
| `libs/models/enums.py` | `Surface` enum (next to `ManagerRole`) + `ManagerRole.LABORATORY` | edit |
| `libs/services/normalizer_surface.py` | `SurfaceConfig` + `SURFACES` registry (imports `Surface`) | new |
| `libs/services/document_reader.py` | `DocumentReaderService` (defensive parse) | new |
| `libs/mcp/tools/read_file.py` | `read_file` tool (self-registers) | new |
| `libs/mcp/registry.py` | `AssistantTool.surfaces` + `ToolContext.surface` | edit |
| `libs/mcp/server.py` | two-axis visibility + double-lock | edit |
| `potential/services/advisor_context.py` | `HistoryScope` + per-scope slices | edit |
| `libs/services/topic_service.py` | forum-topic lifecycle engine | new |
| `libs/middleware/feature/topic_group_guard.py` | generic group guard | new |
| `libs/templates/topic_group.py` | bilingual guard texts | new |
| `libs/models/manager.py` | `lab_id: int \| None` | edit |
| `db/migrations/call_bot/017_managers_lab_id.sql` | `ADD COLUMN lab_id` + partial index | new |
| `libs/config*` | `LAB_REGISTRY` (config) + lab/default `ClaudePool` providers | edit |
| `scripts/setup_surface.sh` | generic per-surface bundle builder; wire `DOCUMENT_READER` | new |
| `tests/mock_server/methods/forum.py` (+ `server.py::_route_method`) | `deleteForumTopic` + `hideGeneralForumTopic` | edit |
| `tests/mock_server/tests/...` | mock-feature test for the two new methods | new |
| `tests/libs/...`, `tests/potential/...` | unit + isolation tests for every unit above | new |

## 12. Acceptance test — TECHNICAL (per reuse-plan §0d; MED0 ships no manager behaviour)

After post-work, in a clean session, run the technical acceptance (NOT document-driven — that starts at
LAB2):
1. **Pools:** two managers on different pools run concurrently to cap; same pool serializes at cap.
2. **read_file:** `DocumentReaderService.read` returns correct type + fields on a bundled sample document;
   the defensive parser survives fenced/malformed/empty replies.
3. **Surface gate:** a `surfaces=…` tool is visible only under its surface; role-gated tools unchanged;
   double-lock denies a forged call.
4. **History scopes:** MANAGER byte-identical to today; LAB/DOCTOR slices drop the forbidden lines.
5. **Topics:** create → delete-after-24h-gated → rebuild-by-`file_id`; sweep cleans overdue; race lock
   serializes; delete-fail keeps the mark; against the mock server (incl. the two new methods).
6. **Guard:** blocks managers (toast + junk delete), passes `laboratory`.
7. **Role/migration:** migration applies idempotently; scoping resolver allows the bound lab, denies others;
   `Manager` round-trips `lab_id`.

Then the owner repeats the mechanical bits by hand where sensible. Done only when both pass.

## 13. Pre-mortem / risks

- **Touching `claude_process_manager.send`** (the per-pool swap) is the one edit on the hottest live path.
  Mitigation: `DEFAULT_POOL` default keeps every current caller identical; the existing normalizer + QA E2E
  must stay green (the regression net). No behaviour change intended.
- **`read_file` pulling live Opus vision into a "no-behaviour" phase.** Mitigation: it's a libs unit no prod
  surface calls; the only cost is a CI/acceptance vision call on a sample doc (the separate $200/mo Agent-SDK
  pool — negligible at this volume; the real draw starts at LAB2's bulk reads, flagged there).
- **`topic_service` is large and entirely new.** Mitigation: built + tested in isolation against the mock
  server now, so LAB1 wires a proven engine rather than building under feature pressure. Split into small
  focused units (lifecycle / sweep / rebuild / lock).
- **Forum-topic creation is new in prod** (only read today) — but MED0 creates nothing in prod; only the
  mock + isolation tests exercise it. Real prod creation is LAB1 with the manual group bootstrap.
- **DO NOT deploy `master`→`main`** — `treatment.md` + the money trims in `analyses.md` are live brain files
  already changed for the unbuilt conduit (reuse-plan §8). MED0 stays on master with the rest.

## 14. Skill audit — to READ in main context at the Plan step

- **python-layered-architecture** — libs vs per-surface placement, Protocol boundaries, monorepo direction
  (the core of every deliverable). READ.
- **python-design-patterns** — surface-as-config Strategy, dict-of-tools registry, read_file Adapter, no God
  class. READ.
- **async-python-patterns** — the per-pool semaphore (bounded, per-instance, testable); APScheduler sweep +
  fire-and-forget cleanup. READ.
- **postgres-patterns** — the `lab_id` migration, nullable add, partial index, backwards-read compat. READ.
- **redis-patterns** — the topic timer + `SET NX` race lock + sweep fallback. READ.
- **telegram-features** — forum topics (create/delete/hide-general), `can_manage_topics`, mock parity. READ.
- **structured-logging** — the new events + drift-locked registry. READ.
- **python-testing-strategies** / **mock-telegram-server** — isolation tests for libs units, mock parity,
  `/mock-sync`. READ.
- **error-handling-patterns** — defensive JSON parse, delete-fail handling, no silent failure. READ.
- SKIPPED: **fastapi-patterns** (no new HTTP route), **docker-patterns / docker-networking** (no compose/
  image change in MED0 — `ffmpeg` + local Bot API are LAB2), **telegram-webapp / ios-* / webapp-*** (no Mini
  App surface).

(Each later conduit phase re-runs the full checklist in its own Plan; this audit covers MED0 only.)
