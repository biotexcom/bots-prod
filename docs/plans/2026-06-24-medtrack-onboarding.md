# Medical track — onboarding for the next session (2026-06-24)

Read this FIRST, then the files in the order below. Everything the previous session knew came
from these files + the owner's decisions (all recorded here / in memory). Read in main context,
NOT via subagents (they summarize and lose the nuances). This is a DESIGN/brainstorm phase.

## STATUS
- **DONE & committed (master `7472bfd7`):** program-choice + «Другое» MERGED into ONE unified
  analyses normalizer behind a single `✍️ Написать` entry — NO program buttons. Brain files
  `analyses.md` + `program-panels.md` written; design doc updated + de-staled.
- **NEXT block (agreed):** the DOCTOR CONDUIT (§13 of the design). Everything in §13.10.3
  (outside consult, certificate, money Б/А detail, after-treatment, 2nd-doctor) funnels through
  it, so it comes first.

## READING LIST (in order, why)
1. `CLAUDE.md` + `.claude/rules/development-plan.md` — the mandatory dev cycle, spec rules,
   phase backlog (LAB1–5 + the medtrack).
2. The normalizer engine: `potential/flows/text_input_cli.py`,
   `libs/services/claude_process_manager.py`, `potential/providers/normalizer.py`,
   `scripts/setup_potential_normalizer.sh` (how the brain `.md` files reach the runtime CLI).
3. The brain files in `docs/potential/system/normalizer/`:
   `potential-normalizer-claude.md` (Role), `reason-quality.md`, `pipeline-knowledge.md`,
   `formatting.md`, `actions.md`, `glossary.md`, `treatment.md`, `lifecycle.md`, `examples.md`
   — then the NEW `analyses.md` (unified program+«Другое» brain) and `program-panels.md`.
4. The design doc `docs/plans/2026-06-18-lab-system-unified-design.md`: §3 (lab), §4 (producer,
   identity matching, receive), §5 (Q&A), and §13 (DOCTOR conduit — the next block) + §13.10
   («Другое», now pointing to `analyses.md`).
5. The history builder `potential/services/advisor_context.py` (what HISTORY the normalizer
   actually gets), `potential/repositories/candidate_events_repo.py` (events store / cycles).
6. Memory file `project_other_retest_design.md` — the full decision log of the medtrack design.

## KEY DECISIONS & NUANCES (the «tonkosti»)
- **Three brains, one per SURFACE:** manager-normalizer (exists), doctor-group (NEW, RU),
  lab-group (NEW, UZ). Within each: ONE brain + per-ACTION skill files. Engine + the 3 buttons
  (✅/✏️/◀) UNCHANGED. OUTPUT-LANGUAGE per surface.
- **Eager rules, NOT Skills:** the normalizer loads its brain as eager `.claude/rules/*.md`
  (tools=""); it does NOT use the Skill tool. The QA assistant is the one that uses Skills.
- **Tools = a per-flow allow-list dial:** vision = default everywhere (managers drop files in
  any flow); web = by condition (ignore the $200 budget for the analyses surface; knowledge
  first); MCP = allow-list per flow (video-УЗИ IS an MCP tool). The analyses/«Другое» surface
  needs a SEPARATE setup with tools ON (vision+web+MCP) — the base `setup_potential_normalizer.sh`
  has tools="". This separate setup is NOT built yet.
- **Unified analyses entry:** screen = `✍️ Написать` + `◀ Назад` only. No program buttons, no
  `❓ Другое`, no `📜 История` there. The normalizer infers the action from the first message +
  HISTORY + CURRENT STATE. Donor invariant + program lock + donor-block are TEXT RULES now (the
  instant visual donor red-button guard was deliberately dropped).
- **MCP tools the analyses brain calls:** link-by-passport · set/switch-program · deliver-to-topic.
  set/switch-program writes the program onto the girl's record (first choice AND switch).
- **Funnel to OUR doctor:** everything new → our doctor go/no-go FIRST; which doctor by program
  (surrogate→1st, donor→2nd, both→both; asymmetric rejections: 1st=global stop, 2nd=stays
  ordinary surrogate). This is WHY the doctor conduit must come next.
- **History invariant (confirmed in code, do NOT change):** the normalizer gets HISTORY = the
  CURRENT pipeline entry only (since the latest `added_to_pipeline`; prior entries cut by D13;
  re-entry fires a new `added_to_pipeline`, retakes don't) + CURRENT STATE, on the first input.
  For the medtrack: lab + doctor must WRITE events into `candidate_events` + add renderers in
  `advisor_context.py` so their events appear.
- **Anti-fraud + manager accountability (in `analyses.md`):** pay only per the price-list FILE,
  not more than that or than the doctor prescribed; card+passport in ONE photo (the passport
  must be HERS, the card may be a relative's); accountant confirmation = proof of TRANSFER, not
  approval; unknown marker on a form → web-check before calling it extra; flags recorded at the
  moment (not gated on ✅); wrong-lab / lost money / unproven consult → cost charged to the
  MANAGER (in the report); girl disappeared → manager closes "gone" + flag; never close a piece
  while something important is missing.
- **▸ priority hierarchy (manager):** 1) treatment + extra analyses / external doctor · 2) extra
  docs/analyses of the program (e.g. donor fluorography) · 3) docs/receipts/payment owed · 4)
  reschedule reason ONLY if important (a pure date move shows nothing, but the reason is ALWAYS
  asked + kept for analytics). Cancel overrides all. Write only WHAT'S TO DO (not what's
  submitted — known from HISTORY); format per `formatting.md` (numbered list 2+ / prose 1).
- **`program-panels.md`:** surrogate / donor / union sets + SHARED-carries-over + transition
  deltas; donor age ≤31; fluorography EXTERNAL (place of residence, not our lab); karyotype
  excluded; donor smears ≠ surrogate STI PCR. Analyses lists STILL to confirm with the clinic.
- **Consult money = ALWAYS light** (manager's word, often free, no receipt, conclusion = proof);
  routes to the 1st/2nd doctor by program. Detailed consult/after-treatment FLOW = with the
  doctor conduit.

## STILL TODO (after / with the doctor conduit)
- §13.10.3: outside-consult flow + certificate + money Б/А document detail + after-treatment +
  2nd-doctor/donor — design WITH the doctor conduit (they funnel to our doctor).
- Naming cleanup: drop the `potential-normalizer-` prefix from the brain files (redundant inside
  `normalizer/`); update the cp-list in `scripts/setup_potential_normalizer.sh`. Separate
  mechanical task.
- Build the analyses/«Другое» surface's own normalizer setup (tools ON).

## PROCESS REMINDERS
- Record only on the owner's «записывай»; small pieces; confirm before writing.
- Brain/skill files are ENGLISH only (the model is multilingual, matches RU/UZ forms itself);
  RU strings only where a design mockup needs them.
- Do NOT edit `CLAUDE.md` / `.claude/rules/*` (except removing a finished phase row from
  `development-plan.md`). Subagents forbidden in Design.
- `master` = dev branch; commit there, never `main` directly.
