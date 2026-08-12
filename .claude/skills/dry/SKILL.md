---
name: dry
description: Catalog of this repo's reusable components (dry-mechanism cards) + the reuse-ladder rules + the naming glossary. Use when designing or planning ANY new module, helper, service, renderer or handler — BEFORE writing new code — to check what already exists; when NAMING any new public symbol (function, method, class, constant) — the «Naming is the search key» glossary maps concepts to canonical name shapes so the reuse probe can find the code later; when deciding whether to extract duplicated code (rule of three), merge two similar blocks, promote a component to common/ or libs/, or demote one; and when judging wrong-abstraction risk. Consult it at every Design/Plan reuse moment even when nobody says «dry», «reuse» or «duplicate» — proposing a new component without reading the cards is the exact failure this skill prevents.
---

# dry — the component catalog + reuse ladder

## 1. What this is

The curated half of the `tooling/dry/` code-reuse mechanism (machinery + gate:
`tooling/dry/README.md`; generated consumer counts: `docs/system/dry-registry.md`).
The cards — in the `cards-*.md` shards beside this file — describe components
that already exist so that new code is written INTO them, not beside them.

- **Read the cards BEFORE proposing new code** at Design and Plan — a threshold
  hit inside the phase's own code becomes the plan's FIRST task (preparatory
  refactor); Execute never writes the 3rd duplicate — it extracts on the spot,
  in its own commit.
- **A card update ships in the SAME commit as the component change** it
  documents (CLAUDE.md standing exception 3 — this skill is edited autonomously).
- Card keys are DOTTED MODULE PATHS (= registry component keys, grimp
  granularity). A method-level helper is documented INSIDE its module's card,
  never as its own key. Numbers (consumer counts) live ONLY in the registry —
  never copy them into cards.
- **Card scope line (optional, recommended):** directly after the path line a
  card MAY carry ``**Card scope:** paths `a.py`, `b.py` · verified `<short-sha>` ``
  — the paths the card's claims were verified against and the commit they were
  verified at. `tooling/dry/cards_freshness.py --check` (check.sh step 7c) REDS
  the gate on a stamped card whose scope path changed after its sha — re-read the
  code, then restamp. Cards without the line report as "unstamped" (no back wall).

## 2. Reuse ladder

**Two axes — do not conflate.** SIZE (function → class → module → package)
grows when code BLOATS — judged by ruff thresholds (`C901` complexity 10 ·
`PLR0912` branches 12 · `PLR0913` args 8 · `PLR0915` statements 50) + the
1000-line file cap, ratcheted shrink-only in `tooling/dry/size-baseline.json`.
PLACE (feature → `<proj>/common/` → `libs/`) grows with CONSUMERS — computed by
the registry. Independent axes.

**PLACE rules (mechanical, not owner decisions):**
1. 2nd consumer in one project = MAY extract (if same meaning); 3rd = MUST
   (rule of three — Fowler/Roberts).
2. 2nd PROJECT needs it = MUST move to `libs/` immediately — no counter;
   cross-project imports are forbidden, so `libs/` is the only legal path.
3. External-repo consumer → standalone lib: FROZEN (single repo, recorded so
   nobody "improves" it).
4. DEMOTION: a `libs/` module with single-project consumers for 1 month →
   do-or-drop, move via `/prove-pure-move`. The registry's ⬇️ list is
   report-only — a human files the `### dry` backlog row.

**Extraction floor:** below the detector floor (~4 similar lines / 100 tokens)
do NOT extract — even the radar stays silent. EXCEPTION: a business rule is
extracted however short.

**Wrong-abstraction tripwire (Sandi Metz):** if merging two similar blocks
requires per-consumer params/branches in the shared code — NOT one component,
do not merge; record the verdict in the card's "NOT for" field once. Cure for an
existing wrong abstraction = inline back into callers, delete unused branches.

**Per-stage principles are pointers, not copies:** structure/placement →
`python-layered-architecture`; abstractions → `python-design-patterns`;
line-level style → PEP 8 / `python-idioms`.

**When improvements STOP:** all locks green + not a ladder candidate = done.
Do not polish further.

## 3. Naming is the search key

A public symbol's NAME is how the next author (and the reuse probe) will find
it — a name encodes the CONCEPT, not the mechanics: `mime_for_kind`, not `_m`;
`resolve_kind_via_chain`, not `_walk`. Before naming a new public symbol, scan
the glossary below: if the concept has a canonical term, use its shape.

- **Good / bad:** `build_report(day)` (concept: build a surface) vs
  `mk_rep(d)` (unsearchable); `wait_days_for_track(track)` (map value→value)
  vs `calc(t)`.
- **Enforcement is advisory** — review judgement at Design/Plan/Execute, not a
  linter; the payoff is that `reuse_probe` queries (EN or RU) actually match
  your symbol next phase.

| concept | canonical term | synonyms | RU query aliases |
|---|---|---|---|
| build/render a surface | `build_*` / `render_*` | format, compose | собрать, отрисовать |
| map value→value | `<x>_for_<y>` | mapping, lookup | маппинг, соответствие |
| walk a chain/history | `*_via_chain` / `walk_*` | traverse, fold | цепочка, обход |
| guard/validate | `ensure_*` / `validate_*` | check, verify | проверка |

(Seed table — grows opportunistically; each row = one concept, one canonical
term. `tooling/dry/probe/glossary.py` parses this exact 4-column table — keep
the header row intact.)

## 4. Cards — read the shards beside this file

Before proposing ANY new component: Read every `cards-*.md` shard beside this
skill (at Design/Plan — ALL of them; they are small). A concept that already
has a card is extended or composed per its card — never re-invented.

**Zone-scope carve-out (this file is the single source — dev-plan §3's
catalog check and the Design-stage reuse gate both point HERE instead of
restating the rule).** Every card below is bot-domain: the registry's own
`SCAN_ROOTS = ('apps', 'libs')` (`tooling/dry/common/paths.py:6`), and
`docs/system/dry-registry.md` holds zero `tooling.*` rows. When a phase's
WHOLE zone lies OUTSIDE `apps/` and `libs/` (e.g. a `tooling/selfheal`-only
phase, or an estate-zone design touching only hooks + `tooling/`), the
session still runs the mechanical reuse probe over its concepts — that step
NEVER becomes optional:
`uv run python -m tooling.dry.probe.reuse_probe "<concepts>" --area <folder>`.
ONLY when the probe comes back with NO relevant matches (an empty "duplicate
families" report / zero hits) MAY the session skip reading the `cards-*.md`
shards below — and it records the probe's OWN output, not its opinion, in the
exact spot the shard-read note would have gone (e.g. "catalog checked: cards
SKIPPED — zone `tooling/selfheal` outside SCAN_ROOTS; probe: `families in your
area: 0`"). A phase whose zone touches `apps/` or `libs/` at all — even
partially — still reads every shard unconditionally; this carve-out never
applies there.

- [cards-doctor.md](cards-doctor.md) — `apps/doctor` components: the analyses
  category map, the delivered-file naming source (`panel_filename`).
- [cards-lab.md](cards-lab.md) — `apps/lab` components: board card post/edit
  (`card_ops`), pinned topic anchor (`board_service`).
- [cards-potential.md](cards-potential.md) — `apps/potential` components: the
  `ACTION_EXTENDED` payload builder (`action_payload`).
- [cards-libs.md](cards-libs.md) — `libs/` components: flood-aware forum-group
  sender, Uzbek-Latin output guard, dialog-capture DI
  provider, per-topic queue/conductor, observer proposal fates, deliveries map.
- [cards-libs-llm.md](cards-libs-llm.md) — `libs/llm/capture` components: the
  brain-dialog capture stack (model · repo · recorder).
- [cards-libs-models.md](cards-libs-models.md) — `libs/models` components: the
  pipeline-side trash reason vocabulary.
- [cards-libs-repositories.md](cards-libs-repositories.md) — `libs/repositories`
  components: the per-number advisory phone locks and the global lock order.
- [cards-libs-flows.md](cards-libs-flows.md) — `libs/flows` components: observer
  proposal fates, the deliveries map, the per-topic turn queue/conductor.
- [cards-libs-flows-confirm.md](cards-libs-flows-confirm.md) — the ✅ affordance:
  the group confirm keyboard/poster and the shared press toast.
- [cards-libs-flows-brain.md](cards-libs-flows-brain.md) — the brain-reply
  pipeline: the marker grammar (parse + scrub) and the reply transport.
- [cards-libs-vision.md](cards-libs-vision.md) — `libs/vision` components: the
  eyes' prompt home (neutral preamble + the per-type perception contract) and the
  capture-time read prefetch.
- [cards-libs-telegram.md](cards-libs-telegram.md) — `libs/telegram` components:
  flood-aware group sender, album/DM composers, card geometry, direct-address
  predicate, transient-retry session middleware.
- [cards-libs-telegram-rooms.md](cards-libs-telegram-rooms.md) — the room
  permission policy: the 16 member switches and the bot's 7 admin rights.
- [cards-libs-rooms.md](cards-libs-rooms.md) — `libs/rooms` components: the room
  vocabulary and the `call_bot.rooms` registry.

Find a component by concept: `grep -il "<concept>" .claude/skills/dry/cards-*.md`.
A new zone gets its own `cards-<zone>.md` beside this file — the card parser
(`tooling/dry/registry/cards.py`, glob `cards-*.md`) picks it up automatically;
the card format rules stay in §1.
**Shard shape (drift-locked in `tests/tooling/dry/test_dry_skill.py`):** every
shard opens with an H1 + a `## Contents` list naming each card key in
backticks; every shard is ≤250 lines AND linked from this §4 by filename. The
binding cap is the repo-wide house cap for every skill/command file
(`tests/test_skill_size_drift.py::test_skill_and_command_files_within_house_cap`,
250) — it fires BEFORE this skill's own 300-line shard lock, so 250 is the
number to plan against. At
the cap, split the fat sub-zone out by PACKAGE — the new name joins the card
key's leading segments with hyphens (`libs.llm.capture.*` → `cards-libs-llm.md`,
`libs.telegram.*` → `cards-libs-telegram.md`): move the cards verbatim, keep
the H1 + Contents shape, add the new link line here; the parser glob covers
any `cards-*.md`.
