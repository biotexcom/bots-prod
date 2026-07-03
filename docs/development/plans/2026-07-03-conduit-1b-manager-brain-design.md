# Conveyor-1b — manager brain (plumbing) — design

> Date: 2026-07-03 · Status: DESIGN · Phase: Conveyor-1b (medtrack conduit).
> Foundation (sole source of truth for cross-cutting decisions):
> `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` (§3 brain-as-conductor,
> §4 brains, §5 machinery, §9 data, §10 capture). This per-phase design is thin and references it.
> English-only (owner rule 2026-07-03). Prior phase: Conveyor-1a COMPLETE (vision + capture + storage).

## 1. Problem

**Context.** The conduit's manager side needs a brain wired the same uniform way as the lab side, so
the later producer phase (1c) can hang tools off it cleanly. Today the manager's normalizer is wired
the OLD way — two hardcoded `ClaudeProcessManager` subclasses — while `lab-operator` already runs on
the `SurfaceConfig` registry. 1b closes that gap and does two small carried cleanups. **1b changes
NOTHING a manager can see and ships NO DB migration** — it is invisible plumbing.

Scope was cut with the owner (2026-07-03, this session) to **Option B**: the `call_bot.managers` split
and the partner registry move OUT of 1b to the phase that first READS them (`lab_partners` → 1c;
`doctor_partners`/`nurses`/`doctor_nurse` → Conveyor-2). Rationale: in 1b the manager brain is
tool-less, so nothing reads partner tables; splitting the live-auth table before any reader exists is
high blast-radius churn (see the read-site inventory below) for zero 1b value, and half of it
(doctor/nurse) is speculative until Conveyor-2. The foundation end-state (§9, full split) is
unchanged — only the build *order* is refined; foundation §17 build-map already assigns the
`managers` split to "Conveyor-1" broadly, not to 1b specifically, so this is not a foundation change.

**Decision drivers.**
- **Behaviour-neutral** — the live Potential pipeline (≈20 normalizer flow handlers) must behave
  byte-for-byte the same after 1b: same brain, same model (Opus), same memory, same output.
- **Low blast-radius** — do not disturb the production auth table (`call_bot.managers`) or the ≈20
  flow files that inject the two normalizer Dishka keys.
- **Uniform machinery** — the manager brain constructed from a `SurfaceConfig` row exactly like
  `lab-operator`, so 1c adds tools/gate by extension, not rewrite.
- **YAGNI** — build partner tables at their first reader, not speculatively.
- **Type-safety at the 1a seams** — the new `LlmProvider`/`FileSource`/`FileCategory` StrEnums are
  currently passed as raw `str`; type the boundaries (owner-proposal #2).

**Success criteria.**
- The regular + treatment normalizers are constructed from a `SurfaceConfig` builder and their
  surfaces (`MANAGER_ANALYSES`, `TREATMENT`) are registered — same construction pattern as
  `build_lab_operator_config`; full suite green with no behavioural test change.
- `ai/common/rules/conductor.md` exists (content authored + owner-reviewed here); it is NOT yet
  attached to any brain (that is 1c).
- `FileRecord.category`/`.source`, `LlmUsageRecorder.record(...)` and the vision-layer `surface`
  parameter are enum-typed; no DB churn; suite green.

**Out of scope (recorded here + in the hand-off).**
- Splitting `call_bot.managers`; building `lab_partners` → **Conveyor-1c**.
- `doctor_partners` / `nurses` / `doctor_nurse` → **Conveyor-2**.
- The manager's MCP tools (`send_to_lab`, `link_by_passport`, `set_switch_program`, …), attaching
  `conductor.md` to the brain, rewriting the 🧪 producer surface, any button/UX change → **1c+**.
- Any user-visible change, any DB migration, any deploy (big-bang, foundation §17).

## 2. Decision

Two decisions were settled with the owner this session; both are recorded, not re-litigated:

1. **Split strategy = Option B** (§1). The `managers` split rides to 1c/Conveyor-2 with its first
   reader; 1b ships no migration. (Options A "full split now" and C "defer `lab_partners` too" were
   weighed; B is the minimal-risk cut that still lands the foundation end-state incrementally.)
2. **Manager brain identity = the existing normalizer.** The foundation's `manager-operator`
   (surface `MANAGER_ANALYSES`) IS today's `potential-normalizer` brain, which over the conduit gains
   tools — NOT a new parallel brain. So 1b registers the existing brain under the two surfaces and
   creates **no** new `ai/surfaces/manager-operator/` folder. This avoids a second empty brain and a
   needless repoint of the ≈20 flow handlers.

The remaining work is mechanical (refactor + one doc + type-cleanup) — no ≥3-option matrix needed.

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | Add a `build_normalizer_config(surface, brain_dir, pool)` builder; register `MANAGER_ANALYSES` + `TREATMENT`; build the two normalizer managers FROM the config (behaviour-identical) | `libs/llm/engine/normalizer_surface.py`, `apps/potential/providers/normalizer.py` |
| 2 | Author `conductor.md` (shared dirigent method); **not attached** to any brain in 1b | `ai/common/rules/conductor.md` (new) |
| 3 | Enum-type the 1a seams: `FileRecord.category`/`.source`; `LlmUsageRecorder.record` provider/surface/purpose; new `LlmPurpose`; thread `Surface` through the vision read path | `libs/models/enums.py`, `libs/files/model.py`, `libs/files/capture.py`, `libs/files/repo.py`, `libs/llm/usage.py`, `libs/vision/gemini_reader.py`, `libs/vision/claude_reader.py`, `libs/llm/engine/document_reader.py`, `libs/llm/mcp/tools/read_file.py`, `libs/providers/llm_usage.py`/`vision.py` (call sites) |
| 4 | Update the one drift-lock that this refactor trips + add the builder/registration tests (see §4.1) | `tests/apps/potential/providers/test_normalizer_provider.py`, `tests/libs/llm/engine/test_normalizer_surface.py`, + vision tests that assert `surface=str` (§4.3) |
| 5 | Knowledge-sync: sync the 3 specs the refactor makes stale + the read-file spec for the enum seam | `docs/system/libs/llm/engine/surfaces.md`, `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md`, `docs/system/apps/potential/llm-normalization.md`, `docs/system/libs/llm/mcp/tools/read-file-service.md` |
| 6 | Carry (proposal #7): re-run PyCharm diagnostics on the 1a diff if the IDE MCP is available | — (verification step, no file) |

## 4. Detail

### 4.1 Normalizer unification onto `SurfaceConfig` (change 1)

**Target pattern** = `apps/lab/providers/intake.py` (already builds a `ClaudeProcessManager` FROM a
`SurfaceConfig`). Today `apps/potential/providers/normalizer.py` hardcodes the two managers with inline
literals (`cwd`, `brain_dir`, `disallowed_tools=DENY_ALL_FS`, `model=MODEL_OPUS`,
`session_store=RedisSessionStore(r, surface="norm")`). We move those literals into a builder.

**New builder** in `normalizer_surface.py`:
```python
def build_normalizer_config(
    *, surface: Surface, brain_dir: str, claude_pool: ClaudePool
) -> SurfaceConfig:
    """The manager's normalizer surface (foundation §4/§5). Opus text
    reasoning; per-UI-language output; no SDK built-ins (it has no hands in
    1b); MEMORY on (one Redis session per manager-person). Used for both
    MANAGER_ANALYSES (regular) and TREATMENT (treatment) — identical wiring
    today; the two are distinct surfaces so 1c can gate their tools apart."""
    return SurfaceConfig(
        surface=surface,
        brain_dir=brain_dir,
        output_language=None,          # per UI lang (normalizer flips ru/uz)
        tools="",                      # no SDK built-ins
        pool=claude_pool,              # == DEFAULT_POOL (behaviour preserved)
        memory=True,                   # session store on
        memory_namespace="norm",       # NEW field (see below) — one memory per manager
        model=MODEL_OPUS,              # named constant → the Opus lock stays greppable
        disallowed_tools=DENY_ALL_FS,
    )
```
**`SurfaceConfig` gains one field** (Gemini review F2 + self-review #4 — a real unification gap):
`memory_namespace: str | None = None`. Today the "norm" namespace lives as a literal in the provider,
so the config does NOT fully declare the surface's behaviour — a smell once a 3rd memory surface
appears. Move it into the config: the two normalizer surfaces set `memory_namespace="norm"` (shared —
one memory per manager-person); `lab-operator`/`document-reader` keep the default `None` (they are
`memory=False`, no impact). The provider then builds `RedisSessionStore(r, surface=cfg.memory_namespace)`
when `cfg.memory` — the namespace is config-driven, not hardcoded. (Existing configs get the defaulted
field → backwards-compatible; the `test_normalizer_surface.py` field assertions add the new field.)
Notes preserving behaviour exactly:
- **Pool.** The injected `ClaudePool` provided by `ClaudePoolProvider.default_pool` returns the
  module-global `DEFAULT_POOL` — the same object the managers already use via the
  `pool: ClaudePool = DEFAULT_POOL` default. So passing the injected `ClaudePool` is byte-identical.
- **`max_turns`.** The normalizer relies on the `ClaudeProcessManager` default `max_turns=3`.
  `SurfaceConfig` carries no `max_turns` field; constructing from the config keeps the default → 3
  preserved. (No new field needed.)
- **Session store / memory namespace.** Both managers share ONE memory (one memory per
  manager-person). The shared `"norm"` namespace now lives in `SurfaceConfig.memory_namespace` (above);
  the provider builds `RedisSessionStore(r, surface=cfg.memory_namespace)` when `cfg.memory`. Both
  surfaces use `"norm"` → the shared-memory contract is preserved AND now config-declared.
- **`common`.** Stays `()` — the normalizer does not include `messaging.md` today, and `conductor.md`
  is NOT attached in 1b. No change.

**Provider rewrite** (`normalizer.py`) — the two providers now:
1. `cfg = build_normalizer_config(surface=Surface.MANAGER_ANALYSES, brain_dir=settings.potential_normalizer_project_path, claude_pool=claude_pool)` (resp. `Surface.TREATMENT`);
2. `if cfg.surface not in SURFACES: register_surface(cfg)` (idempotent guard, like lab/vision);
3. construct **its own** existing subclass — `NormalizerProvider` → `NormalizerProcessManager`,
   `TreatmentNormalizerProvider` → `TreatmentNormalizerProcessManager` (the two distinct Dishka keys
   are unchanged) — from `cfg` fields + `session_store=RedisSessionStore(r, surface=cfg.memory_namespace)`;
   `yield` then `stop_all()`.

**The two Dishka keys stay.** `NormalizerProcessManager` / `TreatmentNormalizerProcessManager` remain
as thin subclasses (markers) so the ≈20 flow handlers that inject them and
`NormalizerKillMiddleware(manager_types=(...,))` are UNTOUCHED. The unification is purely *how the
provider builds them*, not *what type flows resolve*.

**DI note (not a new-surface violation).** DI §15 "a new LLM surface adds its own subclass + provider
file" governs ADDING a surface. 1b adds none: `NormalizerProvider` + `TreatmentNormalizerProvider`
ALREADY coexist in `apps/potential/providers/normalizer.py` today (auto-discovered by
`get_all_providers()` scanning the module, not the filename). This is a behaviour-neutral REFACTOR of
those two existing providers to build from `SurfaceConfig`; no file is split or added.

**Why register a surface nothing reads yet.** Registration puts the manager brain in the same
`SURFACES` registry as `lab-operator` (the unification goal) and is the seam 1c extends (its
`ToolContext(surface=MANAGER_ANALYSES)` + tool gating). It is idempotent and cheap. No consumer reads
`SURFACES[MANAGER_ANALYSES]` in 1b — that is expected.

**Tests — behaviour tests unchanged, but ONE drift-lock trips + two additions (verified against the
suite, not assumed):**
- **BREAKS → must re-point:** `tests/apps/potential/providers/test_normalizer_provider.py::test_both_providers_wire_opus`
  asserts `normalizer.py` source contains `model=MODEL_OPUS` **exactly twice**. After the refactor the
  Opus choice moves INTO the builder, so `normalizer.py` no longer greps that. **Preserve the intent,
  not the letter:** the builder uses the named `MODEL_OPUS` constant (not a bare `"opus"`) so the Opus
  guarantee stays greppable, and the drift-lock re-points to assert (a) `build_normalizer_config` in
  `normalizer_surface.py` pins `model=MODEL_OPUS`, and (b) both providers call `build_normalizer_config`.
  The Opus safety guarantee ("all normalization on Opus") must not be able to silently regress.
- **UNAFFECTED (confirmed):** `test_treatment_opus_injection_driftlock.py` and
  `test_normalizer_lifecycle_driftlock.py` grep the FLOW files + `text_input_cli.py` /
  `normalizer_kill.py` / handlers `__init__.py` — none of which 1b touches (the two Dishka keys + flow
  injections stay). The other three tests in `test_normalizer_provider.py` construct managers directly
  and still pass (subclasses stay; base default sonnet; can-run-opus).
- **ADD:** in `test_normalizer_surface.py`, a unit test that `build_normalizer_config` yields the
  expected `SurfaceConfig` (surface, brain_dir, memory=True, model=MODEL_OPUS, tools="", DENY_ALL_FS,
  output_language=None) and that resolving both providers registers `MANAGER_ANALYSES` + `TREATMENT`
  idempotently and both share the `"norm"` memory namespace.

### 4.2 `conductor.md` — the shared dirigent method (change 2)

A NEW shared rule in `ai/common/rules/` — a **method of reasoning**, not a brain and not a tool. It is
authored now and **attached to the manager brain in 1c** (when the brain gets hands); no surface
includes it in 1b. It must NOT overlap `messaging.md` (compose/clean/translate/confirm) or
`purchase-control.md` (money) — it is only *how an operator decides what the target set is and what to
do next*. House-style: thin, imperative, English, closed reasoning frame. Draft for owner review:

```markdown
# Conductor — how an operator reasons

You are a conductor, not a button translator. Nobody tells you the next action — you work it
out. Your inputs arrive in labelled blocks that are for REASONING ONLY, never echoed back:
ROLE (who handed this to you), HISTORY (this girl's current cycle), STATE (her card now),
INPUT (what just arrived). Every time, in this order:

1. **See the target set.** From STATE and your surface's rules, work out what the COMPLETE set
   SHOULD be for this girl at this point — her program, her stage. Reason it out; there is no
   fixed script.
2. **Compare with history.** Hold that target against HISTORY and STATE: what is already done,
   what is still missing, and — above all — what CONTRADICTS the chronology.
3. **Act or ask — one thing.** If you can act, act through your own tools. If something is
   missing or unclear, ask ONE focused question — the single most important gap — and name the
   exact HISTORY fact behind it. Never an interrogation.
4. **When unsure, ask; never invent.** You know only what your rules and these blocks say.
   Ambiguous input, or input that contradicts HISTORY → ask. Never guess a "reasonable"
   reading, never add a fact that is not there.
5. **Let the person see and undo — confirm what is ambiguous or irreversible.** Never commit
   something the person cannot see and correct. Present anything ambiguous, or anything that
   leaves your surface, for confirmation first; where your surface treats an input as
   unambiguous (a recognized form), commit it and acknowledge visibly instead of asking.
   Correcting and cancelling stay open. You advise; the person decides.
6. **Never let the person get stuck.** If a hard rule blocks what they ask, do not just refuse.
   Question them closely on WHY, then let it through ONLY when your tool records the
   justification (an event with its flag) — code keeps the invariant, you judge the reason.

Your surface supplies the concrete target set, the tools that are your hands, and the language.
This file is only the method.
```
The three buttons themselves (`[✅ confirm] [✏️ edit] [◀ cancel]`) are rendered by CODE (the flow
framework keyed on the brain's output shape: clarification `❓` → re-ask/cancel; final text → the
confirm keyboard), not emitted by the brain; step 5 states only the METHOD principle (confirm the
ambiguous/irreversible; auto-commit an unambiguous recognized artifact with a visible acknowledgment —
so it also fits the built lab-operator, which auto-slots a recognized analysis form and gates safety at
the single end-of-panel "collected" approval), and the message-specific confirm mechanics stay in
`messaging.md` (no duplication). Owner reviews this text before Execute writes the file. **Wiring (1c):** attach
`conductor.md` to the manager brain AND retrofit it onto `lab-operator` in the same manager↔lab phase
(so foundation §4 "all operators include it" holds within Conveyor-1), deduping each brain's own method
wording against it; doctor includes it in Conveyor-2.

### 4.3 Enum-typing the 1a seams — owner-proposal #2 (change 3)

Purely type-level; `StrEnum` is a `str` subclass → **zero DB churn**; pass `.value` at the asyncpg
param boundary (matching `manager_repo` `role.value`), coerce to the enum when READING a row.

- **`FileRecord`** (`libs/files/model.py`): `category: FileCategory`, `source: FileSource`.
  `file_record_from_row`: `category=FileCategory(row["category"])`, `source=FileSource(row["source"])`
  — the coercion becomes the validation gate (a bad DB value fails loud, which is correct for our own
  data). `capture.py`: `category=FileCategory.UNCLASSIFIED.value` (was the literal `"unclassified"`);
  `source` already flows as a `FileSource` — insert keeps `.value`. `repo.py` insert `source` param
  typed `FileSource`, passes `.value`.
- **`LlmUsageRecorder.record`** (`libs/llm/usage.py`): signature
  `record(*, provider: LlmProvider, surface: Surface, ..., purpose: LlmPurpose)`; the INSERT passes
  `provider.value, surface.value, …, purpose.value`. Callers (`gemini_reader._record_usage`) pass
  `provider=LlmProvider.GEMINI` (drop the `.value`), `surface=<Surface>`, `purpose=LlmPurpose.VISION`.
- **New `LlmPurpose`** in `libs/models/enums.py`:
  ```python
  class LlmPurpose(StrEnum):
      """Why an LLM call was made. Stored as text in call_bot.llm_usage.purpose."""
      VISION = "vision"
  ```
  (Only value in use today; extensible per future surface.)
- **Thread `Surface` through the vision read path** so `record(surface=Surface)` receives a real enum
  instead of a re-parsed string: `document_reader.read(surface: Surface)`,
  `gemini_reader.read/_record_usage(surface: Surface)`, `claude_reader.read(surface: Surface)`, and
  `read_file.py:48` → `surface=ctx.surface or Surface.DOCUMENT_READER` (a `Surface`, was
  `ctx.surface.value if ctx.surface else "document_reader"`). `logger.info(surface=…)` renders the
  StrEnum's value unchanged. This is a contained (~4 vision-layer files) and is the honest way to type
  `record`'s `surface` (the alternative — `Surface(surface_str)` at the boundary — re-parses and is
  uglier). **Test impact:** the recorder-arg tests switch string literals → enum members; and the lab
  vision-bank tests (`tests/apps/lab/test_vision_bank.py`, `test_video_vision_bank.py`) must be checked
  for a hard-coded `surface="..."` / `.read(surface=<str>)` expectation and updated to the enum (they
  exercise `read`, whose `surface` param is now typed). Only `gemini_reader` calls `record` (the Claude
  fallback records NO usage — hand-off), so the recorder change has ONE call site.

### 4.4 Knowledge-sync — specs made stale by the refactor (change 5)

The construction change is invisible to managers but DOES change the developer-facing wiring, so per
the process knowledge-sync gate these specs are drafted here and finalized @Execute:
- `docs/system/libs/llm/engine/surfaces.md` — the surface-registry spec: add `MANAGER_ANALYSES` +
  `TREATMENT` rows (one brain, two surfaces) built via `build_normalizer_config`.
- `docs/system/apps/potential/normalizer/potential-normalizer-lifecycle.md` +
  `docs/system/apps/potential/llm-normalization.md` — the normalizer is now constructed from a
  `SurfaceConfig` (was two inline-literal providers); the two Dishka keys + Opus + `"norm"` memory are
  unchanged — say so explicitly.
- `docs/system/libs/llm/mcp/tools/read-file-service.md` — the `surface` parameter is now `Surface`
  (was `str`) end-to-end.
No **manager-facing** behaviour changes → **no manager-skill (`dev-manager-skill`) update**; the only
ai-brain artifact is `conductor.md` (§4.2), authored here. `test_docs_system_structure.py` is a
structure drift-lock — edits to existing spec files do not add/remove files, so it stays green (confirm
at Execute).

### 4.5 Carry — proposal #7 (change 6)

Re-run `mcp__ide__getDiagnostics` (PyCharm) on the 1a diff during 1b `/lint` if the IDE MCP is
available; if unavailable again, note it and continue (ruff + mypy still gate).

## 5. Grill results

**Pre-mortem — "3 months on, 1b broke something; why?"**
1. *The normalizer behaves differently after the refactor.* Mitigation: the builder reproduces every
   arg (pool == `DEFAULT_POOL`, `max_turns=3` default, memory `surface="norm"`, model opus, `tools=""`,
   `DENY_ALL_FS`); a behaviour test on a real flow (unchanged) plus a `build_normalizer_config` unit
   test guard it. ACCEPT (verified arg-by-arg in §4.1).
2. *`register_surface` raises on a double register* (two providers, or app re-init in tests).
   Mitigation: the `if cfg.surface not in SURFACES` guard, same as lab/vision. ACCEPT.
3. *Enum coercion `FileCategory(row["category"])` raises on a legacy/None DB value and breaks a read
   path.* Mitigation: the `files` table is NEW in 1a and NOT deployed — there is NO legacy data to be
   incompatible with (database.md §19 backwards-read is about cross-deploy schema change; here neither
   schema nor deployment exists yet). 1a is the only writer, always `"unclassified"` + a valid
   `FileSource`. A bad value SHOULD fail loud (our own controlled enum) — a silent fallback (Gemini F3)
   would MASK corruption, which is worse. ACCEPT fail-loud. **Forward-compat discipline** (normal
   StrEnum rule): the later Gemini-Flash classifier writes the other `FileCategory` members — any new
   value must be added to the enum BEFORE a writer emits it (add-member-first), so a reader never meets
   an unknown value. Note for Execute: confirm `category`/`source` are NOT NULL in the 1a migration.
4. *Threading `Surface` misses a call site → a `str`/`Surface` mypy break or a wrong-typed log.*
   Mitigation: mypy is the gate; the path is short (read_file → document_reader → gemini/claude
   reader → recorder). ACCEPT.
5. *Registering `MANAGER_ANALYSES` now conflicts with 1c when it wires tools.* Mitigation: the SURFACES
   registry (construction config) is orthogonal to the MCP gate (Surface enum + tool allowlist); 1c
   extends, does not re-register. ACCEPT.

**Red-team.** *Concurrency:* the two providers register at APP-scope resolution; the `not in SURFACES`
guard + single-process/single-worker (main.md) means no register race. *Bad input:* no new user input
path. *Partial failure:* no new external I/O. *Naming:* `MANAGER_ANALYSES` is narrower than what the
regular normalizer covers (all non-treatment tracks) — accepted as a foundation-locked enum name
(owner confirmed keep; renaming = churn for nil gain).

**Inversion (what guarantees failure?).** Changing which brain/model/memory the flows resolve; adding a
DB migration; attaching `conductor.md` to a tool-less brain. We do none of these.

**Prerequisite feasibility.** No owner-side/external setup — pure in-repo refactor. No dependency on
GCP/Meta/etc.

## 6. Self-review

Checked: no duplication (single builder for both surfaces; `conductor.md` scoped away from
`messaging.md`/`purchase-control.md`); no bottleneck/SPOF added; §1–§4 consistent (B + identity
decision threaded through scope, changes, detail); every 1b outcome covered (unify, doc, enums,
carry); the one real assumption — pool identity — was VERIFIED in code (`ClaudePoolProvider.default_pool`
returns `DEFAULT_POOL`), not assumed. Relocation/decision-reversal sweep: the split-order change is
reflected in §1/§7 here and will be swept into the hand-off "Conveyor-1 SPLIT" section at session end
(1b loses the split; 1c gains `lab_partners`; doctor/nurse → Conveyor-2). No stale contradictory
reference introduced in this doc.

## 7. Out of scope

- `call_bot.managers` split + `lab_partners` (→ 1c); `doctor_partners`/`nurses`/`doctor_nurse`
  (→ Conveyor-2). Foundation §9 end-state unchanged — only build order refined (foundation §17
  already scopes the split to Conveyor-1 broadly).
- Manager MCP tools, attaching `conductor.md`, rewriting 🧪, any button/UX change (→ 1c+).
- Any user-visible behaviour change, any DB migration, any deploy (big-bang, §17).
- The `MANAGER_ANALYSES` naming (foundation-locked; owner chose keep).
