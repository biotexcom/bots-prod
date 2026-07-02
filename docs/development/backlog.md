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

### WhatsApp intake (Meta Cloud API — replaces old W2/W3; each phase its OWN design)
| Phase | Status | Design | Plan |
|---|---|---|---|
| WA1 — intake to обзвон: `apps/ad_whatsapp/` webhook + referral→program + Flows form (имя/возраст/узб.номер) + `IntakeService.submit` + `program_type` + `whatsapp_messages` log + 💬/🥚🤰 badge + edit-until-card-opened; reuse `ad_intake`/`phone`, extract validator/texts to `libs`; migration 018 | **DESIGN done → NEXT Plan** · hand-off `docs/development/handoff/whatsapp-intake.md` | `docs/development/plans/2026-07-01-whatsapp-intake-design.md` | — |
| WA2 — обзвон for WA leads: 🔁 one-shot next-day replay for ALL ad leads (mig 019 + `assign_priority_batch` v2) · list icons 📞/📞📣/📞💬🥚🤰/🔁 · daily 10:00 no-form scheduler (profile name as-is) · foreign «Написать» = collect-only query | **DESIGN done → NEXT Plan** (order: AFTER WA1 Plan→Execute — hybrid) · hand-off `docs/development/handoff/wa2-obzvon.md` | `docs/development/plans/2026-07-02-wa2-obzvon-design.md` | — |
| WA-chat — human WhatsApp via Telegram bridge (manager writes; foreign outreach; green-on-sent) | roadmap (own design later) | — | — |
| WA3 — LLM concierge (Sonnet 5); precond prod ≥16GB (AWS→Hetzner migration) | roadmap (own design later) | — | — |
| WA4 — Meta Ads Conversions API (`ctwa_clid`) — cheaper ads + audiences | roadmap (own design later) | — | — |
| identity-layer — `person`/`person_identifiers` unify contacts+trash by phone/wa_id (separate future project) | roadmap (own design later) | — | — |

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
| SELFOPT — nightly self-optimization on a prod-clone (LAB), human PROD gate. FIRST build = Axis A only (logging-first + normalizer-brain testing: Langfuse + DeepEval/Opus 4.8 judge + GEPA). Code-health (Axis B = 100% code check) + product proposals (Axis C) + Splink identity-resolution parked in design §6. Build AFTER conduit is live. | concept | `docs/development/plans/2026-06-26-selfopt-design.md` | — |

### medtrack (medical conduit — SEPARATE projects `lab/` + `doctor/` (distinct entities) + `potential/` manager wiring; common machinery in `libs/`, no cross-project imports; re-sliced 2026-06-25 per design §0a)
Design doc = `docs/development/plans/2026-06-18-lab-system-unified-design.md` (cited as `design §X`); build spine = `docs/development/plans/2026-06-25-medtrack-conduit-reuse-plan.md` (cited as `reuse`). Each phase runs its OWN Design→Plan→Execute→Post-work; the FINAL Execute task of each writes its spec PAIR (manager + system) + adds the project to `SKILL_PROJECTS` + events-catalog + logging-events.

| Phase | Status | Design | Plan |
|---|---|---|---|
| LAB3 — manager wiring 🧪: producer (passport vision, combined photo+date, send-to-lab), receive states (🟡/🟠/🔵/🟢/🔴 + deviations), reschedule/no-show via ✍️, Q&A (observers, native-reply, deliver), 💬 badge (3-row tab + list + card), board auto-cleanup, history via the normalizer | NEXT: Design · hand-off: `docs/development/handoff/lab3-manager-wiring.md` | design §4 + §5 + §4.7a | — |
| MED-DOC — doctor conduit (NEW `doctor/` project; 1st+2nd, one role-aware brain): doctor groups + topics, record-response (4 outcomes/2 buckets), set-program-gate (DIF/flight), send-to-doctor (auto when all-ours / manager-confirm when external), auto-transitions (collected→doctor, verdict→close), verdict = text in ▸ (no circles), donor routing | scoped | design §13 (§13.1/§13.8a) | — |
| MED-TREAT — treatment + purchase-control: ✍️ activation (timing), money (SELF/REIMBURSE/PREPAY), anti-fraud flags, closing gate, after-treatment loop | scoped | design §13.7/§13.7d + `ai/common/rules/purchase-control.md` | — |
| MED-OTHER — «Другое» (re-take / outside consult): finish §13.10.3 design first (Б/А money, consult, after-treatment, 2nd-doctor screens), then build | concept | design §13.10 (§13.10.3) | — |
