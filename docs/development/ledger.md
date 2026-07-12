# Ledger — dry-3-fix Design session (2026-07-12)

## Step ledger
- [x] Step 1 (Triage): DONE — NON-TRIVIAL (repair phase over ~35 verified findings + 4 open
  forks) → full chain run.
- [x] Step 2 (Appetite): DONE — one design session (~half a day); Discover capped to local
  reading + live measurements, no new web research.
- [x] Step 3 (Discover): DONE — LOCAL read in full, main context: the seed
  `2026-07-12-dry-3-fix-design.md`, the dry-3 pair (`2026-07-09` OWNER DECISIONS +
  `2026-07-11` buildable spec), `git show 83ac52cf`, `tooling/dry/README.md`, check.sh and
  ALL 17 `tooling/dry/**/*.py`. Research plan shown to the owner (no agents: prior art
  already URL-verified at seed-hardening 2026-07-12 — 4 agents, seed §Prior-art) and
  accepted. External-dependency checks named: griffe member-walk/labels/decorator facts =
  seed prior-art D (mkdocstrings.github.io/griffe, agent-URL-verified) + live engine
  behaviour this session; ruff D1 rule stability = prior-art C (docs.astral.sh/ruff).
  Spikes (live, this session): seed §1 script re-run verbatim → `333 indexed / 63 classes
  / 541 invisible`; option-A engine simulation → `+672 methods (535 dataclass · 135
  Protocol · 2 BaseModel-validators), 642 undocumented`; `live_hatch_count == 0`;
  `tests/tooling/` = 108 tests / 8.4 s. Reuse gate: `dry` skill invoked (cards + ladder +
  glossary) with `docs/system/dry-registry.md` context; reuse_probe run twice — reports
  pasted in the design's `## New components/concepts`. **Reuse verdict: extend** the
  shipped dry-3 mechanism in place + ONE new `tooling/dry/common/` package (rule of three
  measured: 10 `parents[N]` · 7 git sites · 3 baseline shells · 3 generated headers).
- [x] Step 4 (Define): DONE — design §1 (context, drivers, success criteria, out of scope).
- [x] Step 5 (Clarify): DONE — 4 owner forks resolved in chat, one at a time (Q1 engine
  scope = A; Q2 prune out of gate = A; Q3 `tests/tooling/` into the canonical command = A;
  Q4 `common/` layout approved after a self-critique round the owner requested).
- [skip] Step 6 (Brainstorm skill): SKIPPED — the option space was pre-enumerated by the
  seed §1/§2 options + prior-art A–D and closed via the owner forks (Q1–Q4); invoking
  superpowers:brainstorming would re-derive a settled space. Options + trade-offs recorded
  per fork in design §2 (rejected alternatives named with reasons).
- [x] Step 7 (Decide): DONE — weighted matrix not required (each fork is 2-option with a
  dominant criterion, allowed by dev-design §7); reasons in §2.1–§2.5, rejections §4.15.
- [x] Step 8 (Grill): DONE — `pre-mortem` skill invoked on the chosen design; report
  folded into design §5 items 11–13 (its home — a root PRE-MORTEM.md would orphan):
  2 design corrections (renderer coverage assert §4.3; registry/FEATURES committed-
  freshness suite-locks DROPPED — gate determinism tooth only, §4.16) + 3 pins (decorator
  final-segment matching §4.1; `collect_specs` two-consumer coupling §4.17; Cyrillic-gate
  allowlist §5.5). Red-team / inversion / prerequisite feasibility = §5.8–5.10.
- [x] Step 9 (Write doc): DONE —
  `docs/development/plans/2026-07-12-dry-3-fix-design-v2.md`; the 32-row §3 overview was
  presented to the owner BEFORE §4 detail (completeness gate), incl. an owner-requested
  adversarial re-pass that added №30 (ruff band canary) + 3 interaction pins.
- [x] Step 10 (Self-review): DONE — design §6 (duplication / contradiction check
  §4.4↔§4.16 after the pre-mortem corrections / scope + cut line / edge-case floors /
  every load-bearing number measured live this session).
- [x] Step 11 (Finish): DONE — owner approved 2026-07-12 in chat (delegated finalization
  «ты сам можешь решить и хорошее решение принять» + explicit skill procedure «правишь их
  по дизайну, потом skill-creator и harden-skill»); skill edits №19/№20 + baseline merge
  №2 authorized, recorded in the design header; this ledger + hand-off update + backlog
  sync + commit (pre-authorized).
