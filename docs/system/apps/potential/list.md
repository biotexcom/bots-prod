# System — potential candidate list

Technical twin of the `potential-list`, `potential-list-sorting`, and
`potential-list-filters-search` skills. Source of truth: `potential/` code.
Cross-links: `system/main-card.md` (what a row opens), `system/card-modes.md`
(`compute_card_mode`), `system/events-catalog.md` (the event fold that builds a
row), `system/redis-keys.md` (the persisted UI state).

## Screens ↔ files

| Surface | File · symbol |
|---|---|
| List message text | `render/list_view.py::build_list_text` |
| List keyboard | `render/list_view.py::build_list_keyboard` |
| Render + fire-and-forget | `render/list_view.py::render_list` / `fire_and_forget_list_render` / `drain_pending_list_renders` |
| Header date phrase | `render/weekday.py::header_date_phrase` (+ `weekday_short`, `format_day_month_short`, `_MONTH_SHORT_RU/UZ`) |
| Name (full, no abbreviation) | `render/name_format.py::format_list_name` |
| Active-row line + treatment-yield render | `render/formatting.py::format_candidate_view` (track-B line = per-stage winner via `render/track_b_stage_view.py::build_b_winner_line`) |
| Idle (💤) line | `render/idle_line.py::build_idle_line` |
| Per-track active list lines | `render/track_a_list_line.py`, `track_c_list_line.py`, `track_d_list_line.py`; **track B** = per-stage winner via `render/track_b_stage_view.py` |
| Action-icon registry | `render/action_icon.py::ActionIcon` — single source of all 9 domain action icons |
| Track-B active stage → icon+date view | `render/track_b_stage_view.py::build_b_winner_line` — a SELECTOR only: it delegates to the CARD builders (fix-5 T9; the per-stage `build_*_active_line` twins are deleted) |
| Relative-date phrase | `render/relative_date.py::relative_date_phrase` |
| Card-selection + pagination rows | `render/keyboard_parts.py::build_card_selection_row` / `build_pagination_row` / `DEAD_END_POPUP` |
| Filter overlay keyboard | `render/filter_view.py` (`fire_and_forget_filter_keyboard` / `fire_and_forget_filter_with_list`) |
| Search overlay keyboard | `render/search_view.py` (`fire_and_forget_search_keyboard` / `fire_and_forget_search_with_list`) |
| Page / refresh / open handlers | `handlers/list.py` (`handle_pot_list_page`, `handle_pot_refresh`, `handle_pot_list_open`; `create_list_router`) |
| Filter handlers | `handlers/filter_menu.py` (open / pick / reset / back / back-from-sub / sub-pick / paginate) |
| Search handlers | `handlers/search.py` (open / text / reset / back / paginate). **B9:** `handle_search_reset` with a query → `state.set_state(None)` + `fire_and_forget_list_render(filter_=None, page=1)` (exits the overlay to the plain list, like the filter reset); no query → "nothing to reset" popup, no render, no state change. |
| List/tab-return helper | `handlers/navigate_to_list.py::fetch_list_preserving_ui` |
| Page assembly + paginate | `services/list_service.py::ListPageService.fetch_page` |
| Per-category counts | `services/filter_counts_service.py` (+ `ListPageService._compute_counts`, identical numbers) |
| Folded-row cache | `services/list_cache.py::ListRowCache` |
| Models | `models/list_page.py` (`ContactRow`, `CandidateRow` — carries the 4 per-stage track-B boxes `analyses`/`doctor_1st`/`doctor_2nd`/`treatment` + `effective_program` for the B8 icon, `ListPageData`), `models/enums.py` |

## Callbacks (registered)

`PotListPage`, `PotRefresh`, `PotListOpen` (list router); `PotFilterMeta`
(`OPEN`/`RESET`/`BACK_TO_LIST`/`BACK_FROM_SUB`), `PotFilterPick`,
`PotSubFilterPick`, `PotFilterPage` (filter router); `PotSearchMeta`
(`OPEN`/`RESET`/`BACK`), `PotSearchPage` + a `SearchSG.waiting_query` message
handler (search router). FSM: `CardSG.viewing` set on open; `SearchSG.waiting_query`
during search input.

## Row build pipeline (`ListPageService`)

`fetch_page` (post-fold filtering — predicates are event-derived, not SQL-comparable):
1. `_load_folded_rows(telegram_id)` — cache hit → return; miss → `reader.get_page(filter_=None, offset=0, limit=_UNFILTERED_LIMIT=10_000)` → `events.get_batch_for_contacts([ids])` (one bulk fetch, no N+1) → per row `_safe_build_candidate_row` (see corrupt-contact guard below).

**Corrupt-contact fold guard (5-bugfixes Bug 4)** — `_safe_build_candidate_row` wraps `_build_candidate_row` in a NARROW `except (ValueError, KeyError)`: a single contact whose stored stage-date payload is malformed (`parse_iso_date` → `ValueError`) or missing a required key (`KeyError`) is SKIPPED (row dropped) instead of escaping the comprehension and blanking the whole page. The skip logs `logger.exception("candidate_fold_failed", contact_id=…)` at ERROR → `TelegramErrorHandler` forwards it (dedup-suppressed) to the error topic so the owner repairs the data by hand; the contact reappears once fixed. The except is narrow — genuine bugs (`TypeError`, …) still propagate to the middleware. `FilterCountsService.compute_counts` carries the SAME per-contact guard (its `matches_filter` counting loop stays OUTSIDE the try) so list ↔ counts stay consistent. Both prod and dev are currently clean (0 malformed / 0 missing-key date payloads, verified 2026-06-05) — defensive guard.
2. `_build_candidate_row` order is load-bearing (PM-S11-24): `fold_card_states(events, now)` → `compute_is_fresh_cycle(events)` → build `CandidateRow` (its `effective_program` = `compute_effective_program(contact.program_type, events)`, B8) → `compute_priority_group(row)` → `copy.replace(priority_group=…)` → `compute_sort_key(row, now)` → `copy.replace(sort_key=…)`. (`fold_card_states` lost its dead `program_type` param in smart-normalizer P4.)
3. `counts = _compute_counts(all_rows)` unless caller preloads (filter overlay preloads via `FilterCountsService`).
4. base sort `all_rows.sort(key=r.sort_key)`.
5. filter: `[r for r in all_rows if matches_filter(filter_, r)]`, then re-sort `compute_filtered_sort_key(r, filter_, now)`.
6. sub-filter counts (`compute_sub_counts`) when `filter_ in CATEGORY_SUBS`; sub-filter narrowing `matches_sub_filter`.
7. search narrowing: `q in (r.name or "").lower()` (substring, case-insensitive). `sub_filter` and `search_query` are mutually exclusive (`ValueError` if both passed).
8. paginate `PAGE_SIZE` (= `potential/common/constants.py::PAGE_SIZE`, 5). Page clamp to `[1, total_pages]`, log `list_page_clamped` on change. `prev_neighbour_row` / `next_neighbour_row` = the rows straddling the page boundary (icon hint on ◀/▶).

`ListPageData.total_unfiltered` is set only when a filter or search is active (drives the `shown/total` header split).

## Track-B state — unified per-stage model

Track-B state is ONE model: four per-stage states `AnalysesState`, `Doctor1stState`,
`Doctor2ndState`, `TreatmentState` (folded by `compute_analyses` / `compute_doctor_1st` /
`compute_doctor_2nd` / `compute_treatment`). `fold_card_states` builds them once and hands the
same four boxes to the card, the list, and the counts — one assembly site, no divergence.

`compute_priority_group` selects the active stage (doctor_2nd > doctor_1st > treatment >
analyses; treatment yields), and the `↳` line is drawn from THAT SAME stage via `build_b_winner_line`,
which hands it to the CARD builder for that stage (fix-5 T9). Active-stage date map (do not swap
donor fields): analyses→`appointment_date`, doctor_1st→`scheduled_date`,
treatment→`treatment_end_date`, **doctor_2nd→`scheduled_date`** (NOT `donor_verdict_at`, which is
`None` until the stage closes — reading it reproduced the old empty-row bug). Invariant, enforced by
`test_list_line_matches_priority_group`: the `↳` icon == the `priority_group` icon, and an active
row is never empty.

Action icons are a single registry `render/action_icon.py::ActionIcon` (all 9 domain actions; the
dialing flow `call_bot` is a separate domain with its own icons). The stage-line selector lives in
`render/track_b_stage_view.py`, called by the card, the list, idle, and the tests; the
only card↔list difference is the leading status circle (added by the card only). No render module
holds a hardcoded action-icon glyph — enforced by `test_no_hardcoded_action_icons`. That guard
greps the file's TEXT and cannot tell a comment from code, so a comment naming an icon by symbol
reds it: name icons as `ActionIcon.<MEMBER>` in prose.

## Sort & priority

**Priority groups** — `models/enums.py::PriorityGroup` (IntEnum, value = list position):
`NEW=0, FINAL=1, DIF=2, DOCTOR_2ND=3, DOCTOR_1ST=4, TREATMENT=5, ANALYSES=6, COKE=7, WAITING_PERIOD=8, OTHER=9, IDLE=10`.

`compute_priority_group(row)` (`services/track_state/priority.py`):
- `list_visible_tracks(row)` → letters from {A,B,C,D} that are active (`is_a_active`, `TrackBStageKind.ACTIVE` in any B stage, `track_c.kind == OTHER_ACTIVE`, `is_d_active`).
- `group_for_track` maps each visible letter to a `PriorityGroup` (D→FINAL if `is_d_flight` else DIF; A→COKE if coke ACTIVE else WAITING_PERIOD; B→reads the 4 per-stage boxes' `.kind` in fixed if-order doctor_1st→doctor_2nd→analyses→treatment, returns the first ACTIVE; C→OTHER).
- **Treatment yielding**: `non_treatment = [g for g in groups if g != TREATMENT]`; return `min(non_treatment)` if any, else `min(groups)`. So treatment determines the group only when it is the *only* active group (🔖 OTHER is a separate group, not "treatment", so treatment+other → treatment stays — matches the manager rule).
- no visible tracks → `NEW` if `is_fresh_cycle` else `IDLE`.

**Within-group sort** — `compute_sort_key(row, today)` → `(int(group), within, -pipeline_ts, -id)`. NEW/IDLE use `within=0` (so they order by `pipeline_added_at` desc, newest first). Active groups: `within = _determining_track_date` = days-to-event of the determining track, where treatment is pushed to `999` when >1 track is visible (mirrors the yield). Overdue = negative days sort first.

**Filtered sort** — `compute_filtered_sort_key(row, filter_, today)` → `(sub_group, days_to_event, -pipeline_ts, -id)`. Sub-group order matches the button icon order L→R: TRACK_A coke(0)<period(1); TRACK_B treatment(0)<doctor(1)<donor(2)<analyses(3) per `_track_b_sub_group` (derived from the priority winner); TRACK_D flight(0)<dif(1); TRACK_C single group.

## Filter predicates (`services/track_state/filter_predicates.py`)

`matches_filter(category, row)`: `IN_PROGRAM` card mode → never matches (enrolled women never appear). `NEW`/`IDLE` match the priority group directly; the four track categories match via `_GROUP_TO_CATEGORY` (FINAL+DIF→TRACK_D, TREATMENT+DOCTOR_1ST+DOCTOR_2ND+ANALYSES→TRACK_B, COKE+WAITING_PERIOD→TRACK_A, OTHER→TRACK_C). Because a row has exactly one `priority_group`, it matches exactly one category — the "one contact = one filter" invariant.

`CATEGORY_SUBS`: TRACK_A→(COKE,PERIOD); TRACK_B→(DONOR,DOCTOR,TREATMENT,ANALYSES); TRACK_D→(FLIGHT,DIF). `matches_sub_filter` encodes the exclusions: PERIOD excludes rows where coke is ACTIVE (coke outranks); the four B sub-filters are winner-based (`_B_GROUP_TO_SUB[row.priority_group]`), so each row matches EXACTLY one B sub — a treatment-active row that also has an active doctor stage counts as DOCTOR, not TREATMENT (treatment yields). The priority winner is the single source (one B stage per row).

**Filter migration** — `filter_migration.py::parse_filter_or_default`: current values pass through; legacy values (`period`/`analyses`/`coke`/`new`/`other`/… from the S11 and pre-S11 eras) map via `_LEGACY_TO_NEW` (logs `filter_legacy_value_migrated`); anything unknown → `None` + `filter_legacy_value_normalised` WARN (next `save_ui_state` overwrites the stale string, so the WARN does not repeat). `parse_sub_filter_or_default` parses `SubFilterKind` or WARN→None.

## List cache (`services/list_cache.py`)

`ListRowCache` = per-trainee `TTLCache(maxsize=2000, ttl=15s)` of the UNFILTERED folded `list[CandidateRow]`. Allowed in memory by the project rule (TTLCache with acceptable post-restart miss); single-process/worker + `events_isolation` ⇒ no cross-process/same-tid race. `get` returns the list **by reference** — `fetch_page` copies (`list(...)`) before its in-place sort so the cached order is never corrupted. Busted by: `invalidate(tid)` on every list-/tab-return (`fetch_list_preserving_ui`) and on 🔄 refresh (`handle_pot_refresh`), on reassignment (see `system/transfer.md`), and by the 15s TTL. A hit therefore only ever serves rapid in-list navigation (pagination/filter/search). Cross-link `system/redis-keys.md`.

## Return-to-list state

`handlers/navigate_to_list.py::fetch_list_preserving_ui` is the shared list/tab-return path: `invalidate` → read `PotentialUIState` (page/filter/search/sub_filter) → `fetch_page` preserving them (search nulled when a filter is active) → **empty-filter fallback**: if a filter/search yields zero rows it logs `list_filter_fallback_empty_results`, clears filter+search+sub_filter, and refetches page 1 of the full list → `save_ui_state` with `opened_contact_id=None`. `handle_pot_refresh` and `/start` reset to page 1 / no filter / no search directly. UI-state field semantics + TTL: `system/redis-keys.md`.

## Header / formatting facts

- Header: `ListTemplates.header_today` / `header_with_filter` + `weekday.header_date_phrase`. Weekday maps `_DOW_RU`/`_DOW_UZ`; month short maps `_MONTH_SHORT_RU`/`_MONTH_SHORT_UZ` (manager `list.md` §1.4 table matches these exactly). Avoids `locale.setlocale`.
- Row dispatch in `build_list_text`: `PriorityGroup.NEW` → `ListTemplates.row(is_new=True)`; `IDLE` → `build_idle_line`; else `format_candidate_view(row, today, filter_)`. **B8 program icon:** `_PROGRAM_ICONS = {surrogate:🤰, surrogate_donor:🤰🥚, donor:🥚}`; `icon = _PROGRAM_ICONS.get(row.effective_program or "", "")` is passed as `program_icon=` to every `ListTemplates.row(...)` call (the `is_new=True` branch ignores it by construction). `ListTemplates.row` glues the badge `{⚠️}{program_icon}` (warn only on the active-view overdue branch; idle/state-line branches pass `warn=""`), then ONE space before the name.
- **Active-stage expandable converter.** `ListTemplates.row`'s active-view `<blockquote expandable>` body runs through `libs.telegram.markdown_html.md_to_telegram_html(raw)` (escapes HTML first, then converts the `**bold**`/`*italic*`/`` `code` `` subset) — parity with the card/idle accordion. The candidate NAME at line ~122 stays on `html.escape` (no Markdown in names). Drift guard: `test_list_row_s47.py::test_expandable_renders_markdown_bold` + `test_expandable_html_escapes_user_text`.
- `relative_date_phrase`: `0→сегодня/bugun`, `1→завтра/ertaga`, `-1→1 день назад/1 kun oldin`, `>1→через N …`, `<-1→N … назад`. Bilingual via `_lang_var` + `_plural_ru`/`_plural_uz`.
- Idle winner pick (`build_idle_line`): collect closed candidates across coke/period/track_b/track_c/track_d, `sort((close_date, event_id), reverse=True)`, take first. Status icon: `CLOSED_SUCCESS→✅`, doctor icons (🥼/🥼🥼)→🔴, else ❌. Coke idle appends `coke_total_days/(COKE_COURSE_DAYS × (1+extension_count))`. **A STOPPED coke with `closed_auto_trigger == "dif_injected"` is fed as `CLOSED_SUCCESS` (→ `✅`) with the synthesized `CokeStopTemplates.auto_stop_reason` as its full text; any other STOPPED coke stays `CLOSED_NEGATIVE` (→ `❌`) with the trainee's reason.**
- **Uniform `event_id` tie-break (5-bugfixes Bug 5)** — every candidate feeds its CLOSING event id into the `(close_date, event_id)` sort, so a same-day double-close honestly resolves to "last actually-closed wins". coke/period/track_c/track_d already carry a close-time id; the 4 Track-B states now also carry `closed_event_id: int = 0`, set at each close transition in `compute_analyses`/`compute_treatment`/`compute_doctor_1st`/`compute_doctor_2nd` (doctor_2nd uses the DONOR-VERDICT event id, NOT the schedule id). `build_idle_line` feeds `<stage>.closed_event_id` for all four (the previous `appointment_event_id`/`scheduled_event_id` OPENING ids made the tie-break apples-to-oranges and could pick the wrong stage icon on a same-day tie).

## Notes / dead code

- **Name is shown in FULL.** `format_list_name` returns `raw.strip()` (or `без имени`/`ismsiz` when empty) — there is **no** abbreviation.
- `ListPageService._compute_counts` deliberately duplicates `FilterCountsService.compute_counts` so the service can fold events once; both run `matches_filter` over the full set and must stay in sync.


## The open-question row line + the idle winner

**One action line per row (fix-5 T11, owner 2026-07-26 «всегда без исключений одно
действие в списке»).** An open question is a REGULAR ladder competitor, not a
second line beside the winner: it ranks at the ASKED performer's rung
(`services/track_state/priority.py::_group_for_track_b` — DOCTOR_2ND for a
donor-family ask, ANALYSES for a lab ask, DOCTOR_1ST otherwise), and whichever
of the two loses the ladder lives on the CARD only. `list_visible_tracks` counts
track B when a question owns a line, so a girl whose ONLY live thing is a
question no longer falls to 💤.

A question OWNS a line only when it is not riding its host's accordion
(`_question_owns_a_line`): while the performer's action is still open the
question rides that line's expandable instead (История А — see
`system/apps/doctor/questions.md`). The revoked f9 clarify 11 («the open
question is always visible beside the winner») and its `_append_question_line`
appender are DELETED.

A CLOSED ruling no longer joins the 💤 idle candidates (fix-2 ledger 11): the
idle line competes among real ACTIONS only. The ruling stays visible on the
performer's own line (change 16, 🟢/🔴 + the bold label) — detail:
`system/apps/doctor/questions.md`.

## The list line IS the card line (fix-5 T9)

There is no longer a second, simpler set of list-only builders. The four
`build_*_active_line` functions are DELETED; `render/track_b_stage_view.py::build_b_winner_line`
is a SELECTOR that delegates to the CARD builders (`build_analyses_lines`,
`build_doctor_1st_lines`, `build_doctor_2nd_lines`, `build_treatment_lines`).
When a question wins the rung it falls through to the PERFORMER's own stage
line (fix-2 ledger 11 — the dedicated question line is deleted; change 16's
admission question renders inside the doctor builders via
`build_admission_question_line`). Card and list
therefore cannot drift: they render the same text from the same code, and the
only remaining difference is the leading status circle the card adds.
