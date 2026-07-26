# dry symbols — doctor — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 38fe1795 · symbols 174 · documented 171 · undocumented 3 -->

## all
`all_in_norm() -> str` — The clean-summary verdict. · `apps/doctor/features/board/templates.py:121`
`all_zones_clean() -> str` — The clean-ultrasound verdict. · `apps/doctor/features/board/templates.py:73`

## board
`board_caption(program, girl_name, passport_name, dispatch_date, status, blocks) -> str` — The doctor card body (F2-60), composed through the SHARED layout core: · `apps/doctor/features/board/render.py:77`
`board_header() -> str` — The one-line pinned board header. · `apps/doctor/features/board/templates.py:54`
`board_topic_title() -> str` — The renamed General-topic title for the doctor board. · `apps/doctor/features/board/templates.py:34`

## build
`build_doctor_batch_runner(container) -> TopicBatchRunner` — Register-per-surface runner: the conductor calls this with one topic's · `apps/doctor/features/dialog/runner.py:201`
`build_expected_line(snapshot, plan_remaining_ru, open_question) -> str` — Compose the doctor ОЖИДАЕТСЯ line from the round/kind, a tapped-but- · `apps/doctor/services/expected_line.py:11`
`build_verdict_state(case, snapshot, cs, facts, duty) -> str` — The STATE block: program · round · chosen kind · panel · deviations · · `apps/doctor/services/verdict_context.py:77`

## by
`by_contact_and_doctor(contact_id, doctor_id) -> DoctorCase | None` — The girl's case with THIS doctor (f7 §4.11 — the manager-question · `apps/doctor/repositories/case_repo.py:124`
`by_thread(thread_id, doctor_ids) -> DoctorCase | None` — The live case behind a topic — scoped to the GROUP's doctors (ф5). · `apps/doctor/repositories/case_repo.py:138`

## case
`case_for_topic(chat_id, thread_id) -> TopicCase | None` — The live case behind this topic, or None (General thread, dead topic, · `apps/doctor/services/dialog_service.py:96`
`case_id_from_key(key) -> int` — Inverse of the `case:{id}` topic key — used by the sweep writeback. · `apps/doctor/services/topic_sweep_source.py:29`

## checklist
`checklist_blocks(entries) -> tuple[str, ...]` — The 📋 «loaded» checklist as F2-60 §3's three blocks, in fixed order: · `apps/doctor/features/board/render.py:213`
`checklist_entries(cs) -> list[ChecklistEntry]` — The collected slots that carry files, frozen as label+kind for the card. · `apps/doctor/features/board/render.py:198`

## commit
`commit_question_ruling_surface(case_id, allow) -> None` — f9 §4.6 steps 3-4 (on ✅, under the topic lock; the event is already · `apps/doctor/services/board_service.py:1094`
`commit_verdict_surface(case_id, thread_id, verdict, actor_id, evidence) -> None` — Everything the doctor SEES after ✅ (§4.8) — the verdict event is · `apps/doctor/services/board_service.py:950`

## compose
`compose_batch(topic, entries, first_turn, rebuild, thread_id) -> str` — The batched prompt (ф5а §4.5): every buffered line as a `#id`-tagged, · `apps/doctor/services/dialog_service.py:175`
`compose_delivery(cs, supplement, round_kind) -> tuple[DeliveryMessage, ...]` — Compose the ordered doctor delivery. Order: 1 main УЗИ pack → 2 finding · `apps/doctor/services/delivery.py:284`

## config
`config_for(tg_group_id) -> DoctorGroupConfig | None` — The group config for a Telegram group id, or None if unknown. · `apps/doctor/config.py:61`
`config_for_db_id(group_db_id) -> DoctorGroupConfig | None` — The group config by its DB id — the case-scoped routing read (ф5а). · `apps/doctor/config.py:99`
`config_for_doctor(doctor_id) -> DoctorGroupConfig | None` — The doctor's group config — his first duty row whose group is known. · `apps/doctor/config.py:114`

## create
`create_board_router() -> Router` — Build the doctor board router (name='doctor_board'). · `apps/doctor/features/board/handlers.py:28`
`create_doctor_dialog_router() -> Router` — Build the doctor topic-dialog router (name='doctor_dialog'). · `apps/doctor/features/dialog/handlers.py:123`

## deliver
`deliver(cfg, case_id, thread_id, messages) -> list[PostedFile]` — Post every message in order; return every PostedFile (record_round input). · `apps/doctor/services/delivery.py:344`
`deliver_manager_message(contact_id, duty, text_ru, sender_name, files, reply_to_message_id, sender_id, sender_role) -> int` — f7 §4.11: the manager's named message into the girl's case topic for · `apps/doctor/adapters/doctor_link.py:206`

## doctor
`doctor_ids(tg_group_id) -> frozenset[int]` — DB doctor ids serving this group — the case-lookup scope (ф5): a · `apps/doctor/config.py:76`
`doctor_status_line(kind, has_treatment) -> str` — The card's status line (F2-60 §5). `None` = no committed verdict = 🔵. · `apps/doctor/features/board/render.py:124`

## duty
`duty_for(doctor_id, group_db_id) -> DutyRow | None` — The doctor's duty row IN one group — prefer this over · `apps/doctor/config.py:106`
`duty_holder_ids(tg_group_id) -> frozenset[int]` — Telegram ids of every duty holder posting into this group. · `apps/doctor/config.py:68`
`duty_row_for(tg_group_id, telegram_id) -> DutyRow | None` — The duty row for this exact (group, person) pair — the ONE home the · `apps/doctor/config.py:90`
`duty_row_for_doctor(doctor_id) -> DutyRow | None` — The doctor's first duty row — carries his group ids (ф5 rights). · `apps/doctor/config.py:83`

## edit
`edit_card_caption(sender, group_id, message_id, caption, kb) -> bool` — Repaint a live card's caption + keyboard in ONE edit (a caption-only edit · `apps/doctor/features/board/card_ops.py:74`
`edit_card_keyboard(sender, group_id, message_id, kb) -> None` — Repaint a live card's keyboard only (topic-appeared / list toggle). Suppress · `apps/doctor/features/board/card_ops.py:58`

## ensure
`ensure_topic(case_id, operator_id) -> int` — Ensure the personal topic exists (create / rebuild) and return its id. · `apps/doctor/services/board_service.py:689`
`ensure_verdict_keyboard(case_id, rnd, committed, expanded) -> InlineKeyboardMarkup` — THE one topic-card keyboard derivation (G6) — the first anchor post AND · `apps/doctor/features/board/render.py:289`

## get
`get(case_id) -> DoctorCase | None` — The case row by id, or None. · `apps/doctor/repositories/case_repo.py:117`
`get_or_create(contact_id, doctor_id, group_db_id) -> DoctorCase` — Idempotent by the (contact_id, doctor_id) UNIQUE — one case per pair. · `apps/doctor/repositories/case_repo.py:92`

## is
`is_clinic_member(topic, telegram_id) -> bool` — True for a registry duty holder (incl. the chief) OR a nurse of this · `apps/doctor/services/dialog_service.py:140`
`is_nurse_of_group(group_db_id, telegram_id) -> bool` — True if `telegram_id` is an active nurse of a doctor serving this group. · `apps/doctor/repositories/registry_repo.py:99`

## latest
`latest_round(snap) -> CaseRound | None` — The most recently appended round, or None for a case with no rounds yet — · `apps/doctor/models/snapshot.py:167`
`latest_verdict_committed(case_id) -> CommittedVerdict | None` — The latest VERDICT_COMMITTED event — the rebuild's truth (ф5 §4.8). · `apps/doctor/repositories/case_repo.py:289`

## list
`list_hide() -> str` — The 📋 hide-checklist button label. · `apps/doctor/features/board/templates.py:49`
`list_show() -> str` — The 📋 show-checklist button label. · `apps/doctor/features/board/templates.py:44`

## no
`no_echo_pathology() -> str` — The tail of the clean-zones line. · `apps/doctor/features/board/templates.py:89`
`no_endometrium_warn() -> str` — Warning when the endometrium measurement is missing from the бланк. · `apps/doctor/features/board/templates.py:178`
`no_follicles_warn() -> str` — Warning when the follicles are missing from the pelvic бланк — the · `apps/doctor/features/board/templates.py:167`
`no_uzi_conclusion_warn() -> str` — Warning when a УЗИ video arrives without a sonographer's бланк. · `apps/doctor/features/board/templates.py:159`

## nurse
`nurse_id_of_group(group_db_id, telegram_id) -> int | None` — The `nurses.id` of an active nurse of this group, or None (ф5 rights: · `apps/doctor/repositories/registry_repo.py:91`
`nurse_name(group_db_id, telegram_id) -> str | None` — The active nurse's full name for speaker attribution (ф5 §4.18-A1); · `apps/doctor/repositories/registry_repo.py:85`

## open
`open_case_surface(case, cfg, cs, girl_name, manager, round_kind) -> CaseSurface` — Board card + eager personal topic + pinned passport card. Idempotent: · `apps/doctor/services/board_service.py:315`
`open_question_surface(case, cfg, program, girl_name, manager, passport_file_id) -> int` — f9 §4.3 scene 1: birth the girl's topic from a QUESTION, before any · `apps/doctor/services/board_service.py:475`

## overdue
`overdue(now) -> list[OverdueTopic]` — Map every idle case with a live topic to a deletable OverdueTopic. · `apps/doctor/services/topic_sweep_source.py:45`
`overdue_topics(cutoff) -> list[DoctorOverdueRow]` — Cases with a live topic, no pending question, idle since before cutoff. · `apps/doctor/repositories/case_repo.py:248`

## post
`post_card_photo(sender, group_id, thread_id, photo, caption, kb, reply_parameters) -> Message` — Post the passport photo as the doctor board/topic card (caption + kb). · `apps/doctor/features/board/card_ops.py:34`
`post_to_topic(cfg, case_id, thread_id, items, caption) -> list[PostedFile]` — THE post choke point (parent design §5.5: every delivery message goes · `apps/doctor/services/board_service.py:1326`

## question
`question_board_keyboard(case_id, jump_url) -> InlineKeyboardMarkup` — The pre-entry board card's keyboard: ONLY the 📂 jump button (f9 §4.3 · `apps/doctor/features/board/render.py:187`
`question_caption(program, girl_name, ask_date) -> str` — The question-stage caption `{emoji} {Фамилия И.О.} · {дата}` — · `apps/doctor/features/board/render.py:110`

## register
`register() -> None` — Register `record_response` on import (idempotent — the registry is global). · `apps/doctor/mcp_tools.py:516`
`register() -> None` — Register `record_decision` on import (idempotent — global registry). · `apps/doctor/mcp_tools_decision.py:380`
`register() -> None` — Register `record_donor_answer` on import (idempotent — registry global). · `apps/doctor/mcp_tools_donor.py:179`
`register() -> None` — Register both observer tools on import (idempotent — global registry). · `apps/doctor/mcp_tools_observer.py:628`

## resolve
`resolve_evidence_pairs(dialog, topic, facts_raw) -> list[FilePair]` — The confirm's `evidence_file_nos` → (file_id, kind) pairs (f8b §4.9, · `apps/doctor/features/dialog/runner.py:66`
`resolve_press_actor(registry, tg_group_id, telegram_id) -> DoctorActor | None` — WHO MAY PRESS the buttons of a decision proposal (f8a §4.1): the group's · `apps/doctor/services/decision_rights.py:45`
`resolve_speaker(registry, repo, checker, tg_group_id, group_db_id, telegram_id) -> Speaker | None` — Registry first (duty rows), then the nurses table, then an active manager · `apps/doctor/services/speakers.py:36`
`resolve_speaker_for(topic, telegram_id) -> Speaker | None` — The line's author as the brain reads it (name + role from the · `apps/doctor/services/dialog_service.py:161`
`resolve_verdict_actor(registry, repo, duty, tg_group_id, group_db_id, telegram_id) -> VerdictActor | None` — The actor behind a VERDICT in THIS group, or None when he has no right — · `apps/doctor/services/verdict_rights.py:58`
`resolve_voiced_actor(registry, repo, kind, duty, tg_group_id, group_db_id, telegram_id) -> VerdictActor | None` — The actor behind a decision of `kind` in THIS group, or None (no right). · `apps/doctor/services/decision_rights.py:60`

## set
`set_pending_question(case_id, value) -> None` — f9 §4.3 item 16: hold or release the sweep on an open doctor question. · `apps/doctor/repositories/case_repo.py:234`
`set_topic_thread(case_id, thread_id, created_by) -> None` — Bind the personal topic thread + append a TOPIC_CREATED event. · `apps/doctor/repositories/case_repo.py:193`

## status
`status_approved() -> str` — `approved` with no treatment prescribed. · `apps/doctor/features/board/templates.py:197`
`status_approved_treatment() -> str` — `approved` that carries a treatment plan. · `apps/doctor/features/board/templates.py:202`
`status_cure_first() -> str` — `cure_first` — treat her before the programme decision. · `apps/doctor/features/board/templates.py:210`
`status_preliminary() -> str` — `preliminary_approved` (F2-67) — fits, on an incomplete panel. · `apps/doctor/features/board/templates.py:215`
`status_rejected() -> str` — `rejected`. · `apps/doctor/features/board/templates.py:220`
`status_waiting() -> str` — No committed verdict yet — she is waiting on the doctor. · `apps/doctor/features/board/templates.py:192`

## tail
`tail_cure() -> str` — Caption tail of a `cure_first` verdict. · `apps/doctor/features/board/templates.py:237`
`tail_fits() -> str` — Caption tail of an `approved` verdict with no plan. · `apps/doctor/features/board/templates.py:227`
`tail_fits_plan() -> str` — Caption tail of an `approved` verdict that carries treatment. · `apps/doctor/features/board/templates.py:232`
`tail_preliminary() -> str` — Caption tail of a `preliminary_approved` verdict (fix-4 F2-67). · `apps/doctor/features/board/templates.py:242`
`tail_reject() -> str` — Caption tail of a `rejected` verdict. · `apps/doctor/features/board/templates.py:247`

## topic
`topic_btn() -> str` — The 📂 open-personal-topic button label. · `apps/doctor/features/board/templates.py:39`
`topic_title(passport_name, girl_name, manager, glyphs) -> str` — Personal-topic title `{glyphs} Фамилия И.О. (Manager)`, clamped to 128 · `apps/doctor/features/board/render.py:62`

## touch
`touch(case_id) -> None` — Keep the 12h idle sweep off a live interrogation. · `apps/doctor/services/dialog_service.py:331`
`touch_activity(case_id) -> None` — Bump last_activity_at (defers the idle sweep). · `apps/doctor/repositories/case_repo.py:227`

## verdict
`verdict_glyphs(kind, has_treatment, has_analyses) -> str` — The topic-title glyphs of a decided case (parent §4.6-3): `approved` wears · `apps/doctor/features/board/render.py:273`
`verdict_tail(kind, has_plan) -> str` — The caption tail a decided card wears (§4.8-4): `· 🟢 Подходит` · · `apps/doctor/features/board/render.py:244`

## other verbs
`analyses_header() -> str` — The one analyses summary's header word. · `apps/doctor/features/board/templates.py:108`
`analysis_category(category) -> str` — A summary heading, by `AnalysisCategory` VALUE (a plain str keeps · `apps/doctor/features/board/templates.py:139`
`anketa_header() -> str` — The анкета delivery-caption header. · `apps/doctor/features/board/templates.py:99`
`apply_to_snapshot(case_id, mutate) -> DoctorCaseSnapshot` — Atomic read-modify-write in ONE txn under the row's `FOR UPDATE` lock. · `apps/doctor/repositories/case_repo.py:165`
`ask_question(ask) -> int` — f9 §4.3: the manager's doctor-bound question about the girl. · `apps/doctor/adapters/doctor_link.py:259`
`blood_header() -> str` — The blood-analyses delivery-caption header. · `apps/doctor/features/board/templates.py:94`
`cancel_question(contact_id, reason_ru, sender_name, sender_id) -> None` — f9 §4.9: the manager withdrew an unanswered question. The reason · `apps/doctor/adapters/doctor_link.py:319`
`card_keyboard(case_id, place, jump_url, expanded) -> InlineKeyboardMarkup` — The doctor card keyboard. `place="topic"` omits the 📂 Топик button (the · `apps/doctor/features/board/render.py:170`
`category_of(slot_id) -> AnalysisCategory` — The heading a slot belongs under. An unknown id lands in OTHER and pages · `apps/doctor/services/analysis_categories.py:95`
`designated_presser_for(topic) -> DesignatedPresser | None` — The case DUTY doctor as the row-stamped designated presser (f8a) — · `apps/doctor/services/dialog_service.py:121`
`deviations_count(n) -> str` — «⚠️ 2 отклонения» — the deviating-summary verdict. · `apps/doctor/features/board/templates.py:126`
`dispatch_case(contact_id, program, send_id, girl_name, manager, duty, supplement, round_kind) -> DispatchResult` — Route + deliver one girl to her doctor. Raises DoctorNotConfiguredError · `apps/doctor/adapters/doctor_link.py:106`
`evidence_pairs(topic, file_nos) -> list[FilePair]` — Resolve decision-basis file NUMBERS to `(file_id, kind)` pairs from · `apps/doctor/services/dialog_service.py:306`
`execute(row, presser_id, topic) -> bool` — Deliver the relay; True = delivered (fate written), False = kept · `apps/doctor/services/relay_executor.py:130`
`expected_line_for(topic) -> str` — ф6 T14: the ОЖИДАЕТСЯ line for the capture context — same snapshot + · `apps/doctor/services/dialog_service.py:294`
`findings_count(n) -> str` — «⚠️ 2 с находками» — the with-findings ultrasound verdict. · `apps/doctor/features/board/templates.py:81`
`force_ru() -> None` — The doctor group surface renders in Russian for everyone (D4). · `apps/doctor/features/board/render.py:52`
`group_ids() -> frozenset[int]` — Every configured doctor Telegram group id. · `apps/doctor/config.py:57`
`handle_media(msg, state, seam) -> None` — Dispatch an inbound non-text message (f7 §4.13 + f8b §4.9): voice → · `apps/doctor/features/dialog/media.py:228`
`has_verdict_committed(case_id, round_no) -> bool` — True once a VERDICT_COMMITTED event exists for this round (ф5 G6) — · `apps/doctor/repositories/case_repo.py:270`
`insert_event(case_id, event_type, payload, created_by) -> None` — Append one row to the case event log. · `apps/doctor/repositories/case_repo.py:325`
`load() -> DoctorRegistry` — Snapshot every active group + active-doctor duty into a DoctorRegistry. · `apps/doctor/repositories/registry_repo.py:24`
`mark_topic_swept(case_id) -> None` — NULL the thread + append TOPIC_SWEPT (the sweep write-port target). · `apps/doctor/repositories/case_repo.py:212`
`next_file_no(snap) -> int` — The next append-only file ordinal: max(existing) + 1, or 1 when empty. · `apps/doctor/models/snapshot.py:173`
`norm_prefix() -> str` — The «— норма 3.9–5.6» reference prefix on a deviation line. · `apps/doctor/features/board/templates.py:134`
`observer_surface(topic) -> str` — The fate-table surface tag of this topic's case (f7 §4.8). · `apps/doctor/services/dialog_service.py:156`
`panel_filename(label_ru, kind, index, paged) -> str` — The name a delivered file wears in the doctor's topic (F2-55-доп-2). · `apps/doctor/services/delivery.py:80`
`positions_count(n) -> str` — «28 позиций» — how many panel positions the summary covers. · `apps/doctor/features/board/templates.py:113`
`press_actor_for(topic, telegram_id) -> DoctorActor | None` — WHO MAY PRESS this topic's decision buttons (f8a §4.1): the group's · `apps/doctor/services/dialog_service.py:110`
`primary_for(duty) -> DutyRow | None` — The single active primary duty holder, or None (registry mis-seed). · `apps/doctor/config.py:50`
`program_emoji(program) -> str` — 🤰 surrogate · 👑 surrogate+donor · 👶 donor (unknown → 🩺). · `apps/doctor/features/board/render.py:57`
`read_snapshot(case_id) -> DoctorCaseSnapshot` — Validate the typed snapshot off the jsonb column (DB = source of truth). · `apps/doctor/repositories/case_repo.py:155`
`recommended_prefix() -> str` — The «Рекомендовано:» finding-recommendation prefix. · `apps/doctor/features/board/templates.py:154`
`record_round(case_id, send_id, round_no, board_mid, topic_mid, posted, kind, dispatch_date) -> None` — The ONE file_no assignment site (per-case append-only ordinals frozen · `apps/doctor/services/board_service.py:1508`
`refresh_board_keyboard(case_id, force_no_topic) -> None` — Repaint the board card keyboard — the 📂 button flips 🟢↔🔵 as the topic · `apps/doctor/services/board_service.py:1591`
`repaint_question_stage(case_id, glyph) -> None` — Flip the question-stage glyph on both cards and the topic title · `apps/doctor/services/board_service.py:1115`
`round_for_send(snap, send_id) -> CaseRound | None` — The round already recorded for `send_id`, or None (idempotent re-entry). · `apps/doctor/models/snapshot.py:159`
`routing_duty_for_doctor(doctor_id) -> DoctorDutyKind | None` — The case's routing duty = the doctor's VERDICT duty (ф5 fold · `apps/doctor/config.py:125`
`sheets_count(n) -> str` — «3 листа» — the questionnaire album's page count. · `apps/doctor/features/board/templates.py:146`
`speaker_prefix(speaker, text, message_id, stamp) -> str` — `[HH:MM #id] Name (role): text` when `message_id` is given (the batched · `apps/doctor/services/speakers.py:73`
`toggle_list(case_id, show, cs, thread_id) -> tuple[str, InlineKeyboardMarkup]` — Recompute the card caption + keyboard with the checklist toggled. · `apps/doctor/services/board_service.py:1621`
`uzi_header() -> str` — The УЗИ summary's header word (bold applied by the composer). Lost · `apps/doctor/features/board/templates.py:59`
`verdicts_committed(case_id) -> list[CommittedVerdict]` — Every round's latest committed verdict, ordered by round (ф6 T10 · `apps/doctor/repositories/case_repo.py:305`
`video_plus_conclusions(n) -> str` — «видео + 5 заключений» — what the one ultrasound album contains. · `apps/doctor/features/board/templates.py:65`

## types
`AnalysisCategory` — A summary heading. English values (the house enum doctrine); the RU/UZ · `apps/doctor/services/analysis_categories.py:23`
`CaseHeader` — The case-surface constants a topic rebuild needs (photo, title, icon). · `apps/doctor/models/snapshot.py:76`
`CaseRound` — One delivery round posted for a `send_id` — its cards + file ordinals. · `apps/doctor/models/snapshot.py:34`
`CaseSurface` — The three ids `open_case_surface` opened. A frozen dataclass, NOT a · `apps/doctor/services/board_service.py:149`
`ChecklistEntry` — One collected slot as the card's checklist remembers it (fix-4 F2-60). · `apps/doctor/models/snapshot.py:61`
`ChiefDoctorActor` — The главврач (`verdict_override` duty) — `clinician_id` is a · `apps/doctor/services/verdict_rights.py:38`
`ChosenKind` — The 4 topic-card buttons; the event merges the first two into approved. · `apps/doctor/models/enums.py:46`
`CommittedVerdict` — The doctor-side mirror of a recorded verdict (ф5) — what a rebuilt topic · `apps/doctor/repositories/case_repo.py:33`
`DecisionKind` — The decision kinds the matrix gates (f7 §4.5, f9 §4.5). · `apps/doctor/services/decision_rights.py:31`
`DeliveryItem` — One file to deliver into the doctor topic, resolved to kind + storage. · `apps/doctor/services/delivery.py:42`
`DeliveryMessage` — One outbound message: its files, its HTML caption, video-carry flag. · `apps/doctor/services/delivery.py:63`
`DoctorActor` — The group's duty doctor — `clinician_id` is a `doctor_partners.id` row. · `apps/doctor/services/verdict_rights.py:30`
`DoctorBoardTemplates` — Bilingual strings for the doctor board card + delivery captions. · `apps/doctor/features/board/templates.py:30`
`DoctorCardAction` — Doctor board-card button actions. · `apps/doctor/features/board/callbacks.py:9`
`DoctorCase` — A `doctor_cases` row: one girl's case with one doctor. · `apps/doctor/models/case.py:9`
`DoctorCaseEventType` — Append-only event kinds written to `doctor_case_events`. · `apps/doctor/models/enums.py:33`
`DoctorCaseSnapshot` — The full delivery history of one case — the topic-rebuild source. · `apps/doctor/models/snapshot.py:114`
`DoctorDutyKind` — The verdict duty a doctor holds — routes a girl to the right group. · `apps/doctor/models/enums.py:18`
`DoctorGroupConfig` — One doctor Telegram group as the registry sees it. · `apps/doctor/config.py:20`
`DoctorGroupLabel` — Which doctor group a Telegram chat is (doctor 1 vs doctor 2). · `apps/doctor/models/enums.py:11`
`DoctorMediaSeam` — The media handler's deps, bundled so the seam functions stay below the · `apps/doctor/features/dialog/media.py:56`
`DoctorOverdueRow` — A case with a live topic idle past the cutoff — a sweep candidate. · `apps/doctor/repositories/case_repo.py:24`
`DoctorRegistry` — The boot snapshot of who receives which duty in which group. · `apps/doctor/config.py:43`
`DutyRow` — A doctor's verdict duty plus the group it is served in. · `apps/doctor/config.py:29`
`FileRefEntry` — One posted file with its frozen append-only ordinal, for topic rebuild. · `apps/doctor/models/snapshot.py:23`
`NurseActor` — A nurse (repeat-girl right only) — `clinician_id` is a `nurses.id` row. · `apps/doctor/services/verdict_rights.py:47`
`PendingSurface` — fix-1 F2-27: surface steps already POSTED for a send whose round is · `apps/doctor/models/snapshot.py:102`
`PostedFile` — One file actually posted into the topic — the record_round input. · `apps/doctor/services/board_service.py:139`
`RecordedVerdict` — What `record_response` just committed — the surface paints from THIS, never · `apps/doctor/services/board_service.py:127`
`RoundKind` — A delivery round is the first (primary) or a later (secondary) pass. · `apps/doctor/models/enums.py:26`
`Speaker` — Who wrote a line, as the brain will read it. · `apps/doctor/services/speakers.py:28`
`TopicCase` — The girl behind a topic, plus the group she is being decided in. · `apps/doctor/services/dialog_service.py:53`

## errors

## services
`BoardDoctorDispatcher` — Delivers a collected girl into her doctor's group (the DoctorDispatcher). · `apps/doctor/adapters/doctor_link.py:74`
`DoctorBoardService` — Posts + repaints the doctor board card and the girl's personal topic. · `apps/doctor/services/board_service.py:295`
`DoctorCaseRepository` — Pool-only access to one girl's case with one doctor + its event log. · `apps/doctor/repositories/case_repo.py:84`
`DoctorDeliveryService` — Posts the composed messages, resolving the D6 video decision per message. · `apps/doctor/services/delivery.py:329`
`DoctorDialogService` — Compose a doctor's topic turn for the brain. · `apps/doctor/services/dialog_service.py:61`
`DoctorGroupFilter` — True only for updates from a configured doctor group. · `apps/doctor/features/board/filters.py:13`
`DoctorOverdueTopicSource` — Yields the doctor personal topics idle past the 12 h TTL. · `apps/doctor/services/topic_sweep_source.py:34`
`DoctorRegistryRepository` — Pool-only reader for the doctor registry tables. · `apps/doctor/repositories/registry_repo.py:16`
`RelayExecutor` — One press = one deterministic delivery from the proposal row. · `apps/doctor/services/relay_executor.py:55`

## constants
`CATEGORY_BY_SLOT = {'cbc_esr': AnalysisCategory.BLOOD_URINE, 'cbc': AnalysisCat…` · `apps/doctor/services/analysis_categories.py:44`
`CATEGORY_ORDER = (AnalysisCategory.BLOOD_URINE, AnalysisCategory.SMEARS, Anal…` · `apps/doctor/services/analysis_categories.py:80`
`VERDICT_REASON_CODES = frozenset({'infection', 'thyroid', 'hemoglobin', 'uterus_sca…` · `apps/doctor/models/enums.py:57`
