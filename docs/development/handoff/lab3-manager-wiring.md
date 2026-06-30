# Hand-off — medtrack/LAB3 (manager wiring 🧪 — Потенциальные ↔ lab conduit)

> Cross-session hand-off for the `LAB3` phase. A fresh `/clear`'d session reads
> THIS file first, then acts. Updated + committed at the end of every cycle step;
> deleted at Post-work completion. Backlog row: `docs/development/backlog.md`
> → ### medtrack. This file is freely editable + auto-committed (no asking).
> SEEDED 2026-06-29 when TIER-B-POT was RETIRED (owner decision — see §"Why this
> phase replaced TIER-B-POT"). NOTHING is ticked yet; the first step is Design.

## Progress
- [ ] Design    → `superpowers:brainstorming` → write `docs/development/plans/2026-06-29-lab3-manager-wiring-design.md` (PHASE-specific; the unified doc §4/§5/§4.7a is the umbrella source)
- [ ] Plan
- [ ] Execute
- [ ] Post-work
- Backlog: `docs/development/backlog.md` → ### medtrack (the cycle is governed by `.claude/rules/process.md` + the `dev-*` skills)
- Umbrella design (authoritative): `docs/development/plans/2026-06-18-lab-system-unified-design.md` — §0a DECISIONS LOG (overrides everything below it), §4 (D1–D8 manager side), §5 (Q&A), §4.7a (💬 badge)
- Build spine (authoritative engineering order + reuse map): `docs/development/plans/2026-06-25-medtrack-conduit-reuse-plan.md` — §1 reuse map, §2 MCP registry, §4 auto-transition graph, §5 MCP-vs-code split, §7 sequencing, §8 gotchas

## NEXT — Design
Clean session. Follow `.claude/rules/process.md` (the dev-cycle route) → invoke the
`dev-design` skill; read `process.md` + `CLAUDE.md` first. The `dev-design` skill runs
`superpowers:brainstorming` to
write `docs/development/plans/2026-06-29-lab3-manager-wiring-design.md` — the PHASE-specific
design that draws the manager-facing behaviour from unified §4/§5/§4.7a + the
reuse spine. The design MUST draft BOTH specs of every touched feature
(manager-facing behaviour — every screen + EVERY outcome — AND the system changes).
→ handoff → `/clear`.

## WHAT this phase is
LAB3 wires the **Потенциальные manager side** to the already-built lab conduit
(LAB1/LAB2/LAB2d done). The lab READS analyses and writes milestones; LAB3 makes
the manager **produce** sends and **see** results passively on his card. Concretely
(unified §6 "LAB3" + §4):
- **D1** — the 🧪 stage becomes ONE `[✍️ Написать]` text entry (program buttons
  REMOVED, decided 2026-06-23, §4.1). Sub-card = `[✍️ Написать] [◀ Назад]`, both blue.
- **D2** — producer flow: manager drops a passport photo (Opus vision via `read_file`
  MCP) + date in one combined request (NO calendar — date from text), confirm, then
  `send_to_lab` → a lab board card + the send are created.
- **D3** — identity matching (`link_by_passport`: DOB+number; full match auto-links,
  partial → ask via the 3 standard buttons).
- **D4** — lab-unavailable on dispatch.
- **D5** — receive: lab events drive the 🧪 stage (🟡/🟠/🔵 ждём / 🟢 collected / 🔴 /
  no-show); **deviations shown to the manager only**, in an expandable block;
  manager reschedule/no-show via the `✍️` normalizer (text, NO buttons, NO calendar).
- **§5 Q&A** — manager ↔ lab: managers are read-only observers in the lab group
  (`TopicGroupGuard`); 3 topics incl. `❓ Общие вопросы`; native-reply + agent router;
  `deliver_to_topic` posts cleaned/translated messages both ways; media passthrough.
- **§4.7a** — 💬 unseen-message badge: 3-row tab layout + list + card; PULL-only
  (no pings, ever); seen-set in Redis, reset on READ.
- **Board auto-cleanup** once the card is the entry point.
- **History via the normalizer** — sub-card has no log; the manager asks the
  normalizer «что было по анализам?» and it answers from current-cycle HISTORY.

## Why this phase replaced TIER-B-POT (owner decision 2026-06-29)
TIER-B-POT was "manager drops an analysis file → read values + deviations → show +
persist". Verified against all three designs: that work **dissolves** into already-
planned pieces, so a standalone phase is redundant:
- Reading the analysis file + extracting values/deviations = the **lab side**
  (`lab-operator` + `read_file` + `record_analysis`) — ALREADY BUILT.
- Showing those deviations to the manager = **THIS phase, LAB3** (D5 "deviations
  expandable").
- The manager directly reading a document he holds (passport / external заключение /
  extra analyses) = `read_file` on the `manager_analyses` surface, used inside the
  producer / send-to-doctor flows (Foundation builds the tool; LAB3/LAB4 use it).
TIER-B-POT's hand-off + backlog row were deleted. Its umbrella design doc
`docs/development/plans/2026-06-27-tier-b-analysis-reader-design.md` is LEFT as the git archive
(per the rules — completed/retired phases live in git log + docs/development/plans/); it now
records the lab-Tier-B-is-built reasoning only. Owner may delete it later if desired.

## LOCKED decisions (unified §0a + reuse spine — do NOT re-litigate in Design)
1. **No pings, fully passive** — nothing is pushed to the manager; every lab→manager
   signal is a silent state change he sees only when HE opens the card (§0a, §1).
2. **lab→potential = a DB write** through `libs/lab_link` ports, never a Telegram ping;
   the 🧪 fold recomputes (§2.1).
3. **No cross-project imports** — `potential/` MUST NOT import `lab/`; shared code in
   `libs/` only (drift-locked).
4. **Button invariant** — every manager confirm screen = EXACTLY the 3 normalizer
   buttons `[✅ Подтверждаю] [✏️ Исправить] [◀ Отмена]`; only behaviour changes.
5. **Deviations shown to the MANAGER only**, never the lab.
6. **MCP-vs-code split (reuse §5)** — AI writes the EVENT via MCP where judgment is
   needed (`read_file`, `link_by_passport`, `send_to_lab`, `deliver_to_topic`); CODE
   owns the fold, status lines, gates, auto-transitions (reuse §4).
7. **Colour names ALWAYS written in words** (owner is red-green colourblind, §13.9).
8. **No deploy master→main while the conduit is unbuilt** (reuse §8) — `treatment.md`
   + money trims in `analyses.md` are live brain files not yet wired.

## OPEN decision to resolve WITH the owner at Design (do NOT silently pick)
**Where does the AI classify free input on the manager side?** Two design docs
conflict and the owner must pick:
- **reuse §13.7b / §5 (2026-06-25, authoritative spine):** the manager side is
  BUTTON-DRIVEN. The ACTION + routing are decided by CODE (which button + DB state)
  BEFORE the normalizer runs; the normalizer only cleans/translates + reads a file by
  a known ACTION key. AI classifies free files ONLY on the partner (lab/doctor) side.
- **retired umbrella (2026-06-27):** the manager normalizer is a "single smart front
  door" that itself decides whether to call `read_file` and triages question/analysis/
  unsure. (Owner leaned this way in the 2026-06-29 chat.)
Resolve this FIRST in Design — it shapes D1/D2/D5 and whether `manager_analyses` gets
ambient file-drop or stays button-entered.

## READ-FIRST (Design step)
- `.claude/rules/process.md` (the dev-cycle route) + the `dev-design` skill + `CLAUDE.md`.
- `docs/development/plans/2026-06-18-lab-system-unified-design.md` — §0a, §4 (esp. §4.1 D1, §4.2 D2,
  §4.3 D3, §4.5 D5 + D5b), §5 (Q&A), §4.7a (💬 badge), §13.9 (colour-in-words).
- `docs/development/plans/2026-06-25-medtrack-conduit-reuse-plan.md` — §1.4 (read_file MCP), §2
  (the 9 conduit tools + surface gating; `manager_analyses` owns send_to_lab /
  send_to_doctor / set_switch_program / link_by_passport / read_file / deliver_to_topic),
  §3 (popup/toast policy), §4 (auto-transition graph), §5, §7, §8 (gotchas).
- Current manager 🧪 surface (what gets rebuilt): `ai/surfaces/qa-assistant/potential/skills/potential-track-b/SKILL.md` +
  `docs/system/apps/potential/track-b.md`; the producer touches `ai/surfaces/qa-assistant/potential/skills/potential-main-card*/SKILL.md`.
- The lab side already built: `ai/surfaces/lab-operator/CLAUDE.md`,
  `ai/mcp/document-reader/CLAUDE.md` (the read_file brain).
- Code anchors: `libs/mcp/tools/read_file.py` (read_file MCP — surfaces already include
  `MANAGER_ANALYSES`), `libs/services/document_reader.py`, `potential/providers/
  normalizer.py` (today text-only, no MCP — LAB3 adds the manager surface's MCP),
  `potential/repositories/candidate_events_repo.py` + `potential/models/enums.py`
  (EventType — new conduit events per reuse §4), `libs/lab_link/` (the ports).
- Relevant skills (decide per the `dev-plan` skill's skill checklist).

## GOTCHAS
- **Verify the Foundation pieces exist before assuming.** Reuse §7 lists a Foundation
  phase (per-pool concurrency, surface registry, read_file MCP, MCP registry surface
  axis, history scoping, topic service, TopicGroupGuard, ManagerRole.LABORATORY). Much
  appears already built by LAB1/LAB2 (`read_file` + `MANAGER_ANALYSES` surface exist in
  code). At Design, CHECK what is present vs missing and fold any genuinely-missing
  Foundation bit into LAB3's scope (or flag a tiny pre-phase).
- **D1 rebuilds the 🧪 surface** — track-b.md still documents the OLD program-buttons +
  `[🟢 Submitted]` flow. The spec PAIR for track-b must be rewritten to the `✍️` entry
  (reuse §8 "reconcile at build").
- **`actions.md` / `pipeline-knowledge.md` describe the manager ENTERING the doctor
  verdict** — in the conduit the doctor GROUP produces it. Those rows are trimmed in the
  DOCTOR phase (LAB4), NOT here — but be aware when touching the brain.
- **DI scope (MCP1 bug)** — conduit tools resolve services from `ctx.container` = the
  APP parent, never the closed REQUEST sub-container.
- **Mock-server parity** — any new Telegram method the producer/Q&A calls (forum-topic
  methods etc.) must be added to `tests/mock_server/` in the SAME phase (testing.md).
- **Budget** — `read_file` Opus spawns draw the $200/mo Agent-SDK pool; check the Usage
  "Agent SDK" line after go-live; read-once / dedup applies.
- **Per-phase acceptance test (reuse §0d)** — after Post-work, a fresh session runs an
  AI-driven + human-driven end-to-end over every variant (came / no-show / collected /
  incomplete / surrogate / donor / surrogate+donor / Q&A both directions).

## OUT of scope (later phases)
- **Doctor conduit** (🥼 1st/2nd, verdicts, send_to_doctor, gates) — LAB4 / MED-DOC.
- **Treatment + purchase-control** — MED-TREAT.
- **«Другое»** (re-take / outside consult) — LAB5 / MED-OTHER (design gaps §13.10.3).
- **Ultrasound video Level Б** (bot's own opinion) — parked.

`NEXT:` Design — clean session, follow `.claude/rules/process.md` → invoke the
`dev-design` skill (it runs `superpowers:brainstorming`) → `docs/development/plans/2026-06-29-lab3-manager-wiring-design.md`
(draft BOTH spec pairs; resolve the OPEN classification decision with the owner first)
→ handoff → `/clear`.
