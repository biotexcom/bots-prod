# dry symbols — doctor — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 4511ee5f · symbols 78 · documented 76 · undocumented 2 -->

## board
`board_caption(program, girl_name, dispatch_date) -> str` — Board-card caption `{emoji} {girl} · {дата}` — the free field HTML-escaped · `apps/doctor/features/board/render.py:82`
`board_header() -> str` — The one-line pinned board header. · `apps/doctor/features/board/templates.py:37`
`board_topic_title() -> str` — The renamed General-topic title for the doctor board. · `apps/doctor/features/board/templates.py:17`

## edit
`edit_card_caption(sender, group_id, message_id, caption, kb) -> None` — Repaint a live card's caption + keyboard in ONE edit (a caption-only edit · `apps/doctor/features/board/card_ops.py:70`
`edit_card_keyboard(sender, group_id, message_id, kb) -> None` — Repaint a live card's keyboard only (topic-appeared / list toggle). Suppress · `apps/doctor/features/board/card_ops.py:54`

## get
`get(case_id) -> DoctorCase | None` — The case row by id, or None. · `apps/doctor/repositories/case_repo.py:69`
`get_or_create(contact_id, doctor_id) -> DoctorCase` — Idempotent by the (contact_id, doctor_id) UNIQUE — one case per pair. · `apps/doctor/repositories/case_repo.py:52`

## list
`list_hide() -> str` — The 📋 hide-checklist button label. · `apps/doctor/features/board/templates.py:32`
`list_show() -> str` — The 📋 show-checklist button label. · `apps/doctor/features/board/templates.py:27`

## no
`no_endometrium_warn() -> str` — Warning when the endometrium measurement is missing from the бланк. · `apps/doctor/features/board/templates.py:70`
`no_uzi_conclusion_warn() -> str` — Warning when a УЗИ video arrives without a sonographer's бланк. · `apps/doctor/features/board/templates.py:62`

## overdue
`overdue(now) -> list[OverdueTopic]` — Map every idle case with a live topic to a deletable OverdueTopic. · `apps/doctor/services/topic_sweep_source.py:39`
`overdue_topics(cutoff) -> list[DoctorOverdueRow]` — Cases with a live topic, no pending question, idle since before cutoff. · `apps/doctor/repositories/case_repo.py:155`

## post
`post_card_photo(sender, group_id, thread_id, photo, caption, kb) -> Message` — Post the passport photo as the doctor board/topic card (caption + kb). · `apps/doctor/features/board/card_ops.py:34`
`post_to_topic(cfg, case_id, thread_id, items, caption) -> list[PostedFile]` — THE post choke point (Grill-5). Transport by shape; F-Z4a self-heal on · `apps/doctor/services/board_service.py:243`

## topic
`topic_btn() -> str` — The 📂 open-personal-topic button label. · `apps/doctor/features/board/templates.py:22`
`topic_title(passport_name, girl_name, manager) -> str` — Personal-topic title `🔵 Фамилия И.О. (Manager)`, clamped to 128 chars. · `apps/doctor/features/board/render.py:69`

## other verbs
`anketa_header() -> str` — The анкета delivery-caption header. · `apps/doctor/features/board/templates.py:52`
`apply_to_snapshot(case_id, mutate) -> DoctorCaseSnapshot` — Atomic read-modify-write in ONE txn under the row's `FOR UPDATE` lock. · `apps/doctor/repositories/case_repo.py:86`
`blood_header() -> str` — The blood-analyses delivery-caption header. · `apps/doctor/features/board/templates.py:47`
`card_keyboard(case_id, place, jump_url, expanded) -> InlineKeyboardMarkup` — The doctor card keyboard. `place="topic"` omits the 📂 Топик button (the · `apps/doctor/features/board/render.py:120`
`case_id_from_key(key) -> int` — Inverse of the `case:{id}` topic key — used by the sweep writeback. · `apps/doctor/services/topic_sweep_source.py:23`
`checklist_block(cs) -> str` — The 📋 «loaded» checklist: one `✅ {label_ru}` line per slot with files. · `apps/doctor/features/board/render.py:138`
`compose_delivery(cs, supplement) -> tuple[DeliveryMessage, ...]` — Compose the ordered doctor delivery. Order: 1 main УЗИ pack → 2 finding · `apps/doctor/services/delivery.py:172`
`config_for(tg_group_id) -> DoctorGroupConfig | None` — The group config for a Telegram group id, or None if unknown. · `apps/doctor/config.py:56`
`create_board_router() -> Router` — Build the doctor board router (name='doctor_board'). · `apps/doctor/features/board/handlers.py:28`
`deliver(cfg, case_id, thread_id, messages) -> list[PostedFile]` — Post every message in order; return every PostedFile (record_round input). · `apps/doctor/services/delivery.py:223`
`dispatch_case(contact_id, program, send_id, girl_name, manager) -> DispatchResult` — Route + deliver one girl to her doctor. Raises DoctorNotConfiguredError · `apps/doctor/adapters/doctor_link.py:59`
`duty_holder_ids(tg_group_id) -> frozenset[int]` — Telegram ids of every duty holder posting into this group. · `apps/doctor/config.py:63`
`ensure_topic(case_id, operator_id) -> int` — Ensure the personal topic exists (create / rebuild) and return its id. · `apps/doctor/services/board_service.py:202`
`force_ru() -> None` — The doctor group surface renders in Russian for everyone (D4). · `apps/doctor/features/board/render.py:42`
`group_ids() -> frozenset[int]` — Every configured doctor Telegram group id. · `apps/doctor/config.py:52`
`insert_event(case_id, event_type, payload, created_by) -> None` — Append one row to the case event log. · `apps/doctor/repositories/case_repo.py:177`
`is_nurse_of_group(group_db_id, telegram_id) -> bool` — True if `telegram_id` is an active nurse of a doctor serving this group. · `apps/doctor/repositories/registry_repo.py:64`
`jump_link(group_id, thread_id) -> str` — Deep link into a private-supergroup topic (members only). · `apps/doctor/features/board/render.py:54`
`load() -> DoctorRegistry` — Snapshot every active group + active-doctor duty into a DoctorRegistry. · `apps/doctor/repositories/registry_repo.py:24`
`mark_topic_swept(case_id) -> None` — NULL the thread + append TOPIC_SWEPT (the sweep write-port target). · `apps/doctor/repositories/case_repo.py:133`
`next_file_no(snap) -> int` — The next append-only file ordinal: max(existing) + 1, or 1 when empty. · `apps/doctor/models/snapshot.py:81`
`open_case_surface(case, cfg, cs, girl_name, manager, round_no) -> tuple[int, int, int]` — Board card + eager personal topic + pinned passport card. · `apps/doctor/services/board_service.py:89`
`primary_for(duty) -> DutyRow | None` — The single active primary duty holder, or None (registry mis-seed). · `apps/doctor/config.py:45`
`program_emoji(program) -> str` — 🤰 surrogate · 👑 surrogate+donor · 👶 donor (unknown → 🩺). · `apps/doctor/features/board/render.py:47`
`read_snapshot(case_id) -> DoctorCaseSnapshot` — Validate the typed snapshot off the jsonb column (DB = source of truth). · `apps/doctor/repositories/case_repo.py:76`
`recommended_prefix() -> str` — The «Рекомендовано:» finding-recommendation prefix. · `apps/doctor/features/board/templates.py:57`
`record_round(case_id, send_id, round_no, board_mid, topic_mid, posted) -> None` — The ONE file_no assignment site (Grill-3): append the round with · `apps/doctor/services/board_service.py:398`
`refresh_board_keyboard(case_id, force_no_topic) -> None` — Repaint the board card keyboard — the 📂 button flips 🟢↔🔵 as the topic · `apps/doctor/services/board_service.py:448`
`round_for_send(snap, send_id) -> CaseRound | None` — The round already recorded for `send_id`, or None (idempotent re-entry). · `apps/doctor/models/snapshot.py:73`
`set_topic_thread(case_id, thread_id, created_by) -> None` — Bind the personal topic thread + append a TOPIC_CREATED event. · `apps/doctor/repositories/case_repo.py:114`
`short_name(full) -> str` — `Rahmonova Oygul Anvarovna` → `Rahmonova O.A.`; a single token is as-is. · `apps/doctor/features/board/render.py:60`
`toggle_list(case_id, show, cs) -> tuple[str, InlineKeyboardMarkup]` — Recompute the board card caption + keyboard with the checklist shown/hidden. · `apps/doctor/services/board_service.py:477`
`touch_activity(case_id) -> None` — Bump last_activity_at (defers the idle sweep). · `apps/doctor/repositories/case_repo.py:148`
`uzi_header() -> str` — The УЗИ delivery-caption header (bold applied by the composer). · `apps/doctor/features/board/templates.py:42`

## types
`CaseHeader` — The case-surface constants a topic rebuild needs (photo, title, icon). · `apps/doctor/models/snapshot.py:45`
`CaseRound` — One delivery round posted for a `send_id` — its cards + file ordinals. · `apps/doctor/models/snapshot.py:30`
`DeliveryItem` — One file to deliver into the doctor topic, resolved to kind + storage. · `apps/doctor/services/delivery.py:34`
`DeliveryMessage` — One outbound message: its files, its HTML caption, video-carry flag. · `apps/doctor/services/delivery.py:49`
`DoctorBoardTemplates` — Bilingual strings for the doctor board card + delivery captions. · `apps/doctor/features/board/templates.py:13`
`DoctorCardAction` — Doctor board-card button actions. · `apps/doctor/features/board/callbacks.py:9`
`DoctorCase` — A `doctor_cases` row: one girl's case with one doctor. · `apps/doctor/models/case.py:9`
`DoctorCaseEventType` — Append-only event kinds written to `doctor_case_events`. · `apps/doctor/models/enums.py:30`
`DoctorCaseSnapshot` — The full delivery history of one case — the topic-rebuild source. · `apps/doctor/models/snapshot.py:62`
`DoctorDutyKind` — The verdict duty a doctor holds — routes a girl to the right group. · `apps/doctor/models/enums.py:15`
`DoctorGroupConfig` — One doctor Telegram group as the registry sees it. · `apps/doctor/config.py:15`
`DoctorGroupLabel` — Which doctor group a Telegram chat is (doctor 1 vs doctor 2). · `apps/doctor/models/enums.py:8`
`DoctorOverdueRow` — A case with a live topic idle past the cutoff — a sweep candidate. · `apps/doctor/repositories/case_repo.py:24`
`DoctorRegistry` — The boot snapshot of who receives which duty in which group. · `apps/doctor/config.py:38`
`DutyRow` — A doctor's verdict duty plus the group it is served in. · `apps/doctor/config.py:24`
`FileRefEntry` — One posted file with its frozen append-only ordinal, for topic rebuild. · `apps/doctor/models/snapshot.py:19`
`PostedFile` — One file actually posted into the topic — the record_round input. · `apps/doctor/services/board_service.py:57`
`RoundKind` — A delivery round is the first (primary) or a later (secondary) pass. · `apps/doctor/models/enums.py:23`

## errors

## services
`BoardDoctorDispatcher` — Delivers a collected girl into her doctor's group (the DoctorDispatcher). · `apps/doctor/adapters/doctor_link.py:39`
`DoctorBoardService` — Posts + repaints the doctor board card and the girl's personal topic. · `apps/doctor/services/board_service.py:71`
`DoctorCaseRepository` — Pool-only access to one girl's case with one doctor + its event log. · `apps/doctor/repositories/case_repo.py:44`
`DoctorDeliveryService` — Posts the composed messages, resolving the D6 video decision per message. · `apps/doctor/services/delivery.py:208`
`DoctorGroupFilter` — True only for updates from a configured doctor group. · `apps/doctor/features/board/filters.py:13`
`DoctorOverdueTopicSource` — Yields the doctor personal topics idle past the 12 h TTL. · `apps/doctor/services/topic_sweep_source.py:28`
`DoctorRegistryRepository` — Pool-only reader for the doctor registry tables. · `apps/doctor/repositories/registry_repo.py:16`

## constants
`PROGRAM_TOPIC_ICON = {'surrogate': '5386609083400856174', 'surrogate_donor': '535…` · `apps/doctor/features/board/render.py:35`
`TITLE_MAX = 128` · `apps/doctor/features/board/render.py:31`
