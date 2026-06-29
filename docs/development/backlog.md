# Development backlog

Pending work ONLY — completed phases live in `git log` (their design/plan files are deleted at Post-work; git log is the archive).
Row format: title · Status (`NEXT: <step> · hand-off: …`) · Design · Plan.

## Backlog

### call_bot
| Phase | Status | Design | Plan |
|---|---|---|---|
| 83 — SIP cause codes (FAIL/18, FAIL/31, FAIL/65) + retry card + auto-trash | scoped | `docs/development/plans/2026-05-05-phase-83-design.md` | — |

### potential
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_telegram (public lead capture — 3 phases, AD1→AD2→AD3)
| Phase | Status | Design | Plan |
|---|---|---|---|

### ad_whatsapp (WhatsApp ad intake — 3 phases, W1→W2→W3)
| Phase | Status | Design | Plan |
|---|---|---|---|
| W2 — WhatsApp webhook intake + migration 011 + parked + WA badge | scoped | `docs/development/plans/2026-05-31-ad-whatsapp-w2-webhook-intake-design.md` | — |
| W3 — reconciliation poller (chakrahq API safety net) | scoped | `docs/development/plans/2026-05-31-ad-whatsapp-w3-poller-design.md` | — |

### qa (assistant MCP tools platform — umbrella concept: `docs/development/plans/2026-06-11-assistant-mcp-platform-design.md`; per-phase design at each Design step; order after MCP1 = owner's choice)
| Phase | Status | Design | Plan |
|---|---|---|---|
| MCP2 — Обзвон report (`report_obzvon` + 📊 menu entry; needs its own report spec first) | concept | umbrella §Phase 2 | — |
| MCP3 — Training: PDF guidebook (flow map + per-screen pages, RU/UZ, rebuilt on deploy) + live demo cards (`show_demo_card`, `demo:` namespace, production renderers) | concept | umbrella §Phase 3 | — |
| MCP4 — Owner logs: `query_logs` owner-ONLY tool + code→human dictionary from logging-events + "All strings" (drift-locked) + forbidden-list in owner prompt + log retention | concept | umbrella §Phase 4 | — |
| MCP5 — Advisor rules (deterministic next-step rules over the fold, collected from owner) + dynamic ❓-tab badge (`❓ Помощник · 2🟠 1🟡`) | concept | umbrella §Phase 5 | — |
| MCP6 — Advisor quality (Claude critique of notes/sequences, BATCHED nightly — Agent SDK budget guard) | concept | umbrella §Phase 6 | — |

### infra
| Phase | Status | Design | Plan |
|---|---|---|---|
| REPO-ARCH: libs/ reorg (layout A — core/llm/reporting; dissolve common/ + root files) | NEXT: Plan · hand-off: `docs/development/handoff/libs-reorg.md` | `docs/development/plans/2026-06-29-libs-reorg-design.md` | — |
| REPO-ARCH: apps/ move + deployment prod/dev split (next AFTER libs) | NEXT: Plan · hand-off: `docs/development/handoff/apps-move.md` | `docs/development/plans/2026-06-29-apps-move-design.md` | — |
| REPO-ARCH: docs/ + process-rules (tiered loading — thin CLAUDE.md + `process.md` route + on-demand stage skills; backlog→`docs/development/backlog.md`; dissolve development-plan.md) | NEXT: Post-work · hand-off: `docs/development/handoff/docs-process-rules.md` | `docs/development/plans/2026-06-29-docs-process-rules-design.md` | `docs/development/plans/2026-06-29-docs-process-rules.md` |
| REPO-ARCH: ai/ brain bundles (4th phase — move every LLM brain into repo-root `ai/`, simplify engine to load by path, delete the 3 setup scripts; qa IN) | NEXT: Plan · hand-off: `docs/development/handoff/ai-brain-bundles.md` | `docs/development/plans/2026-06-29-ai-brain-bundles-design.md` | — |
| SELFOPT — nightly self-optimization on a prod-clone (LAB), human PROD gate. FIRST build = Axis A only (logging-first + normalizer-brain testing: Langfuse + DeepEval/Opus 4.8 judge + GEPA). Code-health (Axis B = 100% code check) + product proposals (Axis C) + Splink identity-resolution parked in design §6. Build AFTER conduit is live. | concept | `docs/development/plans/2026-06-26-selfopt-design.md` | — |

### medtrack (medical conduit — SEPARATE projects `lab/` + `doctor/` (distinct entities) + `potential/` manager wiring; common machinery in `libs/`, no cross-project imports; re-sliced 2026-06-25 per design §0a)
Design doc = `docs/development/plans/2026-06-18-lab-system-unified-design.md` (cited as `design §X`); build spine = `docs/development/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited as `reuse`). Each phase runs its OWN Design→Plan→Execute→Post-work; the FINAL Execute task of each writes its spec PAIR (manager + system) + adds the project to `SKILL_PROJECTS` + events-catalog + logging-events.

| Phase | Status | Design | Plan |
|---|---|---|---|
| LAB3 — manager wiring 🧪: producer (passport vision, combined photo+date, send-to-lab), receive states (🟡/🟠/🔵/🟢/🔴 + deviations), reschedule/no-show via ✍️, Q&A (observers, native-reply, deliver), 💬 badge (3-row tab + list + card), board auto-cleanup, history via the normalizer | NEXT: Design · hand-off: `docs/development/handoff/lab3-manager-wiring.md` | design §4 + §5 + §4.7a | — |
| MED-DOC — doctor conduit (NEW `doctor/` project; 1st+2nd, one role-aware brain): doctor groups + topics, record-response (4 outcomes/2 buckets), set-program-gate (DIF/flight), send-to-doctor (auto when all-ours / manager-confirm when external), auto-transitions (collected→doctor, verdict→close), verdict = text in ▸ (no circles), donor routing | scoped | design §13 (§13.1/§13.8a) | — |
| MED-TREAT — treatment + purchase-control: ✍️ activation (timing), money (SELF/REIMBURSE/PREPAY), anti-fraud flags, closing gate, after-treatment loop | scoped | design §13.7/§13.7d + `docs/libs/normalizer/purchase-control.md` | — |
| MED-OTHER — «Другое» (re-take / outside consult): finish §13.10.3 design first (Б/А money, consult, after-treatment, 2nd-doctor screens), then build | concept | design §13.10 (§13.10.3) | — |
