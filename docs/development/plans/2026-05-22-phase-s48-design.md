# Phase S48 — Filter updates for S47 compatibility

## Summary
Update filter system to match S47's new priority order and Track B split. S47 changes PriorityGroup (DOCTOR_1ST/DOCTOR_2ND split, new sort order 🤒→🥼→🥼🥼→🧪) and removes exclusivity from `list_visible_tracks`. S48 aligns filter UI and predicates with those changes.

## Fix 1 — Track B filter button icon order

### Problem
Current button label `🥼🤒🧪` reflects old priority (doctor → treatment → analyses). S47 reorders to 🤒→🥼→🥼🥼→🧪. Button label must match.

### Changes

#### 1.1 Button label
`potential/features/potential_pipeline/templates/filter_menu.py:24`

BEFORE:
```python
FilterCategory.TRACK_B: "🥼🤒🧪",
```

AFTER:
```python
FilterCategory.TRACK_B: "🤒🥼🧪",
```

#### 1.2 Sub-filter button order
`potential/services/track_state/filter_predicates.py:115-120`

BEFORE:
```python
FilterCategory.TRACK_B: (
    SubFilterKind.DOCTOR,
    SubFilterKind.TREATMENT,
    SubFilterKind.ANALYSES,
    SubFilterKind.DONOR,
),
```

AFTER:
```python
FilterCategory.TRACK_B: (
    SubFilterKind.TREATMENT,
    SubFilterKind.DOCTOR,
    SubFilterKind.ANALYSES,
    SubFilterKind.DONOR,
),
```

Render iterates `for sub_kind in subs:` (`filter_view.py:89`) — tuple order = button order on screen.

## Fix 2 — "Назад" from sub-filter buttons skips filter overlay

### Problem
When filter category is picked (e.g. Track B) and 4 sub-filter buttons are shown (🤒🥼🥼🥼🧪), pressing "◀ Назад" jumps directly to the main list instead of going back one step to the 6-category filter overlay.

### Root cause
`handle_pot_filter_back_to_list` (`filter_menu.py:204-265`) has two branches:
1. `current_sub is not None` → clears sub, shows sub-filter buttons (correct)
2. `current_sub is None` → renders main list (wrong — skips 6-category overlay)

### Fix
Split the else branch into two: check if filter is active.

`potential/features/potential_pipeline/handlers/filter_menu.py:254-265`

BEFORE:
```python
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    fire_and_forget_list_render(
        callback.bot,
        tid,
        page_data,
        msg_id=msg_id,
    )
```

AFTER:
```python
    if active is not None:
        await session.save_ui_state(
            tid,
            page=1,
            filter_key=None,
            opened_contact_id=ui["opened_contact_id"],
            search_query=None,
            sub_filter=None,
        )
        counts = await counts_reader.compute_counts(tid)
        page_data = await list_fetcher.fetch_page(tid, filter_=None, page=1)
        fire_and_forget_filter_with_list(
            bot=callback.bot,
            chat_id=tid,
            message_id=msg_id,
            list_text=build_list_text(page_data),
            active=None,
            counts=counts,
            data=page_data,
        )
        logger.info("pot_filter_back_to_categories", telegram_id=tid)
        return

    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=None,
        page=ui["page"] or 1,
        search_query=ui["search_query"],
    )
    fire_and_forget_list_render(
        callback.bot,
        tid,
        page_data,
        msg_id=msg_id,
    )
```

### Navigation after fix (3 levels)
1. `sub is not None` → clear sub, show sub-filter buttons (existing)
2. `sub is None, filter active` → **NEW**: clear filter, show 6-category overlay
3. `sub is None, no filter` → main list (existing)

## Fix 3 — Empty filter result renders blank list instead of popup

### Problem
When a filter is active and data changes (contacts exit the filtered category), re-renders (pagination, re-entry) show an empty list with a red button. Should show popup «Нет кандидаток в этой категории» instead.

The guard `counts.get(chosen, 0) == 0 → popup` only runs at filter pick time. Subsequent renders have no empty check.

### Changes

#### 3.1 Pagination within filter
`potential/features/potential_pipeline/handlers/filter_menu.py` — `handle_pot_filter_page`, after `fetch_page` (line 364)

BEFORE:
```python
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=callback_data.page,
        sub_filter=current_sub,
    )
    await session.save_ui_state(
```

AFTER:
```python
    page_data = await list_fetcher.fetch_page(
        tid,
        filter_=active,
        page=callback_data.page,
        sub_filter=current_sub,
    )
    if not page_data.rows:
        callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
        return
    await session.save_ui_state(
```

#### 3.2 Filter re-entry (click same filter again)
`potential/features/potential_pipeline/handlers/filter_menu.py` — `handle_pot_filter_pick` re-entry branch (line 124)

BEFORE:
```python
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=active,
            page=ui["page"] or 1,
            sub_filter=current_sub,
        )
        fire_and_forget_filter_keyboard(
```

AFTER:
```python
        page_data = await list_fetcher.fetch_page(
            tid,
            filter_=active,
            page=ui["page"] or 1,
            sub_filter=current_sub,
        )
        if not page_data.rows:
            callback_answer.text = FilterMenuTemplates.popup_empty_in_category()
            return
        fire_and_forget_filter_keyboard(
```

#### 3.3 Already guarded
`handle_pot_sub_filter_pick` already checks `sub_counts.get(chosen_sub, 0) == 0` → popup. No change needed.

## Fix 4 — Consolidate potential migration files

### Problem
8 migration files in `db/migrations/potential/`, never applied on production. Files 006+007 cancel each other (add indexes then drop them). File 005 is replaced by 008. Unnecessary noise for first production deploy.

### Fix
Replace all 8 files with a single clean `001_init.sql` containing the final schema state.

### Final state (from 8 files collapsed)

**Columns added to `call_bot.contacts`:**
- `pipeline_added_at timestamptz` (from 001)
- `in_program_at timestamptz` (from 002)
- `program_type text CHECK(... IN ('surrogate','surrogate_donor'))` (from 004)

**Table:**
- `call_bot.candidate_events` — id, contact_id FK, event_type, payload jsonb, created_at, created_by (from 001)

**Indexes (8 total):**
- `idx_events_contact_created_desc` — (contact_id, created_at DESC) (from 001)
- `idx_events_type` — (event_type) (from 001)
- `idx_contacts_pipeline_active` — partial: (assigned_to, pipeline_added_at DESC) WHERE status IN ('hot','warm') (from 001)
- `idx_unique_contact_joined_program` — partial unique: (contact_id) WHERE event_type='contact_joined_program' (from 002)
- `idx_unique_contact_archived` — partial unique: (contact_id) WHERE event_type='contact_archived' (from 002)
- `idx_unique_contact_not_joined_program` — partial unique (from 003)
- `idx_unique_contact_returned_to_queue` — partial unique (from 003)
- `idx_contacts_program_type` — partial: (program_type) WHERE NOT NULL (from 004)

**Function:**
- `call_bot.set_program_type(bigint, text)` — upsert version from 008 (overrides set-once 005)

**Data migration:**
- INSERT `added_to_pipeline` events for existing contacts (from 001)
- UPDATE `contacts.pipeline_added_at` backfill (from 001)

**Dropped (006 undone by 007):**
- ~~idx_unique_dif_injected~~ — not in final state
- ~~idx_unique_flown~~ — not in final state

### Steps
1. Delete files 002–008
2. Rewrite `001_init.sql` with the consolidated schema above
3. Locally: `dropdb bots_dev && createdb bots_dev`, bot auto-applies on startup

## Fix 5 — Eliminate double `compute_counts` in filter handlers

### Problem
Three filter handlers call `compute_counts` for the guard check, then call `fetch_page` which internally calls `compute_counts` again. Double fold of ALL contacts + ALL events on every filter click.

Affected handlers:
- `handle_open_filter_menu` (line 81 + fetch_page:104)
- `handle_pot_filter_pick` (line 139 + fetch_page:104)
- `handle_pot_filter_back_to_list` (line 231 + fetch_page:104)

### Fix
Add optional `counts` parameter to `fetch_page`. When provided, skip internal `compute_counts`.

#### 5.1 Protocol
`potential/services/protocols.py:19-27`

BEFORE:
```python
class ListPageFetcher(Protocol):
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
    ) -> ListPageData: ...
```

AFTER:
```python
class ListPageFetcher(Protocol):
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
        counts: dict[FilterCategory, int] | None = None,
    ) -> ListPageData: ...
```

#### 5.2 Service
`potential/services/list_service.py:82-115` — `ListPageService.fetch_page`

BEFORE:
```python
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
    ) -> ListPageData:
        ...
        async with asyncio.TaskGroup() as tg:
            rows_task = tg.create_task(...)
            counts_task = tg.create_task(
                self._counts_reader.compute_counts(telegram_id),
            )
            total_task = tg.create_task(...)

        all_contact_rows = rows_task.result()
        counts = counts_task.result()
        total_unfiltered = total_task.result()
```

AFTER:
```python
    async def fetch_page(
        self,
        telegram_id: int,
        *,
        filter_: FilterCategory | None,
        page: int,
        search_query: str | None = None,
        sub_filter: SubFilterKind | None = None,
        counts: dict[FilterCategory, int] | None = None,
    ) -> ListPageData:
        ...
        if counts is not None:
            rows_task_result, total_unfiltered = await asyncio.gather(
                self._reader.get_page(telegram_id, filter_=None, offset=0, limit=_UNFILTERED_LIMIT),
                self._reader.count_active(telegram_id),
            )
            all_contact_rows = rows_task_result
        else:
            async with asyncio.TaskGroup() as tg:
                rows_task = tg.create_task(...)
                counts_task = tg.create_task(
                    self._counts_reader.compute_counts(telegram_id),
                )
                total_task = tg.create_task(...)
            all_contact_rows = rows_task.result()
            counts = counts_task.result()
            total_unfiltered = total_task.result()
```

#### 5.3 Handlers — pass pre-computed counts
Three handlers already have `counts` before calling `fetch_page`:

`handle_open_filter_menu`:
```python
counts = await counts_reader.compute_counts(tid)
page_data = await list_fetcher.fetch_page(tid, filter_=active, ..., counts=counts)
```

`handle_pot_filter_pick`:
```python
counts = await counts_reader.compute_counts(tid)
page_data = await list_fetcher.fetch_page(tid, filter_=chosen, ..., counts=counts)
```

`handle_pot_filter_back_to_list` (sub→overlay branch):
```python
counts = await counts_reader.compute_counts(tid)
page_data = await list_fetcher.fetch_page(tid, filter_=active, ..., counts=counts)
```

Handlers without pre-computed counts (`handle_pot_filter_page`, `handle_pot_sub_filter_pick`, `handle_pot_filter_reset`) pass nothing — `fetch_page` computes internally as before.

## Fix 6 — Block tab switch from potential card/sub-card to obzvon

### Problem
Trainee can switch to 📞 Обзвон while viewing a potential card or sub-card (flow). This abandons the current card context silently.

### Desired behavior
- On the main potential list (or filter/search overlay) → tab switch works normally (📞 blue)
- On a card, sub-card, or any flow → 📞 Обзвон button is red (danger), click shows popup instead of switching

### Detection
`RedisPotentialSession.get_ui_state(tid)["opened_contact_id"]` — set when card is opened, cleared on BACK_TO_LIST. Covers card + all sub-card flows (they don't clear `opened_contact_id`).

### Changes

#### 6.1 Handler guard
`call_bot/services/tab_render_coordinator.py` — `switch_tab` method (line 90)

BEFORE:
```python
    async def switch_tab(self, telegram_id: int, *, target: ActiveTab) -> SwitchResult:
        current = await self._session.get_active_tab(telegram_id)
        if current == target:
            return SwitchResult(already_active=True, popup_text=tab_already_active_popup())
        ...
```

AFTER:
```python
    async def switch_tab(self, telegram_id: int, *, target: ActiveTab) -> SwitchResult:
        current = await self._session.get_active_tab(telegram_id)
        if current == target:
            return SwitchResult(already_active=True, popup_text=tab_already_active_popup())

        if target == "obzvon" and current == "potential":
            _, ui = await self._pot_session.get_handler_state(telegram_id)
            if ui["opened_contact_id"] is not None:
                return SwitchResult(
                    already_active=False,
                    popup_text=_t(
                        ru="Сначала вернитесь на список",
                        uz="Avval ro'yxatga qayting",
                    ),
                )
        ...
```

#### 6.2 Button color on card renders
`libs/templates/main_keyboard.py` — `build_tab_row`

BEFORE:
```python
def build_tab_row(*, active_tab: ActiveTab) -> list[InlineKeyboardButton]:
    ...
    return [
        styled_button(text=obzvon_label, ..., style="success" if active_tab == "obzvon" else "primary"),
        styled_button(text=potential_label, ..., style="success" if active_tab == "potential" else "primary"),
    ]
```

AFTER:
```python
def build_tab_row(
    *,
    active_tab: ActiveTab,
    blocked_tab: ActiveTab | None = None,
) -> list[InlineKeyboardButton]:
    ...
    def _style(tab: ActiveTab) -> str:
        if tab == blocked_tab:
            return "danger"
        return "success" if active_tab == tab else "primary"
    return [
        styled_button(text=obzvon_label, ..., style=_style("obzvon")),
        styled_button(text=potential_label, ..., style=_style("potential")),
    ]
```

Callers that render card/sub-card views pass `blocked_tab="obzvon"`. List renders pass nothing (default `None`).

#### 6.3 Handler popup condition
`call_bot/features/trainee/handlers/tab_switch_callback.py` — `handle_tab_switch` (line 33)

BEFORE:
```python
    if result.already_active and result.popup_text is not None:
        callback_answer.text = result.popup_text
```

AFTER:
```python
    if result.popup_text is not None:
        callback_answer.text = result.popup_text
```

Without this change, the blocked case (`already_active=False, popup_text="..."`) would silently do nothing — `False and True` = `False`.

## Files affected

### Fix 1 (icon order)
- `potential/features/potential_pipeline/templates/filter_menu.py`
- `potential/services/track_state/filter_predicates.py`

### Fix 2 (Назад navigation)
- `potential/features/potential_pipeline/handlers/filter_menu.py`

### Fix 3 (empty filter popup)
- `potential/features/potential_pipeline/handlers/filter_menu.py`

### Fix 4 (migration consolidation)
- `db/migrations/potential/001_init.sql` — rewrite
- `db/migrations/potential/002–008` — delete

### Fix 5 (double counts)
- `potential/services/protocols.py`
- `potential/services/list_service.py`
- `potential/features/potential_pipeline/handlers/filter_menu.py`

### Fix 6 (tab switch block)
- `call_bot/services/tab_render_coordinator.py`
- `call_bot/features/trainee/handlers/tab_switch_callback.py`
- `libs/templates/main_keyboard.py`
- All potential card/sub-card renderers (pass `blocked_tab`)

### Specs
- `docs/potential/list-filter-search.md` — update icon order tables, navigation spec
