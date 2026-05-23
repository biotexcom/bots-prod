# Phase S50 — Treatment priority demotion in list view

## Summary

When treatment (🤒) is active alongside any other active track, treatment drops from the main line priority and becomes a secondary blockquote. Only treatment gets this special behavior — all other secondary tracks are hidden entirely. The main track keeps its own blockquote (full_ru) if present.

## Problem

Current behavior: treatment has priority #3 (TREATMENT in PriorityGroup), higher than DOCTOR_1ST(4), DOCTOR_2ND(5), ANALYSES(6), COKE(7), WAITING_PERIOD(8), OTHER(9). When treatment + coke are both active, the list shows:

```
12. Камила
   ↳ 🤒 30 мая через 7 дн.
   <blockquote expandable>антибиотики 2 недели</blockquote>
```

Coke is invisible. The trainee can't see active coke in the list — only on the card.

## Desired behavior

Treatment demotes when other tracks exist. Coke becomes main, treatment becomes blockquote:

```
12. Камила
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

## Rule

1. If treatment is the **only** active track → main line `↳ 🤒` + blockquote with full_ru (no change)
2. If treatment is active + **any other** active track → treatment is extracted from priority, the next-priority track becomes main. Treatment is appended as `<bq>🤒 {full_ru}</bq>` (only if full_ru/full_uz is non-empty)
3. Main track keeps its own blockquote with full_ru (if present, no icon)
4. Other secondary tracks (not treatment) are **not shown** — no blockquote, nothing
5. Rule applies **everywhere**: no filter, any filter (including TRACK_B filter)
6. **Card is not affected** — all track lines render as before on the card
7. **Filter sort is not affected** — contacts still sorted by current sub_group order
8. **⚠️ overdue triangle is not affected** — `_any_track_overdue` checks all tracks regardless

## Visual structure (max 3 elements per row)

```
{index}. {⚠️ if overdue}{name}
   ↳ {main_line}                                    ← always
   <blockquote expandable>{main full_ru}</blockquote> ← only if main has full_ru
   <blockquote expandable>🤒 {treatment full_ru}</blockquote> ← only if treatment extracted + has full_ru
```

## All examples (today = 23 мая)

### Treatment alone — main line (unchanged)

```
1. Саида
   ↳ 🟡 🤒 3 июн. через 11 дн.
   <blockquote expandable>антибиотики 2 недели</blockquote>
```

### Treatment + coke (no coke extension text)

```
2. Камила
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

### Treatment + coke with extension text

```
3. Камила
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>начала со 2го дня</blockquote>
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

### Treatment + period waiting

```
4. Зулфия
   ↳ 🟡 🌙 28 мая через 5 дн.
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

### Treatment + period with extension text

```
5. Зулфия
   ↳ 🟡 🌙 28 мая через 5 дн.
   <blockquote expandable>месячные не начались</blockquote>
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

### Treatment + flight rescheduled with text

```
6. Зарина
   ↳ 🟡 ✈️ 15 июн. через 23 дн.
   <blockquote expandable>задержка документов</blockquote>
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

### Treatment + DIF rescheduled with text

```
7. Хуршида
   ↳ 🟡 💉 5 июн. через 13 дн.
   <blockquote expandable>не успела приехать</blockquote>
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

### Treatment + coke + period (3 tracks, only coke visible + treatment bq)

```
8. ⚠️ Рано
   ↳ 💊 8 июн. 5/21
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

Period not shown (COKE=7 < PERIOD=8 wins). ⚠️ if period overdue.

### Treatment + flight + coke (3 tracks, flight wins)

```
9. Гавхар
   ↳ 🟡 ✈️ 15 июн. через 23 дн.
   <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

FINAL(1) wins. Coke invisible.

### Treatment without full_ru + coke

```
10. Матлюба
    ↳ 💊 8 июн. 5/21
```

Treatment blockquote not rendered — full_ru is empty. Treatment invisible.

### Treatment overdue + coke

```
11. ⚠️ Матлюба
    ↳ 💊 8 июн. 5/21
    <blockquote expandable>🤒 воспаление</blockquote>
```

⚠️ because treatment is overdue (via `_any_track_overdue`). Treatment in blockquote.

### Coke + period (no treatment) — no blockquotes

```
12. Рано
    ↳ 💊 8 июн. 5/21
```

No secondary blockquotes. Period invisible.

### Filter TRACK_B active, treatment + coke

```
13. Камила
    ↳ 💊 8 июн. 5/21
    <blockquote expandable>🤒 антибиотики 2 недели</blockquote>
```

Contact visible in filter (track_b.kind in ACTIVE_B). Sorted in sub_group=0 (treatment top). But LINE shows coke as main — treatment rule applies regardless of filter.

### 5 active tracks: treatment + coke + period + flight + DIF

```
14. ⚠️ Гавхар
    ↳ 🟡 ✈️ 15 июн. через 23 дн.
    <blockquote expandable>🤒 воспаление</blockquote>
```

FINAL(1) wins. All others invisible except treatment blockquote.

## Scope — NOT affected

- Card rendering (`build_all_track_lines`, `_build_card_body`) — unchanged
- Filter predicates (`matches_filter`, `matches_sub_filter`) — unchanged
- Filter sort (`compute_filtered_sort_key`, `_track_b_sub_group`) — unchanged
- Priority computation (`compute_priority_group`) — unchanged
- Overdue detection (`_any_track_overdue`) — unchanged
- `format_candidate_state_lines` — uses `view.main_line` only, will reflect new main automatically
- `ListTemplates.row` — template unchanged, consumes `CandidateListView` as before

## Files affected

### Production code

**`potential/features/potential_pipeline/render/formatting.py`** — single function `format_candidate_view`, lines 96-129.

BEFORE (lines 96-129):
```python
    track_lines: list[tuple[str, TrackLine]] = []
    for letter in visible:
        tl = builders[letter]()
        if tl is not None:
            track_lines.append((letter, tl))

    if not track_lines:
        return None

    track_lines.sort(key=lambda pair: int(group_for_track(row, pair[0])))

    matched = _FILTER_TO_TRACK.get(filter_) if filter_ is not None else None
    if matched:
        for i, (letter, _) in enumerate(track_lines):
            if letter == matched:
                track_lines.insert(0, track_lines.pop(i))
                break

    main_letter, main_tl = track_lines[0]
    expandables: list[ListExpandable] = []

    if main_tl.full_ru or main_tl.full_uz:
        expandables.append(ListExpandable(icon="", full_ru=main_tl.full_ru, full_uz=main_tl.full_uz))

    for letter, tl in track_lines[1:]:
        if tl.full_ru or tl.full_uz:
            icon = tl.text.split()[0] if tl.text else ""
            expandables.append(ListExpandable(icon=icon, full_ru=tl.full_ru, full_uz=tl.full_uz))
```

AFTER:
```python
    track_lines: list[tuple[str, TrackLine]] = []
    for letter in visible:
        tl = builders[letter]()
        if tl is not None:
            track_lines.append((letter, tl))

    if not track_lines:
        return None

    track_lines.sort(key=lambda pair: int(group_for_track(row, pair[0])))

    treatment_tl: TrackLine | None = None
    if len(track_lines) > 1:
        for i, (letter, _) in enumerate(track_lines):
            if letter == "B" and row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE:
                treatment_tl = track_lines.pop(i)[1]
                break

    matched = _FILTER_TO_TRACK.get(filter_) if filter_ is not None else None
    if matched:
        for i, (letter, _) in enumerate(track_lines):
            if letter == matched:
                track_lines.insert(0, track_lines.pop(i))
                break

    main_letter, main_tl = track_lines[0]
    expandables: list[ListExpandable] = []

    if main_tl.full_ru or main_tl.full_uz:
        expandables.append(ListExpandable(icon="", full_ru=main_tl.full_ru, full_uz=main_tl.full_uz))

    if treatment_tl and (treatment_tl.full_ru or treatment_tl.full_uz):
        expandables.append(ListExpandable(icon="🤒", full_ru=treatment_tl.full_ru, full_uz=treatment_tl.full_uz))
```

Key implementation details:
- `TrackStateKind` is already imported in this file (line 28). No new imports needed.
- The old loop `for letter, tl in track_lines[1:]` (lines 120-123) is **deleted entirely** — not modified, deleted. It was responsible for showing ALL secondary tracks as blockquotes. S50 replaces it with a single `if treatment_tl` check.
- `track_lines.pop(i)` during enumerate is safe because of the immediate `break`.
- After pop, `track_lines` always has ≥1 entry (guard `len > 1` ensures ≥2 before pop).
- The condition `row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE` is checked alongside `letter == "B"` because Track B can also be ANALYSIS_ACTIVE or WAITING_DONOR_VERDICT — only TREATMENT_ACTIVE should be extracted.

### Tests

**`tests/potential/features/potential_pipeline/render/test_candidate_view_s47.py`** — 2 tests break, new tests needed.

#### Breaking test 1: `test_two_tracks_highest_priority_wins` (line 78)

Current: treatment(🤒) + period(🌙), asserts `🤒` in main_line.
After S50: treatment demotes, period becomes main → `🌙` in main_line.

Fix: change assertion from `assert "🤒" in view.main_line` to `assert "🌙" in view.main_line`. Add treatment blockquote assertion.

#### Breaking test 2: `test_secondary_track_full_text_has_icon` (line 113)

Current: analyses + period(full_ru="ожидание"), asserts secondary period expandable has icon.
After S50: secondary tracks (non-treatment) don't get expandables.

Fix: change to expect `expandables == []` (neither track is treatment).

#### New tests to add

1. **Treatment alone = main** — treatment only active track, assert `🤒` in main_line, expandable icon="" (own full_ru)
2. **Treatment + coke = coke main, treatment bq** — assert `💊` in main_line, expandable with icon=`🤒`
3. **Treatment + coke with extension = both bqs** — coke full_ru + treatment full_ru, assert len(expandables)==2, first icon="", second icon="🤒"
4. **Treatment without full_ru + coke = no treatment bq** — assert expandables==[] (coke has no full_ru either)
5. **Treatment + coke in TRACK_B filter = coke still main** — filter_=TRACK_B, assert `💊` in main_line (treatment demotes even in Track B filter)
6. **Three tracks: treatment + coke + flight = flight main** — assert `✈️` in main_line, treatment bq, coke invisible

### Spec

**`docs/potential/list-filter-search.md`** — add section after "Промоция строки при фильтре":

```markdown
## Лечение в списке (S50)

Лечение (🤒) имеет особый приоритет:
- Единственное активное действие → main line `↳ 🤒` как обычно
- Есть другие активные действия → лечение выпадает из приоритета main line, показывается как `<blockquote expandable>🤒 {full_ru}</blockquote>` после main blockquote
- Другие вторичные треки (не лечение) не показываются в blockquote
- Правило действует на всех экранах списка (без фильтра, с любым фильтром)
- Карточка не затронута
```
