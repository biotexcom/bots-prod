# selfheal-hook-shadow — design

Pre-phase 2 before selfheal-ф7 (owner word 2026-08-11). Parent machine: the shipped selfheal
engine (`docs/system/tooling/selfheal.md`); this design extends its hook-repair lane.

## 1. Problem

**Context.** The machine can repair every open-door artifact kind except the one that gates
everything else: hooks systematically park. Live queue today: 457 `waiting`
(`require-harden-marker.sh`, 2 attempts burned), 719 `waiting` (`block-git-push.sh`, 2
attempts), 776 `open` (`checkout-claim-guard.sh` — the retro's re-cluster of parked 332+436),
plus proposals 547/715 and open 791 behind them. Two independent walls cause the parking:

- **The live-fire wall (`process.md` §Hard boundaries).** A hook that reads its own process
  context is NOT proven by its scenario battery — the battery feeds fake stdin to a shell the
  real event never spawns (repair 258: 27 green scenarios, failed live twice). The machine has
  NO live-fire mechanism, so for this hook class it structurally cannot produce sufficient
  evidence, however good the fix.
- **The division-of-labor wall (read from the pilots' own verdicts).** Verifiers reject hook
  diffs for steps the fixer structurally cannot perform: 457 was refused for not re-stamping
  `.claude/approved-config.sha256` — a file only the conductor may touch
  (`worktrees.py::restamp_config_manifest`); 332 was refused for placing battery scenarios
  outside `tooling/selfheal/batteries/` — outside its lease; 719's probe was malformed JSON by
  construction, so its rerun proved nothing.

**Decision drivers.** (a) **FULL AUTOMATION — owner word 2026-08-11 (in-session): hooks heal
with ZERO owner participation; the owner's only remaining touches are the post-hoc veto and
reopening a self-closed breaker, both optional emergency brakes, never process steps.**
(b) Evidence must be mechanical and REAL — live process topology + real traffic, never
opinion; (c) zero enforcement gap during rollout — the old hook keeps deciding until the
candidate is proven; (d) blast radius of a bad candidate ≈ 0 — it must not be able to block or
break a session; (e) `settings.json` untouched forever — shadow rides inside hook CONTENT;
(f) the scenario battery stays NECESSARY, never retired; (g) per-session overhead near zero
when nothing is shadowed; (h) the machinery itself must be battery-provable.

**Success criteria.** The three pilots (457, 719, 776) travel the full ladder — candidate
installed as shadow → real-traffic agreement weeks → enforce swap — with zero owner
involvement; a wrong candidate is caught by a real disagreement and auto-disabled without ever
having decided anything; `process.md`'s live-fire requirement is satisfied mechanically for
machine repairs.

**Out of scope.** `settings.json` and hook WIRING · info/lifecycle hooks (`session-start.sh`,
`skill-eval.sh`, the compaction pair, `checkout-claim-session-start/end.sh` — output-shaped or
state-writing; v1 shadows decision gates only) · the OOM cause (repair 803) · ф7 skills merge ·
frozen-limit changes beyond the new shadow knobs · bot code · deploy.

## 2. Decision

**Options considered.**

- **A. Synchronous in-line shadow (self-exec dispatch).** One shared lib sourced by every
  decision hook; when a candidate bundle exists, the hook re-runs its own file (env-flagged)
  to get the OLD decision, runs the candidate with the same stdin, compares exit codes, logs,
  replays the old output verbatim and exits with the old code. Old decides at every rung until
  the enforce swap.
- **B. Detached/async shadow.** The hook exits with the old decision immediately; a detached
  background process runs the candidate and logs. Zero added latency, but non-deterministic
  (events lost on session exit), a disable-flag write race, and the machinery itself is much
  harder to battery-prove.
- **C. Generic dispatcher hooks.** Every hook body becomes a thin shim dispatching to
  versioned implementations (a mini feature-flag system). Maximum flexibility, but all 23
  hooks turn into indirection — auditability and the minimal-delta law suffer, and the
  approved-config churn doubles.
- **D. Engine-driven live-fire probe.** No shadow: the Saturday engine spawns a REAL
  `claude -p` session in a scratch checkout with the candidate installed and drives it to fire
  the hook, reading the real outcome. Real topology, but an AUTHORED scenario — it can never
  discover the 332-class defect (a heredoc payload no battery author imagined); that class is
  found only by real traffic distribution.

**Weighted matrix** (criteria from the drivers; weights fixed before scoring):

| Criterion (weight) | A | B | C | D |
|---|---|---|---|---|
| Promotion-evidence quality: real traffic + real topology (30) | 5 | 5 | 5 | 2 |
| Rollout safety: no gap, ~0 blast radius (25) | 5 | 4 | 4 | 5 |
| Machinery battery-provable, deterministic (15) | 5 | 2 | 4 | 3 |
| Per-session overhead (10) | 4 | 5 | 4 | 5 |
| Simplicity + auditability, minimal delta (15) | 4 | 3 | 2 | 3 |
| Time-to-enforce (5) | 3 | 3 | 3 | 5 |
| **Total (500 max)** | **465** | 390 | 395 | 350 |

**Chosen: A.** Sensitivity: doubling the overhead weight at simplicity's expense still leaves
A ahead of B by determinism alone; D's evidence score is disqualifying for the exact defect
class the pilots carry. D survives as a NOTED future extension (a topology probe for
near-zero-traffic hooks), not built now.

### 2a. Research grounding — the disagreement question (verified at source 2026-08-11)

Owner question: how does the industry separate an INTENDED divergence (the fix is supposed to
change the decision) from a regression, and does anyone auto-revert on one mismatch? Three
web sweeps (Scientist family · traffic-diff tools · policy/progressive delivery), every
load-bearing fact below re-opened and confirmed in main context:

1. **Expected differences are DECLARED, never guessed.** Scientist holds them in the
   EXPERIMENT DEFINITION beside `use`/`try`: `ignore` blocks exist for mismatches «for
   reasons you know and understand but haven't yet fixed», and «If there are any ignore
   blocks, the candidate behavior is _guaranteed_ to be different» — declared, reviewed,
   temporary debt (github.com/github/scientist README, verified). Diffy/Keploy/Speedscale do
   the same with config-side ignore rules; no surveyed engine infers intent.
2. **Errors are never "expected".** Scientist: «The ignore blocks are only called if the
   _values_ don't match» — an exception is compared by its own explicit comparator, never
   ignore-listed away (verified). Diffy separates NOISE (its two-old-instances floor) from
   semantic diffs.
3. **Undeclared mismatch fails loudly.** Scientist's `raise_on_mismatches` raises
   `MismatchError` on any unignored mismatch (verified) — the CI backstop against
   under-declaring.
4. **Single-mismatch rollback exists only as a NAMED opt-in, never the default.** Kayenta:
   a metric marked `critical: true` «immediately sets the canary score to 0» (spinnaker.io
   judge doc, verified); everything else surveyed is rate/window/threshold-based (Diffy dual
   thresholds, SageMaker 2×10-min alarm windows, Flagger failed-checks threshold; Argo
   Rollouts' `failureLimit: 0` default is the other named zero-tolerance case).
5. **Where a judgment call remains, the industry sits a HUMAN** (Gatekeeper dryrun review —
   no automated dryrun→deny promotion exists, verified; Mixpanel spot-checks; Uber per-team
   custom logic). Guardrail-vs-primary metric split (LaunchDarkly/Statsig): the metric a
   change is MEANT to move is excluded from the rollback trigger; separate untouched
   guardrails do the gating.

**The disagreement mechanism this design adopts (§4.4)** maps those findings onto the owner's
full-automation directive: declarations live in the HARNESS (`shadow.json`, Scientist's
model), the runtime tag comes from the candidate (the only place the state is known) but is
accepted ONLY against the declared allowlist; the battery pins the tags to their scenarios
(the `raise_on_mismatches` analog); errors/timeouts are never excusable and ride their own
budget (Diffy's noise separation); agreement-on-the-unchanged-surface is the guardrail and
the declared-divergence surface is the excluded primary (LaunchDarkly/Statsig split); and the
owner's «ONE unexplained disagreement kills» stays — our comparator is deterministic (same
input, same state, both ran clean), so a true disagreement is semantic, not statistical, and
the kill costs nothing (the old hook was deciding anyway) — the Kayenta `critical: true`
shape, chosen deliberately. Where the industry sits a human, this machine sits its EXISTING
zero-context verifier at install time; after install everything is arithmetic.

**Reuse verdict:** compose `tooling/selfheal/engine/batteries.py::judge_hook_change` (the
HOOKS_DIR-parameterized judge — extended to judge a candidate OVERLAID onto the hooks dir),
`tooling/selfheal/engine/hook_repair.py` (the two hook belts — the shadow flow slots between
them), `tooling/selfheal/engine/worktrees.py::restamp_config_manifest`/`revert_commit`, and
the `.claude/hooks/lib-checkout-claim.sh` estate pattern (shared sourced hook lib + journal in
the COMMON git dir + advisory→enforce mode ladder, proven on the 2026-07-28 flip); build new
(no catalog neighbour — the dry cards cover bot components under `apps/`+`libs/`; the reuse
probe over `tooling/selfheal` + `.claude/hooks` returned 0 relevant symbols and 0 duplicate
families) for the two genuinely new units: `lib-hook-shadow.sh` and
`tooling/selfheal/engine/shadow.py`.

## New components/concepts

Probe run (dry-3 gate): `uv run python -m tooling.dry.probe.reuse_probe "hook shadow runner
lib, shadow candidate install, promotion ladder shadow warn enforce, agree disagree event log
journal, auto revert disable quarantine flag, streak evaluation judge, staged rollout advisory
mode" --area tooling/selfheal --area .claude/hooks` (2026-08-11).

Report: `SOURCES: symbols ok · registry ok · live_code ok · features ok · glossary 4 rows`.
Similar symbols: 7-of-473 raw matches shown, all bot-domain enums (`BloodType`, `City`,
`ContactStatus`, `Disposition`, `FileCategory`, `FileSource`, `LlmProvider`) — name-overlap
noise, no mechanism overlap. Similar features: logging-registry and capture docs — no overlap.
**Duplicate families in the probed areas: 0** (repo total 22, none in scope). Nothing in the
catalog is a neighbour of a shadow runner, a promotion ladder or an agreement log; the closest
real precedents are the un-carded estate mechanisms named in the Reuse verdict, which this
design composes rather than re-invents.

## 3. Changes — overview

| № | What changes | Files |
|---|---|---|
| 1 | **`lib-hook-shadow.sh`** — the shadow dispatch lib: fall-through fast path (one directory `stat`, stdin untouched) when no live candidate; otherwise read stdin once, self-exec the hook's own file (`HOOK_SHADOW_INNER=1`) for the OLD decision, run the candidate bundle (`HOOK_SHADOW_EXEC=1`, `timeout 2`), compare EXIT CODES, log one JSONL event, replay the old stdout/stderr verbatim, exit with the old code. Verdicts: `agree` / `intended` / `disagree` / `cand_error` / `cand_timeout`. ONE `disagree` writes the disable flag on the spot. Any lib failure fails OPEN into the original body — the shadow can never block a session. | `.claude/hooks/lib-hook-shadow.sh` (new) |
| 2 | **Dispatch stanza** — one identical ~4-line block at the top of every DECISION hook (13 gates: the 8 Bash-matcher PreToolUse hooks + `require-harden-marker.sh`, `selfheal-write-gate.sh`, `checkout-claim-guard.sh`, `require-agent-model-tag.sh`, `config-change-watchman.sh`); manifest entries gain `"shadow": true/false` (the ground truth of which hooks are decision hooks); a drift-lock test asserts every `shadow: true` hook carries the stanza. | the 13 hook files; `tooling/selfheal/batteries/manifest.json`; `tests/test_selfheal_guards.py` |
| 3 | **Shadow bundle home** `.claude/hooks/shadows/<hook-name>/` — the FULL candidate (hook file + every lib it sources, unmodified ones copied verbatim, so a lib repair shadows via its consuming decision hook) + `shadow.json` (stage `shadow`/`warn`, repair_id, `old_sha` of the live hook at install, installed_at, **`expected_divergences` — the declared tag allowlist**). Committed, auditable, covered by the existing `lib-config-sha.sh` manifest (it already globs `.claude/hooks/**/*.sh`). `seed_estate.py` excludes `shadows/**` — a candidate is its repair row's artifact, never an estate row. | `.claude/hooks/shadows/` (new), `tooling/selfheal/seed_estate.py` |
| 4 | **Runtime records in the COMMON git dir** (the `lib-checkout-claim.sh` journal precedent — one home for main checkout + all worktrees, never committed): `.git/hook-shadow/events.jsonl` (ts, hook, stage, old_exit, cand_exit, verdict, tag, cand_ms, input sha — NEVER raw input), `.git/hook-shadow/<hook>.disabled` (the kill flag, honored by every checkout instantly), `.git/hook-shadow/disagree-*.json` (quarantined full inputs+outputs for diagnosis — read as foreign files, never injected into any prompt). | runtime only (lives inside `.git/`) |
| 5 | **Engine module `tooling/selfheal/engine/shadow.py`** — Saturday's shadow leg: process disable flags (revert the install commit, park the row `waiting` with the event); ingest the log; per live shadow compute the week's verdict; promote `shadow → warn` and `warn → enforce` when the rung's window is clean (thresholds in №7); the ENFORCE swap is mechanical — refuse if the live hook's sha moved from `shadow.json.old_sha`, else copy the candidate over the live hook, delete the bundle, re-run the battery against the installed set, commit in the conductor's own name, re-stamp the config sha, stamp the row `fixed` with `green_tier='fact'`; a shadow older than the max age with insufficient traffic → parking, reason `insufficient live traffic`. Wired into `conductor.py::_run_workload` as its own step (after the battery sweep, before the repair loop) + report lines; every stage transition clears the row's `meta.reported_at` so the catch-up report re-renders it. Log rotation + quarantine pruning after ingest. | `tooling/selfheal/engine/shadow.py` (new), `tooling/selfheal/engine/conductor.py`, `tooling/selfheal/store.py` |
| 6 | **Hook-repair flow rerouted through the ladder** — a `kind='hook'` fixer no longer edits the live hook: it writes the candidate BUNDLE + `shadow.json` (stage `shadow`, declared divergence tags); its lease auto-extends to `.claude/hooks/shadows/<hook>/**` and the hook's own battery file (kills the 332-class refusal); `battery_admits` judges the candidate OVERLAID onto the worktree's hooks dir; a diff touching the LIVE hook file is refused mechanically; the merge installs the shadow and the row becomes `shadowing`. Engine-authored prompt footer for hook fixers AND their verifiers states the division of labor: the conductor owns the config re-stamp and the promotion (their absence in the diff is NOT red — kills the 457-class refusal); battery scenarios for the CHANGED behavior go into the battery file; deliberate divergences must be declared in `shadow.json` and tagged at the changed branch (`HOOK_SHADOW_INTENDED: <tag>` on stderr, gated on `HOOK_SHADOW_EXEC`), each pinned by a battery scenario; process-context reads must ancestry-walk, never bare `$PPID` (repair 258). | `tooling/selfheal/engine/hook_repair.py`, `worktrees.py`, `launchers.py`, `repair_queue.py` |
| 7 | **New limits** (in `EngineLimits`, drift-locked): per-rung promotion window — min 7 days AND min 50 firings AND 0 unexplained disagreements AND ≤3 candidate errors/timeouts AND intended-divergence share ≤20% of firings; max 4 concurrent live shadows; max shadow age 8 weeks. With Saturday cadence: install Sat-0 → warn Sat-1 → enforce Sat-2 (≈2 weeks per hook repair), fully automatic. The owner CAN promote by word any day (optional accelerator, never a process step). | `tooling/selfheal/engine/limits.py`, `tests/tooling/selfheal/engine/test_limits.py` |
| 8 | **The shadow lib's own judge** — `battery-shadow.sh` + a manifest row for `lib-hook-shadow.sh`: replay fidelity (stdout/stderr/exit byte-identical through the dispatcher), the fall-through path consumes no stdin, the skip env is honored, one disagreement writes the flag, the declared-tag allowlist is enforced, lib failure fails open. `batteries.py::run_battery` sets `HOOK_SHADOW_SKIP=1` so battery/sweep scenarios NEVER pollute the real-traffic log with synthetic agreements. HOUSE RULE: `lib-hook-shadow.sh` itself never rides its own ladder (verify-the-verifier — its repairs are battery + owner-word, like the gate scripts). | `tooling/selfheal/batteries/battery-shadow.sh` (new), `manifest.json`, `tooling/selfheal/engine/batteries.py` |
| 9 | **DB migration 008** — status `shadowing` joins `chk_repairs_status` (a row whose candidate is live on the ladder: not launchable, not fixed, honestly in between); `RepairStatus.SHADOWING` in `model.py`; the checker's unfinished-repair skip widens to `('open','waiting','shadowing')` (`checker.py:70`); store writers, the report and the queue reads learn the status. | `tooling/selfheal/db/migrations/008_hook_shadow.sql`, `store.py`, `model.py`, `checker.py` |
| 10 | **Rule + spec sync** (door contract: marker · guard · journal · own commit · zero-context wording reader): `process.md` §Hard boundaries LIVE-FIRE paragraph gains the shadow clause — for MACHINE repairs the ladder IS the mechanized live-fire (the battery stays NECESSARY, never sufficient, unchanged); `.claude/rules/selfheal.md` doors-table hook row notes the ladder; `docs/system/tooling/selfheal.md` gains the shadow section (knowledge-sync gate, spec-template). | `.claude/rules/process.md`, `.claude/rules/selfheal.md`, `docs/system/tooling/selfheal.md` |
| 11 | **Pilot re-equips** — 457 and 719 re-equipped `waiting → open` with shadow-shaped prescriptions (bundle path, declared divergence tags, battery expectations) and honest probes (719's malformed probe replaced by a battery `cmd:`); 776 (already open) gets its prescription's verifier expectations aligned with the new division of labor. Rows 791/547/715 stay untouched — not pilots; they inherit the lane once it is proven. | selfheal DB rows (journaled), no code |

**Folder/package layout (owner-approved 2026-08-11 in-session):** new files land in the two
existing homes only — `.claude/hooks/lib-hook-shadow.sh` + `.claude/hooks/shadows/<hook>/`
(estate side) and `tooling/selfheal/engine/shadow.py` +
`tooling/selfheal/batteries/battery-shadow.sh` (engine side). Runtime traces live under the
common `.git/hook-shadow/`. No new top-level directory, no new package.

## 4. Detail

### 4.1 `lib-hook-shadow.sh` — the dispatcher

One public function, `hook_shadow_dispatch <hook-file-path>`, called by the stanza (§4.2).

- **Fast path (the every-session cost).** Returns control to the original body — with stdin
  UNTOUCHED — when any of: `HOOK_SHADOW_INNER` or `HOOK_SHADOW_SKIP` is set; the bundle dir
  `$(dirname "$0")/shadows/$(basename "$0" .sh)/` does not exist; the disable flag exists;
  `shadow.json` is unreadable or its `stage` is not `shadow`/`warn`. Cost: one `stat`.
- **Live path.** `INPUT=$(cat)` once. OLD: `HOOK_SHADOW_INNER=1 bash "$0" <<<"$INPUT"`,
  capturing stdout, stderr, exit code — this is the authoritative decision. CANDIDATE:
  `HOOK_SHADOW_INNER=1 HOOK_SHADOW_EXEC=1 timeout 2 bash "<bundle>/<hook>.sh" <<<"$INPUT"`,
  captured the same way. Compare exit codes (exact integer equality = agreement). Log one
  event (§4.3). Replay the old stdout verbatim, the old stderr to stderr, `exit <old_exit>`.
- **Failure law (fail-open, ordered).** Before stdin is read, ANY lib problem → fall through
  to the original body. After stdin is read, the OLD self-exec result is authoritative; a
  candidate failure is a logged verdict, never an influence; a logging failure is swallowed
  (`|| true`). If the OLD self-exec itself cannot run, the dispatcher exits 2 with a
  fail-closed message — the same law every gate already follows for its own tool failures.
- **Warn-stage visibility.** On a non-`agree` verdict in stage `warn`, the dispatcher makes
  the event visible to the session: a `{"systemMessage": "⚠️ hook-shadow (warn): …"}` line
  when the old hook produced NO stdout (the common case — gates are silent on pass; the
  checkout-claim advisory precedent), else a stderr line. Stage `shadow` is always silent.
- The candidate runs with the same cwd and env as the real firing minus the two shadow
  variables' absence — its ancestry still contains the real `claude` process, so
  ancestry-walking context reads (the house pattern since repair 258) see the real topology;
  only the immediate `$PPID` differs, and bare `$PPID` is already an outlawed pattern.

### 4.2 The stanza and its drift-lock

At the very top of each decision hook (after the shebang/comment header, before any logic):

```bash
# hook-shadow dispatch (selfheal-hook-shadow; drift-locked — do not edit)
if [ -z "${HOOK_SHADOW_INNER:-}${HOOK_SHADOW_SKIP:-}" ] \
   && [ -d "$(dirname "$0")/shadows/$(basename "$0" .sh)" ]; then
  . "$(dirname "$0")/lib-hook-shadow.sh" 2>/dev/null && hook_shadow_dispatch "$0"
fi
```

The dispatch function EXITS the process itself when it handled the firing; every fast-path
return falls through with stdin untouched. The exact `set -e`-safe form is fixed at Plan and
pinned by a battery scenario (a hook under `set -e`/`set -u` must fall through, not die).
`manifest.json` entries gain `"shadow": true|false`; the drift-lock in
`tests/test_selfheal_guards.py` walks every `shadow: true` entry and asserts the marker line
is present in the hook file; `engine/shadow.py` refuses to install a bundle for a hook whose
manifest says `shadow: false` or whose live file lacks the marker.

### 4.3 The bundle, the manifest, the event log

`shadow.json` (written by the fixer, judged by the verifier at install, stage flipped only by
the engine in its own commits):

```json
{
  "stage": "shadow",
  "repair_id": 457,
  "old_sha": "<sha256 of the live hook file at install>",
  "installed_at": "2026-08-15T03:20:00Z",
  "expected_divergences": [
    {"tag": "stale-marker-expiry",
     "description": "a marker older than 24h now blocks where the old hook passed"}
  ]
}
```

Event log line (`.git/hook-shadow/events.jsonl`, O_APPEND, one short line ≪ PIPE_BUF so
concurrent sessions never interleave):

```json
{"ts":"…","hook":"require-harden-marker","stage":"shadow","old_exit":0,"cand_exit":2,
 "verdict":"intended","tag":"stale-marker-expiry","cand_ms":41,"input_sha":"a1b2c3d4e5f6",
 "tool":"Edit","sid":"<session id>"}
```

No raw input ever enters the log (the selfheal injection law). A `disagree` event
additionally quarantines the full input + both outputs to
`.git/hook-shadow/disagree-<ts>-<hook>.json` — opened by a diagnosing fixer with Read as a
foreign file, never spliced into a prompt. `shadow.json` is not a `.sh` file, so engine stage
flips do not touch the config sha; the bundle's `.sh` files ARE covered by `lib-config-sha.sh`
(recursive glob), so install, enforce-swap and removal each ride the existing conductor
re-stamp.

### 4.4 Verdicts — the disagreement mechanism (grounded in §2a)

Given both processes ran (old exit `o`, candidate exit `c`):

- `agree` — `o == c`. The guardrail surface.
- `intended` — `o != c` AND the candidate's stderr carries `HOOK_SHADOW_INTENDED: <tag>` AND
  `<tag>` is in `shadow.json.expected_divergences` (mechanical string match against the
  harness-held allowlist — Scientist's model; the candidate emits the tag because only it
  knows the state, but it can only "spend" declared tags). Counted, reported, never a kill.
- `disagree` — `o != c` with no tag or an undeclared tag. ONE such event: the dispatcher
  touches `.git/hook-shadow/<hook>.disabled` immediately (the shadow stops running park-wide;
  behavior stays exactly the old hook's) and quarantines the input; Saturday reverts the
  install commit and parks the row `waiting` with the event. Deliberate single-event kill —
  our comparator is deterministic, and the kill costs nothing (the Kayenta `critical: true`
  shape, §2a-4).
- `cand_error` / `cand_timeout` — the candidate crashed, timed out, or `timeout` killed it.
  NEVER excusable by a tag (errors are not values — §2a-2), never a kill (noise, not
  semantics), but budgeted: >3 in the rung window blocks promotion; a persistent offender
  ages out at the 8-week cap and parks.

Anti-tag-spray belts, all mechanical: the allowlist is judged against the prescription by the
zero-context verifier at install; every declared tag must have a battery scenario proving it
fires exactly on its declared case (the `raise_on_mismatches` analog — §2a-3); the
intended-share ceiling (≤20% of the rung's firings) parks a candidate whose "expected"
divergences dominate real traffic — the pilots' defects are edge-shaped, not majority-shaped.

### 4.5 `engine/shadow.py` — the Saturday leg

Runs in `_run_workload` after the battery sweep (step 3b), before the repair loop, so a
disable or a promotion is settled before new hook repairs launch. In order:

1. **Disable flags.** For each `<hook>.disabled`: `revert_commit` the install commit, remove
   the bundle, park the row `waiting` with `meta.shadow = {killed_at, event, quarantine}`,
   clear `meta.reported_at`. A failed revert follows the existing
   `_open_revert_failed_finding` path (urgent row).
2. **Ingest.** Parse `events.jsonl` since the last run per live bundle; write per-shadow
   metrics rows (`shadow_firings`, `shadow_agreements`, `shadow_intended`, `shadow_errors`).
3. **Promotion.** A rung window is clean when: ≥`shadow_min_days_per_rung` since the last
   transition AND ≥`shadow_min_firings_per_rung` events AND 0 `disagree` AND ≤
   `shadow_error_budget` errors AND intended share ≤ `shadow_intended_share_max`. Clean at
   `shadow` → stage `warn` (edit `shadow.json`, own commit). Clean at `warn` → ENFORCE:
   refuse if sha256(live hook) ≠ `old_sha` (the world moved — disable + park, reason
   `superseded`); else copy the candidate over the live hook, delete the bundle, run the
   battery against the installed set (red → revert the swap commit + park), commit, re-stamp
   the config sha, stamp the row `fixed` (`green_tier='fact'`, `result_summary` names the
   ladder evidence: N firings, M days, K intended).
4. **Expiry.** age > `shadow_max_age_weeks` and the window never filled → disable + park,
   reason `insufficient live traffic` (a hook that almost never fires keeps battery-only
   evidence; option D of §2 is the noted future answer for that class).
5. **Housekeeping.** Rotate the ingested log tail; prune quarantine files older than the max
   age; every transition clears `meta.reported_at` so the catch-up report re-renders the row.

The step is guarded like every close-out leg: its failure marks the run `failed` but never
masks the repair loop's own outcome.

### 4.6 The rerouted hook-repair flow

- **Queue/lease** (`repair_queue.py`, `worktrees.py`): for `kind='hook'` rows the lease set
  (`conflict_paths`) and the worktree grants (`create_fixer_worktree(extra_roots=…)`) and the
  landing check (`validate_diff_scope`) all gain, in lockstep, `.claude/hooks/shadows/<hook>/`
  and `tooling/selfheal/batteries/<its battery file>`. Two hook repairs whose bundles or
  batteries overlap are serialized by the existing ready-queue conflict rule.
- **Fixer contract** (`launchers.py`, a `_SHADOW_BLOCK` beside `_FRESHNESS_LINE`, appended
  for `kind='hook'`): write the candidate as a full bundle; NEVER edit the live hook (the
  landing check refuses it mechanically); declare every deliberate behavior change as an
  `expected_divergences` tag + the stderr tag at the changed branch + a battery scenario per
  tag; the conductor owns the config re-stamp and the promotion; ancestry-walk, never bare
  `$PPID`.
- **Verifier contract** (same block, verifier variant): the verdict bar is the bundle diff +
  battery evidence; conductor-owned steps (re-stamp, promotion, enforce) are NOT missing
  parts; declared divergences must be justified by the prescription.
- **`battery_admits`** for a shadow repair: build a temp hooks dir = the worktree's
  `.claude/hooks/` with the bundle's files overlaid at their LIVE names, run
  `judge_hook_change` against it — the battery judges the candidate as if installed, before
  the verifier ever sees the diff.
- **Merge** installs the bundle; the row is stamped `shadowing` (not `fixed` — the attempt
  succeeded, the repair has not). `settle_landed_hook` keeps its duty against the installed
  set (with `HOOK_SHADOW_SKIP=1` in the battery env, §4.8).
- `_BOT_CODE_RE` and the vacuous-probe pre-check keep working unchanged; a `shadowing` row is
  invisible to `fetch_open_repairs` (status filter is `open`).

### 4.7 Limits

New `EngineLimits` fields (engineering defaults born with this design, drift-locked like the
rest): `shadow_min_days_per_rung=7` · `shadow_min_firings_per_rung=50` ·
`shadow_error_budget=3` · `shadow_intended_share_max=0.20` · `shadow_max_live=4` (the engine
installs no fifth shadow while four ride; latency is paid only on shadowed hooks) ·
`shadow_max_age_weeks=8`.

### 4.8 The shadow lib's own judge

`battery-shadow.sh` scenarios (manifest row: `lib-hook-shadow.sh` → `battery-shadow.sh`):
no-bundle fall-through leaves behavior and stdin byte-identical; replay fidelity of stdout /
stderr / exit through a live shadow; `HOOK_SHADOW_SKIP` short-circuits; one undeclared
disagreement writes the flag and a flagged hook stops running its candidate; a declared tag
is accepted, an undeclared one is not; candidate timeout → `cand_timeout`, never a kill; lib
sourcing failure falls through. `batteries.py::run_battery` adds `HOOK_SHADOW_SKIP=1` to the
battery env (beside the existing `HOOKS_DIR` handling), so every battery, the weekly sweep and
`settle_landed_hook` are invisible to the real-traffic log. House rule (recorded in the spec
section and the manifest comment): the shadow lib never rides its own ladder — a session must
not let the mechanism verify its own repair; its changes are battery + hand live-fire /
owner word, the same class as the gate scripts that check other doors.

### 4.9 Migration 008 and status wiring

`008_hook_shadow.sql`: re-bind `chk_repairs_status` with `shadowing` added (same
drop-and-re-add shape as migrations 005/006). `model.py::RepairStatus` gains `SHADOWING`;
`checker.py:70`'s unfinished-repair skip becomes `status IN ('open','waiting','shadowing')`
(a hook mid-ladder must not be double-queued by the rot checker); `store.py` accepts the
status in `record_attempt_result`; the catch-up report renders a `shadowing` row as
`id · path · «shadow live: stage S, N firings, 0 disagreements»` from `meta.shadow`.

### 4.10 Rule and spec edits (shipped at Execute through the door contract)

- `process.md` §Hard boundaries, the LIVE-FIRE paragraph: add that a MACHINE hook repair
  satisfies the live-fire requirement through the shadow ladder (real firings on real
  topology, evidence in the event log), while the scenario battery stays NECESSARY and never
  sufficient — unchanged for hand repairs.
- `.claude/rules/selfheal.md` doors table, the hooks row: append the ladder to the door's
  description (battery-gated + shadow-laddered for machine repairs).
- `docs/system/tooling/selfheal.md`: a new «Hook shadow ladder» section (spec-template form)
  documenting §§4.1–4.9 as shipped.
Each rule edit carries the marker, keeps a green guard test, gets the zero-context wording
reader in its editing session, and ships in its own commit — the standing contract.

### 4.11 Pilot re-equips (Execute task, journaled)

- **457** (`require-harden-marker.sh`): prescription rewritten for the bundle flow; declared
  tags `stale-marker-expiry` (24h expiry blocks where old passed) — the wording half changes
  no decisions and needs no tag; probe → `cmd: bash tooling/selfheal/batteries/battery-c.sh`.
- **719** (`block-git-push.sh`): prescription keeps its PRIMARY (refusal message names the
  ExitWorktree route — no decision change, no tag) and SECONDARY (remote `'.'` passes —
  declared tag `local-dot-remote`); the malformed probe replaced by
  `cmd: bash tooling/selfheal/batteries/battery-git-guards.sh`.
- **776** (`checkout-claim-guard.sh`): already `open` with a sound probe; prescription gains
  the bundle-flow paragraph + declared tag `payload-text-not-target` (the heredoc false-block
  now passes — a divergence only when the old hook false-blocked).
Status moves and prescription edits are recorded through the journal (owner-word engine/DB
edits, this phase's own commits).

## 5. Grill results

Pre-mortem in design-grill mode («3 months later it failed — why?»), red-team and inversion;
each finding carries its mitigation (all mitigated in §4, none deferred):

1. **Intended-divergence auto-kill** — a correct fix dies on its first correct firing under a
   naive one-strike rule. → §4.4: harness-declared tag allowlist + candidate tags + battery
   pins; only UNDECLARED disagreement kills.
2. **Synthetic traffic poisons the log** — batteries/sweep/settle execute installed hooks
   with fake stdin; their events would inflate the streak (the exact battery≠live-fire
   confusion this phase cures). → §4.8: `HOOK_SHADOW_SKIP=1` in the battery runner env, pinned
   by a scenario.
3. **Trivial-pass streak = coverage illusion** — 50 agreements can be 50 `ls` passes; the
   push branch may never fire. → accepted honestly: the shadow proves parse+context+
   distribution safety; the battery remains the decision-branch judge (driver f); the report
   prints the streak's composition (non-zero-exit counts) so the evidence is legible.
4. **Immediate-parent topology differs in shadow-exec** — a bare-`$PPID` candidate measures
   the dispatcher shell, not the installed reality. → ancestry-walking is the house pattern
   (repair 258); the fixer contract restates it; residual gap documented, accepted.
5. **Worktree stranding** — per-checkout flags/logs would let a worktree session keep running
   a killed candidate. → §3 row 4: everything lives in the COMMON git dir (checkout-claim
   precedent).
6. **Enforce-swap drift** — master moved between install and swap; a 2-week-old candidate
   would silently revert an interim change. → §4.5-3: sha check against `old_sha`; mismatch =
   disable + park `superseded`; same-artifact repairs are lease-serialized anyway.
7. **Stanza rot** — a future hook lacks the stanza; its shadows silently never run. →
   §4.2: manifest `shadow:` flag + drift-lock test + the engine's install-time refusal.
8. **Zombie shadows** — a near-zero-traffic hook (config-change-watchman) never fills the
   window; the row sits `shadowing` forever and the artifact is invisible to the rot checker.
   → §4.5-4: 8-week expiry parks with an honest reason; option D noted as the future answer.
9. **Replay infidelity** — the dispatcher is the highest-blast-radius file in the estate: a
   bug breaks 13 gates at once. → §4.8: its own battery with byte-fidelity scenarios; manifest
   coverage means `door_hook` demands it green; fail-open law in §4.1.
10. **Quarantine PII/injection** — disagreement inputs can carry secrets. → §4.3: log carries
    hashes only; quarantine files are foreign-file reads, never prompt-spliced; pruned at max
    age.
11. **Trigger-happy kill on a loaded box** — a candidate `timeout` during an OOM Saturday is
    not a semantic disagreement. → §4.4: errors/timeouts are their own budgeted verdict,
    never a kill.

Inversion (what would guarantee failure — none present): comparing raw stdout bytes (wording
changes are the point of many fixes) — we compare exit codes; giving the candidate any
authority before enforce — never; retiring the battery — driver (f); touching `settings.json`
— never; a blocking shadow lib — the fail-open law. Prerequisite feasibility: everything is
in-repo bash/python/psql; no owner-side or external setup exists to fail.

## 6. Self-review

Author pass over the finished doc: duplication — none found (each mechanism has one home;
the dispatcher's law stated once in §4.1, referenced elsewhere). Bottleneck — the dispatcher
adds one hook-body re-exec + one candidate run ONLY on shadowed hooks (≤4 at a time, ~2 weeks
each); the fast path is one `stat`. Contradictions between sections — §3 rows re-checked
against §4 details after the §2a research landed (the `intended` verdict, `shadow.json`
allowlist and the two ceilings were added to BOTH). SIGNATURE-VS-PROSE — the stanza's
fall-through contract vs the dispatcher's exit behavior was the one live conflict found
(a `&& exit $?` draft would have exited on fast paths too); resolved by fixing the contract:
the dispatcher exits the process itself only when it handled the firing (§4.1/§4.2), and the
battery pins the `set -e`-safe form. Scope — one phase; the eleven §3 rows are one coherent
mechanism plus its pilots, no independent subsystem to split. Unproven assumptions — the
harness-shows-systemMessage behavior for warn-stage visibility follows the shipped
checkout-claim advisory path (proven live 2026-07-20+); Claude Code hook stdin/exit semantics
are read from the repo's own working hooks, not from memory. Every owner decision this session
is inlined where it binds: full automation (§1 driver a), folder layout (§3 footer), the
research-grounded disagreement mechanism (§2a/§4.4).

## 7. Out of scope

See §1 Out-of-scope; additionally noted for the future, not built now: option D (an
engine-spawned real-session topology probe) for hooks with near-zero traffic; comparing JSON
decision payloads (v2 — v1 compares exit codes only); shadowing the info/lifecycle hooks;
extending the ladder to the home-lane estate (no hooks live there).
