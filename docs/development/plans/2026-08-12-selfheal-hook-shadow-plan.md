# selfheal-hook-shadow — plan

Zero-context TDD plan for design `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md`
(READ IT IN FULL FIRST — every §4 signature is a contract the tests below pin).
Hand-off: `docs/development/handoff/selfheal-hook-shadow.md`.

---

## 1. Context briefing

### What this phase builds

The selfheal machine can repair every open-door artifact kind except HOOKS: they park,
because (a) a hook that reads its own process context is not proven by a scenario battery
(`process.md` §Hard boundaries, LIVE-FIRE, repair 258) and (b) verifiers reject hook diffs
for steps the fixer structurally cannot perform. This phase installs a SHADOW LADDER: a
fixed candidate is installed as a full bundle BESIDE the still-enforcing live hook; on every
real firing both run on the same live input and process topology; only the OLD one decides;
exit codes are compared and logged; promotion `shadow → warn → enforce` is automatic on
clean real-traffic windows; ONE undeclared disagreement disables the candidate on the spot.

### Stack + architecture

- Estate side: POSIX bash under Claude Code CLI hooks (`.claude/hooks/*.sh`), wired by
  `.claude/settings.json` (READ-ONLY forever — this phase never touches it).
- Engine side: Python 3.13, asyncpg over the separate `selfheal` Postgres DB, structlog,
  synchronous `subprocess` driven through `asyncio.to_thread` (the house pattern —
  `worktrees.py` module docstring).
- Layering (`python-layered-architecture`, Layered default): the conductor orchestrates,
  `engine/*.py` modules own one concern each, `store.py` is the ONLY DB writer
  (D29-C2 sanitize choke point). Nothing new subclasses anything; new units are pure
  functions + frozen dataclasses (`python-design-patterns` §Decision Framework 1/4).

### READ FIRST (in this order)

1. `docs/development/plans/2026-08-11-selfheal-hook-shadow-design.md` — the spec.
2. `docs/system/tooling/selfheal.md` — the shipped machine this extends.
3. `.claude/rules/selfheal.md` (the ruler + doors table) · `.claude/rules/process.md`
   (§Hard boundaries — LIVE-FIRE) · `.claude/rules/testing.md` (§1 the ONE test command,
   §28 the tests/ mypy ratchet) · `.claude/rules/database.md` §15-18 (migrations).
4. `.claude/skills/harden-skill/hooks.md` — the hook repair contract (exit codes, fail-closed
   law, the scenario battery's RED definitions).
5. Seams, in full: `tooling/selfheal/engine/hook_repair.py` · `batteries.py` · `worktrees.py` ·
   `repair_queue.py` · `launchers.py` · `conductor.py` (`_run_workload`, `_attempt_repair`,
   `_verify_and_land`) · `store.py` · `checker.py` · `model.py` · `seed_estate.py`.

### Global constraints (exact values)

| Constraint | Value | Source |
|---|---|---|
| Hook wire timeout | 5 s per hook | `.claude/settings.json` (every registration) |
| Candidate run cap | `timeout 2` | design §4.1 |
| Measured live-path budget | old ≤0.062 s + candidate ≤2 s + ~0.05 s dispatcher ≈ 2.2 s < 5 s | measured 2026-08-12, §Clarify C3 |
| Fast-path cost | 0.44 ms/hook (fork-free stanza) | measured 2026-08-12, §Clarify C3 |
| Event-log line | < 1024 bytes (PIPE_BUF is 4096 — `getconf PIPE_BUF /`) | design §4.3 |
| Promotion rung | ≥7 days AND ≥50 firings AND 0 `disagree` AND ≤3 errors AND intended share ≤0.20 | design §4.7 |
| Max live shadows | 4 | design §4.7 |
| Max shadow age | 8 weeks | design §4.7 |
| Ruff | line-length 88 · C901 10 · PLR0912 12 · PLR0913 8 · PLR0915 50 | `pyproject.toml:75-105` |
| File cap | 1000 lines — a HOUSE norm here, not a gate: the ratchet scans `SCAN_ROOTS = ("apps", "libs")` only (`tooling/dry/common/paths.py:6`), so nothing under `tooling/` is mechanically capped (that is why the 1426-line `conductor.py` is neither red nor allowlisted) | `tooling/dry/size_ratchet.py:29` + `paths.py:6`, measured 2026-08-12 |
| mypy | `apps libs main.py` at ZERO; every file THIS phase writes is `/lint`-clean; `mypy tests/` total ≤ 26 | `testing.md` §Mypy scope + §28 |
| Test command | `uv run pytest tests/` (the ONE command) | `testing.md` §1 |

### Skill audit trail (§2)

READ IN FULL:
- `python-idioms` — every line of the new Python (guard clauses, `dict.get` defaults, EAFP,
  `str.removeprefix`, no mutable defaults, `isinstance` over `type()`).
- `error-handling-patterns` — narrow catches, `raise X from e`, log-OR-raise, minimal try
  scope, no bare `except Exception` outside the batch boundary the conductor already owns.
- `structured-logging` — one `structlog.get_logger(__name__)` per module, snake_case event
  names, structured kwargs never f-strings, `*_started`/`*_completed` pairing.
- `python-testing-strategies` — TDD, `@pytest_asyncio.fixture`, mock at the boundary, one
  concept per test, no sleeps.
- `python-layered-architecture` — placement of the two new engine modules; Protocol at the
  consumer; the pure/impure split.
- `python-design-patterns` — start with functions; frozen dataclasses over classes with
  state; enum + dict dispatch for the stage machine; no Strategy class for ≤2 options.
- `async-python-patterns` — `asyncio.to_thread` for every subprocess/filesystem call inside
  the conductor's event loop (contextvars copy — the reason `to_thread` beats
  `run_in_executor`); no bare `create_task`.
- `postgres-patterns` — migration 008 shape (`$1` params, `timestamptz`, CHECK rebuilt not
  edited), asyncpg exception classes.
- `test-quality` — the rung evaluator is real business logic (arithmetic over a window):
  parametrized boundary tests at each threshold, both sides.
- `dry` (SKILL.md + all 14 `cards-*.md` shards + `docs/system/dry-registry.md`) — see the
  catalog ledger below.
- `harden-skill/hooks.md` + `harden-skill/spec-template.md` — the hook repair contract and
  the doc template T15 syncs with.

SKIPPED, with proof (each grep was RUN 2026-08-12; the hits are classified, not waved away):
- `telegram-features` / `mock-telegram-server` / `telegram-webapp` / `fastapi-patterns` —
  the phase touches no bot handler, no Telegram API method, no HTTP route.
  `grep -rnE 'aiogram|fastapi' tooling/selfheal .claude/hooks` returns 20 lines and NOT ONE
  is an import or a call: they are a skill NAME in `seed_estate.py:56`'s rot-tier list,
  package SUBJECTS in `versions.py:196,199` (the fact sheet reads PyPI), prose inside a
  `seed_repairs.py:213` red-evidence string, and gitignored copies under
  `tooling/selfheal/backups/skills/**` (home-skill snapshots, not code).
- `redis-patterns` — same shape: `grep -rni redis tooling/selfheal` returns 124 lines, all
  either the `redis-patterns` skill name, a `versions.py` fact-sheet subject, or a backup
  snapshot; `grep -rn "^import redis\|^from redis" tooling/selfheal` returns nothing, and
  the phase stores state in files and Postgres only.
- `docker-patterns` / `docker-networking-images` — no deployment artifact changes.
- `python-performance` — the one hot path (the stanza) is BASH, and it was measured
  directly rather than reasoned about (§Clarify C3); no Python hot path is added.
- `ios-telegram-style` / `webapp-*` / `js-*` / `vanilla-js-modern` / `mobile-form-ux` — no
  frontend file is touched.
- `tighten-types` / `try-except` — Execute-time audit skills, run on the code written
  (`dev-execute`), not Plan-reading skills.

### Catalog check (REUSE-CATALOG ledger)

cards read: `cards-doctor.md`, `cards-lab.md`, `cards-libs.md`, `cards-libs-flows.md`,
`cards-libs-flows-brain.md`, `cards-libs-flows-confirm.md`, `cards-libs-llm.md`,
`cards-libs-models.md`, `cards-libs-repositories.md`, `cards-libs-rooms.md`,
`cards-libs-telegram.md`, `cards-libs-telegram-rooms.md`, `cards-libs-vision.md`,
`cards-potential.md`, plus `docs/system/dry-registry.md`.
symbol shards grepped: none — `docs/system/dry-symbols/` indexes `apps/*` + `libs/*` only
(`ls docs/system/dry-symbols/` = ad_telegram · call_bot · doctor · lab · libs · potential ·
qa), and this phase changes NO file under `apps/`, `libs/` or `webapp/`.
Concept grep over every shard + the registry
(`grep -inE 'shadow|candidate|promotion|ladder|hook|bundle|dispatch|exit code|agree|disagree|quarantin|jsonl|event log|battery|estate'`)
returned only name-collision noise. Nearest neighbour: `libs.llm.hooks.claim_guard`
(`cards-libs-llm.md`) — NOT reused: it is an Agent-SDK `Stop`/`PostToolUse` seatbelt INSIDE a
`claude -p` brain turn (it blocks a Stop when the reply claims an action no tool performed);
this phase's subject is a Claude Code CLI `PreToolUse` gate's own process, a different
runtime, a different event family and a different failure mode. Second-nearest:
`libs.flows.observer_proposals` (a raise→fate ledger) — NOT reused: it is a Postgres table of
BRAIN proposals bound to Telegram surfaces, importable only from bot code; the shadow ledger
is a `.git`-local JSONL written by bash with no DB and no bot import.
Reuse probe: the design's run of 2026-08-11 covers this phase's concepts verbatim
(`uv run python -m tooling.dry.probe.reuse_probe "hook shadow runner lib, shadow candidate
install, promotion ladder shadow warn enforce, agree disagree event log journal, auto revert
disable quarantine flag, streak evaluation judge, staged rollout advisory mode" --area
tooling/selfheal --area .claude/hooks` → `Duplicate families in the probed areas: 0`).
Plan introduces no component the design's probe did not cover, so no re-run is owed.
REUSED (not rewritten): `batteries.judge_hook_change` / `run_battery` / `load_manifest`
(the judge), `worktrees.restamp_config_manifest` / `validate_diff_scope` /
`cherry_pick_into_master`, `repair_queue.grant_roots` / `conflict_paths`,
`store.SelfhealStore` (the only writer), `launchers._FRESHNESS_LINE`'s block pattern,
and the `.claude/hooks/lib-checkout-claim.sh` estate pattern (a sourced hook lib + a journal
in the COMMON git dir + a mode ladder).

### Out of scope (do NOT touch)

`.claude/settings.json` and hook WIRING · the six info/lifecycle hooks (`session-start.sh`,
`skill-eval.sh`, `pre_compact_snapshot.sh`, `session_start_compact_restore.sh`,
`checkout-claim-session-start.sh`, `checkout-claim-session-end.sh`) · the three libs
(`lib-checkout-claim.sh`, `lib-config-sha.sh`, `lib-git-classify.sh`) as SHADOW subjects ·
the unwired `commit-ledger-gate.sh` · the OOM cause (repair 803) · ф7's skills merge ·
owner-frozen limits · bot code (`apps/`, `libs/`, `webapp/`) · deploy / `main` merge.

---

## 2. Norms & Safeguards

**Naming** (dry §3 «Naming is the search key»): `hook_shadow_dispatch` (the ONE public bash
function) · `shadow_lane_for` (map value→value: manifest+path → bool) · `build_candidate_hooks_dir`
(build a surface) · `evaluate_rung` (guard/validate shape) · `validate_bundle` ·
`parse_shadow_event` · `run_shadow_leg`. Every new public Python symbol is typed; no `Any`.

**Closed sets are typed, never bare `str`:**
- `ShadowStage = StrEnum{SHADOW="shadow", WARN="warn"}` — the two on-disk stages.
- `ShadowVerdict = Literal["agree","intended","disagree","cand_error","cand_timeout"]`.
- `RepairStatus.SHADOWING = "shadowing"` (StrEnum member + migration 008 CHECK, per
  `model.py`'s own contract).
- `AttemptStatus` Literal gains `"shadowing"`.
- `SkipReason` Literal gains `"shadow_cap"`.
- `ParkReason = Literal["disagreement","superseded","insufficient_traffic","battery_red"]`.
- Constant collections are `frozenset`; new data shapes are `@dataclass(frozen=True,
  slots=True)`; absence is `| None`, never a sentinel string.

**Invariants that must never break** (each has a NAMED task step realizing it):

| # | Invariant | Realized by |
|---|---|---|
| I1 | The shadow can never BLOCK or BREAK a session: any lib problem before stdin is read falls through to the original body; after stdin is read the OLD result is authoritative | T1 steps 3-5, battery-shadow §1/§7/§9 |
| I2 | A hook under `set -e`/`set -u` FALLS THROUGH, never dies | T2 step 2 (`\|\| true`), battery-shadow §2 |
| I3 | The fast path consumes NO stdin and forks NO process | T2 step 2, battery-shadow §1 |
| I4 | Synthetic (battery/sweep/settle/probe) traffic NEVER reaches the real-traffic log | T3 (both halves), battery-shadow §3 |
| I5 | The live hook file is never edited by a shadow-lane fixer | T10 step 4 (mechanical landing refusal) |
| I6 | Only the CONDUCTOR writes `old_sha`/`installed_at`/`stage_since`, re-stamps the config sha and flips a stage | T10 step 5, T8 |
| I7 | Raw hook input never enters the event log; quarantine files are foreign-file reads | T1 step 6, T8 step 5 |
| I8 | `lib-hook-shadow.sh` never rides its own ladder | T2 step 1 (`shadow:false` in the manifest) + T6 (a bundle may not CARRY the dispatcher — Execute 2026-08-12) + T15 (house rule in the spec) |
| I9 | Every battery stays GREEN against the installed set at EVERY rung and after the swap | T7's TAG-PIN contract + T16's scenarios |

**Logging** — every new Python path emits structured events at INFO with `run_id` bound
(the conductor binds it) plus `hook=` and `repair_id=`:
`shadow_leg_started` / `shadow_leg_completed` · `shadow_events_ingested` ·
`shadow_disabled` · `shadow_promoted` · `shadow_enforced` · `shadow_parked` ·
`shadow_admit_started` / `shadow_admit_completed` · `shadow_install_stamped` ·
`shadow_log_rotated` · `shadow_cap_reached`. Every `*_started` has its `*_completed`
(park-wide pairing guard: `tests/test_rule_guards_drift.py::test_flow_log_events_are_paired_started_completed`).
Failures log at ERROR with `logger.exception` (they run outside the bot process; the
conductor's own `logger.exception` at the batch boundary is the forwarding path).

**Errors** — no new exception hierarchy: the engine leg is a conductor step guarded like every
other close-out leg (its failure marks the run `failed`, never masks the repair loop). Narrow
catches only: `OSError`, `json.JSONDecodeError`, `KeyError`, `ValueError`, `asyncpg.PostgresError`.
Never `except Exception` outside the existing conductor boundary.

**Bash house style** — `set -uo pipefail` INSIDE the lib's function, snapshot-restored, never
at its top level (Execute amendment 2026-08-12 — see T1 step 2); every `$(...)` quoted; `[ ]` not `[[ ]]`
except where a regex is needed; every failure path documented in a comment as either
"feature absent → degrade" or "tooling broken → fail closed" (`hooks.md` §Fail-closed law).

---

## 3. Clarify log — every ambiguity and its resolution

Nothing below is left open.

**C1 — The decision-hook set is 12 files, not 13.** Design §3 row 2 says «13 gates: the 8
Bash-matcher PreToolUse hooks + `require-harden-marker.sh`, `selfheal-write-gate.sh`,
`checkout-claim-guard.sh`, `require-agent-model-tag.sh`, `config-change-watchman.sh`».
`checkout-claim-guard.sh` is BOTH one of the eight Bash-matcher hooks AND named again (it is
wired TWICE, on `Bash` and on `Edit|Write|NotebookEdit` — `.claude/settings.json`), so the
union is 12 FILES. **Resolution — the enumerated set (verified against `.claude/settings.json`
2026-08-12):** `block-git-push.sh` · `block-dangerous-git.sh` · `require-selfverify.sh` ·
`dev-ledger-gate.sh` · `block-commit-on-reviewer-worktrees.sh` · `require-selfcheck-stamp.sh` ·
`checkout-claim-guard.sh` · `rules-gate.sh` (Bash) + `require-harden-marker.sh` ·
`selfheal-write-gate.sh` (Edit|Write) + `require-agent-model-tag.sh` (Agent) +
`config-change-watchman.sh` (ConfigChange). One hook, one stanza, one manifest flag; the
`tool` field on each event tells the two `checkout-claim-guard.sh` surfaces apart.

**C2 — `shadow: true|false` gates the REROUTE, not only the stanza.** Design §3 row 6 says a
`kind='hook'` fixer «no longer edits the live hook», unconditionally. Applied literally that
would make the six info/lifecycle hooks, the three libs and the unwired
`commit-ledger-gate.sh` — all explicitly OUT of scope (design §1) — permanently unrepairable:
the reroute would demand a bundle the ladder refuses to install for them. **Resolution:** the
manifest's `shadow` flag is the ONE predicate (`shadow_lane_for`), read by the lease, the
prompt footer, `battery_admits`, the landing refusal and the merge stamp. `shadow: false`
⇒ the CURRENT direct-edit flow is byte-identical to today.

**C3 — The stanza's exact form is fixed by measurement, not taste.** Two facts, both proven
on this machine 2026-08-12 (probe transcript in the ledger):
(a) **RED:** a hook carrying `set -euo pipefail` whose dispatcher RETURNS non-zero (every
fall-through past the bundle check) exits **1** without the `|| true` — the gate silently
stops gating. With `|| true` it correctly returns 2 on its block case. `set -e`'s
`&&`-list exemption covers the SOURCE failing, not the function after the final `&&`.
(b) **Cost:** the `$(dirname -- "$0")`/`$(basename …)` form measured **12.4 ms** per hook
invocation (3 forks); the parameter-expansion form **0.44 ms**. With 8 Bash-matcher hooks per
Bash tool call that is **99 ms vs 3.5 ms of pure tax on every tool call in every session** —
driver (g) («per-session overhead near zero when nothing is shadowed») decides it.
**Resolution — the LITERAL stanza (copy exactly; ≤88 cols):**
```bash
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
_hook_shadow_name=${0##*/}; _hook_shadow_name=${_hook_shadow_name%.sh}
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "${0%/*}/shadows/$_hook_shadow_name" ]; then
  . "${0%/*}/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0" || true
fi
```
`${0%/*}` degrades SAFELY when `$0` carries no `/` (it then equals `$0`, the `-d` test is
false, the hook falls through and no shadow ever runs) — pinned by battery-shadow §10.

**C4 — A battery scenario for a CHANGED behaviour is a TAG PIN, never a bare new-behaviour
assertion.** A scenario asserting the NEW outcome is RED against the installed OLD hook, and
the design's own machinery would then punish it twice: `settle_landed_hook` re-judges the
INSTALLED set right after the merge and would `git revert` the install commit, and
`sweep_all_batteries` would open a `battery_sweep_red` row every Saturday. Conditioning on
"is this the candidate?" cannot work either — after the enforce swap the bundle is gone while
the new behaviour is live. **Resolution:** every deliberately changed branch emits
`HOOK_SHADOW_INTENDED: <tag>` on stderr, gated on `HOOK_SHADOW_EXEC` (so a real firing of the
installed hook never prints it), and its scenario branches on the tag:
```bash
# TAG PIN <tag> — green against the old hook, the candidate overlay and the
# post-swap hook alike; the ONE shape a changed-behaviour scenario may take.
err=$(HOOK_SHADOW_EXEC=1 bash "$HOOKS_DIR/<hook>.sh" <<<"$declared_case" 2>&1 >/dev/null)
rc=$?
if grep -q 'HOOK_SHADOW_INTENDED: <tag>' <<<"$err"; then
  [ "$rc" = "<new_rc>" ] && <assert the NEW observable>
else
  [ "$rc" = "<old_rc>" ] && <assert the OLD observable>
fi
```
plus a NEGATIVE control asserting the tag does NOT fire on the neighbouring case (design
§4.4's «proving it fires exactly on its declared case»). A tag whose change does NOT move the
exit code (a message rewording) is still emitted, for the pin — but is NOT listed in
`shadow.json.expected_divergences`, so an unexpected exit-code move on that branch is still
an undeclared `disagree` and still kills.

**C5 — A shadow repair's probe is `--admit`, never a bare battery run.** Design §4.11
prescribes `cmd: bash tooling/selfheal/batteries/battery-c.sh` (457) and
`…/battery-git-guards.sh` (719). MEASURED 2026-08-12: both are GREEN on the current tree
(`battery-c exit=0 … ALL PASS`, `battery-git-guards exit=0 … ALL PASS`). A `cmd:` probe that
is already green on the unfixed tree trips `conductor._attempt_repair`'s vacuous-probe
pre-check (`conductor.py:1019-1046`) and parks the row `waiting` with `probe_vacuous` WITHOUT
burning an attempt — all three pilots would die before the first fixer ran.
**Resolution:** the shadow lane's probe is
`cmd: uv run python -m tooling.selfheal.engine.shadow --admit .claude/hooks/<hook>.sh`,
which exits non-zero with «no candidate bundle» pre-fix (RED) and 0 once the bundle validates
AND the battery is green against the overlay (GREEN). One implementation, two consumers:
`battery_admits` calls the same `admit_candidate()` with MASTER's battery file (the
authoritative judge, `batteries.py` rule 1), the probe calls it from the worktree so the
fixer's own new scenarios actually run — deliberate, and stated in the fixer footer.

**C6 — `selfheal-write-gate.sh` must learn the shadow lease, or every shadow fixer is blocked
on its first write.** The gate licenses `"$DECLARED" | "$DECLARED"/* | tests/* | others/*`
(`selfheal-write-gate.sh:50-52`), all DERIVED from the DB row. A bundle lives at
`.claude/hooks/shadows/<hook>/**` and the battery at `tooling/selfheal/batteries/<file>` —
both outside. **Resolution:** two additional arms, still DERIVED from `$DECLARED` (the DB
stays the source of truth — never an env-supplied lease, which would let a caller widen it):
the bundle dir named after `basename $DECLARED .sh`, and the ONE battery `manifest.json` maps
that hook to. The gate stays permissive about `$DECLARED` itself (it is a LEASE gate); the
LANDING check is what mechanically refuses the live hook (I5).

**C7 — Batteries export `HOOK_SHADOW_SKIP=1` themselves, on top of `run_battery`'s env.**
Design §4.8 puts the variable only in `batteries.py::run_battery`. That leaves the HAND-run
path open — and hand runs are the common case: every `cmd: bash
tooling/selfheal/batteries/battery-*.sh` probe rerun and every owner/session invocation would
write synthetic `agree` events into the real-traffic log and inflate the promotion streak
(the exact battery≠live-fire confusion this phase cures). **Resolution:** both halves. A
battery is synthetic traffic BY DEFINITION, whoever starts it, so each of the seven battery
scripts exports it at the top; `run_battery`'s env keeps it as the belt for the engine paths.
`battery-shadow.sh` is the ONE exception — it manages the variable per scenario.

**C8 — A killed shadow does NOT feed breaker leg B.** `retro._QUALITY_FAILURES` counts rows
`status='reverted'` or `outcome='recurred'`. A disabled candidate parks `waiting`, so it never
counts. That is deliberate and stays: the kill is the mechanism WORKING — the candidate never
decided anything, nothing on master was wrong, and nothing was reverted. Recorded here so a
later reader does not "fix" it into a breaker trip.

**C9 — Disable REMOVES the bundle in its own commit; it does not `git revert`.** Design
§4.5-1 says «`revert_commit` the install commit, remove the bundle» — the two are
contradictory (a revert already removes it) and a revert would CONFLICT with the conductor's
own later `shadow.json` stamp commit. **Resolution:** `git rm -r .claude/hooks/shadows/<hook>`
+ one commit + a config-sha re-stamp (the bundle's `.sh` files are inside
`lib-config-sha.sh`'s recursive glob). The disable FLAG is the safety property and it already
took effect at write time, park-wide; the commit is housekeeping, so a failed commit is
logged at ERROR and the row parks `waiting` anyway.

**C10 — The Saturday leg is SPLIT across the doors gate.** Design §4.5 places the whole leg
«after the battery sweep (step 3b), before the repair loop», but the sweep runs BEFORE
`_run_workload`'s doors + owner-claim gates (`conductor.py:788-795`) and the leg's
disable/promote/enforce steps COMMIT TO MASTER. **Resolution:** two named steps —
**3c (ungated, tokenless, no git writes):** ingest `events.jsonl`, record metrics, rotate the
log. **8a (inside the doors + owner-claim gates, immediately before `plant_decoys`):**
disable processing → promotion → enforce swap → expiry → quarantine prune. Every other
master-writing step in this engine already sits behind those gates.

**C11 — `did_something` must count shadow transitions.** `_Tally.did_something` gates the
report flag on `planned + skipped + demoted + sweep_findings`. A Saturday whose ONLY work was
promoting a shadow would close with the flag DOWN, and the transition's cleared
`meta.reported_at` would never reach the owner. **Resolution:** `_Tally.shadow_transitions`
joins the sum.

**C12 — a shadow install counts in `tally.done`.** The honest remainder is
`planned = done + skipped + demoted + open`; a `shadowing` row belongs to none of the other
three, so leaving it out breaks the arithmetic the owner reads. It counts in `done`, and
`meta.shadowed` (a run-meta counter) carries the distinction.

**C13 — `shadow.json` carries `stage_since`.** The rung window is «≥ N days since the LAST
transition» (design §4.5-3); after a `shadow → warn` flip, `installed_at` no longer answers
that. `stage_since` is written at install and rewritten at every stage flip. Both are
conductor-owned (I6).

**C14 — Two engine modules, one folder.** A single `shadow.py` forecasts ~900 lines at this
repo's comment density. The 1000-line cap is NOT mechanically enforced here (the ratchet
scans `apps` + `libs` only — see the constraints table), so this is a HOUSE-NORM decision,
not a gate forcing our hand: the same move that produced `hook_repair.py` («Extracted from
`conductor.py` to keep it under the 1000-line cap») and the same pure/impure seam every other
engine module keeps. `shadow_bundle.py` (PURE: models, validation, overlay, event parsing,
the rung evaluator — no DB, no git, no subprocess, so its tests need neither) +
`shadow.py` (the Saturday leg, the battery judge, the CLI). Same owner-approved folder, no
new package, no new top-level dir (design §3 footer).

**C15 — `archive.py` and `has_live_sweep_finding` learn `shadowing`.** `archive.py:41` keeps
the transcript of every UNFINISHED repair (`open`,`waiting`,`proposal`) — a mid-ladder row is
unfinished by definition and its fixer transcript must survive the two weeks the ladder runs.
`store.py:660`'s `has_live_sweep_finding` guards against a duplicate sweep row while one is
still live — a sweep finding that entered the shadow lane is still live.

**C16 — the harden marker and the config re-stamp ride EVERY hook-touching commit.**
`require-harden-marker.sh` gates `.claude/hooks/**`, so Execute writes
`others/harden/marker.md` (target · date · docs-fetch · form) BEFORE its first hook edit; and
`tests/test_selfheal_guards.py::test_settings_and_hooks_match_owner_approved_sha` goes RED the
moment any hook byte changes, so every such task ends with
`bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256` + `git add`.

---

## 4. Task graph

```
T1 lib-hook-shadow.sh + battery-shadow.sh + manifest row        (no deps)
T2 the stanza x12 + manifest shadow: flags + drift-lock          (T1)
T3 HOOK_SHADOW_SKIP=1: run_battery env + 7 battery scripts       (T1)
T4 migration 008 + status wiring (model/store/checker/archive)   (no deps)  [P with T1]
T5 EngineLimits shadow knobs + drift-lock                        (no deps)  [P with T1]
T6 shadow_bundle.py — models, validation, overlay                (T1, T5)
T7 shadow_bundle.py — event parse + evaluate_rung                (T6)
T8 shadow.py — admit_candidate + the CLI                         (T6)
T9 shadow.py — the Saturday leg                                  (T4,T5,T7,T8)
T10 conductor wiring (3c + 8a + tally + meta)                    (T9)
T11 hook-repair reroute (shadow_lane_for, admits, stamp)         (T4,T8)
T12 lease widening (queue + worktrees + grants + shadow_cap)     (T11)
T13 selfheal-write-gate.sh shadow arms + battery-c scenarios     (T2,T3)
T14 launchers._SHADOW_BLOCK fixer + verifier footers             (T11)
T15 seed_estate.py excludes shadows/** + guard                   (no deps)  [P]
T16 rule + spec sync (process.md, selfheal.md, system spec)      (T1..T15)
T17 pilot re-equips 457 / 719 / 776 + journal                    (T16)
```

`[P]` = truly independent, may run in any order relative to the tasks it is marked against.
T4 and T5 touch no file T1 touches. T15 touches only `seed_estate.py` + one guard test.
**T1 and T2 are two tasks but ONE commit** — the lib alone reds
`test_every_hook_file_is_wired` until at least one hook names it (measured; T1 step 6).

---

## 5. Tasks

### T1 — `lib-hook-shadow.sh`: the dispatcher, and its own judge

**Files**
- CREATE `.claude/hooks/lib-hook-shadow.sh`
- CREATE `tooling/selfheal/batteries/battery-shadow.sh`
- EDIT `tooling/selfheal/batteries/manifest.json` (one entry)
- EDIT `.claude/approved-config.sha256` (re-stamp, C16)

**Interfaces**

```
hook_shadow_dispatch <hook-file-path>
  consumes: stdin (the hook's JSON payload) — ONLY on the live path
  produces: on the live path, EXITS the process with the OLD hook's exit code after
            replaying its stdout and stderr byte-for-byte; otherwise RETURNS (any status)
            with stdin untouched, and the caller's `|| true` swallows the status.
  env in:   HOOK_SHADOW_INNER (set => never dispatch) · HOOK_SHADOW_SKIP (same)
  env out:  the inner runs get HOOK_SHADOW_INNER=1; the candidate additionally
            HOOK_SHADOW_EXEC=1
```

**TDD steps**

1. Write `tooling/selfheal/batteries/battery-shadow.sh` FIRST, in the house shape
   (`battery-git-guards.sh` is the model: `set -uo pipefail`, `here`/`root`/`HOOKS_DIR`,
   a `check()` helper, a `/var/tmp/battery-shadow-$$` sandbox with a cleanup trap, a final
   `ALL PASS` / `N FAILED` + exit 0/1). It builds its OWN throwaway hooks dir under the
   sandbox — it must NEVER install anything into `.claude/hooks/`. Scenarios:
   1. no bundle → the hook body decides, stdin arrives INTACT, and no file is created under
      the sandbox's git-common dir (the fast path touches nothing);
   2. **SPLIT IN TWO at Execute 2026-08-12 — as written this scenario did not pin what its
      Definition of Done claims.** `2a` the hook carries `set -euo pipefail` and the lib is
      MISSING → the body still decides (exit 2 on its block case); PROVEN not to be the
      C3(a) RED: a failing `.` is not the LAST command of the `&&` list, so `set -e` exempts
      it, and 2a passes with the `|| true` removed. `2b` IS the C3(a) RED and the only pin of
      the trailing `|| true`: the same `set -euo pipefail` hook against a STUB lib whose
      `hook_shadow_dispatch` RETURNS 1 — the last command of the list — must still block
      (exit 2); with the `|| true` removed it exits **1**, a non-blocking status, i.e. the
      gate silently stops gating. A stub is correct here: the subject is the STANZA the 12
      hooks carry, which must stay safe against any future return, and the lib as shipped
      returns 0 on every fast path;
   3. `HOOK_SHADOW_SKIP=1` with a live bundle → no event line is written;
   4. replay fidelity: with a live bundle, the dispatcher's stdout, stderr and exit code are
      byte-identical to the same payload run with `HOOK_SHADOW_INNER=1` (compare with `cmp`);
   5. agreement: old 0 / candidate 0 → one event line, `"verdict":"agree"`;
   6. declared divergence: candidate exits 2 and prints `HOOK_SHADOW_INTENDED: demo-tag`,
      `shadow.json` lists `demo-tag` → `"verdict":"intended"`, NO `.disabled` file;
   7. undeclared divergence: same divergence with the tag REMOVED from `shadow.json` →
      `"verdict":"disagree"`, `<hook>.disabled` exists, a `disagree-*.json` quarantine file
      exists, and the OLD exit code is still what the session sees;
   8. after the flag exists, the next firing writes NO new event (the candidate stops
      running) and the hook still decides;
   9. candidate hangs → `"verdict":"cand_timeout"` within ~2 s, no `.disabled` file, old
      decides; candidate exits 3 with no tag → `"verdict":"cand_error"`, no `.disabled`;
   10. `$0` with no `/` (invoked as `bash gate.sh` from its own dir) → falls through, no
       event;
   11. NO RECURSION: one firing writes EXACTLY one event line;
   12. the event line is < 1024 bytes and contains no substring of the raw input (feed a
       payload containing the literal `SECRETVALUE` and grep the log for it);
   13. `jq` absent from PATH with a live bundle → falls through, hook still decides, no
       event (feature-absent degrade, never a block);
   14. **option leak (added at Execute 2026-08-12, see step 2):** a hook that sources the lib,
       takes a fast-path return (a live bundle whose `<hook>.disabled` flag is set) and THEN
       references an unguarded variable still reaches its own decision — the lib must not
       leave `set -u`/`pipefail` armed in the caller.
   Run: `bash tooling/selfheal/batteries/battery-shadow.sh` → EXPECT FAIL
   (`battery-shadow: N FAILED`, exit 1) — the lib does not exist yet.
2. Write `.claude/hooks/lib-hook-shadow.sh`. Structure (one public function, helpers
   prefixed `_hook_shadow_`):
   - **Shell options are set INSIDE `hook_shadow_dispatch` and restored on every return —
     NEVER at the lib's top level.** AMENDED AT EXECUTE 2026-08-12 (the plan as written said
     «`set -uo pipefail` at the top, NEVER `set -e` (a sourced lib must not arm the caller)»
     — its own reason condemns its own instruction: `.` runs in the CALLER's shell, so a
     top-level `set -u` arms the caller just as `set -e` would). PROVEN: a gate sourcing a
     lib whose top level runs `set -uo pipefail`, then referencing one unguarded variable,
     died with `SOME_OTHER_UNSET: unbound variable` and **exit 1** instead of reaching its own
     decision — the same silent-degating shape as the C3(a) RED, and a direct violation of
     invariant I1. This is not a theoretical path: after a `disagree` kill the bundle stays on
     disk with `<hook>.disabled` set until Saturday removes it, so for up to a week EVERY
     firing of that hook takes a fast-path return AFTER the source. The form:
     `local _opts; _opts=$(set +o); set -uo pipefail; …; eval "$_opts"` before returning
     (`set +o` prints a restore script for exactly the caller's option set). `set -e` is never
     used at all. Pinned by battery-shadow §14.
   - FAST-PATH returns (each `return 0`, so the caller's `&& … || true` is a no-op):
     `HOOK_SHADOW_INNER`/`HOOK_SHADOW_SKIP` set; `jq` absent; the bundle dir missing; the
     candidate file `<bundle>/<name>.sh` missing; the common git dir unreadable; the
     `<hook>.disabled` flag present; `shadow.json` unreadable or its `stage` not
     `shadow`/`warn`.
   - COMMON GIT DIR: `git -C "${0%/*}" rev-parse --path-format=absolute --git-common-dir`
     (verified 2026-08-12 to return the MAIN checkout's `.git` from both the main checkout
     and a linked worktree — the one home the disable flag must have, design §5-5).
   - LIVE PATH: `_dir=$(mktemp -d)` with a `trap` cleanup; `cat > "$_dir/in"` (stdin read
     ONCE); OLD: `HOOK_SHADOW_INNER=1 bash "$hook" < "$_dir/in" > "$_dir/o.out" 2> "$_dir/o.err"`,
     capture `$?`; CANDIDATE: `HOOK_SHADOW_INNER=1 HOOK_SHADOW_EXEC=1 timeout 2 bash "$cand"
     < "$_dir/in" > "$_dir/c.out" 2> "$_dir/c.err"`, capture `$?`.
   - VERDICT (design §4.4): equal codes → `agree`; candidate exit 124 → `cand_timeout`;
     candidate exit ≥126 or a non-{0,2} code → `cand_error`; otherwise unequal codes with a
     `HOOK_SHADOW_INTENDED: <tag>` line in `c.err` whose `<tag>` (first 64 chars) is in
     `shadow.json.expected_divergences[].tag` → `intended`; else `disagree`.
   - ONE `disagree` → `touch "<common>/hook-shadow/<hook>.disabled"` and write
     `<common>/hook-shadow/disagree-<utc>-<hook>.json` holding the input and both outputs.
   - EVENT: build with `jq -cn --arg …` (valid JSON + escaping for free) and append with
     `>> events.jsonl` (O_APPEND); fields exactly as design §4.3 —
     `ts, hook, stage, old_exit, cand_exit, verdict, tag, cand_ms, input_sha, tool, sid`.
     `input_sha` = first 12 hex of `sha256sum < in`. `tool` = `.tool_name` from the input,
     accepted only as `[A-Za-z]{0,32}`; `sid` = `.session_id`, only `[0-9a-fA-F-]{0,64}`;
     `tag` truncated to 64 chars. NEVER the raw input (I7). The whole write is
     `|| true` — a logging failure is swallowed (design §4.1).
   - WARN-STAGE VISIBILITY: on a non-`agree` verdict at stage `warn`, if `o.out` is EMPTY
     print exactly one line `{"systemMessage": "⚠️ hook-shadow (warn): <hook> <verdict>"}`
     (the `checkout-claim-guard.sh:57` advisory precedent — the ONLY thing on stdout), else
     print the same sentence to stderr. Stage `shadow` is always silent.
   - REPLAY: `cat "$_dir/o.out"`; `cat "$_dir/o.err" >&2`; `exit "$old_rc"`.
   - FAIL-CLOSED, the one case: the hook file itself is unreadable AFTER stdin was consumed →
     `echo "BLOCKED - hook-shadow: cannot re-exec $hook (fail-closed)" >&2; exit 2`.
   Run: `bash tooling/selfheal/batteries/battery-shadow.sh` → EXPECT PASS
   (`battery-shadow: ALL PASS`, exit 0).
3. Add the manifest row (keep the file's alphabetical key order):
   `".claude/hooks/lib-hook-shadow.sh": {"battery": "battery-shadow.sh", "scenarios": 16,
   "shadow": false}` — `shadow:false` IS invariant I8 in mechanical form. (13 → 16 at
   Execute: scenario 14, the option-leak pin, plus the 2a/2b split.)
4. `chmod +x` both new files (drift-lock
   `test_every_registration_resolves_to_an_executable_file` covers registrations; the house
   keeps every hook executable).
5. Re-stamp: `bash .claude/hooks/lib-config-sha.sh > .claude/approved-config.sha256`.
6. **T1 and T2 land in ONE commit — measured, not hedged.** Probed 2026-08-12: with
   `lib-hook-shadow.sh` present and NO stanza anywhere,
   `tests/test_hook_wiring_drift.py::test_every_hook_file_is_wired` FAILS (the lib is
   registered in no `settings.json` and its name appears in no `.claude/**` file — the
   manifest lives under `tooling/`, outside that test's corpus); with the stanza in a SINGLE
   hook it PASSES. So: do NOT commit at the end of T1. `git add` T1's files, run T2, and
   commit both together at T2 step 7. (The tree was restored after the probe; `git status`
   clean.)
7. Stage only: `git add .claude/hooks/lib-hook-shadow.sh
   tooling/selfheal/batteries/battery-shadow.sh tooling/selfheal/batteries/manifest.json
   .claude/approved-config.sha256`

**Definition of Done** — `bash tooling/selfheal/batteries/battery-shadow.sh` prints
`battery-shadow: ALL PASS` and exits 0; scenario 2 fails if the `|| true` is dropped from the
stanza used in its fixture; a payload containing `SECRETVALUE` produces an event line of
`< 1024` bytes with no `SECRETVALUE` substring anywhere under `hook-shadow/events.jsonl`.

**Risk / rollback** — the highest-blast-radius file in the estate (a bug breaks 12 gates at
once). Mitigated by the fail-open law (I1) plus the fact that nothing SOURCES the lib until
T2. Rollback: `git revert` this commit; with no stanza installed the lib is inert.

---

### T2 — the dispatch stanza in all 12 decision hooks + its drift-lock

**Files** — EDIT each of the 12 hooks named in C1; EDIT
`tooling/selfheal/batteries/manifest.json` (add `"shadow": true|false` to EVERY entry);
EDIT `tests/test_selfheal_guards.py`; EDIT `.claude/approved-config.sha256`.

**TDD steps**

1. Add to `tests/test_selfheal_guards.py`:
```python
_SHADOW_MARKER = "# hook-shadow dispatch (selfheal-hook-shadow; drift-locked"


def test_every_shadow_hook_carries_the_dispatch_stanza() -> None:
    """A `shadow: true` hook with no stanza never runs its candidate.

    Design §4.2 grill 7 (stanza rot): the manifest flag is the ground truth of
    which hooks the ladder may shadow, so a hook that claims the flag and lacks
    the marker is a silently dead shadow — the engine's install-time refusal
    would catch it later, this catches it now.
    """
    import json

    raw = json.loads(
        (_REPO_ROOT / "tooling/selfheal/batteries/manifest.json").read_text(
            encoding="utf-8"
        )
    )
    flagged = sorted(p for p, e in raw["batteries"].items() if e.get("shadow"))
    assert len(flagged) == 12, f"the decision-hook set moved: {flagged}"
    missing = [
        path
        for path in flagged
        if _SHADOW_MARKER not in (_REPO_ROOT / path).read_text(encoding="utf-8")
    ]
    assert missing == [], (
        "a `shadow: true` hook has no dispatch stanza — its candidate would "
        "never run:\n" + "\n".join(missing)
    )


def test_every_manifest_entry_declares_its_shadow_flag() -> None:
    """No entry may be silent about it — an absent flag reads as false and
    would quietly make a decision hook unshadowable."""
    import json

    raw = json.loads(
        (_REPO_ROOT / "tooling/selfheal/batteries/manifest.json").read_text(
            encoding="utf-8"
        )
    )
    silent = sorted(p for p, e in raw["batteries"].items() if "shadow" not in e)
    assert silent == [], "manifest entries with no `shadow` flag:\n" + "\n".join(silent)
```
   Run: `uv run pytest tests/test_selfheal_guards.py -k shadow` → EXPECT FAIL
   (`KeyError`/assert — no entry carries a `shadow` flag yet).
2. Paste the C3 stanza VERBATIM into each of the 12 hooks, immediately after the header
   comment block and after any `set -…` line, before the first executable statement.
   Verified placements: `block-git-push.sh` after line 10 · `block-dangerous-git.sh` after
   line 7 · `require-selfverify.sh` after line 10 · `dev-ledger-gate.sh` after line 12 ·
   `block-commit-on-reviewer-worktrees.sh` after line 9 · `require-selfcheck-stamp.sh` after
   line 5 · `checkout-claim-guard.sh` after line 12 (`set -u`) · `rules-gate.sh` after line
   12 · `require-harden-marker.sh` after line 22 · `selfheal-write-gate.sh` after line 21 ·
   `require-agent-model-tag.sh` after line 5 · `config-change-watchman.sh` after line 19
   (`set -uo pipefail`). NOTHING ELSE in these files changes.
3. Add `"shadow": true` to those 12 manifest entries and `"shadow": false` to the other 11
   (`lib-hook-shadow.sh` from T1 already has it) — 23 entries total.
   Run: `uv run pytest tests/test_selfheal_guards.py -k shadow` → EXPECT PASS.
4. Re-stamp the config sha; run the FULL battery set against the installed hooks —
   `for b in tooling/selfheal/batteries/battery-*.sh; do echo "== $b"; bash "$b" >/dev/null
   || echo "RED $b"; done` → EXPECT exactly ONE `RED` line, `battery-b.sh`, and it must fail
   on scenario 4 ONLY (the pre-existing rot of §8's baseline, repair 817). Any other red, or
   a second failing scenario inside battery-b, is the stanza's doing: the stanza must be
   invisible to every existing scenario.
5. LIVE-FIRE probe (`process.md` §Hard boundaries — MANDATORY for this hook class, and the
   stanza reads `$0`, i.e. its own process context): in THIS session, after the stanza is
   installed, run a real `git status` through Bash (fires all 8 Bash-matcher hooks) and a
   real Edit into `others/` (fires the Edit|Write pair) and record in the ledger that both
   completed normally with no stray output. Then install a THROWAWAY bundle for
   `block-dangerous-git.sh` whose candidate is a verbatim copy, run a real
   `git log --oneline -1` through Bash, and confirm ONE `"verdict":"agree"` line landed in
   `$(git rev-parse --path-format=absolute --git-common-dir)/hook-shadow/events.jsonl` —
   then delete the throwaway bundle and the log. Quote both outcomes in the ledger. A green
   battery WITHOUT this probe is NOT DONE.
6. `uv run pytest tests/` → EXPECT PASS (§8's baseline: the one pre-existing
   `test_skill_size_drift` failure and nothing else).
7. Commit T1 + T2 together (see T1 step 6):
   `git commit -m "feat(selfheal): the hook-shadow dispatcher, its battery, and the dispatch
   stanza in the 12 decision hooks"`

**Definition of Done** — all 8 batteries green against the installed set; the two new guards
pass; the live-fire probe recorded ONE `agree` event for the throwaway bundle and zero events
once it was removed; `git diff --stat` shows exactly 6 added lines per hook file and nothing
else.

**Risk / rollback** — a stanza typo breaks 12 gates. Mitigated by step 4 (the full battery
sweep is exactly the estate's own regression suite) and step 5. Rollback: `git revert`.

---

### T3 — synthetic traffic never reaches the real-traffic log

**Files** — EDIT `tooling/selfheal/engine/batteries.py::_base_env`; EDIT the 7 existing
battery scripts (`battery-b.sh`, `battery-c.sh`, `battery-checkout-claim.sh`,
`battery-compaction.sh`, `battery-gates.sh`, `battery-git-guards.sh`, `battery-info.sh`);
EDIT `tests/tooling/selfheal/engine/test_batteries.py`.

**TDD steps**

1. Add to `tests/tooling/selfheal/engine/test_batteries.py`:
```python
def test_run_battery_marks_its_traffic_synthetic(tmp_path: Path) -> None:
    """Grill finding 2: a battery executes INSTALLED hooks with fake stdin, so
    without this flag every battery run, the weekly sweep and settle_landed_hook
    would write synthetic agreements into the real-traffic log and inflate the
    promotion streak — the exact battery-is-not-live-fire confusion this phase
    cures."""
    script = tmp_path / "tooling/selfheal/batteries/echo-env.sh"
    script.parent.mkdir(parents=True)
    script.write_text(
        '#!/usr/bin/env bash\nprintf "%s" "${HOOK_SHADOW_SKIP:-unset}"\n',
        encoding="utf-8",
    )
    result = run_battery(
        repo_root=tmp_path,
        entry=BatteryEntry(hook_path="x", battery="echo-env.sh", scenarios=1),
        hooks_dir=tmp_path / ".claude/hooks",
    )
    assert result.output.strip() == "1"
```
   Run: `uv run pytest tests/tooling/selfheal/engine/test_batteries.py -k synthetic` →
   EXPECT FAIL (`assert 'unset' == '1'`).
2. In `_base_env`, beside the existing `env.pop("HOOKS_DIR", None)`, add
   `env["HOOK_SHADOW_SKIP"] = "1"` with a comment naming grill finding 2.
   Run the same test → EXPECT PASS.
3. Add `export HOOK_SHADOW_SKIP=1` to each of the 7 battery scripts, immediately after their
   `set -uo pipefail` line, with the one-line comment
   `# a battery is SYNTHETIC traffic whoever starts it — never a real-traffic shadow event`.
   (`battery-shadow.sh` is deliberately NOT edited — it manages the variable per scenario.)
4. Run all 8 batteries → EXPECT the §8 baseline exactly: `battery-b` red on scenario 4
   only (repair 817), every other battery green.
5. `uv run pytest tests/tooling/selfheal/` → EXPECT PASS.
6. Re-stamp the config sha? NO — battery scripts live under `tooling/`, outside
   `lib-config-sha.sh`'s governed set (`find .claude/hooks -type f -name '*.sh'`). Verify with
   `bash .claude/hooks/lib-config-sha.sh` matching `.claude/approved-config.sha256` unchanged.
7. Commit: `git commit -m "fix(selfheal): battery traffic never pollutes the shadow log"`

**Definition of Done** — the new test passes; a hand-run
`bash tooling/selfheal/batteries/battery-c.sh` with a live throwaway bundle installed writes
ZERO lines to `events.jsonl` (verify by hand once, quote in the ledger).

---

### T4 — migration 008 and the `shadowing` status wiring

**Files** — CREATE `tooling/selfheal/db/migrations/008_hook_shadow.sql`; EDIT
`tooling/selfheal/model.py`, `tooling/selfheal/store.py`, `tooling/selfheal/checker.py`,
`tooling/selfheal/archive.py`; EDIT `tests/tooling/selfheal/test_migrate.py`,
`tests/tooling/selfheal/test_store.py`, `tests/tooling/selfheal/test_checker.py`.

**Interfaces**
```
RepairStatus.SHADOWING = "shadowing"
AttemptStatus = Literal["open", "fixed", "reverted", "waiting", "shadowing"]
AttemptResult.__post_init__:  commit_sha  allowed on {"fixed", "shadowing"}
                              verdict green requires status in {"fixed", "shadowing"}
                              verdict red  forbids  status in {"fixed", "shadowing"}
```

**TDD steps**

1. Bump `_MIGRATION_FILES = 7` → `8` in `tests/tooling/selfheal/test_migrate.py:23`
   (BLAST-GREP hit: it is the fresh-DB inventory count).
   Run: `uv run pytest tests/tooling/selfheal/test_migrate.py` → EXPECT FAIL
   (`assert 7 == 8`).
2. Add to `tests/tooling/selfheal/test_store.py`:
```python
async def test_a_shadowing_row_keeps_its_commit_and_its_green_verdict() -> None:
    """A landed candidate is neither fixed nor failed: the ATTEMPT succeeded
    (a green verdict, a real commit) while the REPAIR has not (the ladder still
    rides). The one-directional guards must admit exactly that shape."""
    result = AttemptResult(
        attempts=1,
        status="shadowing",
        run_id=1,
        tokens=0,
        cost_usd=0.0,
        verdict="green",
        commit_sha="deadbeef",
    )
    assert result.status == "shadowing"


def test_a_red_verdict_still_cannot_claim_the_shadow_status() -> None:
    with pytest.raises(ValueError, match="red verdict"):
        AttemptResult(
            attempts=1,
            status="shadowing",
            run_id=1,
            tokens=0,
            cost_usd=0.0,
            verdict="red",
        )
```
   Run → EXPECT FAIL (`ValueError: commit_sha only lands on a fixed repair`).
3. Write `tooling/selfheal/db/migrations/008_hook_shadow.sql`, the drop-and-re-add shape of
   005/006 (`database.md` §18 — a CHECK is REBUILT, never edited):
```sql
-- selfheal-hook-shadow §4.9: a repair whose candidate is LIVE on the shadow
-- ladder is neither launchable nor fixed — not `open` (the queue would relaunch
-- it), not `fixed` (nothing is repaired until the enforce swap), not `waiting`
-- (nothing is parked). It gets its own honest in-between status.
ALTER TABLE repairs DROP CONSTRAINT chk_repairs_status;
ALTER TABLE repairs ADD CONSTRAINT chk_repairs_status CHECK (status IN
    ('open', 'fixed', 'reverted', 'waiting', 'proposal', 'closed', 'decoy',
     'shadowing'));
```
4. Add `SHADOWING = "shadowing"` to `RepairStatus` (with the design citation comment);
   widen `AttemptStatus`; widen the three `AttemptResult.__post_init__` guards to the
   `{"fixed", "shadowing"}` sets, keeping the messages one-directional.
   Run steps 1-2's tests → EXPECT PASS. Run
   `uv run pytest tests/tooling/selfheal/test_model_sql_sync.py` → EXPECT PASS (the enum and
   the CHECK move together — that guard is the reason both edits are in ONE task).
5. Widen the four SQL status sets, each with a one-line reason comment:
   - `checker.py:70` `_LEASED_ARTIFACT_IDS` → `('open', 'waiting', 'shadowing')`
     («a hook mid-ladder is unfinished work on that artifact — a rot row would double-queue
     it»);
   - `store.py:634` `mark_report_shown` → add `'shadowing'` to the status IN-list
     («a stage transition clears `reported_at`, so the row must be re-stampable»);
   - `store.py:660` `has_live_sweep_finding` → add `'shadowing'` (C15);
   - `archive.py:41` `_UNFINISHED_WITH_TRANSCRIPT` → add `'shadowing'` (C15).
6. Add to `tests/tooling/selfheal/test_checker.py`:
```python
async def test_a_shadowing_repair_leases_its_artifact(
    selfheal_pool: asyncpg.Pool, tmp_path: Path
) -> None:
    """A candidate riding the ladder for two weeks must not collect a fresh rot
    row every Saturday — the lease covers `shadowing` exactly as it covers
    `open` and `waiting`."""
```
   (Arrange one artifact + one `shadowing` repair with an expired passport; act:
   `run_checker`; assert zero new rows for that artifact.)
   Run → EXPECT FAIL before step 5's `checker.py` edit, PASS after.
7. `uv run pytest tests/tooling/selfheal/` → EXPECT PASS.
8. Commit: `git commit -m "feat(selfheal): migration 008 — the shadowing status"`

**Definition of Done** — a fresh DB applies 8 migrations; `test_enum_matches_sql_check`
passes for `RepairStatus`; a `shadowing` row is invisible to `fetch_open_repairs`
(status filter is `open` — verify by reading `_SELECT_QUEUE`, no code change needed) and
invisible to `retro._UNSTAMPED` (`status='fixed'`, no change needed).

**Risk / rollback** — a migration is one-way (`database.md` §18: never edit an applied one).
Rollback is a NEW migration. Blast radius is nil while nothing writes the status yet.

---

### T5 — the shadow ladder's knobs

**Files** — EDIT `tooling/selfheal/engine/limits.py`; EDIT
`tests/tooling/selfheal/engine/test_limits.py`.

**TDD steps**

1. Add to `test_limits.py`:
```python
def test_shadow_ladder_knobs_are_engineering_defaults() -> None:
    # Engineering picks born with the selfheal-hook-shadow design (§4.7), NOT
    # owner numbers: one Saturday cadence gives install -> warn -> enforce in
    # ~2 weeks. Changing one needs evidence, not the owner's word.
    assert FROZEN_LIMITS.shadow_min_days_per_rung == 7
    assert FROZEN_LIMITS.shadow_min_firings_per_rung == 50
    assert FROZEN_LIMITS.shadow_error_budget == 3
    assert FROZEN_LIMITS.shadow_intended_share_max == 0.20
    assert FROZEN_LIMITS.shadow_max_live == 4
    assert FROZEN_LIMITS.shadow_max_age_weeks == 8


def test_a_rung_cannot_be_shorter_than_the_saturday_cadence() -> None:
    # A rung shorter than 7 days could promote twice in one week off ONE window.
    assert FROZEN_LIMITS.shadow_min_days_per_rung >= 7
    assert FROZEN_LIMITS.shadow_max_live <= FROZEN_LIMITS.concurrent_fixers
```
   Run → EXPECT FAIL (`AttributeError: 'EngineLimits' object has no attribute
   'shadow_min_days_per_rung'`).
2. Add the six fields to `EngineLimits`, in the «engineering defaults» half of the dataclass
   (below the owner-frozen line), typed `int`/`float`, each with its design citation.
   Run → EXPECT PASS.
3. Commit: `git commit -m "feat(selfheal): shadow ladder limits"`

---

### T6 — `shadow_bundle.py`: models, validation, the overlay

**Files** — CREATE `tooling/selfheal/engine/shadow_bundle.py`; CREATE
`tests/tooling/selfheal/engine/test_shadow_bundle.py`.

**Interfaces (exact signatures)**

```python
class ShadowStage(StrEnum):
    SHADOW = "shadow"
    WARN = "warn"

@dataclass(frozen=True, slots=True)
class ExpectedDivergence:
    tag: str
    description: str

@dataclass(frozen=True, slots=True)
class ShadowManifest:
    stage: ShadowStage
    repair_id: int
    expected_divergences: tuple[ExpectedDivergence, ...] = ()
    old_sha: str | None = None          # conductor-stamped at install (I6)
    installed_at: datetime | None = None
    stage_since: datetime | None = None

def bundle_dir(hooks_dir: Path, hook_path: str) -> Path: ...
def read_manifest(bundle: Path) -> ShadowManifest: ...     # raises ValueError
def write_manifest(bundle: Path, manifest: ShadowManifest) -> None: ...
def validate_bundle(
    *, repo_root: Path, hook_path: str, battery_file: str, stanza_marker: str
) -> tuple[str, ...]: ...   # () == valid; else one human sentence per problem
def build_candidate_hooks_dir(*, hooks_dir: Path, hook_path: str, dest: Path) -> Path: ...
```

**TDD steps**

1. Write `tests/tooling/selfheal/engine/test_shadow_bundle.py`, one concept per test, all
   `tmp_path`-based (no DB, no git):
   - `test_read_manifest_rejects_an_unknown_stage` — `{"stage":"enforce",…}` raises
     `ValueError` naming the field (the engine flips stages; a bundle may only claim the two
     pre-enforce ones);
   - `test_validate_bundle_refuses_a_candidate_without_the_stanza` — the candidate must carry
     the dispatch marker, because the enforce swap copies it OVER the live hook and a
     stanza-less live hook can never be shadowed again (design §4.2 grill 7);
   - `test_validate_bundle_refuses_a_declared_tag_the_candidate_never_emits` — every
     `expected_divergences[].tag` must appear literally in the candidate's text
     (anti-tag-spray belt, design §4.4);
   - `test_validate_bundle_refuses_a_declared_tag_with_no_battery_scenario` — the tag must
     also appear in the hook's battery file (the `raise_on_mismatches` analog, §2a-3);
   - `test_validate_bundle_refuses_duplicate_tags`;
   - `test_validate_bundle_refuses_a_bundle_that_is_missing_a_sourced_lib` — every
     `. "…/lib-*.sh"` the candidate sources must exist inside the bundle (design §3 row 3:
     the FULL candidate, unmodified libs copied verbatim) — **with ONE carve-out, added at
     Execute 2026-08-12 after the shipped `--admit` probe hit it on a real bundle:
     `lib-hook-shadow.sh` is EXCLUDED, and a bundle that carries it is REFUSED.** Every
     decision hook's stanza sources the dispatcher, so the rule as written demanded that
     every bundle ship a copy of it — and since the enforce swap installs the bundle's `.sh`
     files at their live names, that copy would overwrite the LIVE dispatcher. That is
     invariant I8 (`lib-hook-shadow.sh` never rides its own ladder) breached through the back
     door, by a candidate for some OTHER hook. It is also harmless to exclude: the candidate
     always runs with `HOOK_SHADOW_INNER=1`, so its own stanza never sources anything. Two
     tests: `test_a_bundle_never_carries_the_dispatcher_itself` (I8, mechanical) and the
     carve-out arm of the missing-lib test;
   - `test_validate_bundle_accepts_a_complete_bundle` (non-vacuity: the happy path returns
     `()`);
   - `test_build_candidate_hooks_dir_overlays_at_live_names` — the destination holds every
     file of the source hooks dir, with the bundle's files replacing their live namesakes,
     and the `shadows/` subtree copied through unchanged (so a battery may still reach the
     bundle when it needs to);
   - `test_build_candidate_hooks_dir_leaves_the_source_untouched` (a `cmp -r`-shaped
     assertion over the source before/after).
   Run: `uv run pytest tests/tooling/selfheal/engine/test_shadow_bundle.py` → EXPECT FAIL
   (`ModuleNotFoundError` — exempt from the RED-FIXTURES proof rule, trivially red).
2. Write `tooling/selfheal/engine/shadow_bundle.py`. Notes: `read_manifest` parses with
   `json.loads` and converts with explicit guard clauses (never `**payload`); datetimes are
   `datetime.fromisoformat` and tz-aware UTC (`timezone.md`: the machine's own stamps are
   UTC end-to-end); `build_candidate_hooks_dir` uses `shutil.copytree(dirs_exist_ok=True)`
   then copies the bundle's `*.sh` over their live names, and creates `dest/.claude/hooks/`
   so `judge_hook_change(worktree=dest.parent.parent)` resolves (it computes
   `worktree / ".claude/hooks"`).
   Run → EXPECT PASS.
3. `uv run mypy tooling/selfheal/engine/shadow_bundle.py` → EXPECT `Success` (the file is new,
   so `/lint`'s git-diff scope will check it; start clean).
4. Commit: `git commit -m "feat(selfheal): shadow bundle model + overlay"`

**Definition of Done** — 9 tests pass; the module is < 300 lines; `ruff check` reports zero
findings for the F E W I UP B C4 SIM RET PTH TC families.

---

### T7 — `shadow_bundle.py`: the event log and the rung evaluator

**Files** — EDIT `tooling/selfheal/engine/shadow_bundle.py`; EDIT
`tests/tooling/selfheal/engine/test_shadow_bundle.py`.

**Interfaces**

```python
ShadowVerdict = Literal["agree", "intended", "disagree", "cand_error", "cand_timeout"]

@dataclass(frozen=True, slots=True)
class ShadowEvent:
    ts: datetime
    hook: str
    stage: ShadowStage
    verdict: ShadowVerdict
    tag: str | None = None

@dataclass(frozen=True, slots=True)
class RungTally:
    firings: int = 0
    agreements: int = 0
    intended: int = 0
    disagreements: int = 0
    errors: int = 0

    @property
    def intended_share(self) -> float: ...   # 0.0 when firings == 0

@dataclass(frozen=True, slots=True)
class RungVerdict:
    clean: bool
    reason: str            # "" when clean; else ONE sentence naming the failing gate

def parse_shadow_events(lines: Iterable[str], *, hook: str) -> tuple[ShadowEvent, ...]: ...
def tally_rung(events: Iterable[ShadowEvent], *, since: datetime) -> RungTally: ...
def evaluate_rung(
    tally: RungTally, *, age_days: float, limits: EngineLimits
) -> RungVerdict: ...
```

**TDD steps**

1. Add tests (parametrized at every threshold, BOTH sides — `test-quality` §Boundary):
   - `test_a_malformed_line_is_skipped_not_fatal` — one truncated JSONL line among good ones
     yields the good events and no exception (a concurrent append can in principle tear);
   - `test_events_of_another_hook_are_not_counted`;
   - `@pytest.mark.parametrize` over `(firings, days, disagreements, errors, intended)`
     covering: 49 firings → not clean («fewer than 50 firings»); 50 → clean; 6.9 days → not
     clean; 7.0 → clean; 1 disagreement → not clean whatever else holds; 3 errors → clean;
     4 errors → not clean; intended share 0.20 → clean; 0.21 → not clean;
   - `test_a_clean_verdict_carries_no_reason` and
     `test_an_unclean_verdict_names_exactly_one_failing_gate` (the reason is what the
     report and `meta.shadow` show the owner);
   - `test_zero_firings_never_divides_by_zero`.
   **Derived, not eyeballed:** the intended-share cases are computed from the SAME tallies the
   test builds — `intended=10, firings=50 → 0.20` (clean, `<=`), `intended=11, firings=50 →
   0.22` (not clean).
   Run → EXPECT FAIL (`ImportError: cannot import name 'evaluate_rung'`).
2. Implement. `evaluate_rung` is a flat sequence of guard clauses returning the FIRST failing
   gate's sentence (`python-idioms` §2), so it stays at ~8 statements / 6 branches — far
   under PLR0915/PLR0912. `parse_shadow_events` catches `json.JSONDecodeError`, `KeyError`
   and `ValueError` per line and skips, counting skips into a `logger.warning`
   (`shadow_events_unparseable`, with `count=`) — never silently.
   Run → EXPECT PASS.
3. `uv run pytest tests/tooling/selfheal/engine/test_shadow_bundle.py` → EXPECT PASS.
4. Commit: `git commit -m "feat(selfheal): shadow event parsing + the rung evaluator"`

**Definition of Done** — every threshold has a test on both sides; `shadow_bundle.py` stays
< 500 lines.

---

### T8 — `shadow.py`: the candidate judge and the `--admit` CLI

**Files** — CREATE `tooling/selfheal/engine/shadow.py`; CREATE
`tests/tooling/selfheal/engine/test_shadow.py`.

**Interfaces**

```python
def shadow_lane_for(manifest: Mapping[str, BatteryEntry], hook_path: str | None) -> bool: ...

@dataclass(frozen=True, slots=True)
class AdmitResult:
    ok: bool
    reason: str          # "" when ok
    battery_verdict: BatteryVerdict | None = None
    battery_output: str = ""

def admit_candidate(*, repo_root: Path, hook_path: str) -> AdmitResult: ...
def _main() -> int: ...     # argparse: --admit <hook path> | --list
```

`admit_candidate` order: (1) the manifest must flag the hook `shadow: true`; (2) the bundle
must exist — absent ⇒ `ok=False, reason="no candidate bundle for <hook>"` (this is the
probe's RED); (3) `validate_bundle` must return `()`; (4) build the overlay in a `tempfile.
TemporaryDirectory()` and run `judge_hook_change(repo_root=repo_root, entry=…,
worktree=<overlay root>)`; green ⇒ `ok=True`. Every non-ok path names ONE reason.

**TDD steps**

1. Write `tests/tooling/selfheal/engine/test_shadow.py`:
   - `test_admit_refuses_a_hook_the_manifest_does_not_flag` (C2 in mechanical form);
   - `test_admit_is_red_without_a_bundle` — asserts the exact reason substring
     `"no candidate bundle"` (this IS the pilots' pre-fix RED, C5);
   - `test_admit_is_red_when_the_bundle_is_invalid` (monkeypatch `validate_bundle` to return
     one sentence; assert it rides into `reason`);
   - `test_admit_runs_the_battery_against_the_overlay_not_the_live_hooks` — monkeypatch
     `judge_hook_change` to record its `worktree=` argument; assert the recorded path is NOT
     `repo_root` and that the candidate's bytes sit at the LIVE name inside it;
   - `test_admit_is_red_on_a_battery_red_and_carries_the_output_tail`;
   - `test_admit_is_green_on_a_valid_bundle_and_a_green_battery` (non-vacuity);
   - `test_shadow_lane_for_reads_the_manifest_flag` (both values + an unknown path → False,
     fail-closed).
   Run → EXPECT FAIL (`ModuleNotFoundError`).
2. Implement `shadow.py`'s judge half + `_main`. `_main` prints ONE line to stderr on
   failure and returns 1; on success prints one line to stdout and returns 0 — so a `cmd:`
   probe's captured output is legible in the verifier's prompt. `if __name__ == "__main__":
   raise SystemExit(_main())`.
3. RED-FIXTURE PROOF (run it, quote the output in the ledger):
   `cd /root/clinic-bot && uv run python -m tooling.selfheal.engine.shadow --admit
   .claude/hooks/require-harden-marker.sh; echo "exit=$?"` → EXPECT a non-zero exit and
   `no candidate bundle` on stderr. This is the exact command the three pilots' probes will
   carry, proven RED on the live tree BEFORE any fixer runs.
4. `uv run pytest tests/tooling/selfheal/engine/test_shadow.py` → EXPECT PASS.
5. Commit: `git commit -m "feat(selfheal): the candidate judge + the --admit probe"`

**Definition of Done** — step 3's command exits non-zero with the named reason; the seven
tests pass; `admit_candidate` never mutates `repo_root` (assert the tree's mtime set is
unchanged in the overlay test).

---

### T9 — `shadow.py`: the Saturday leg

**Files** — EDIT `tooling/selfheal/engine/shadow.py`; EDIT
`tests/tooling/selfheal/engine/test_shadow.py`.

**Interfaces**

```python
@dataclass(frozen=True, slots=True)
class ShadowLegSummary:
    ingested: int = 0
    disabled: int = 0
    promoted: int = 0
    enforced: int = 0
    parked: int = 0

    @property
    def transitions(self) -> int: ...   # disabled + promoted + enforced + parked

async def ingest_shadow_events(
    context: _RunContext,
) -> int: ...                       # step 3c — metrics + rotation, no git writes

async def settle_shadow_ladders(
    context: _RunContext,
) -> ShadowLegSummary: ...          # step 8a — behind the doors + claim gates
```

Decomposition (each helper ≤ 50 statements / ≤ 12 branches, PLR0915/PLR0912):
`_live_bundles(repo_root)` · `_process_disable_flags(context, bundles)` ·
`_promote_or_expire(context, bundle)` · `_enforce_swap(context, bundle, manifest)` ·
`_park(context, repair_id, reason: ParkReason, detail: str)` ·
`_prune_quarantine(common_git_dir, older_than)`.

Behaviour, in order (design §4.5, corrected placement per C10):

- **3c `ingest_shadow_events`** — for each live bundle: read `events.jsonl`, `tally_rung`,
  write four metrics per hook (`shadow_firings`, `shadow_agreements`, `shadow_intended`,
  `shadow_errors`, scope `artifact`, `meta={"hook": …, "stage": …, "repair_id": …}`), then
  ROTATE: move the ingested prefix to `events.jsonl.1` (keep ONE generation) and truncate.
  Rotation is by BYTE OFFSET recorded in `state` (`shadow_log_offset`) so a concurrent
  append during the run is never lost — the run ingests `[stored_offset, size_at_read)` and
  stores the new offset; it never truncates a file another session is appending to.
- **8a `settle_shadow_ladders`**:
  1. **Disable flags** — for each `<hook>.disabled`: `git rm -r` the bundle + commit
     (`chore(selfheal): disable shadow for repair N — <reason>`), re-stamp the config sha
     (C9), remove the flag, `_park(..., "disagreement", <the quarantined event line>)`,
     merge `meta.shadow = {"killed_at", "verdict", "quarantine"}`, clear
     `meta.reported_at`, log `shadow_disabled` at WARNING.
  2. **Promotion** — for each surviving bundle: `evaluate_rung`; unclean ⇒ nothing (log
     `shadow_rung_open` at INFO with the reason). Clean at `shadow` ⇒ rewrite
     `shadow.json.stage="warn"` + `stage_since=now`, commit, clear `meta.reported_at`, log
     `shadow_promoted`. Clean at `warn` ⇒ ENFORCE.
  3. **Enforce swap** — refuse when `sha256(live hook) != manifest.old_sha` (park
     `"superseded"`); else copy the candidate over the live hook, `git rm -r` the bundle,
     run the hook's battery against the INSTALLED set; red/error ⇒ revert the swap commit
     (`worktrees.revert_commit`) + park `"battery_red"`; green ⇒ commit, re-stamp the config
     sha, `record_attempt_result(status="fixed", verdict="green", green_tier="fact",
     commit_sha=…, result_summary="shadow ladder: N firings over M days, K intended, 0
     disagreements")`, log `shadow_enforced`.
  4. **Expiry** — `age_days > shadow_max_age_weeks * 7` and the rung never filled ⇒ remove
     the bundle + park `"insufficient_traffic"`.
  5. **Housekeeping** — prune `disagree-*.json` older than `shadow_max_age_weeks`.

**TDD steps**

1. Tests (each arranges a `git_sandbox` repo + a `selfheal_pool`, monkeypatching
   `run_battery`/`judge_hook_change` where a real battery would be needed):
   - `test_a_disable_flag_removes_the_bundle_and_parks_the_row` — asserts the bundle is gone
     from the tree AND from git, the row is `waiting`, `meta.shadow.killed_at` is set,
     `meta.reported_at` is absent;
   - `test_a_disable_with_a_failed_commit_still_parks_the_row` (C9: the flag is the safety,
     the commit is housekeeping) — monkeypatch the commit to fail, assert `waiting` + an
     ERROR log;
   - `test_a_clean_shadow_rung_promotes_to_warn_and_nothing_else` — `shadow.json` reads
     `warn`, `stage_since` moved, the live hook's bytes are UNCHANGED;
   - `test_an_unclean_rung_changes_nothing`;
   - `test_the_enforce_swap_refuses_when_the_live_hook_moved` — park reason `superseded`,
     live hook untouched;
   - `test_the_enforce_swap_installs_the_candidate_and_deletes_the_bundle` — live hook now
     equals the candidate's bytes, bundle gone, row `fixed` with `green_tier='fact'` and a
     `result_summary` naming the firings and the days;
   - `test_a_red_battery_after_the_swap_reverts_it` — live hook back to the old bytes, row
     parked;
   - `test_an_aged_out_shadow_parks_with_insufficient_traffic`;
   - `test_ingest_records_four_metrics_per_hook_and_rotates_by_offset` — append MORE lines
     after the read point and assert none are lost on the next ingest;
   - `test_quarantine_files_older_than_the_cap_are_pruned`.
   Run → EXPECT FAIL.
2. Implement. Every subprocess/filesystem call goes through `asyncio.to_thread`
   (`async-python-patterns`: it copies contextvars, which is what keeps `run_id` bound in the
   logs). Narrow catches only.
3. `uv run pytest tests/tooling/selfheal/engine/test_shadow.py` → EXPECT PASS.
4. `uv run mypy tooling/selfheal/engine/shadow.py tooling/selfheal/engine/shadow_bundle.py`
   → EXPECT `Success`.
5. Commit: `git commit -m "feat(selfheal): the Saturday shadow leg"`

**Definition of Done** — 10 tests pass; `shadow.py` < 600 lines; no function over 50
statements (`ruff check --select PLR0915 tooling/selfheal/engine/shadow.py` clean).

**Risk / rollback** — the enforce swap writes to master. Guarded three ways: the `old_sha`
check, the post-swap battery, and the revert. Rollback: `git revert` the swap commit; the
row parks and the ladder can be re-run.

---

### T10 — conductor wiring

**Files** — EDIT `tooling/selfheal/engine/conductor.py`; EDIT
`tests/tooling/selfheal/engine/test_conductor.py`.

**TDD steps**

1. Tests:
   - `test_the_shadow_ingest_runs_with_the_doors_closed` — a run with `doors='closed'`
     still records the shadow metrics (tokenless, no git writes — C10);
   - `test_the_shadow_settle_never_runs_with_the_doors_closed` — monkeypatch
     `settle_shadow_ladders` to raise; a closed-doors run completes;
   - `test_a_promotion_only_saturday_raises_the_report_flag` — planned/skipped/demoted/sweep
     all 0, one transition ⇒ `state.report_pending_run` is set (C11);
   - `test_the_run_meta_carries_the_shadow_counters`.
   Run → EXPECT FAIL.
2. Wire:
   - `_Tally` gains `shadow_transitions: int = 0` and `shadowed: int = 0`; `did_something`
     adds `+ self.shadow_transitions`.
   - `_run_workload`: after `sweep_all_batteries` (step 3b) insert
     `await ingest_shadow_events(...)`; after the doors + owner-claim gates and
     `open_trial_if_owed`, BEFORE `plant_decoys`, insert
     `summary = await settle_shadow_ladders(...)` and fold its counters into the tally.
   - `_finish_run_row`'s meta gains `"shadow_transitions"`, `"shadowed"` (only when non-zero,
     the `crashed` precedent).
   - Both calls go through ONE guarded helper `_run_shadow_step(name, coro, tally)` rather
     than two inline `try/except` blocks — not for a size cap (`_run_workload` measures 34
     statements / 6 branches against caps of 50 / 12, so either shape fits), but because the
     two legs share one failure contract: `logger.exception("shadow_leg_failed", leg=name)`
     and a `failed` run status, so a shadow failure never masks the repair loop's outcome
     (design §4.5 closing line) and there is exactly ONE place that contract lives.
   Run → EXPECT PASS.
3. `uv run pytest tests/tooling/selfheal/` → EXPECT PASS.
4. Commit: `git commit -m "feat(selfheal): wire the shadow leg into the Saturday run"`

---

### T11 — the hook-repair reroute

**Files** — EDIT `tooling/selfheal/engine/hook_repair.py`,
`tooling/selfheal/engine/conductor.py`; EDIT
`tests/tooling/selfheal/engine/test_hook_repair.py`.

**TDD steps**

1. Tests:
   - `test_battery_admits_judges_the_overlay_for_a_shadow_lane_hook` — for a `shadow: true`
     hook, `battery_admits` calls `admit_candidate`-shaped judging against the OVERLAY, not
     the bare worktree;
   - `test_battery_admits_is_unchanged_for_a_shadow_false_hook` (C2 — byte-identical to
     today's behaviour: `judge_hook_change(worktree=<the worktree>)`);
   - `test_a_shadow_lane_diff_touching_the_live_hook_is_refused` — the landing check returns
     the live hook path as out-of-scope, so nothing merges (I5);
   - `test_a_landed_shadow_bundle_stamps_the_row_shadowing_not_fixed` — status
     `shadowing`, `commit_sha` present, `tally.done` incremented (C12), `meta.shadow.stage
     == "shadow"`;
   - `test_the_conductor_stamps_old_sha_and_installed_at_after_the_merge` — the fixer's
     `shadow.json` had neither; after the merge both are set and `stage_since == installed_at`
     (I6/C13).
   Run → EXPECT FAIL.
2. Implement:
   - `hook_repair.battery_admits` branches on `shadow_lane_for(manifest, repair.artifact_path)`:
     shadow lane ⇒ build the overlay and call `judge_hook_change(repo_root=…,
     entry=…, worktree=<overlay root>)`; otherwise unchanged.
   - `hook_repair.refuse_live_hook_edit(repo_root, branch, hook_path) -> tuple[str, ...]` —
     the paths in `master...branch` that touch the live hook; called from `_verify_and_land`
     BEFORE `_land_if_not_decoy` for a shadow-lane row; non-empty ⇒ `AttemptOutcome(
     kind="failed")` after `_record_red(..., verdict_reason="the diff edits the LIVE hook; a
     shadow-lane repair writes the candidate BUNDLE only")`.
   - `hook_repair.stamp_shadow_install(context, repair, commit_sha) -> None` — after
     `settle_landed_hook` returns `"stood"`: write `old_sha` (sha256 of the live hook file),
     `installed_at`, `stage_since` into the landed `shadow.json`, `git add` + commit
     `chore(selfheal): stamp shadow install for repair <id>`.
   - `_verify_and_land` records `status="shadowing"` (with `verdict="green"`, `commit_sha`,
     `green_tier=spec.tier`, `result_summary=action`) for a shadow-lane row, `"fixed"`
     otherwise, and merges `meta.shadow = {"stage": "shadow", "installed_at": …}`.
   Run → EXPECT PASS.
3. `uv run pytest tests/tooling/selfheal/` → EXPECT PASS.
4. Commit: `git commit -m "feat(selfheal): reroute hook repairs through the shadow ladder"`

**Blast-grep note** — `hook_repair.py` gains no new DI dependency. There is no Dishka
container anywhere in `tooling/selfheal/**`: `grep -rn 'make_async_container|container\.get\('
tooling/` returns exactly two lines, both PROSE inside `seed_repairs.py:228,292` red-evidence
strings describing BOT-code defects. The DI blast-grep is therefore N/A for this phase.

---

### T12 — the lease: queue, worktree, grants, the live-shadow cap

**Files** — EDIT `tooling/selfheal/engine/repair_queue.py`,
`tooling/selfheal/engine/conductor.py`; EDIT
`tests/tooling/selfheal/engine/test_repair_queue.py`.

**TDD steps**

1. Tests:
   - `test_a_shadow_lane_lease_covers_the_bundle_and_the_battery` — `conflict_paths` for a
     shadow-lane hook row contains `.claude/hooks/<hook>.sh`,
     `.claude/hooks/shadows/<hook>/` and `tooling/selfheal/batteries/<its battery>`;
   - `test_two_hook_repairs_sharing_a_battery_never_run_together` — `pick_next_ready`
     refuses the second while the first holds the battery path (battery-c covers eight
     hooks, so this is the common case, not an edge);
   - `test_a_fifth_shadow_is_skipped_with_a_named_reason` — with 4 live shadows a fifth
     shadow-lane row is skipped `reason="shadow_cap"`, while a NON-hook row beside it is
     still launched;
   - `test_the_cap_does_not_touch_a_shadow_false_hook`.
   Run → EXPECT FAIL.
2. Implement:
   - `SkipReason` gains `"shadow_cap"`.
   - `split_ready(repairs, *, doors, live_shadows: int = 0, shadow_hooks: frozenset[str] =
     frozenset(), shadow_cap: int = 0)` — pure; `_skip_reason` returns `"shadow_cap"` when
     the row's artifact is in `shadow_hooks` and `live_shadows >= shadow_cap`. Defaults keep
     every existing caller and test byte-identical.
   - `shadow_lease_roots(hook_path, battery_file) -> tuple[str, ...]` in `repair_queue.py`,
     spliced into `conflict_paths` AND into `_grants_for`'s result in `conductor.py`, so the
     prompt line, the worktree marker, `validate_diff_scope` and the ready-queue lease all
     widen in LOCKSTEP (the `grant_roots` docstring's own law).
   - `_run_repair_loop` reads the live-shadow count once
     (`SELECT count(*) FROM repairs WHERE status='shadowing'`) and passes it plus the
     manifest's shadow set into `split_ready`.
   Run → EXPECT PASS.
3. `uv run pytest tests/tooling/selfheal/` → EXPECT PASS.
4. Commit: `git commit -m "feat(selfheal): the shadow lane's lease and its live cap"`

---

### T13 — `selfheal-write-gate.sh` learns the shadow lease

**Files** — EDIT `.claude/hooks/selfheal-write-gate.sh`; EDIT
`tooling/selfheal/batteries/battery-c.sh`; EDIT `.claude/approved-config.sha256`.

**TDD steps**

1. Add two scenarios to `battery-c.sh`'s write-gate block (it already stages a synthetic
   `repairs`/`artifacts` row against a live selfheal DB — scenarios 10-13; follow that
   shape exactly, and keep the existing numbering by appending `13b`/`13c`):
   - `13b write-gate: a hook lease admits its shadow bundle` — declared path
     `.claude/hooks/demo-gate.sh`, write target
     `.claude/hooks/shadows/demo-gate/demo-gate.sh` → want exit 0;
   - `13c write-gate: a hook lease admits ONLY its own battery` — write target
     `tooling/selfheal/batteries/<the manifest's battery for that hook>` → want 0, and
     `tooling/selfheal/batteries/battery-info.sh` (a DIFFERENT battery) → want 2.
   Run: `bash tooling/selfheal/batteries/battery-c.sh` → EXPECT FAIL (2 new FAIL lines).
2. Edit `selfheal-write-gate.sh`, immediately after the existing `case "$REL" in … esac`:
```bash
# hook-shadow lane (selfheal-hook-shadow §4.6): a kind='hook' repair writes its
# candidate BUNDLE and the battery that judges it — never the live hook, which
# the LANDING check refuses mechanically. Both paths are DERIVED from $DECLARED,
# the DB's own value: an env-supplied lease would let a caller widen its own.
case "$DECLARED" in
  .claude/hooks/*.sh)
    HOOK=$(basename "$DECLARED" .sh)
    BATT=$(jq -r --arg h "$DECLARED" '.batteries[$h].battery // empty' \
      "$ROOT/tooling/selfheal/batteries/manifest.json" 2>/dev/null) || BATT=""
    case "$REL" in
      ".claude/hooks/shadows/$HOOK/"*) exit 0 ;;
    esac
    [ -n "$BATT" ] && [ "$REL" = "tooling/selfheal/batteries/$BATT" ] && exit 0
    ;;
esac
```
   Run: `bash tooling/selfheal/batteries/battery-c.sh` → EXPECT `ALL PASS`.
3. Re-stamp the config sha; `uv run pytest tests/` → EXPECT PASS.
4. Commit: `git commit -m "fix(selfheal): the write gate admits the shadow lease"`

**Definition of Done** — battery-c green with the two new scenarios; a write to ANOTHER
hook's battery still exits 2 (the lease stays tight).

---

### T14 — the fixer's and the verifier's shadow footers

**Files** — EDIT `tooling/selfheal/engine/launchers.py`; EDIT
`tests/tooling/selfheal/engine/test_launchers.py`.

**Interfaces** — `_SHADOW_BLOCK_FIXER` / `_SHADOW_BLOCK_VERIFIER` module constants beside
`_FRESHNESS_LINE`, appended by `_shadow_block(kind, shadow_lane, *, for_fixer)`.

**TDD steps**

1. Tests: `test_a_shadow_lane_fixer_is_told_never_to_edit_the_live_hook`;
   `test_a_shadow_lane_verifier_is_told_the_conductor_owns_the_restamp` (the 457-class
   refusal); `test_a_shadow_lane_fixer_is_told_where_battery_scenarios_go` (the 332-class
   refusal); `test_a_non_hook_prompt_is_byte_identical_to_today` (a golden-string assertion
   so the block cannot leak into other lanes).
   Run → EXPECT FAIL.
2. Write the two blocks. FIXER (verbatim; ≤88 cols per line):
```
SHADOW LANE — this hook repairs through the shadow ladder, not by editing it:
- Write the candidate as a FULL BUNDLE under
  .claude/hooks/shadows/<hook>/: the hook file itself plus EVERY lib it
  sources, unmodified libs copied verbatim. NEVER edit the live hook file —
  the landing check refuses that diff mechanically.
- The candidate MUST keep the drift-locked `# hook-shadow dispatch` stanza:
  it becomes the live hook at the enforce swap.
- Write .claude/hooks/shadows/<hook>/shadow.json with stage "shadow", this
  repair id, and one `expected_divergences` entry per DELIBERATE change of the
  hook's EXIT CODE: {"tag": "<slug>", "description": "<when it diverges>"}.
- At every changed branch, emit `HOOK_SHADOW_INTENDED: <tag>` on stderr,
  gated on ${HOOK_SHADOW_EXEC:-} being set — including for a change that only
  rewords a message (that tag is NOT declared in shadow.json).
- Add ONE battery scenario per tag, in the hook's own battery file under
  tooling/selfheal/batteries/. It must be a TAG PIN: run the hook under test
  with HOOK_SHADOW_EXEC=1 on the declared case; if the tag appears, assert the
  NEW outcome, else assert the OLD one — plus a negative control proving the
  tag does NOT fire on the neighbouring case. A scenario that asserts the new
  behaviour unconditionally is RED against the installed hook and will be
  rejected.
- The CONDUCTOR owns what you cannot reach: re-stamping
  .claude/approved-config.sha256, stamping shadow.json's old_sha/installed_at,
  and every promotion. Their absence from your diff is CORRECT.
- Reading process context: ancestry-walk (the lib-checkout-claim.sh
  `_session_pid` pattern, <=10 hops, comm=claude). A bare $PPID is an outlawed
  pattern — under the shadow dispatcher it measures the dispatcher shell.
- Verify yourself before finishing:
  uv run python -m tooling.selfheal.engine.shadow --admit <declared hook path>
```
   VERIFIER:
```
SHADOW LANE — the verdict bar for this hook repair:
- The deliverable is the candidate BUNDLE plus its battery scenarios. A diff
  that does NOT touch the live hook file is CORRECT, not incomplete.
- Steps the CONDUCTOR owns are NOT missing parts: re-stamping
  .claude/approved-config.sha256, stamping shadow.json's old_sha/installed_at,
  and the shadow -> warn -> enforce promotion. Do not red a diff for their
  absence.
- Every `expected_divergences` tag must be justified by the prescription and
  must be a change of the hook's EXIT CODE. An undeclared exit-code change is
  what the ladder kills on, so an over-broad allowlist is a red.
- Battery scenarios for a changed branch must be TAG PINs (assert the NEW
  outcome only when the tag is present, the OLD one otherwise). A scenario
  asserting the new behaviour unconditionally is a red.
```
3. Append them for `kind == "hook"` AND `shadow_lane` only.
   Run → EXPECT PASS.
4. Commit: `git commit -m "feat(selfheal): shadow-lane fixer + verifier contracts"`

---

### T15 — `seed_estate.py` never registers a candidate

**Files** — EDIT `tooling/selfheal/seed_estate.py`; EDIT
`tests/tooling/selfheal/test_seed_estate.py`.

**TDD steps**

1. Add:
```python
def test_a_shadow_bundle_is_not_an_estate_artifact(tmp_path: Path) -> None:
    """A candidate is its repair row's artifact, never an estate row: a bundle
    registered as a hook would collect its own rot clock, its own TTL repairs
    and its own door check for the two weeks it exists (design §3 row 3)."""
    hooks = tmp_path / ".claude/hooks/shadows/demo"
    hooks.mkdir(parents=True)
    (hooks / "demo.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    (tmp_path / ".claude/hooks/demo.sh").write_text("#!/bin/bash\n", encoding="utf-8")
    ...
    paths = {seed.path for seed in enumerate_estate(tmp_path, tmp_path / "home")}
    assert ".claude/hooks/demo.sh" in paths
    assert not any("shadows/" in p for p in paths)
```
   Run → EXPECT FAIL. **RED PROVEN on the live tree 2026-08-12:**
   `Path('.').glob('.claude/hooks/**/*.sh')` returned
   `['.claude/hooks/shadows/demo/demo.sh']` for a planted bundle — the current glob DOES
   register candidates.
2. In `enumerate_estate`, filter the hook glob:
   `if "shadows/" not in hook.relative_to(repo_root).as_posix()` with the design citation.
   Run → EXPECT PASS.
3. Commit: `git commit -m "fix(selfheal): shadow bundles are not estate artifacts"`

---

### T16 — rule + spec sync (the door contract)

**Files** — EDIT `.claude/rules/process.md`, `.claude/rules/selfheal.md`,
`docs/system/tooling/selfheal.md`; EDIT `tests/test_selfheal_guards.py`.

This is a rule edit: it ships through the door contract — harden marker (already written per
C16) · a green guard test the promise line cites · its OWN commit · a selfheal journal row ·
a FRESH zero-context wording reader dispatched as the LAST step before the commit
(`.claude/rules/selfheal.md` doors table; the reader only asks «что двусмысленно?» and never
edits). `doors=open` was read live 2026-08-12, and the breaker does not gate a cycle stage's
own approved deliverable in any case (`selfheal.md` §Circuit breaker → SCOPE).

**TDD steps**

1. Add the guard FIRST:
```python
def test_the_live_fire_rule_names_the_shadow_ladder_for_machine_repairs() -> None:
    """The ladder IS the mechanized live-fire for a MACHINE hook repair — and
    the scenario battery stays NECESSARY, never sufficient, for both hands.
    Without this the paragraph could rot back to «battery only», which is the
    wall that parked every hook repair (repairs 457/719/776)."""
    text = _process_rule()
    section = text[text.index("**LIVE-FIRE probe") :]
    section = section[: section.index("\n- ")] if "\n- " in section else section
    for token in ("shadow ladder", "MACHINE", "events log", "NECESSARY"):
        assert token in section, f"the live-fire rule no longer names {token!r}"
```
   Run → EXPECT FAIL.
2. `process.md` §Hard boundaries, the LIVE-FIRE paragraph: append (do NOT rewrite the
   paragraph — a minimal DELTA edit, `selfheal.md` §The repair spine):
   «For a MACHINE hook repair the shadow ladder IS the mechanized live-fire: the candidate
   runs beside the live hook on every real firing, on the real process topology, and its
   evidence is the events log (`.git/hook-shadow/events.jsonl`) — the scenario battery stays
   NECESSARY and never sufficient, unchanged for a hand repair. Guard:
   `tests/test_selfheal_guards.py::test_the_live_fire_rule_names_the_shadow_ladder_for_machine_repairs`.»
   Run → EXPECT PASS.
3. `.claude/rules/selfheal.md` doors table, the hooks row: append «…and, for a MACHINE
   repair, shadow-laddered (the candidate rides `shadow → warn → enforce` on real traffic
   before it ever decides)». KEEP the literal words `battery-gated` — pinned by
   `test_hooks_door_prose_agrees_across_all_six_sites`.
4. `docs/system/tooling/selfheal.md`: add a «Hook shadow ladder» section in spec-template
   form (Read `.claude/skills/harden-skill/spec-template.md` IN FULL first and run its
   self-review gate): Screens↔files rows for `lib-hook-shadow.sh::hook_shadow_dispatch`,
   `engine/shadow.py::settle_shadow_ladders`, `engine/shadow_bundle.py::evaluate_rung`,
   `engine/shadow.py::_main`; the stage machine and its five verdicts; the rung thresholds;
   the HOUSE RULE that `lib-hook-shadow.sh` never rides its own ladder; and the `## Files`
   footer + the new `008_hook_shadow.sql` row in the schema list.
5. Dispatch the zero-context WORDING READER (a `general-purpose` agent, `model: "sonnet"`,
   description ending `[sonnet]`) over the three edited files with exactly one question:
   «что двусмысленно?». Fix every ambiguity IN THIS SESSION (the reader never edits).
6. Journal: `uv run python -m tooling.selfheal.journal --trigger rule-gap --evidence
   "process.md's LIVE-FIRE paragraph had no answer for a MACHINE hook repair, which is why
   457/719/776 parked; the shadow ladder now supplies it" --artifact .claude/rules/process.md`
7. `uv run pytest tests/` → EXPECT PASS.
8. Commit (its OWN commit, per the door contract):
   `git commit -m "docs(rules): the shadow ladder is the machine's live-fire"`

---

### T17 — the three pilots, re-equipped

**Files** — selfheal DB rows only (no code). Journaled.

**TDD steps**

1. RE-READ the live rows first — «sync at apply time» (the hand-off's LOCKED decision):
   `psql -d selfheal -x -c "SELECT id, status, attempts, probe, action FROM repairs WHERE id
   IN (457,719,776)"`. Reconcile the drafts below against what is actually there; if a status
   moved since 2026-08-12 (457 `waiting` · 719 `waiting` · 776 `open`), adjust and say so in
   the ledger.
2. For each pilot call `store.equip_repair(id, action=…, probe=…)` (it revives a `waiting`
   row to `open` with attempts reset to 0, and strips `reported_at` + `verdict_reason` —
   `store.py::_EQUIP_REPAIR`). Run it through a short `uv run python -c` script, never raw
   SQL, so the sanitize choke point is respected.
   - **457** `.claude/hooks/require-harden-marker.sh` — probe:
     `cmd: uv run python -m tooling.selfheal.engine.shadow --admit .claude/hooks/require-harden-marker.sh`.
     Prescription: the two existing halves (EXPIRY: a marker older than 24h is treated as
     ABSENT, the message ordering `rm others/harden/marker.md`; WORDING: narrow the
     «Owner-authorized restructure» line to a content-free restructure) PLUS the bundle
     flow: write the candidate under `.claude/hooks/shadows/require-harden-marker/`, declare
     `expected_divergences` `[{"tag":"stale-marker-expiry","description":"a marker older
     than 24h now blocks where the old hook passed"}]`, emit that tag at the expiry branch
     and an UNDECLARED-but-emitted `marker-bypass-wording` tag at the block-message branch
     (both gated on `HOOK_SHADOW_EXEC`), and add ONE TAG-PIN scenario per tag to
     `tooling/selfheal/batteries/battery-c.sh`. State explicitly that the conductor owns the
     `.claude/approved-config.sha256` re-stamp — that omission is what red-flagged the last
     attempt (the row's `verdict_reason`).
   - **719** `.claude/hooks/block-git-push.sh` — probe:
     `cmd: uv run python -m tooling.selfheal.engine.shadow --admit .claude/hooks/block-git-push.sh`.
     Prescription, SPLIT so every part is inside the fixer's reach: (a) extend
     `block-git-push.sh`'s OWN refusal message to name the route «a worktree session merges
     by leaving the worktree first: ExitWorktree(action=keep), then `git merge --ff-only
     <branch>` from the main checkout» — emitted tag `push-refusal-route`, NOT declared
     (no exit-code change); (b) a remote argument of exactly `.` passes while every named
     remote and every URL stays denied — declared tag `local-dot-remote`; (c) make the
     quoted-span strip non-greedy per quote character; (d) add the same route sentence to
     `.claude/rules/dev-setup.md`'s «Parallel sessions» block (already a GRANT: it is a
     registered `rule` artifact with `door_rule=open`, and `grant_roots` widens the lease
     because the prescription names the path). TWO TAG-PIN scenarios in
     `battery-git-guards.sh`. Note in the prescription that the harness's own
     worktree-isolation message is NOT in this machine's reach and is deliberately excluded.
     The malformed old probe (`p""ush`, unparseable JSON by construction) is REPLACED, not
     patched.
   - **776** `.claude/hooks/checkout-claim-guard.sh` — probe:
     `cmd: uv run python -m tooling.selfheal.engine.shadow --admit .claude/hooks/checkout-claim-guard.sh`.
     Prescription: keep the existing `git_c_target` design, plus the bundle paragraph — the
     bundle must carry `checkout-claim-guard.sh`, `lib-git-classify.sh` AND
     `lib-checkout-claim.sh` (every lib the guard sources), declared tag
     `payload-text-not-target` («a git command whose PATH TEXT lives inside a quoted argument
     or a heredoc payload no longer false-blocks: exit 2 → 0»), one TAG PIN + one negative
     control in `battery-checkout-claim.sh`, and the standing «add NO new test or battery
     file» constraint stays (the previous attempt was refused partly for creating one — the
     scenario goes INTO the existing battery).
3. Verify: `psql -d selfheal -c "SELECT id, status, attempts FROM repairs WHERE id IN
   (457,719,776)"` → all three `open`, attempts 0.
4. Journal one row recording the re-equip
   (`--trigger owner-correction --evidence "…" --artifact .claude/rules/selfheal.md`).
5. Commit the ledger/hand-off updates: `git commit -m "chore(selfheal): re-equip the three
   hook pilots for the shadow lane"`

**Definition of Done** — each of the three probes, run by hand on the current tree, exits
NON-ZERO with `no candidate bundle` (proving the probe is RED before any fix — the exact
check `_attempt_repair` will make); all three rows are `open` with `attempts = 0`.

---

## 6. Spec-coverage map

| Design § / row | Requirement | Task(s) |
|---|---|---|
| §3 row 1, §4.1 | `lib-hook-shadow.sh` — fast path, live path, verdicts, fail-open, warn visibility | T1 |
| §3 row 2, §4.2 | the stanza in every decision hook + manifest flag + drift-lock | T2 |
| §3 row 3, §4.3 | the bundle home, `shadow.json`, seed-estate exclusion | T6, T15 |
| §3 row 4, §4.3 | runtime records in the COMMON git dir (events, flag, quarantine) | T1, T9 |
| §3 row 5, §4.5 | `engine/shadow.py` — disable, ingest, promote, enforce, expiry, housekeeping | T8, T9, T10 |
| §3 row 6, §4.6 | rerouted hook-repair flow (lease, `battery_admits`, landing refusal, `shadowing` stamp) | T11, T12, T13 |
| §3 row 6, §4.6 | fixer + verifier contracts | T14 |
| §3 row 7, §4.7 | new limits + drift-lock | T5 |
| §3 row 8, §4.8 | the lib's own judge + the synthetic-traffic law | T1, T3 |
| §3 row 9, §4.9 | migration 008 + status wiring | T4 |
| §3 row 10, §4.10 | rule + spec sync | T16 |
| §3 row 11, §4.11 | pilot re-equips | T17 |
| §2a / §4.4 | the declared-divergence mechanism (allowlist, tag, budgets, ceilings) | T1, T6, T7, T14 |
| §5 grill 1 | intended-divergence auto-kill | T1 (verdict `intended`), T6 (allowlist validation) |
| §5 grill 2 | synthetic traffic poisons the log | T3 |
| §5 grill 3 | trivial-pass streak legibility | T9 (four metrics per hook) |
| §5 grill 4 | immediate-parent topology | T14 (the ancestry-walk line) |
| §5 grill 5 | worktree stranding | T1 (`--git-common-dir`) |
| §5 grill 6 | enforce-swap drift | T9 (`old_sha` check) |
| §5 grill 7 | stanza rot | T2 (drift-lock) + T8 (`shadow_lane_for` refusal) |
| §5 grill 8 | zombie shadows | T9 (expiry) |
| §5 grill 9 | replay infidelity | T1 (battery §4, byte-compare) |
| §5 grill 10 | quarantine PII | T1 (hashes only), T9 (pruning) |
| §5 grill 11 | trigger-happy kill on a loaded box | T1 (`cand_timeout` never kills) |

No orphan requirement. No orphan task: every task above maps to at least one row.

---

## 7. Knowledge-sync task

Owned by **T16 step 4**, and its steps ENUMERATE the template: Read
`.claude/skills/harden-skill/spec-template.md` IN FULL, author the «Hook shadow ladder»
section of `docs/system/tooling/selfheal.md` in its House structure (Screens↔files · State +
events · flows/invariants each citing `file.py::symbol` · the `## Files` footer), then run
its «Self-review — the 100%-match gate» checklist item by item against the SHIPPED code.
No `user-template.md` and no `brain-template.md` apply: the machine has no manager-facing
surface and no prod brain (`docs/system/tooling/selfheal.md` is the only doc home —
confirmed by its own «Screens ↔ files» line: «The machine has no UI»).

---

## 8. Test scope

`uv run pytest tests/` — the one canonical command (`testing.md` §1). Plus, at T2 and after
any hook edit, the estate's own regression suite:
`for b in tooling/selfheal/batteries/battery-*.sh; do bash "$b" >/dev/null || echo "RED $b"; done`.

**BASELINE, measured on a clean tree at HEAD `0a0520bd7` on 2026-08-12 — read this before
reading any `EXPECT PASS` above:** `uv run pytest tests/` gives
**1 failed, 9851 passed, 7 skipped, 1 xfailed in 80 s**. The one failure is PRE-EXISTING and
belongs to no task here: `tests/test_skill_size_drift.py::test_skill_and_command_files_within_house_cap`
— `.claude/skills/dev-plan/SKILL.md` is 284 lines against the 250-line house cap. It is
journaled as **repair 815** (`gate-friction`) and deliberately NOT fixed by this phase: the
file is the very skill the Plan stage executes, so trimming it mid-stage would have the stage
edit its own instructions. Every `EXPECT PASS` in this plan therefore means «this one
pre-existing failure and nothing else». An executor seeing a SECOND failure has broken
something and must stop.
The estate's own regression suite is NOT fully green either. Measured at the same commit:
`battery-c`, `battery-checkout-claim`, `battery-compaction` (5/5), `battery-gates`,
`battery-git-guards` and `battery-info` all pass; **`battery-b` is RED** with
`FAIL 4 worktree edit: 0 today -> 2 patched; marker/dry/ai-surfaces still 0`. Root cause
proven by probe on 2026-08-12: scenario 4's fixture (`battery-b.sh:93-94`) writes a harden
marker holding only `target`/`date`/`docs-fetch`, while `require-harden-marker.sh` has
demanded a `form:` line since 2026-08-03 — the marked case now exits 2 where the scenario
wants 0. The same marker WITH `form:` exits 0. The scenario rotted; the hook is correct.
Journaled as **repair 817** (`doc-miss`) with the one-line fix. NOT fixed here: a Plan
session ships no code.
**Consequences this plan must respect:** T2 step 4's gate reads «no NEW red» — the executor
compares against this list, and `battery-b`'s scenario 4 stays red until repair 817 lands.
And `lib-config-sha.sh` is currently unrepairable by the machine for an unrelated reason
(`judge_hook_change` reads a master-red battery as `battery_infra_red` and refuses to blame
the fix), which is another reason `lib-hook-shadow.sh` carries `shadow: false` — its
neighbour's door is already jammed.

**`tests/` mypy is AT its ceiling: 26 of 26** (`uv run mypy tests/ | grep -cE '^tests/.*: error:'`
= 26, ceiling `tests/test_rule_guards_drift.py::test_tests_dir_mypy_errors_do_not_grow`).
Every test file this phase writes must therefore add **ZERO** mypy errors — there is no
headroom at all. Annotate every fixture and every helper; run
`uv run mypy tests/tooling/selfheal/` after T6, T8 and T9.

---

## Self-verify (gate — Plan)

- [x] CONSISTENCY: PASS — every design decision has a task (§6 coverage map, 22 rows, no
  orphan either way); terminology matches the design and the code (`shadowing`, `agree`/
  `intended`/`disagree`/`cand_error`/`cand_timeout`, `battery_admits`, `settle_landed_hook`,
  `grant_roots`, `conflict_paths`).
- [x] SELF-CONSISTENCY: PASS — (a) every Norms invariant I1–I9 names the task step that
  realizes it (the table's right column), and each of C1–C16 lands in a task; (b) the two
  verbatim «copy exactly» snippets were re-checked against their FULL sets — the stanza
  covers all four fast-path env/dir conditions and ends in `|| true` (the failing case
  proven), and the write-gate snippet covers BOTH the bundle arm and the battery arm plus
  the `jq`-failure fallback (`|| BATT=""`); (c) every hand-written count was recomputed from
  the prose beside it: 12 decision hooks (8 Bash + 2 Edit|Write + 1 Agent + 1 ConfigChange,
  with `checkout-claim-guard.sh` counted ONCE — recomputed from `.claude/settings.json`),
  23 manifest entries (22 today + `lib-hook-shadow.sh`), 16 battery-shadow scenarios (13 at
  Plan + the option-leak pin and the 2a/2b split added at Execute 2026-08-12) (the
  enumerated list in T1 step 1), 8 migrations (7 today + 008).
- [x] COMPLETENESS: PASS — §6 has no orphan; every verdict, every park reason, every rung
  gate and every failure path has a task + a named test; the Clarify log ends with nothing
  open.
- [x] GRANULARITY: PASS — 17 tasks, each with its own files, its own failing test, its own
  run command and its own commit; no task spans two concerns (the T6/T7 split and the
  T8/T9 split exist for exactly that reason).
- [x] DEPENDENCY: PASS — the graph in §4 is topological (T3 before T10/T11 because a bundle
  must never be able to land while battery traffic can still write events; T4 before T9/T11
  because both write `shadowing`; T2 before T13 because battery-c's new scenarios exercise
  the stanza'd gate). No DI container is resolved anywhere in `tooling/selfheal/**`
  (`grep -rn "make_async_container" tooling/` → empty), so the constructor-reads-disk rule
  is N/A. `[P]` marks only T4/T5/T15, which share no file with T1. The one ordering
  constraint that is not a code dependency was MEASURED rather than assumed: T1's lib reds
  `test_every_hook_file_is_wired` until a hook names it, so T1+T2 share one commit (T1 step
  6 carries the probe).
- [x] TESTABILITY: PASS — every task states the exact test, the exact run command and the
  expected output (`EXPECT FAIL <reason>` / `EXPECT PASS`).
- [x] CONTINUITY-WIRING: PASS — the two continuity predicates are (i) the disable flag's
  park-wide reach and (ii) the log-rotation offset. Both are tested against the REAL
  substrate: the flag against a real `git worktree` sandbox resolving a real common git dir
  (T1 scenarios 7-8 + the `--git-common-dir` probe run 2026-08-12), and the offset against a
  real file with a concurrent append between the two ingests (T9 test 9). No mocked
  substrate stands in for either.
- [x] FRESH-EXECUTOR: PASS — the stanza, the write-gate arm and both prompt blocks are
  given VERBATIM; every seam names its file and its insertion point by line number; every
  ambiguity the design left open is resolved in §3.
- [x] SAFETY: PASS — rollback stated for T1, T2, T4 and T9 (the only tasks that can break
  something live). Irreversible actions: migration 008 (forward-only by `database.md` §18 —
  rollback is a NEW migration) and the enforce swap (guarded by the `old_sha` check, the
  post-swap battery and `revert_commit`). No human checkpoint is required: FULL AUTOMATION
  is the phase's locked decision.
- [N/A] RELOCATIONS: N/A — the phase moves and renames NO file. Every path it touches is
  either created new (`lib-hook-shadow.sh`, `battery-shadow.sh`, `shadow.py`,
  `shadow_bundle.py`, `008_hook_shadow.sql`, `shadows/`) or edited in place.
- [x] OBSERVABILITY: PASS — 11 named structured events listed in §2, each `*_started`
  paired with its `*_completed` (the park-wide pairing guard sees them), all at INFO with
  `run_id` bound by the conductor plus `hook`/`repair_id`; the bash side writes one JSONL
  event per firing carrying stage, both exit codes, the verdict, the tag, the candidate's
  wall time, the input HASH, the tool and the session id — enough to reconstruct any run
  without ever storing the input itself.
- [x] ERROR-SURFACING: PASS — the engine runs OUTSIDE the bot process, so there is no
  Telegram error topic to reach and no user waiting: the surfacing channel is the run row
  (`status='failed'`) plus `logger.exception`, and the OWNER-facing channel is the chat
  report, which the phase explicitly keeps alive (C11: `did_something` counts shadow
  transitions, so a promotion-only Saturday still nags). No path swallows a failure: the
  event-log write is the single deliberate `|| true` (design §4.1) and its loss costs only
  one event, never a decision.
- [x] GROUND-TRUTH: PASS — no third-party library is added, so the External-API ledger has
  no rows to fill; every dependency is in-repo or a POSIX binary, and each was proven
  PRESENT on this machine 2026-08-12: `timeout` `/usr/bin/timeout` · `flock` · `jq` ·
  `sha256sum` · `stat` · `awk` · bash 5.3.9 · `getconf PIPE_BUF /` = 4096 ·
  `git rev-parse --path-format=absolute --git-common-dir` returns the MAIN `.git` from both
  a checkout and a linked worktree (probed with a throwaway repo). Internal facts each carry
  their file:line: `checkout-claim-guard.sh:57` (the systemMessage shape),
  `selfheal-write-gate.sh:50-52` (the lease case), `checker.py:70` (the unfinished-repair
  skip), `store.py:634`/`store.py:660`, `archive.py:41`, `conductor.py:788-795` (the doors
  gate the leg must sit behind), `conductor.py:1019-1046` (the vacuous-probe pre-check that
  C5 turns on), `worktrees.py:39-41` (`_GOVERNED_RE`, why the marker already covers
  `shadows/**`), `batteries.py:153-158` (`_base_env`, the one place T3 edits),
  `tests/tooling/selfheal/test_migrate.py:23` (`_MIGRATION_FILES = 7`),
  `tooling/dry/size_ratchet.py:29` (`MAX_FILE_LINES = 1000`) together with
  `tooling/dry/common/paths.py:6` (`SCAN_ROOTS = ("apps", "libs")` — the line that decides the
  ratchet never reaches `tooling/`; reading only the first of the two would have made this
  plan claim a gate that does not bind), `pyproject.toml:75-105` (the ruff caps). Each named
  symbol is the exact expression the plan's own code or test touches. Nothing is deferred as
  unverifiable-at-Plan.
- [x] CROSS-REFS: PASS — after the final numbering, every internal pointer was re-checked:
  the §4 graph, the §6 map and every «per C<N>» / «(I<N>)» reference resolve to the section
  they name (C1–C16 all exist and all are cited at least once; I1–I9 all exist and each is
  cited by the task in its own table row; T1–T17 all exist and every dependency arrow points
  at a real task).
- [x] RED-FIXTURES: PASS — the three non-trivial RED claims were RUN against the live tree
  on 2026-08-12, not asserted: (1) the `set -e` stanza RED — a hook with `set -euo pipefail`
  and no `|| true` exited **1** on its block case instead of 2, and exited 2 with the
  `|| true` (both transcripts in the probe); (2) the vacuous-probe RED that forces C5 —
  `bash tooling/selfheal/batteries/battery-c.sh` exit **0** `ALL PASS` and
  `battery-git-guards.sh` exit **0** `ALL PASS` on the current tree, so the design's battery
  probes would be parked as already-green; (3) the seed-estate RED —
  `Path('.').glob('.claude/hooks/**/*.sh')` returned the planted
  `.claude/hooks/shadows/demo/demo.sh`. T8's `--admit` RED is scheduled as a step-3 run of
  the exact pilot command. The `ModuleNotFoundError`/`ImportError` fixtures in T6/T7/T8 are
  the exempt new-module case.
- [x] PATH-PIN: PASS — every path cited was `ls`-verified to exist, or is marked as created
  by its task. EXISTS: the 12 hook files, `lib-config-sha.sh`, `lib-checkout-claim.sh`,
  `lib-git-classify.sh`, the 7 batteries, `manifest.json`, `.claude/approved-config.sha256`,
  `tooling/selfheal/{store,model,checker,archive,retro,seed_estate}.py`,
  `tooling/selfheal/engine/{conductor,batteries,hook_repair,worktrees,repair_queue,launchers,limits,interlocks,scheduler}.py`,
  `tooling/selfheal/db/migrations/001..007`, `tests/test_selfheal_guards.py`,
  `tests/test_hook_wiring_drift.py`, `tests/tooling/selfheal/{conftest,test_migrate,test_store,test_checker,test_seed_estate}.py`,
  `tests/tooling/selfheal/engine/{test_limits,test_batteries,test_hook_repair,test_conductor,test_repair_queue,test_launchers}.py`,
  `docs/system/tooling/selfheal.md`, `.claude/rules/{process,selfheal,dev-setup}.md`,
  `.claude/skills/harden-skill/{hooks,spec-template}.md`. CREATED BY A TASK:
  `.claude/hooks/lib-hook-shadow.sh` (T1) · `tooling/selfheal/batteries/battery-shadow.sh`
  (T1) · `.claude/hooks/shadows/**` (written by a fixer, never by Execute) ·
  `tooling/selfheal/db/migrations/008_hook_shadow.sql` (T4) ·
  `tooling/selfheal/engine/shadow_bundle.py` (T6) · `tooling/selfheal/engine/shadow.py` (T8)
  · `tests/tooling/selfheal/engine/test_shadow_bundle.py` (T6) ·
  `tests/tooling/selfheal/engine/test_shadow.py` (T8) ·
  `.git/hook-shadow/**` (runtime, never committed).
- [x] BLAST-GREP: PASS — (a) hardcoded inventories the change invalidates, each with its
  task: `tests/tooling/selfheal/test_migrate.py::_MIGRATION_FILES = 7` → T4 step 1;
  `manifest.json`'s 22 entries → T2 step 3 (all 23 gain a `shadow` flag);
  `test_model_sql_sync.py::test_enum_matches_sql_check[RepairStatus]` → T4 steps 3-4 in ONE
  task, because the enum and the CHECK must move together. (b) migration 008 FKs nothing and
  adds no cross-namespace order problem (the selfheal DB has ONE namespace —
  `tooling/selfheal/db/migrate.py`). (c) ban-/scope-list additions: `SkipReason` gains
  `"shadow_cap"` (T12) and `AttemptStatus`/`RepairStatus` gain `"shadowing"` (T4) — each is
  cross-checked against this plan's own spec for those files and none bans what another task
  mandates. (d) SHRINK-ONLY RATCHETS — RE-DERIVED 2026-08-12 after the first draft got this
  wrong: BOTH ratchets in `tests/tooling/dry/test_size_ratchets.py` walk
  `python_files(root)`, whose `SCAN_ROOTS` is `("apps", "libs")`
  (`tooling/dry/common/paths.py:6`), so **neither reaches a single file this phase writes** —
  `test_noqa_counts_do_not_grow`, `test_no_file_exceeds_cap_outside_allowlist` and
  `test_allowlist_entries_still_violate` are all untouched by it, and that is also why the
  1426-line `conductor.py` is neither red nor allowlisted today. The phase nonetheless adds
  NO `# noqa` and keeps every new file under the house 1000-line norm by the C14 split and
  T9's six-helper decomposition. `test_no_container_get_in_business_code`
  (`tests/test_rule_guards_drift.py`) is likewise untouched: the phase adds no
  `container.get(` and the only two hits of `container.get(`/`make_async_container` under
  `tooling/` are PROSE inside `seed_repairs.py:228,292` red-evidence strings, not code —
  there is no DI container anywhere in `tooling/selfheal/**`, so the DI blast-grep is N/A and
  is recorded as such rather than claimed green. (e) BOUNDARY GUARDS for every package
  touched, each with its update step: `tests/test_selfheal_guards.py` —
  `test_every_wired_hook_has_a_battery_or_is_allowlisted` (T1 adds the manifest row so
  `lib-hook-shadow.sh` is covered; `uncovered` stays EMPTY and never grows),
  `test_settings_and_hooks_match_owner_approved_sha` (re-stamped in T1/T2/T13),
  `test_hooks_door_prose_agrees_across_all_six_sites` (T16 step 3 KEEPS the literal
  `battery-gated`), `test_doors_table_matches_the_state_keys` (no door key is added, so it is
  untouched), `test_estate_has_no_invisible_unicode` (the ⚠️ in the warn message is an
  emoji, not an invisible codepoint — `sanitize.find_invisible` targets zero-width and
  bidi controls); `tests/test_hook_wiring_drift.py` — `test_every_hook_file_is_wired` was
  re-derived by hand and is SAFE by construction: it keys on `hook.name`, so a bundle copy
  named `require-harden-marker.sh` matches the REGISTERED name and is skipped, and
  `lib-hook-shadow.sh` is "called by another corpus file" because the 12 stanzas write its
  filename literally — T2 step 6 verifies this by running the file rather than trusting the
  derivation; `_battery_coverage_universe` likewise rebuilds paths as
  `.claude/hooks/{name}`, so a bundle collapses onto its live hook's already-covered entry.
  PROPERTY TESTS — `grep -rln hypothesis tests/tooling/` (run 2026-08-12) returns SEVEN
  files: `tests/tooling/dry/test_common.py`, `tests/tooling/selfheal/test_home_files.py`,
  `test_journal.py`, `test_sanitize_properties.py`, `test_checker.py`, `engine/test_works.py`,
  `engine/test_properties.py`. Two of them sit on this phase's path and each gets its own
  step: `engine/test_properties.py` pins the LEASE predicates that T12 widens (T12 runs it
  explicitly and updates any pin reading `conflict_paths` as «declared ∪ grants» only), and
  `test_checker.py` is the file T4 step 6 extends — its existing property pins over the
  unfinished-repair skip must be re-read before the status set is widened. The other five
  touch sanitize, the journal, home files, dry and the works legs, none of which this phase
  changes.
- [x] REUSE-CATALOG: PASS — the §1 catalog line names every `cards-*.md` shard read and the
  registry, states the symbol-shard decision with its evidence, names the two nearest
  components (`libs.llm.hooks.claim_guard`, `libs.flows.observer_proposals`) with WHY neither
  is reusable, and lists what IS reused rather than rewritten.
- [x] LINT-FORECAST: PASS, with numbers. (1) Every code block handed to Execute carries
  exact typed signatures — T6 and T7 give the full dataclass and function signatures, T9 and
  T12 give theirs, and the test snippets are fully annotated (`-> None`, typed fixtures);
  every embedded snippet is ≤88 columns. (2) EXISTING functions this phase GROWS, each read
  from the pre-change tree with `uv run ruff check --select PLR0915,PLR0912
  --config 'lint.pylint.max-statements=5' --config 'lint.pylint.max-branches=3'`
  (the caps are lowered only to make ruff PRINT the real counts), run 2026-08-12 — caps are
  50 statements / 12 branches:

  | function | today | after this phase | task |
  |---|---|---|---|
  | `conductor._run_workload` (`conductor.py:702`) | 34 st / 6 br | ~38 / 7 | T10 |
  | `conductor._run_repair_loop` (`conductor.py:856`) | 23 / 4 | ~27 / 5 | T12 |
  | `conductor._verify_and_land` (`conductor.py:1113`) | 23 / 6 | ~29 / 9 | T11 |
  | `hook_repair.battery_admits` (`hook_repair.py:57`) | 14 / 4 | ~19 / 6 | T11 |
  | `repair_queue._skip_reason` (`repair_queue.py:294`) | 7 / 5 | ~9 / 6 | T12 |

  Every post-task number sits well under both caps, so NO extraction is forced and no `# noqa`
  is owed. (An earlier draft of this line carried invented counts and a T10 extraction
  justified by a cap breach that does not exist — the measurement above replaces both; T10's
  guarded helper stays for the one-failure-contract reason stated there, not for size.)
  `selfheal-write-gate.sh` and the 12 stanza'd hooks are bash and carry no ruff counter.
</content>
</invoke>
