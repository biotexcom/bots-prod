# Potential → Skills migration — Design

## Goal

Bring the Потенциальные docs up to the exact same shape as Обзвон (call):
the manager specs become Claude Code **Skills** (progressive disclosure), the
technical detail lives in a **rich `system/`** set written from the real code,
and the QA assistant loads потенциальные knowledge the same way it loads обзвон.
**Docs only — no production code changes.**

## Why

- Today потенциальные manager specs load via the legacy **eager-load** path
  (the script copies `docs/potential/*.md` → `qa-assistant/.claude/rules/`), not
  Skills. Обзвон already moved to Skills; potential is the next step in the
  `call → potential → ad → qa → webapp` migration order.
- The specs have **no frontmatter**, so they cannot be Skills.
- `main-card.md` (and stray lines elsewhere) are in **Russian prose**; call is
  English prose. We want one consistent style.
- `docs/potential/system/` is **thin** (only `db-schema`, `logging-events`,
  `transfer` + the normalizer set) while `docs/call/system/` has 16 files. The
  technical behaviour of potential is barely documented.

## Locked decisions

- **D1 — Language.** ALL manager-flat prose → **English** in every file (UI
  strings stay as `RU` / `UZ` pairs). ALL `system/` files → **English** too
  (including the existing `db-schema.md` / `logging-events.md` Russian titles).
- **D2 — Bilingual policy. REVISED 2026-06-02 (supersedes the original RU-only
  mock-up rule).** Every UI string the manager actually sees on screen is written
  as a `RU` / `UZ` pair — not only buttons and popups, but ALSO the text buttons
  shown inside mock-ups and the format-line examples (`🌙 12 мая через 5 дн.` →
  `🌙 12 may 5 kundan keyin`). Rationale: the in-bot assistant answers an
  Uzbek-speaking manager in Uzbek, so a RU-only example would make it quote the
  Russian string. Carve-outs: (a) **emoji-only** buttons (`[🆕]`, `[1][2][3]`,
  `[⏮][◀]`) need no pair — identical in both languages; (b) **sample data**
  (names, cities) stays as a single illustration; (c) **explanation prose** for
  the assistant (why-blocks, "who appears here", `Blockquote: if…`) is **always
  English** — the assistant re-expresses it in the manager's language, so a UZ
  dup is pointless. Uzbek MUST be taken verbatim from the code's `_t(ru, uz)` /
  `relative_date.py` / `weekday.py`, never invented. **This applies to `call`
  too** (kept consistent in the same pass). Format: inline `RU / UZ` pairs (a
  short `Text buttons (RU / UZ): …` line under each mock-up fence; inline `/`
  pairs for single example lines).
- **D3 — `system/` twins for every feature** (like call's near 1:1). The flat
  file stays thin manager prose; all technical detail (screen↔file, data,
  flows, every branch, invariants) goes into the twin.
- **D5 — "Why so" blocks** added to manager specs (same as the call pass), in
  English, with any quoted Telegram strings as `RU/UZ` pairs.
- **Spec quality pass — describe as fully as possible.** The richer the manager
  spec, the better: audit each against the real code for 100% behaviour coverage
  (every screen, button, popup, outcome), fill every gap, and add a "why" wherever
  it helps the manager — not just the non-obvious rules.
- **Oversized split (resolved).** A manager skill is always the FULL description.
  Manager content is NEVER hidden in `system/`. If a spec is too big for the
  500-line skill limit, split it into several SMALLER manager skills (each a full
  sub-topic). The `system/` twin is a separate, technical-only file.
- **Cross-cutting `system/` files (resolved) — keep them separate.** Author
  dedicated `system/redis-keys.md`, `system/card-modes.md`,
  `system/events-catalog.md` rather than folding them into per-feature twins.
- **specs-index (resolved) — one index, two sections.** A single `specs-index`
  skill with `## Обзвон` and `## Потенциальные` headers, each listing its skills.
- **Normalizer is out of scope.** `docs/potential/system/normalizer/**` feeds a
  different build (`setup_potential_normalizer.sh` → `potential-normalizer/`).
  The QA glob is non-recursive and never touches it. Do not edit it.

## File map

### Flat manager specs → Skills (`potential-<base>`)

`list`, `main-card`, `track-a`, `track-b`, `track-c`, `track-d`, `terminal`,
`llm-normalization`, `pipeline-guide`, `transfer`.

Each gets YAML frontmatter (`name: potential-<base>`, `description:` for
progressive disclosure). The generator already prefixes the folder, so no
name collisions with `call-*`.

**Oversized (> 500-line skill limit):** `list.md` (672), `main-card.md` (686).
These are full manager content, so they are SPLIT into several smaller manager
skills (each a full sub-topic, ≤ 500), not trimmed by moving manager content to
`system/`. Plan defines the exact split, e.g. `potential-main-card` +
`potential-main-card-buttons` + `potential-main-card-subcards`;
`potential-list` + `potential-list-filters-search`. Everything else is already
≤ 500 and stays one skill.

### `system/` — rich, English, from the code (author these)

Per-feature twins: `system/list.md`, `system/main-card.md`,
`system/track-a.md`, `system/track-b.md`, `system/track-c.md`,
`system/track-d.md`, `system/terminal.md`, `system/llm-normalization.md`,
`system/pipeline-overview.md`.
Already present (translate to English, refresh): `system/db-schema.md`,
`system/logging-events.md`, `system/transfer.md`.
Cross-cutting (separate files, confirmed): `system/redis-keys.md`
(RedisPotentialSession), `system/card-modes.md` (compute_card_mode),
`system/events-catalog.md` (candidate_events).

## Script changes (`scripts/setup_qa_assistant.sh`)

**One generator for both topics.** `setup_qa_assistant.sh` already loops over
`SKILL_PROJECTS`; the same single script builds both `call-*` and `potential-*`
skills into one `qa-assistant/`. There is no separate per-project assistant
script. (`setup_potential_normalizer.sh` is a different build — see Out of scope.)

- `SKILL_PROJECTS=(call potential)`.
- **Remove** the legacy block that copies `docs/potential/*.md` →
  `.claude/rules/` (and the matching `rm -rf rules`) — otherwise potential
  loads twice (rules + skills).
- `specs-index` is hardcoded "Обзвон". Generalise to two sections —
  `## Обзвон` and `## Потенциальные` — each listing its skills.
- `docs/qa/system/assistant-claude.md`: change the Потенциальные section from
  "rules (already loaded)" to "open the matching skill" (same instruction as
  обзвон), and update the index wording.

## Authoring the `system/` specs — accuracy method (read this first)

The goal is a `system/` twin that matches the **current, live** code 100% — never
old, intended-but-broken, or dead code. Method for the fresh session:

1. **Code is the source of truth, not the old docs.** The existing manager prose
   is a hint only. Where prose and code disagree, the **code wins** — document
   what the code does and note the correction. Do NOT copy old prose into a
   system spec.
2. **Trace from the live entry point.** Start at `auto_discover` → the registered
   router → registered callbacks/FSM states → services → repositories →
   renderers. Document ONLY what is reachable from a registered handler, webhook,
   or startup hook. Unreachable code is not behaviour.
3. **"Used" = referenced outside its own definition and outside tests.** Before
   documenting any function/branch/field, grep its usages. If it is only defined
   (or only hit by tests), it is **dead** — do NOT describe it as behaviour;
   instead list it under a "dead code found" note for a later cleanup. (Reality
   check: the call pass found `status_icon`, `sheets_created`, `no_email_alert`
   defined-but-unused.)
4. **Every claim is checkable.** Each system twin opens with a screen ↔ file ↔
   function map citing real paths. Each documented `candidate_events` type,
   payload key, and DB column must be both defined AND written/read on a live
   path — cross-check against `system/db-schema.md` and `system/logging-events.md`.
5. **Prefer tests as ground truth** where they exist — a passing test shows the
   real wired behaviour.

## Manager skill quality bar (better than today)

Each manager skill must let a non-technical manager understand 100% of HOW and
WHY, and let the QA assistant answer any "что / почему / зачем" without guessing:

- **100% coverage** — every screen, every button, every popup, every outcome and
  branch, plus empty states and error states. Nothing implied or omitted.
- **Plain manager language** — no code/file/DB terms. All real Telegram strings
  as `RU` / `UZ` pairs; card mock-ups RU-only + a `RU/UZ` label table (like call).
- **Rich rationale on every non-trivial rule** — first WHAT happens, then WHY it
  is needed and WHY this way and not otherwise. Go deeper than the call pass:
  small details, edge reasons, consequences. A manager should never be left
  asking "but why".
- **Screen mock-ups** in fences for each screen; **cross-links** between skills.
- **Acceptance:** read end-to-end, a manager could operate the feature blind; the
  assistant could answer follow-up "почему" questions from the text alone.

## Known drift to verify against code (do NOT document old/fictional behaviour)

Memory flagged these in potential — the fresh session MUST confirm each against
the live code and document the REAL behaviour, not the legacy/intended one:

- Archive reason `doctor_reject_reused` was **fictional**; the real archive
  reason is the `negative_event` free text. Verify; do not document a code path
  that isn't there.
- "5 misses → archived 2 months" is a **no-op** in code (the recall predicate has
  no such status check). Document the ACTUAL recall behaviour, not the broken
  intent.
- The `reason_code` label map is a near-dead fallback — describe it accurately as
  rarely reached, not as the main path.
- Pipeline entry points (the atomic entries that move a contact into Потенциальные)
  — confirm the current wired set.

## Out of scope

- Any production code change (this is docs + script only).
- **The normalizer is fully out of scope.** `docs/potential/system/normalizer/**`
  stays exactly where it is — these files are NOT moved or renamed. The other
  build `setup_potential_normalizer.sh` reads them by their current hardcoded
  paths and therefore needs **no changes**. Plan/Execute MUST NOT touch the
  `system/normalizer/` folder or `setup_potential_normalizer.sh`.
- The call specs (already done).

## Left for Plan (detail only — direction is locked)

- The **exact split** of `list` and `main-card` into sub-skills (how many, where
  the cut lines fall) — decided by reading the real content.
- The **final list of `system/` files** and what goes in each — decided by
  reading the real code.

## Spec sync (mandatory, per `.claude/rules/development-plan.md`)

Both specs of every touched feature are FINALISED as the last task of Execute so
they match shipped behaviour 100%: the flat manager spec (clean, English,
RU/UZ UI strings) AND its `system/` twin (English technical reference).

## For the fresh session — how to handle unknowns (do not re-ask settled things)

- All decisions in this doc are **final**. Do not reopen D1–D5, the bilingual
  policy, English-everywhere, the rich-`system/` direction, the script changes,
  or the guardrails.
- The two "Left for Plan" items (exact split of `list`/`main-card`, final
  `system/` file list) are resolved by **reading the code**, NOT by asking the
  user. Decide them yourself from what the code shows.
- Only pause to ask the user if the code reveals a genuine **product** decision
  that is in neither the code nor any spec (a behaviour gap needing a human
  choice). Everything else: derive it from the code and this design.

## Next step

Plan: read `CLAUDE.md` + `.claude/rules/development-plan.md` + this design + the
skill checklist in main context, then `superpowers:writing-plans` →
`docs/plans/2026-06-02-potential-skills.md` with TDD-ordered tasks.
