# DRY registry — generated
<!-- DO NOT EDIT BY HAND — regenerated each Post-work by tooling/dry/registry/build_registry.py -->

| component | path | description | consumers | projects | level |
|---|---|---|---|---|---|
| `apps.call_bot.common.constants` | `apps/call_bot/common/constants.py` | (no docstring) | 1 | apps.call_bot | common |
| `apps.doctor.services.analysis_categories` | `apps/doctor/services/analysis_categories.py` | Medical categories for the doctor's analyses summary (fix-4 F2-55-доп-2). | 1 | apps.doctor | feature |
| `apps.doctor.services.delivery` | `apps/doctor/services/delivery.py` | Doctor delivery — the pure composer and the sender service (with the | 4 | apps.doctor | feature |
| `apps.lab.features.board.card_dates` | `apps/lab/features/board/card_dates.py` | The dates a checklist card's header shows (fix-3 §4.10, item j). | 6 | apps.lab | feature |
| `apps.lab.features.board.card_ops` | `apps/lab/features/board/card_ops.py` | Shared lab-card post/edit helpers — the ONE place a checklist card is created | 3 | apps.lab | feature |
| `apps.lab.features.board.card_sync` | `apps/lab/features/board/card_sync.py` | The ONE seam that repaints EVERY copy of a send's checklist card. | 2 | apps.lab | feature |
| `apps.lab.features.board.rich_card` | `apps/lab/features/board/rich_card.py` | The checklist card as a RICH message — the accepted layout (queue №10). | 1 | apps.lab | feature |
| `apps.lab.repositories.lab_rooms_repo` | `apps/lab/repositories/lab_rooms_repo.py` | `call_bot.room_send_surfaces` — where one send lives in each room (mig lab/012). | 6 | apps.lab | feature |
| `apps.lab.services.board_service` | `apps/lab/services/board_service.py` | BoardService — personal-topic open / rebuild, jump-link, board keyboard. | 4 | apps.lab | feature |
| `apps.lab.services.slot_matcher` | `apps/lab/services/slot_matcher.py` | perception → slot: the CODE that replaced the intake operator (lab-one §4.12). | 1 | apps.lab | feature |
| `apps.potential.common.action_payload` | `apps/potential/common/action_payload.py` | The ACTION_EXTENDED payload — one home for the shape every reschedule writes. | 5 | apps.potential | common |
| `apps.potential.common.calendar_strip` | `apps/potential/common/calendar_strip.py` | The CALENDAR strip handed to the normalizer brain, and the weekday seatbelt. | 2 | apps.potential | common |
| `apps.potential.common.constants` | `apps/potential/common/constants.py` | Potential constants — page size, filter keys. | 13 | apps.potential | common |
| `apps.potential.features.potential_pipeline.render.identity_confrontation` | `apps/potential/features/potential_pipeline/render/identity_confrontation.py` | The identity confrontation as ONE rich message — the ACCEPTED layout. | 1 | apps.potential | feature |
| `apps.potential.features.potential_pipeline.render.thread_message` | `apps/potential/features/potential_pipeline/render/thread_message.py` | The thread message — the ONE surface of a conversation (fix-2 §4.5). | 1 | apps.potential | feature |
| `apps.potential.services.duty_routing` | `apps/potential/services/duty_routing.py` | duty_routing — which doctor OWNS a round (primary-and-transition §4.7). | 2 | apps.potential | feature |
| `apps.potential.services.track_state.conversation_state` | `apps/potential/services/track_state/conversation_state.py` | The conversation fold (fix-2 design §4.6) — correspondence as an EVENT fold. | 7 | apps.potential | feature |
| `apps.potential.services.track_state.primaries` | `apps/potential/services/track_state/primaries.py` | compute_primaries — the cycle's PRIMARIES boundary (primary-and-transition §4.2). | 2 | apps.potential | feature |
| `libs.ad_intake.channel` | `libs/ad_intake/channel.py` | Channel descriptor — the per-source knobs the shared intake core needs. | 2 | libs | libs |
| `libs.ad_intake.models` | `libs/ad_intake/models.py` | Frozen value objects crossing the repo↔service↔adapter boundary. | 5 | libs | libs |
| `libs.ad_intake.pool_flags` | `libs/ad_intake/pool_flags.py` | Pool-flag-column → ad-source registry — the ONE mapping both AD4 gates share. | 3 | apps.call_bot, libs | libs |
| `libs.ad_intake.protocols` | `libs/ad_intake/protocols.py` | Repository Protocol — defined where it is consumed (the service layer). | 2 | libs | libs |
| `libs.ad_intake.repo` | `libs/ad_intake/repo.py` | AdIntakeRepository — asyncpg access to call_bot.* for ad intake. | 1 | libs | libs |
| `libs.ad_intake.round_robin` | `libs/ad_intake/round_robin.py` | Round-robin pick — pure strategy (least-recently-assigned, NULLS first). | 2 | libs | libs |
| `libs.ad_intake.service` | `libs/ad_intake/service.py` | IntakeService — the submit use case (one transaction). | 1 | libs | libs |
| `libs.api.routes.files` | `libs/api/routes/files.py` | `GET /files/{token}` — the conversation thread's word-links (fix-2 §4.8). | 0 | — | libs |
| `libs.api.routes.health` | `libs/api/routes/health.py` | Health check endpoint. | 0 | — | libs |
| `libs.api.routes.telegram` | `libs/api/routes/telegram.py` | Telegram webhook endpoint. | 0 | — | libs |
| `libs.core.ad_sources` | `libs/core/ad_sources.py` | Single extensible registry of contact origins that count as an "ad lead". | 4 | apps.ad_telegram, apps.call_bot, libs | libs |
| `libs.core.config` | `libs/core/config.py` | Application settings — shared + per-domain nested config. | 69 | apps.call_bot, apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.core.constants` | `libs/core/constants.py` | (no docstring) | 4 | apps.call_bot, libs | libs |
| `libs.core.date_format` | `libs/core/date_format.py` | Bilingual day-month date formatting (RU / UZ), shared across projects. | 5 | apps.call_bot, apps.doctor, apps.lab, apps.potential | libs |
| `libs.core.discovery` | `libs/core/discovery.py` | Auto-discovery utilities for routers and Dishka providers. | 12 | apps.ad_telegram, apps.call_bot, apps.doctor, apps.lab, apps.potential, apps.qa | libs |
| `libs.core.errors` | `libs/core/errors.py` | Base error hierarchy for all bots in the monorepo. | 11 | apps.call_bot, apps.doctor, apps.potential, apps.qa | libs |
| `libs.core.i18n` | `libs/core/i18n.py` | Bilingual i18n helpers with per-request language via ContextVar. | 99 | apps.ad_telegram, apps.call_bot, apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.core.logging_config` | `libs/core/logging_config.py` | structlog configuration — shared across all bots. | 0 | — | libs |
| `libs.core.mrz` | `libs/core/mrz.py` | ICAO 9303 MRZ check digits — TD3 (passport booklet) + TD1 (ID card). | 2 | apps.potential, libs | libs |
| `libs.core.passport_dates` | `libs/core/passport_dates.py` | Passport date facts computed by CODE (fix-1 #2, harden-skill brain-template.md | 1 | libs | libs |
| `libs.core.phone` | `libs/core/phone.py` | Phone helpers shared across projects (DRY — see AD1 design §2a/§2). | 9 | apps.ad_telegram, apps.call_bot, apps.potential, libs | libs |
| `libs.core.timezone` | `libs/core/timezone.py` | Timezone helpers — the single source of truth for clocks in the monorepo. | 60 | apps.call_bot, apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.core.uzbek_latin` | `libs/core/uzbek_latin.py` | Deterministic Uzbek Latin-script guard (design §4.23-H item 8). | 6 | apps.doctor, apps.lab, libs | libs |
| `libs.dev.redis_hooks` | `libs/dev/redis_hooks.py` | Dev Redis lifecycle hooks — flush on startup/shutdown, preserve session keys. | 0 | — | libs |
| `libs.files.bare_capture` | `libs/files/bare_capture.py` | The shared bare-file capture→glance seam (f8c row 30, extracted from the doctor | 1 | apps.doctor | libs |
| `libs.files.capture` | `libs/files/capture.py` | FileCaptureService — the code-driven total-capture seam (foundation §10 / | 7 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.files.link_tokens` | `libs/files/link_tokens.py` | Temporary file links for the conversation thread (fix-2 design §4.8). | 6 | apps.potential, libs | libs |
| `libs.files.markers` | `libs/files/markers.py` | File markers — the brain-facing glance line for a captured bare file | 2 | apps.lab, libs | libs |
| `libs.files.model` | `libs/files/model.py` | The `call_bot.files` row (1a design §4.4). NOT the vision handle — that is | 3 | apps.lab, libs | libs |
| `libs.files.pdf_preview` | `libs/files/pdf_preview.py` | PDF → picture: the first page as a JPEG (fix-3, owner 2026-07-30). | 2 | apps.potential, libs | libs |
| `libs.files.reconcile` | `libs/files/reconcile.py` | GcsReconciler — the GCS self-healing pair (1d Task 20 / §D-4.15). | 0 | — | libs |
| `libs.files.repo` | `libs/files/repo.py` | FilesRepository — asyncpg CRUD for call_bot.files. | 13 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.flows.brain_dialog` | `libs/flows/brain_dialog.py` | brain_dialog — the buttonless conductor engine (1c §4.1, foundation §3). | 10 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.flows.brain_markers` | `libs/flows/brain_markers.py` | The ONE brain-reply marker grammar — parse family + display scrubber. | 4 | apps.lab, apps.potential, libs | libs |
| `libs.flows.brain_reply_send` | `libs/flows/brain_reply_send.py` | How a brain turn's reply reaches the room — text, one photo, or an album. | 1 | libs | libs |
| `libs.flows.date_picker` | `libs/flows/date_picker.py` | DatePickerFlow -- calendar entry via StyledCalendar. | 25 | apps.potential, libs | libs |
| `libs.flows.delivered_refs` | `libs/flows/delivered_refs.py` | Deliveries map — what the bot delivered where (f8b design §4.8, row 16). | 11 | apps.doctor, apps.lab, libs | libs |
| `libs.flows.dialog_collapse` | `libs/flows/dialog_collapse.py` | Dialog-collapse — the standing shared ending of EVERY brain dialog | 1 | apps.potential | libs |
| `libs.flows.fate_seams` | `libs/flows/fate_seams.py` | The fate hook's per-surface seams, and the guarded dispatch of each (T41). | 3 | apps.doctor, apps.lab, libs | libs |
| `libs.flows.group_confirm` | `libs/flows/group_confirm.py` | Group single-confirm mechanics (F2-53): the ONE blue «Подтвердить» keyboard, | 3 | apps.doctor, libs | libs |
| `libs.flows.observer_proposals` | `libs/flows/observer_proposals.py` | Observer proposal fate persistence + STATE lines (f7; the phase plan | 13 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.flows.observer_protocols` | `libs/flows/observer_protocols.py` | Narrow per-consumer Protocol slices of the observer fate repo (DI §14). | 3 | apps.doctor, libs | libs |
| `libs.flows.preconfirm` | `libs/flows/preconfirm.py` | PreconfirmTextInputFlow -- step-0 suggestion chooser + nested TextInputWithLLMFlow. | 2 | apps.potential, libs | libs |
| `libs.flows.press_toast` | `libs/flows/press_toast.py` | The ONE ✅-press acknowledgment (fix-2 ledger 7, owner «правильно, тоастом!»). | 3 | apps.doctor, apps.potential | libs |
| `libs.flows.text_input_llm` | `libs/flows/text_input_llm.py` | TextInputWithLLMFlow — entry transition + FSM setup (Phase S12/S50). | 38 | apps.doctor, apps.potential, libs | libs |
| `libs.flows.text_step` | `libs/flows/text_step.py` | Generic single-step validated text-input engine (AD1 §3). | 2 | apps.ad_telegram, libs | libs |
| `libs.flows.topic_turns` | `libs/flows/topic_turns.py` | Per-topic line queue + debounce/FIFO conductor for group brain dialogs (ф5а §4.2). | 15 | apps.doctor, apps.lab, libs | libs |
| `libs.llm.capture.model` | `libs/llm/capture/model.py` | Vocabularies + per-dialog metadata for the brain-dialog capture store | 11 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.llm.capture.recorder` | `libs/llm/capture/recorder.py` | DialogRecorder + DialogHandle — the ONE writer of brain_dialogs (ф2 §4.4). | 13 | apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.llm.capture.repo` | `libs/llm/capture/repo.py` | BrainDialogsRepo — asyncpg writes for call_bot.brain_dialogs (+turns). | 3 | libs | libs |
| `libs.llm.engine.claude_pool` | `libs/llm/engine/claude_pool.py` | Per-pool Claude concurrency (design §2 / reuse §1.2). | 9 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.llm.engine.claude_process_manager` | `libs/llm/engine/claude_process_manager.py` | (no docstring) | 17 | apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.llm.engine.claude_runner` | `libs/llm/engine/claude_runner.py` | Shared Claude runner: placeholder + waiting animation + run-once, fire-and-forget. | 8 | apps.call_bot, apps.doctor, apps.potential, apps.qa, libs | libs |
| `libs.llm.engine.document_reader` | `libs/llm/engine/document_reader.py` | The ONE shared vision service — the caller of the `VisionReader` port (ports & | 10 | apps.doctor, apps.lab, libs | libs |
| `libs.llm.engine.normalizer_surface` | `libs/llm/engine/normalizer_surface.py` | Surface = DATA (design §3 / reuse §1.3). A surface is one registry row that | 5 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.llm.engine.redis_session_store` | `libs/llm/engine/redis_session_store.py` | Redis adapter for the Agent SDK SessionStore + per-surface session pointer. | 6 | apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.llm.gemini.client` | `libs/llm/gemini/client.py` | Vertex google-genai client builder + a bare concurrency cap. First true | 3 | libs | libs |
| `libs.llm.gemini.config` | `libs/llm/gemini/config.py` | Gemini reviewer knobs (primitives only — translated to the SDK config in | 1 | libs | libs |
| `libs.llm.gemini.cost` | `libs/llm/gemini/cost.py` | Compute per-response USD from Gemini usage_metadata (vision cost tracking). | 4 | libs | libs |
| `libs.llm.hooks.claim_guard` | `libs/llm/hooks/claim_guard.py` | Claimed-action seatbelt for brain surfaces (the relay silent-drop belt). | 3 | apps.doctor, apps.lab, apps.potential | libs |
| `libs.llm.mcp.registry` | `libs/llm/mcp/registry.py` | The MCP foundation: a tiny registry of role-gated assistant tools. | 13 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.llm.mcp.server` | `libs/llm/mcp/server.py` | Assemble the in-process SDK MCP server for ONE requester. Role gate is | 1 | libs | libs |
| `libs.llm.mcp.tools.read_file` | `libs/llm/mcp/tools/read_file.py` | The `read_file` MCP tool — the operators' hands for reading documents | 1 | apps.lab | libs |
| `libs.llm.usage` | `libs/llm/usage.py` | LlmUsageRecorder — one call_bot.llm_usage row per LLM call, 100 % coverage | 8 | libs | libs |
| `libs.middleware.dialog.content_filter` | `libs/middleware/dialog/content_filter.py` | ContentFilterMiddleware — single global instance with feature-registered rules. | 8 | apps.ad_telegram, apps.potential, apps.qa, libs | libs |
| `libs.middleware.dispatcher.behaviour_log` | `libs/middleware/dispatcher/behaviour_log.py` | BehaviourLogMiddleware — the single source of 100% behavioural capture. | 1 | libs | libs |
| `libs.middleware.dispatcher.error_handler` | `libs/middleware/dispatcher/error_handler.py` | Telegram error handling middleware — global error catch. | 1 | libs | libs |
| `libs.middleware.dispatcher.lang` | `libs/middleware/dispatcher/lang.py` | Language middleware -- sets per-user language from Telegram language_code. | 1 | libs | libs |
| `libs.middleware.dispatcher.logging_context` | `libs/middleware/dispatcher/logging_context.py` | Logging context middleware — binds user_id, update_type, flow_run_id. | 1 | libs | libs |
| `libs.middleware.dispatcher.throttle` | `libs/middleware/dispatcher/throttle.py` | ThrottleMiddleware — in-memory callback_query debounce. | 1 | libs | libs |
| `libs.middleware.feature.manager_access` | `libs/middleware/feature/manager_access.py` | ManagerAccessMiddleware — DB-driven access control for private chat. | 3 | apps.call_bot, apps.potential, apps.qa | libs |
| `libs.middleware.feature.topic_group_guard` | `libs/middleware/feature/topic_group_guard.py` | Generic group-surface guard (design §3.12 / §7.2). A fusion of | 3 | apps.doctor, apps.lab | libs |
| `libs.models.age` | `libs/models/age.py` | display_age — the ONE age helper for BOTH projects' renders (1c §4.7). | 6 | apps.call_bot, apps.potential, libs | libs |
| `libs.models.contact` | `libs/models/contact.py` | Contact model — represents a row in call_bot.contacts. | 10 | apps.call_bot, apps.potential, libs | libs |
| `libs.models.contact_phone` | `libs/models/contact_phone.py` | ContactPhone model — represents a row in call_bot.contact_phones. | 8 | apps.call_bot, apps.potential, libs | libs |
| `libs.models.enums` | `libs/models/enums.py` | Shared enums across all bots. | 81 | apps.call_bot, apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.models.manager` | `libs/models/manager.py` | Manager model — represents a row in call_bot.managers. | 8 | apps.call_bot, apps.potential, apps.qa, libs | libs |
| `libs.models.qa_surface` | `libs/models/qa_surface.py` | QaSurface — the assistant Home surface (text + optional keyboard). | 2 | apps.call_bot, apps.qa | libs |
| `libs.models.report_file` | `libs/models/report_file.py` | A built report file, ready to send as a Telegram document. Generic across | 2 | apps.potential, libs | libs |
| `libs.models.trash_reasons` | `libs/models/trash_reasons.py` | Trash reasons written by the PIPELINE side (LOCKED §21). | 3 | apps.call_bot, apps.potential | libs |
| `libs.providers.ad_intake` | `libs/providers/ad_intake.py` | Dishka wiring for the shared ad-intake core (APP scope, stateless). | 1 | libs | libs |
| `libs.providers.classifier` | `libs/providers/classifier.py` | DI for the capture auto-classifier (1d §D-4.11). | 1 | libs | libs |
| `libs.providers.claude_pools` | `libs/providers/claude_pools.py` | DI for per-pool Claude concurrency + the shared document-reader | 1 | libs | libs |
| `libs.providers.delivered_refs` | `libs/providers/delivered_refs.py` | DI for the deliveries-map repo (f8b §4.8). APP scope: one repo over the | 1 | libs | libs |
| `libs.providers.dialog_capture` | `libs/providers/dialog_capture.py` | DI for the brain-dialog capture recorder (conveyor-2 ф2 §4.10). | 1 | libs | libs |
| `libs.providers.files` | `libs/providers/files.py` | DI for the conduit total-capture layer (1a design §2.4/§2.6). | 1 | libs | libs |
| `libs.providers.infra` | `libs/providers/infra.py` | Infrastructure DI provider — APP scope shared resources. | 1 | libs | libs |
| `libs.providers.link_tokens` | `libs/providers/link_tokens.py` | LinkTokenProvider — the thread's temporary file links (fix-2 §4.8). | 1 | libs | libs |
| `libs.providers.llm_usage` | `libs/providers/llm_usage.py` | DI for the 100 %-coverage LLM accounting recorder (1a design §2.5/§2.6). | 1 | libs | libs |
| `libs.providers.observer_proposals` | `libs/providers/observer_proposals.py` | DI for the observer-proposals fate repo (f7 §4.8). APP scope: one repo over | 1 | libs | libs |
| `libs.providers.rooms` | `libs/providers/rooms.py` | Room providers (T24/T25) — the registry, the feed and the roster. | 1 | libs | libs |
| `libs.providers.storage` | `libs/providers/storage.py` | DI for the conduit blob storage (1a design §2.3/§2.6). | 1 | libs | libs |
| `libs.providers.topic_turns` | `libs/providers/topic_turns.py` | TopicTurnsProvider — APP-scope conductor + queue (ф5а §4.2). | 1 | libs | libs |
| `libs.providers.unseen` | `libs/providers/unseen.py` | DI for the 💎 tab badge reader (1d Task 22 / C7). Manual-list provider | 1 | libs | libs |
| `libs.providers.vision` | `libs/providers/vision.py` | DI for the conduit vision service (1a design §2.1/§2.6) — REPLACES the old | 1 | libs | libs |
| `libs.reporting.builder` | `libs/reporting/builder.py` | The report-builder boundary: a libs Protocol so a consumer (the qa assistant | 2 | apps.potential, apps.qa | libs |
| `libs.reporting.report_window` | `libs/reporting/report_window.py` | Fixed report windows in Asia/Tashkent. Shared by every report tool | 3 | apps.potential, apps.qa, libs | libs |
| `libs.reporting.workbook` | `libs/reporting/workbook.py` | Generic .xlsx scaffolding shared by every report (Потенциальные now, Обзвон | 2 | apps.potential | libs |
| `libs.repositories.batch_cleanup` | `libs/repositories/batch_cleanup.py` | Cross-trainee batch cleanup helper. | 2 | apps.call_bot, apps.potential | libs |
| `libs.repositories.phone_guard` | `libs/repositories/phone_guard.py` | Per-number transaction-scoped advisory locks — the save-side phone guard. | 3 | apps.call_bot, libs | libs |
| `libs.repositories.protocols` | `libs/repositories/protocols.py` | Repository protocols — ISP-split by consumer use-case. | 44 | apps.call_bot, apps.doctor, apps.potential, libs | libs |
| `libs.repositories.unseen_lab_messages` | `libs/repositories/unseen_lab_messages.py` | UnseenLabCounts — the 💎 tab badge source (1d Task 22 / §D-4.8, C7; f7 +doctor). | 3 | apps.call_bot, libs | libs |
| `libs.rooms.feed` | `libs/rooms/feed.py` | `call_bot.room_messages` — the append-only record of both rooms (mig conduit/012). | 4 | apps.lab, libs | libs |
| `libs.rooms.mirror` | `libs/rooms/mirror.py` | The mirror — every human word said in one room appears in the other (T35). | 6 | apps.lab | libs |
| `libs.rooms.models` | `libs/rooms/models.py` | The room vocabulary — closed sets as types, never bare strings. | 16 | apps.lab, libs | libs |
| `libs.rooms.repo` | `libs/rooms/repo.py` | `call_bot.rooms` — the registry of every room the bot speaks in (mig 027). | 2 | apps.lab, libs | libs |
| `libs.rooms.roster` | `libs/rooms/roster.py` | `RoomRoster` — the ONE allowed set of a room, across four professions (C3, C18). | 4 | apps.lab, libs | libs |
| `libs.rooms.tags` | `libs/rooms/tags.py` | Member tags — the little word beside a name in a room (queue §16 (6), C8). | 1 | apps.lab | libs |
| `libs.rooms.translator` | `libs/rooms/translator.py` | Room translation — one line, one call, one narrow port (T34). | 4 | apps.lab, libs | libs |
| `libs.scheduler.scheduler` | `libs/scheduler/scheduler.py` | Project-agnostic APScheduler engine (no feature-project imports). | 0 | — | libs |
| `libs.storage.blob` | `libs/storage/blob.py` | The BlobStore port (hexagonal, 1a design §2.3). | 8 | apps.doctor, libs | libs |
| `libs.storage.gcs` | `libs/storage/gcs.py` | GcsStore — the BlobStore adapter over google-cloud-storage. | 1 | libs | libs |
| `libs.telegram.autodelete` | `libs/telegram/autodelete.py` | Awaited self-deleting error reply (AD1 §1). | 2 | apps.ad_telegram, libs | libs |
| `libs.telegram.board_card` | `libs/telegram/board_card.py` | The ONE forum-card geometry core (f8c row 31, extracted byte-identical from the | 2 | apps.doctor, apps.lab | libs |
| `libs.telegram.bot_info` | `libs/telegram/bot_info.py` | Shared bot profile setup — parameterized for multi-domain monorepo. | 0 | — | libs |
| `libs.telegram.calendar` | `libs/telegram/calendar.py` | Custom calendar renderer with colored buttons. | 24 | apps.potential, libs | libs |
| `libs.telegram.colored_button` | `libs/telegram/colored_button.py` | Coloured inline button helper (Bot API 9.4+, aiogram 3.25+). | 48 | apps.ad_telegram, apps.call_bot, apps.doctor, apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.telegram.delete_messages` | `libs/telegram/delete_messages.py` | Chunked deletion of bot messages with safe error swallowing. | 4 | apps.call_bot, apps.potential, libs | libs |
| `libs.telegram.direct_address` | `libs/telegram/direct_address.py` | Direct-address detection for group topic dialogs (ф5а §4.18-A2). | 3 | apps.doctor, apps.lab | libs |
| `libs.telegram.dm_files` | `libs/telegram/dm_files.py` | Named-DM composer (f8c Task 10, extracted from RelayExecutor._compose_dm). | 0 | — | libs |
| `libs.telegram.download` | `libs/telegram/download.py` | The ONE `bot.download` retry home (the 2026-07-30 `### dry` rule-of-three row). | 4 | apps.lab, apps.potential | libs |
| `libs.telegram.edit_message` | `libs/telegram/edit_message.py` | Edit-only message update with safe error swallowing. | 41 | apps.ad_telegram, apps.call_bot, apps.potential, apps.qa, libs | libs |
| `libs.telegram.file_send` | `libs/telegram/file_send.py` | The ONE type-aware single-file sender (fix-3 §4.4). | 7 | apps.doctor, apps.lab, apps.potential, libs | libs |
| `libs.telegram.filters` | `libs/telegram/filters.py` | Generic aiogram filters shared across features. | 4 | apps.ad_telegram, apps.call_bot, apps.potential, apps.qa | libs |
| `libs.telegram.group_sender` | `libs/telegram/group_sender.py` | GroupSender — the ONE flood-aware gateway for forum-group sends/edits | 30 | apps.doctor, apps.lab, libs | libs |
| `libs.telegram.llm_message` | `libs/telegram/llm_message.py` | Send free-form LLM/assistant text under the global HTML parse_mode. | 5 | apps.potential, apps.qa, libs | libs |
| `libs.telegram.manager_lookup` | `libs/telegram/manager_lookup.py` | Cached membership lookup shared by the access middleware and NotManager filter. | 2 | libs | libs |
| `libs.telegram.markdown_html` | `libs/telegram/markdown_html.py` | Convert a locked Markdown subset to Telegram HTML, safely. | 10 | apps.call_bot, apps.doctor, apps.potential, libs | libs |
| `libs.telegram.media_albums` | `libs/telegram/media_albums.py` | Telegram album mechanics — one home for the file→album build+post (f8b §2 | 10 | apps.doctor, apps.lab, libs | libs |
| `libs.telegram.message_tracker` | `libs/telegram/message_tracker.py` | MessageTracker — FSM implementation for message ID tracking. | 0 | — | libs |
| `libs.telegram.room_permissions` | `libs/telegram/room_permissions.py` | The permission set a two-language room runs on (queue §16 (4)/(5)/(7)). | 0 | — | libs |
| `libs.telegram.schedule_delete` | `libs/telegram/schedule_delete.py` | Shared schedule_delete — auto-delete messages after a delay. | 4 | apps.call_bot, libs | libs |
| `libs.telegram.service_messages` | `libs/telegram/service_messages.py` | Service-message content types + the on-sight cleanup for a working group. | 2 | libs | libs |
| `libs.telegram.speech` | `libs/telegram/speech.py` | Relayed-speech composer — the ONE format for any human words the bot re-posts | 5 | apps.doctor, apps.potential, libs | libs |
| `libs.telegram.telegram_error_handler` | `libs/telegram/telegram_error_handler.py` | Logging handler — sends ERROR+ logs to Telegram error topic. | 0 | — | libs |
| `libs.telegram.transient_retry` | `libs/telegram/transient_retry.py` | Transient-network retry for outgoing Telegram calls (fix-1, F2-38 + доп). | 1 | libs | libs |
| `libs.templates.anketa_block` | `libs/templates/anketa_block.py` | Shared contact-anketa block for Обзвон + Потенциальные main cards (Bug 9). | 2 | apps.call_bot, apps.potential | libs |
| `libs.templates.bot_description` | `libs/templates/bot_description.py` | Bot description — shared, set once at startup from main.py. | 0 | — | libs |
| `libs.templates.channel_icons` | `libs/templates/channel_icons.py` | Single source of truth for channel→icon: Telegram = 📣, WhatsApp = 💬. | 3 | apps.ad_telegram, apps.call_bot, libs | libs |
| `libs.templates.claude_banners` | `libs/templates/claude_banners.py` | Shared Claude infra banner templates — errors and status. | 6 | apps.lab, apps.potential, apps.qa, libs | libs |
| `libs.templates.content_filter` | `libs/templates/content_filter.py` | Content filter middleware templates (shared across features). | 5 | apps.ad_telegram, apps.call_bot, apps.potential, apps.qa, libs | libs |
| `libs.templates.flows` | `libs/templates/flows.py` | Universal prompts for `libs/flows/` consumers. | 34 | apps.potential, libs | libs |
| `libs.templates.main_keyboard` | `libs/templates/main_keyboard.py` | Inline-tab anchor keyboard for the single-chat tab UX (Phase S5c). | 5 | apps.call_bot | libs |
| `libs.templates.manager_access` | `libs/templates/manager_access.py` | Manager access middleware templates (shared across features). | 3 | apps.call_bot, apps.potential, apps.qa | libs |
| `libs.templates.observer` | `libs/templates/observer.py` | Bilingual toasts for the observer proposal surfaces — the wrong-presser | 2 | apps.doctor | libs |
| `libs.templates.phone_block` | `libs/templates/phone_block.py` | Shared phone-block formatter for contact cards (Обзвон + Потенциальные). | 2 | apps.potential, libs | libs |
| `libs.templates.report` | `libs/templates/report.py` | Shared report-surface strings. Lives in libs/ because both the qa button | 2 | apps.potential, apps.qa | libs |
| `libs.templates.report_picker` | `libs/templates/report_picker.py` | Shared period-picker for report tools (Потенциальные now, Обзвон in MCP2). | 1 | apps.qa | libs |
| `libs.templates.thread_speech` | `libs/templates/thread_speech.py` | The conversation thread's own words (fix-2 §4.5) — bilingual, one home. | 2 | apps.potential, libs | libs |
| `libs.templates.topic_group` | `libs/templates/topic_group.py` | Bilingual texts for the topic-group surfaces — `TopicGroupGuard` and the | 5 | apps.doctor, apps.lab, libs | libs |
| `libs.templates.waiting_phrases` | `libs/templates/waiting_phrases.py` | (no docstring) | 1 | libs | libs |
| `libs.topics.topic_service` | `libs/topics/topic_service.py` | Forum-topic lifecycle engine (design §3.4 / §7.1, reuse §0b). ONE generic | 17 | apps.doctor, apps.lab, libs | libs |
| `libs.vision.classifier` | `libs/vision/classifier.py` | FileClassifier — the Gemini-Flash per-file label at capture (1d §D-4.11). | 3 | libs | libs |
| `libs.vision.claude_reader` | `libs/vision/claude_reader.py` | ClaudeVisionReader — the Claude-side VisionReader adapter (1a design §2.1/§4.3). | 1 | libs | libs |
| `libs.vision.errors` | `libs/vision/errors.py` | Vision error taxonomy — the source + cause of an infra-level vision failure. | 4 | libs | libs |
| `libs.vision.escalation` | `libs/vision/escalation.py` | VisionEscalator — throttled vision-infra pages to the error topic | 2 | libs | libs |
| `libs.vision.frames` | `libs/vision/frames.py` | ffmpeg frame-extraction for video УЗИ intake (design §1.2, LAB2b). | 2 | apps.lab, libs | libs |
| `libs.vision.gemini_reader` | `libs/vision/gemini_reader.py` | GeminiVisionReader — the PRIMARY VisionReader adapter (1a design §2.1/§4.2). | 2 | libs | libs |
| `libs.vision.prefetch` | `libs/vision/prefetch.py` | VisionPrefetchService — the eye starts reading when the file LANDS, not when | 5 | apps.lab, apps.potential, libs | libs |
| `libs.vision.prompt` | `libs/vision/prompt.py` | The shared vision-extraction preamble (fix-4 §4.5а / §3.5 PLACE rule 1). | 6 | apps.lab, libs | libs |
| `libs.vision.reader` | `libs/vision/reader.py` | The VisionReader port (hexagonal, 1a design §2.1/§4.1). | 4 | libs | libs |
| `libs.vision.route` | `libs/vision/route.py` | Per-read vision routing (fix-2b §4.2) — a pure precedence table. | 1 | libs | libs |
| `libs.vision.transcribe` | `libs/vision/transcribe.py` | Audio transcription on the existing Vertex client (f7 §4.13). | 3 | apps.doctor, libs | libs |

## Ladder candidates

### ⬇️ demote
- `libs.files.bare_capture`
- `libs.flows.dialog_collapse`
- `libs.llm.mcp.tools.read_file`
- `libs.reporting.workbook`
- `libs.rooms.mirror`
- `libs.rooms.tags`
- `libs.templates.main_keyboard`
- `libs.templates.observer`
- `libs.templates.report_picker`

### ⬆️ promote-to-common
- `apps.call_bot.features.trainee.gate_recompute`
- `apps.call_bot.features.trainee.render_batch`
- `apps.call_bot.features.trainee.render_card`
- `apps.doctor.features.board.render`
- `apps.lab.features.board.panels`
- `apps.lab.features.board.render`
- `apps.lab.features.board.templates`
- `apps.lab.features.wiring`

## Modules without cards

### libs (lock 2 — allowlist)
- `libs.ad_intake.channel`
- `libs.ad_intake.models`
- `libs.ad_intake.pool_flags`
- `libs.ad_intake.protocols`
- `libs.ad_intake.repo`
- `libs.ad_intake.round_robin`
- `libs.ad_intake.service`
- `libs.api.routes.health`
- `libs.api.routes.telegram`
- `libs.core.ad_sources`
- `libs.core.config`
- `libs.core.constants`
- `libs.core.date_format`
- `libs.core.discovery`
- `libs.core.errors`
- `libs.core.i18n`
- `libs.core.logging_config`
- `libs.core.mrz`
- `libs.core.passport_dates`
- `libs.core.phone`
- `libs.core.timezone`
- `libs.files.capture`
- `libs.files.model`
- `libs.files.reconcile`
- `libs.files.repo`
- `libs.flows.brain_dialog`
- `libs.flows.date_picker`
- `libs.flows.dialog_collapse`
- `libs.flows.preconfirm`
- `libs.flows.text_input_llm`
- `libs.flows.text_step`
- `libs.llm.engine.claude_pool`
- `libs.llm.engine.claude_process_manager`
- `libs.llm.engine.claude_runner`
- `libs.llm.engine.document_reader`
- `libs.llm.engine.normalizer_surface`
- `libs.llm.engine.redis_session_store`
- `libs.llm.gemini.client`
- `libs.llm.gemini.config`
- `libs.llm.gemini.cost`
- `libs.llm.mcp.registry`
- `libs.llm.mcp.server`
- `libs.llm.mcp.tools.read_file`
- `libs.llm.usage`
- `libs.middleware.dialog.content_filter`
- `libs.middleware.dispatcher.behaviour_log`
- `libs.middleware.dispatcher.error_handler`
- `libs.middleware.dispatcher.lang`
- `libs.middleware.dispatcher.logging_context`
- `libs.middleware.dispatcher.throttle`
- `libs.middleware.feature.manager_access`
- `libs.middleware.feature.topic_group_guard`
- `libs.models.age`
- `libs.models.contact`
- `libs.models.contact_phone`
- `libs.models.enums`
- `libs.models.manager`
- `libs.models.qa_surface`
- `libs.models.report_file`
- `libs.providers.ad_intake`
- `libs.providers.classifier`
- `libs.providers.claude_pools`
- `libs.providers.files`
- `libs.providers.infra`
- `libs.providers.llm_usage`
- `libs.providers.storage`
- `libs.providers.unseen`
- `libs.providers.vision`
- `libs.reporting.builder`
- `libs.reporting.report_window`
- `libs.reporting.workbook`
- `libs.repositories.protocols`
- `libs.repositories.unseen_lab_messages`
- `libs.scheduler.scheduler`
- `libs.storage.blob`
- `libs.storage.gcs`
- `libs.telegram.autodelete`
- `libs.telegram.bot_info`
- `libs.telegram.calendar`
- `libs.telegram.colored_button`
- `libs.telegram.delete_messages`
- `libs.telegram.edit_message`
- `libs.telegram.filters`
- `libs.telegram.llm_message`
- `libs.telegram.manager_lookup`
- `libs.telegram.markdown_html`
- `libs.telegram.message_tracker`
- `libs.telegram.schedule_delete`
- `libs.telegram.service_messages`
- `libs.telegram.telegram_error_handler`
- `libs.templates.anketa_block`
- `libs.templates.bot_description`
- `libs.templates.channel_icons`
- `libs.templates.claude_banners`
- `libs.templates.content_filter`
- `libs.templates.flows`
- `libs.templates.main_keyboard`
- `libs.templates.manager_access`
- `libs.templates.observer`
- `libs.templates.phone_block`
- `libs.templates.report`
- `libs.templates.report_picker`
- `libs.templates.topic_group`
- `libs.templates.waiting_phrases`
- `libs.topics.topic_service`
- `libs.vision.classifier`
- `libs.vision.claude_reader`
- `libs.vision.errors`
- `libs.vision.escalation`
- `libs.vision.frames`
- `libs.vision.gemini_reader`
- `libs.vision.reader`
- `libs.vision.route`
- `libs.vision.transcribe`

### apps/*/common (report-only)
- `apps.call_bot.common.constants`
- `apps.potential.common.calendar_strip`
- `apps.potential.common.constants`
