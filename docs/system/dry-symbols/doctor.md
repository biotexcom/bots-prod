# dry symbols — doctor — GENERATED, do not edit
<!-- regenerate: uv run python -m tooling.dry.symbols.build_symbols -->
<!-- generated: 6074f781 · symbols 17 · documented 17 · undocumented 0 -->

## other verbs
`config_for(tg_group_id) -> DoctorGroupConfig | None` — The group config for a Telegram group id, or None if unknown. · `apps/doctor/config.py:56`
`duty_holder_ids(tg_group_id) -> frozenset[int]` — Telegram ids of every duty holder posting into this group. · `apps/doctor/config.py:63`
`group_ids() -> frozenset[int]` — Every configured doctor Telegram group id. · `apps/doctor/config.py:52`
`next_file_no(snap) -> int` — The next append-only file ordinal: max(existing) + 1, or 1 when empty. · `apps/doctor/models/snapshot.py:63`
`primary_for(duty) -> DutyRow | None` — The single active primary duty holder, or None (registry mis-seed). · `apps/doctor/config.py:45`
`round_for_send(snap, send_id) -> CaseRound | None` — The round already recorded for `send_id`, or None (idempotent re-entry). · `apps/doctor/models/snapshot.py:55`

## types
`CaseRound` — One delivery round posted for a `send_id` — its cards + file ordinals. · `apps/doctor/models/snapshot.py:30`
`DoctorCase` — A `doctor_cases` row: one girl's case with one doctor. · `apps/doctor/models/case.py:9`
`DoctorCaseEventType` — Append-only event kinds written to `doctor_case_events`. · `apps/doctor/models/enums.py:30`
`DoctorCaseSnapshot` — The full delivery history of one case — the topic-rebuild source. · `apps/doctor/models/snapshot.py:45`
`DoctorDutyKind` — The verdict duty a doctor holds — routes a girl to the right group. · `apps/doctor/models/enums.py:15`
`DoctorGroupConfig` — One doctor Telegram group as the registry sees it. · `apps/doctor/config.py:15`
`DoctorGroupLabel` — Which doctor group a Telegram chat is (doctor 1 vs doctor 2). · `apps/doctor/models/enums.py:8`
`DoctorRegistry` — The boot snapshot of who receives which duty in which group. · `apps/doctor/config.py:38`
`DutyRow` — A doctor's verdict duty plus the group it is served in. · `apps/doctor/config.py:24`
`FileRefEntry` — One posted file with its frozen append-only ordinal, for topic rebuild. · `apps/doctor/models/snapshot.py:19`
`RoundKind` — A delivery round is the first (primary) or a later (secondary) pass. · `apps/doctor/models/enums.py:23`

## errors

## services

## constants
