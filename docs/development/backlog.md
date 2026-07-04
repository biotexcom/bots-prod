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
| CH-migration + VPN — переезд прода AWS→Швейцария (Infomaniak/Exoscale, FADP; шифрование диска+бэкапов) + отдельный VPN-узел для менеджеров в Узбекистане (**AmneziaWG** — обход узбекского DPI; владелец выбрал CH). Защита менеджеров от деанонимизации + ПДн от слива. Related (НЕ в фазе): узбекский DID/masking, ревизия ПДн-логов. | **Design DONE 2026-07-03 · Plan NEXT (когда владелец запустит)** · hand-off `docs/development/handoff/infra-ch-migration-vpn.md` | `docs/development/plans/2026-07-03-infra-ch-migration-vpn-design.md` | — |
| SELFOPT — nightly self-optimization on a prod-clone (LAB), human PROD gate. FIRST build = Axis A only (logging-first + normalizer-brain testing: Langfuse + DeepEval/Opus 4.8 judge + GEPA). Code-health (Axis B = 100% code check) + product proposals (Axis C) + Splink identity-resolution parked in design §6. Build AFTER conduit is live. | concept | `docs/development/plans/2026-06-26-selfopt-design.md` | — |

### medtrack (medical conduit — RE-DESIGNED foundation-first 2026-07-02). SEPARATE projects `lab/` + `doctor/` (NEW) + `potential/` manager wiring; common machinery in `libs/`, no cross-project imports.
**Foundation = `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` (Конвейер-0)** — the SOLE source of truth for cross-cutting (мозг-дирижёр, MCP-vs-code, Gemini vision, data model, capture, validation, build-map). The old `2026-06-18-lab-system-unified-design.md` + `2026-06-25-…-reuse-plan.md` are now ARCHIVE/reference — consult ONLY for detailed screen/flow behaviour (D1–D8, §13) until each phase replaces its slice. Every phase runs its OWN Design→Plan→Execute→Post-work referencing the foundation.

| Phase | Status | Design | Plan |
|---|---|---|---|
| Конвейер-0 · Фундамент (cross-cutting: brains/дирижёр, MCP-vs-code split, Gemini vision, data model, total capture, validation, folder/scaling, build-map) | DESIGN done — no own Plan/Execute (foundation is BUILT inside the phases per its §17 build-map) | `docs/development/plans/2026-07-02-conduit-0-foundation-design.md` | — |
| harvest-скрипт (MTProto: выгрузка оценённых анализов + живой переписки из TG-группы → golden-set + слабые места) | **DONE 2026-07-02** — 2000 msgs/1328 files/29 ГБ на LAB `others/harvest/data/` (НЕ git); скрипт `others/harvest/harvest.py`; roles размечены | foundation §16 | — |
| Конвейер-1 · Анализы — **РАЗБИТ на 1а/1б/1в/1г** (2026-07-03; hand-off `docs/development/handoff/conduit.md`) | see sub-rows | foundation §6/§8/§9/§9А/§17 + unified §4/§5/§4.7a | — |
| Конвейер-1б · Мозг менеджера — **обвязка** (унификация 2 нормализаторов на `SurfaceConfig` + новое поле `memory_namespace`; `conductor.md` авторится, подключается в 1в; регистрация surface `MANAGER_ANALYSES`/`TREATMENT`; enum-cleanup 1а-стыков = proposal #2). Разнос `managers` УЕХАЛ в 1в (Option B, owner 2026-07-03) — поведенчески-нейтрально, БЕЗ миграции БД | **Execute DONE 2026-07-04 → Post-work NEXT** (commits `28a13555`…`a1bf19a4`; suite 5439✓ 1xfail; full-repo mypy+ruff clean; behaviour-neutral; NOT deployed) | design + plan `docs/development/plans/2026-07-03-conduit-1b-manager-brain-{design,plan}.md`; foundation §4/§5; hand-off `docs/development/handoff/conduit.md` | — |
| Конвейер-1в · Продюсер D1–D4 (паспорт-зрение, идентификация A/B, dispatch; порты `libs/lab_link`; `send_to_lab`/`link_by_passport`/`set_switch_program`; 🧪-продюсер) **+ разнос `managers`→`lab_partners` (первый читатель; аддитивно-чисто, заменяет `LAB_REGISTRY`-конфиг + строку `role='laboratory'`); подключить `conductor.md` к менеджеру И доклеить `lab-operator`** | scoped | foundation §6/§8/§9 + unified §4.2/§4.3 | — |
| Конвейер-1г · Приём+Q&A+анализ-данные (lab→фолд, отклонения/цвета/💬-бейдж, композер §5, `deliver_to_topic`; §9А(в) `Slot.parameters`+FHIR-поля) | scoped | foundation §9А + unified §4.5/§5/§4.7a | — |
| Конвейер-2 · Врач (`apps/doctor/` NEW; 1st+2nd = one role-aware brain; verdicts, DIF/flight gates, donor routing) **+ `doctor_partners`/`nurses`/`doctor_nurse` (первый читатель партнёрских врач-таблиц — уехали сюда из 1б, Option B)** | scoped | foundation + unified §13 (§13.1/§13.8a) | — |
| Конвейер-3 · Лечение (treatment + purchase-control: money SELF/REIMBURSE/PREPAY, anti-fraud, closing gate, after-treatment) | scoped | foundation + unified §13.7 + `ai/common/rules/purchase-control.md` | — |
| Конвейер-4 · Другое (re-take / outside consult; §13.10.3 gaps finished at its Design) | concept | foundation + unified §13.10 | — |
| ИИ-вердикт (врач-копия) — ROADMAP: модель предлагает вердикт, врач подтверждает; backfill (эта+4 группы) → RAG/pgvector → shadow → assistive+петля коррекции; доверенные знания+мульти-серч (Gemini/GPT); НЕ дообучаем судью (топ-LLM > спец, Nature Med 2026) + аккуратный RAG + опция дообучить embedding/reranker на наших парах (§4а); precond = §9А-корпус набрался. Свой Design→Plan→Execute позже | roadmap | `docs/development/plans/2026-07-02-ai-verdict-design.md` | — |
| УЗ-перевод качество — ROADMAP (оптимизация ПОСЛЕ фаз конвейера): глоссарий RU↔UZ+few-shot+явный скрипт → back-translation QA → внешний Uzbek-MT как tool (Tilmoch/Yandex, PII-каветь) → мерить UzLiB; НЕ дообучаем фронтир (надстройка). Свой Design→Plan→Execute позже | roadmap | `docs/development/plans/2026-07-03-uz-translation-quality-design.md` | — |

### cost-tracking (отдельная фаза — 100% внешних трат в нашей БД; НЕ часть конвейера)
| Phase | Status | Design | Plan |
|---|---|---|---|
| cost-tracking (правило CLAUDE.md 1–2 строки + скилл `cost-tracking`; `cloud_cost_monthly` таблица; GCP Billing→BigQuery export → месячный APScheduler-job → сводка владельцу в Telegram; `llm_usage` per-call строится в конвейер-1а). Свой цикл, когда владелец скажет; hand-off `docs/development/handoff/cost-tracking.md` | **Design DONE 2026-07-03 · Plan NEXT (когда владелец запустит)** | `docs/development/plans/2026-07-03-cost-tracking-design.md` | — |
