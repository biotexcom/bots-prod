# Phase S47 — List simplification: one line + expandable + new priority + remove short_text

## Summary
Simplify the candidate list: show ONE track line per candidate (highest priority), move secondary info into `<blockquote expandable>`, add ⚠️ overdue indicator on the name. Remove `short_ru/short_uz` from the entire stack (LLM, models, services, render).

## Visual spec

### BEFORE (current)
```
2. Дилнора
   ↳ 🌙 12 мая через 5 дн.
   ↳ 💊 22 мая 5/21
3. Амина
   ↳ 🤒 12 мая через 5 дн.
      «антибиотики»
   ↳ 🧪 20 мая через 2 дн.
```

### AFTER (new)
```
2. Дилнора
   ↳ 💊 22 мая 5/21

3. Амина
   ↳ 🧪 20 мая через 2 дн.
   ▶ 🤒 антибиотики до конца мая
```

### Rules
1. **One `↳` line** — the highest-priority active track.
2. **Expandable without icon** — `full_text` of the SAME track (if exists). No icon because it's obvious what track it belongs to.
3. **Expandable with icon** — `full_text` of OTHER active tracks (lower priority). Icon prefix to distinguish.
4. **⚠️ before name** — if ANY active track is overdue, regardless of which track is the main line.
5. **NEW / IDLE** — unchanged. `🆕` suffix on name. `💤 ✅/❌ icon date` as before.
6. **Filter promotion** — when filter active, the filtered track becomes the main line instead of the global priority winner.

### Examples — all combinations

**💊 only:**
```
2. Дилнора
   ↳ 💊 22 мая 5/21
```

**🧪 + expandable own text (analyses rescheduled):**
```
3. Амина
   ↳ 🧪 20 мая через 2 дн.
   ▶ перенос из-за болезни
```

**🥼 doctor + 🤒 treatment expandable:**
```
4. Зарина
   ↳ 🥼 22 мая через 2 дн.
   ▶ 🤒 антибиотики до конца мая
```

**✈️ flight with own text + 🤒 treatment expandable:**
```
5. Нодира
   ↳ ✈️ 25 мая через 3 дн.
   ▶ задержка визы на неделю
   ▶ 🤒 антибиотики до конца мая
```

**✈️ flight without text, no other tracks:**
```
6. Гулноз
   ↳ ✈️ 25 мая через 3 дн.
```

**⚠️ overdue (hidden track overdue, main line in time):**
```
7. ⚠️ Камола
   ↳ 🧪 20 мая через 2 дн.
```
(⚠️ because 🌙 is overdue, but 🧪 is the main line)

**💊 + 🌙 both active (💊 wins by priority):**
```
8. Дилноза
   ↳ 💊 22 мая 5/21
```
(🌙 not shown — 💊 higher priority, 🌙 has no full_text)

**🔖 Другое (exclusive, own text only):**
```
9. Шахноза
   ↳ 🔖 30 мая через 5 дн.
   ▶ ждём справку из больницы
```

## New priority order

| # | Group | Icon | Maps from |
|---|---|---|---|
| 0 | NEW | 🆕 | `is_fresh_cycle=True` |
| 1 | FINAL | ✈️ | `flight_phase="rescheduled"` |
| 2 | DIF | 💉 | `dif_phase="rescheduled"` |
| 3 | TREATMENT | 🤒 | `track_b.kind=TREATMENT_ACTIVE` |
| 4 | DOCTOR_1ST | 🥼 | `track_b.kind=ANALYSIS_ACTIVE, substage=doctor_1st_waiting` |
| 5 | DOCTOR_2ND | 🥼🥼 | `track_b.kind=WAITING_DONOR_VERDICT` |
| 6 | ANALYSES | 🧪 | `track_b.kind=ANALYSIS_ACTIVE, substage=appointment` |
| 7 | COKE | 💊 | `coke.kind=ACTIVE` |
| 8 | WAITING_PERIOD | 🌙 | `period.kind=WAITING` |
| 9 | OTHER | 🔖 | `track_c.kind=OTHER_ACTIVE` |
| 10 | IDLE | 💤 | everything else |

---

## Stage 1 — Priority system

### Task 1.1: `potential/models/enums.py` — new PriorityGroup values

BEFORE:
```python
class PriorityGroup(IntEnum):
    NEW = 0
    FINAL = 1
    DIF = 2
    WAITING_DONOR_VERDICT = 3
    ANALYSES = 4
    TREATMENT = 5
    WAITING_PERIOD = 6
    COKE = 7
    OTHER = 8
    IDLE = 9
```

AFTER:
```python
class PriorityGroup(IntEnum):
    NEW = 0
    FINAL = 1
    DIF = 2
    TREATMENT = 3
    DOCTOR_1ST = 4
    DOCTOR_2ND = 5
    ANALYSES = 6
    COKE = 7
    WAITING_PERIOD = 8
    OTHER = 9
    IDLE = 10
```

### Task 1.2: `potential/services/track_state/priority.py` — mapping + remove exclusivity

BEFORE `group_for_track`:
```python
kind = row.track_b.kind if track_letter == "B" else row.track_c.kind
mapping: dict[TrackStateKind, PriorityGroup] = {
    TrackStateKind.ANALYSIS_ACTIVE: PriorityGroup.ANALYSES,
    TrackStateKind.TREATMENT_ACTIVE: PriorityGroup.TREATMENT,
    TrackStateKind.WAITING_DONOR_VERDICT: PriorityGroup.WAITING_DONOR_VERDICT,
    TrackStateKind.OTHER_ACTIVE: PriorityGroup.OTHER,
}
return mapping.get(kind, PriorityGroup.IDLE)
```

AFTER `group_for_track` (Track B branch):
```python
if track_letter == "B":
    if row.track_b.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if row.track_b.substage == "doctor_1st_waiting":
            return PriorityGroup.DOCTOR_1ST
        return PriorityGroup.ANALYSES
    if row.track_b.kind == TrackStateKind.TREATMENT_ACTIVE:
        return PriorityGroup.TREATMENT
    if row.track_b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        return PriorityGroup.DOCTOR_2ND
    return PriorityGroup.IDLE
kind = row.track_c.kind
mapping: dict[TrackStateKind, PriorityGroup] = {
    TrackStateKind.OTHER_ACTIVE: PriorityGroup.OTHER,
}
return mapping.get(kind, PriorityGroup.IDLE)
```

BEFORE `list_visible_tracks` (exclusive rules):
```python
def list_visible_tracks(row: CandidateRow) -> list[str]:
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        return ["C"]
    if is_d_active(row.track_d):
        visible: list[str] = []
        if row.coke.kind == CokeKind.ACTIVE and not is_d_flight(row.track_d):
            visible.append("A")
        visible.append("D")
        return visible
    visible = []
    if is_a_active(row.period, row.coke):
        visible.append("A")
    if row.track_b.kind in ACTIVE_B:
        visible.append("B")
    return visible
```

AFTER `list_visible_tracks` (no exclusivity — list ALL active):
```python
def list_visible_tracks(row: CandidateRow) -> list[str]:
    visible: list[str] = []
    if is_a_active(row.period, row.coke):
        visible.append("A")
    if row.track_b.kind in ACTIVE_B:
        visible.append("B")
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE:
        visible.append("C")
    if is_d_active(row.track_d):
        visible.append("D")
    return visible
```

### Task 1.3: `potential/features/potential_pipeline/render/keyboard_parts.py` — icon map

BEFORE:
```python
_GROUP_ICON: Final[dict[PriorityGroup, str]] = {
    PriorityGroup.FINAL: "✈️",
    PriorityGroup.DIF: "💉",
    PriorityGroup.NEW: "🆕",
    PriorityGroup.WAITING_DONOR_VERDICT: "🥼🥼",
    PriorityGroup.ANALYSES: "🧪",
    PriorityGroup.TREATMENT: "🤒",
    PriorityGroup.WAITING_PERIOD: "🌙",
    PriorityGroup.COKE: "💊",
    PriorityGroup.OTHER: "🔖",
    PriorityGroup.IDLE: "💤",
}
```

AFTER:
```python
_GROUP_ICON: Final[dict[PriorityGroup, str]] = {
    PriorityGroup.NEW: "🆕",
    PriorityGroup.FINAL: "✈️",
    PriorityGroup.DIF: "💉",
    PriorityGroup.TREATMENT: "🤒",
    PriorityGroup.DOCTOR_1ST: "🥼",
    PriorityGroup.DOCTOR_2ND: "🥼🥼",
    PriorityGroup.ANALYSES: "🧪",
    PriorityGroup.COKE: "💊",
    PriorityGroup.WAITING_PERIOD: "🌙",
    PriorityGroup.OTHER: "🔖",
    PriorityGroup.IDLE: "💤",
}
```

### Task 1.4: `potential/services/track_state/sort_key.py` — update for new groups

BEFORE `compute_sort_key`:
```python
if group in (PriorityGroup.NEW, PriorityGroup.IDLE):
    return (int(group), 0, pipeline_ts, id_breaker)
```

AFTER — same logic, new enum values auto-sort correctly via `int(group)`.

BEFORE `_track_b_sub_group`:
```python
def _track_b_sub_group(row: CandidateRow) -> int:
    b = row.track_b
    if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        return 0
    if b.kind == TrackStateKind.ANALYSIS_ACTIVE and b.substage == "doctor_1st_waiting":
        return 0
    if b.kind == TrackStateKind.TREATMENT_ACTIVE:
        return 1
    return 2
```

AFTER `_track_b_sub_group` (new order: 🤒→🥼→🥼🥼→🧪):
```python
def _track_b_sub_group(row: CandidateRow) -> int:
    b = row.track_b
    if b.kind == TrackStateKind.TREATMENT_ACTIVE:
        return 0
    if b.kind == TrackStateKind.ANALYSIS_ACTIVE and b.substage == "doctor_1st_waiting":
        return 1
    if b.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        return 2
    return 3
```

---

## Stage 2 — List line builders return TrackLine

All `track_*_list_line.py` currently return `str`. Change to return `TrackLine | None` to carry `full_ru/full_uz` for expandables.

### Task 2.1: `potential/features/potential_pipeline/render/track_a_list_line.py`

BEFORE:
```python
def build_track_a_list_line(period: PeriodState, coke: CokeState, today: date) -> str:
    if period.kind == PeriodKind.WAITING and period.expected is not None:
        return format_date_with_relative("🌙", period.expected, today)
    if coke.kind == CokeKind.ACTIVE and coke.coke_start is not None:
        end_day = coke.coke_start + timedelta(days=20)
        date_str = format_day_month_short(end_day, today=today)
        display_day = min(coke.coke_day, _COKE_TOTAL)
        counter = f"{display_day}/{_COKE_TOTAL}"
        if coke.coke_day > _COKE_TOTAL:
            overdue = coke.coke_day - _COKE_TOTAL
            overdue_suffix = format_relative_suffix(-overdue)
            return f"💊 {date_str} {counter} {overdue_suffix}"
        return f"💊 {date_str} {counter}"
    return ""
```

AFTER (returns TrackLine, checks coke FIRST — higher priority):
```python
def build_track_a_list_line(period: PeriodState, coke: CokeState, today: date) -> TrackLine | None:
    if coke.kind == CokeKind.ACTIVE and coke.coke_start is not None:
        end_day = coke.coke_start + timedelta(days=20)
        date_str = format_day_month_short(end_day, today=today)
        display_day = min(coke.coke_day, _COKE_TOTAL)
        counter = f"{display_day}/{_COKE_TOTAL}"
        if coke.coke_day > _COKE_TOTAL:
            overdue = coke.coke_day - _COKE_TOTAL
            overdue_suffix = format_relative_suffix(-overdue)
            text = f"💊 {date_str} {counter} {overdue_suffix}"
        else:
            text = f"💊 {date_str} {counter}"
        return TrackLine(sort_date=end_day, text=text, full_ru=coke.full_ru, full_uz=coke.full_uz)
    if period.kind == PeriodKind.WAITING and period.expected is not None:
        text = format_date_with_relative("🌙", period.expected, today)
        return TrackLine(sort_date=period.expected, text=text, full_ru=period.full_ru, full_uz=period.full_uz)
    return None
```

### Task 2.2: `potential/features/potential_pipeline/render/track_b_list_line.py`

BEFORE: returns `str`, checks analysis_active → treatment_active → donor_verdict.

AFTER: returns `TrackLine | None`, checks in NEW priority order (🤒→🥼→🥼🥼→🧪):
```python
def build_track_b_list_line(state: AnalysisTrackState, today: date) -> TrackLine | None:
    if state.kind == TrackStateKind.TREATMENT_ACTIVE:
        if state.treatment_end_date is not None:
            text = format_date_with_relative("🤒", state.treatment_end_date, today)
            return TrackLine(sort_date=state.treatment_end_date, text=text, full_ru=state.full_ru, full_uz=state.full_uz)
        return None
    if state.kind == TrackStateKind.ANALYSIS_ACTIVE:
        if state.substage == "doctor_1st_waiting" and state.result_date is not None:
            text = format_date_with_relative("🥼", state.result_date, today)
            return TrackLine(sort_date=state.result_date, text=text)
        if state.appointment_date is not None:
            text = format_date_with_relative("🧪", state.appointment_date, today)
            full_ru = state.full_ru if state.extension_count > 0 else ""
            full_uz = state.full_uz if state.extension_count > 0 else ""
            return TrackLine(sort_date=state.appointment_date, text=text, full_ru=full_ru, full_uz=full_uz)
        return None
    if state.kind == TrackStateKind.WAITING_DONOR_VERDICT:
        if state.donor_verdict_at is not None:
            text = format_date_with_relative("🥼🥼", state.donor_verdict_at, today)
            return TrackLine(sort_date=state.donor_verdict_at, text=text, full_ru=state.donor_full_ru, full_uz=state.donor_full_uz)
        return None
    return None
```

### Task 2.3: `potential/features/potential_pipeline/render/track_c_list_line.py`

BEFORE: returns `str`.

AFTER: returns `TrackLine | None`:
```python
def build_track_c_list_line(state: OtherTrackState, today: date) -> TrackLine | None:
    if state.kind != TrackStateKind.OTHER_ACTIVE:
        return None
    if state.end_date is None:
        return TrackLine(sort_date=today, text="🔖", full_ru=state.full_ru, full_uz=state.full_uz)
    text = format_date_with_relative("🔖", state.end_date, today)
    return TrackLine(sort_date=state.end_date, text=text, full_ru=state.full_ru, full_uz=state.full_uz)
```

### Task 2.4: `potential/features/potential_pipeline/render/track_d_list_line.py`

BEFORE: returns `str`.

AFTER: returns `TrackLine | None` (✈️ before 💉 — higher priority):
```python
def build_track_d_list_line(state: DifTrackState, today: date) -> TrackLine | None:
    if state.flight_phase == "rescheduled" and state.flight_date is not None:
        text = format_date_with_relative("✈️", state.flight_date, today)
        return TrackLine(sort_date=state.flight_date, text=text, full_ru=state.flight_full_ru, full_uz=state.flight_full_uz)
    if state.dif_phase == "rescheduled" and state.dif_date is not None:
        text = format_date_with_relative("💉", state.dif_date, today)
        return TrackLine(sort_date=state.dif_date, text=text, full_ru=state.dif_full_ru, full_uz=state.dif_full_uz)
    return None
```

---

## Stage 3 — List rendering (one line + expandable + ⚠️)

### Task 3.1: `potential/features/potential_pipeline/render/formatting.py` — rewrite

Delete `_wrap_short()`, `_get_short_text()`.

BEFORE `format_candidate_state_lines` returns `list[str]` (multiple lines + short texts).

AFTER: new dataclass + new function:
```python
@dataclass(frozen=True, slots=True)
class ListExpandable:
    icon: str       # "" = same track, "🤒" = other track
    full_ru: str
    full_uz: str

@dataclass(frozen=True, slots=True)
class CandidateListView:
    main_line: str              # "🧪 22 мая через 2 дн."
    is_overdue: bool            # any active track overdue → ⚠️ on name
    expandables: list[ListExpandable]

_FILTER_TO_TRACK: dict[FilterCategory, str] = {
    FilterCategory.TRACK_A: "A",
    FilterCategory.TRACK_B: "B",
    FilterCategory.TRACK_C: "C",
    FilterCategory.TRACK_D: "D",
}

_TRACK_ICON: dict[str, str] = {
    "A": "",  # period/coke icon already in the line text
    "B": "",  # analyses/doctor/treatment icon already in the line text
    "C": "",
    "D": "",
}

def format_candidate_view(
    row: CandidateRow,
    today: date | None = None,
    *,
    filter_: FilterCategory | None = None,
) -> CandidateListView | None:
    if today is None:
        today = business_today()

    visible = list_visible_tracks(row)
    if not visible:
        return None

    builders: dict[str, Callable[[], TrackLine | None]] = {
        "A": lambda: build_track_a_list_line(row.period, row.coke, today),
        "B": lambda: build_track_b_list_line(row.track_b, today),
        "C": lambda: build_track_c_list_line(row.track_c, today),
        "D": lambda: build_track_d_list_line(row.track_d, today),
    }

    track_lines: list[tuple[str, TrackLine]] = []
    for letter in visible:
        tl = builders[letter]()
        if tl is not None:
            track_lines.append((letter, tl))

    if not track_lines:
        return None

    # Sort by priority (lowest group number = highest priority)
    track_lines.sort(key=lambda pair: int(group_for_track(row, pair[0])))

    # Filter promotion: matched track becomes first
    matched = _FILTER_TO_TRACK.get(filter_) if filter_ is not None else None
    if matched:
        for i, (letter, _) in enumerate(track_lines):
            if letter == matched:
                track_lines.insert(0, track_lines.pop(i))
                break

    # First = main line
    main_letter, main_tl = track_lines[0]
    expandables: list[ListExpandable] = []

    # Main line's own full_text → expandable WITHOUT icon
    if main_tl.full_ru or main_tl.full_uz:
        expandables.append(ListExpandable(icon="", full_ru=main_tl.full_ru, full_uz=main_tl.full_uz))

    # Other tracks' full_text → expandable WITH icon
    for letter, tl in track_lines[1:]:
        if tl.full_ru or tl.full_uz:
            icon = tl.text.split()[0] if tl.text else ""  # first token = emoji icon
            expandables.append(ListExpandable(icon=icon, full_ru=tl.full_ru, full_uz=tl.full_uz))

    return CandidateListView(
        main_line=main_tl.text,
        is_overdue=_any_track_overdue(row, today),
        expandables=expandables,
    )
```

Overdue check function:
```python
def _any_track_overdue(row: CandidateRow, today: date) -> bool:
    if row.period.kind == PeriodKind.WAITING and row.period.expected and row.period.expected < today:
        return True
    if row.coke.kind == CokeKind.ACTIVE and row.coke.coke_day > _COKE_TOTAL:
        return True
    if row.track_b.overdue_days > 0:
        return True
    if row.track_c.kind == TrackStateKind.OTHER_ACTIVE and row.track_c.overdue_days > 0:
        return True
    td = row.track_d
    if td.flight_phase == "rescheduled" and td.flight_date and td.flight_date < today:
        return True
    if td.dif_phase == "rescheduled" and td.dif_date and td.dif_date < today:
        return True
    return False
```

### Task 3.2: `potential/features/potential_pipeline/templates/list.py` — new row format

BEFORE `ListTemplates.row`:
```python
@staticmethod
def row(*, index: int, name: str | None, state_lines: list[str]) -> str:
    ...
    parts: list[str] = []
    for s in state_lines:
        if s.startswith("<b>«"):
            parts.append(f"      {s}")
        else:
            parts.append(f"   ↳ {s}")
    return f"{head}\n" + "\n".join(parts)
```

AFTER `ListTemplates.row`:
```python
@staticmethod
def row(
    *,
    index: int,
    name: str | None,
    view: CandidateListView | None = None,
    state_lines: list[str] | None = None,
    is_new: bool = False,
) -> str:
    display_name = name or _t(ru="без имени", uz="ismsiz")
    escaped = escape(display_name)
    if is_new:
        return f"{index}. <b>{escaped}</b> 🆕"
    if view is not None:
        prefix = "⚠️ " if view.is_overdue else ""
        head = f"{index}. {prefix}<b>{escaped}</b>"
        parts = [f"   ↳ {view.main_line}"]
        for exp in view.expandables:
            lang = _lang_var.get()
            raw = exp.full_uz if lang == "uz" else exp.full_ru
            if not raw:
                raw = exp.full_ru if lang == "uz" else exp.full_uz
            if raw:
                icon_prefix = f"{exp.icon} " if exp.icon else ""
                parts.append(f"<blockquote expandable>{icon_prefix}{_html.escape(raw)}</blockquote>")
        return head + "\n" + "\n".join(parts)
    # fallback for IDLE
    if state_lines is not None:
        display_name = name or _t(ru="без имени", uz="ismsiz")
        head = f"{index}. <b>{escape(display_name)}</b>"
        if not state_lines:
            return head
        formatted = []
        for s in state_lines:
            if s.startswith("<blockquote"):
                formatted.append(s)
            else:
                formatted.append(f"   ↳ {s}")
        return head + "\n" + "\n".join(formatted)
    return f"{index}. <b>{escaped}</b>"
```

### Task 3.3: `potential/features/potential_pipeline/render/list_view.py` — use new format

BEFORE in `build_list_text`:
```python
for i, row in enumerate(data.rows, start=offset + 1):
    state_lines = format_candidate_state_lines(row, today=today, filter_=data.filter)
    display_name = format_list_name(row.name)
    lines.append(ListTemplates.row(index=i, name=display_name, state_lines=state_lines))
```

AFTER:
```python
for i, row in enumerate(data.rows, start=offset + 1):
    display_name = format_list_name(row.name)
    group = row.priority_group
    if group == PriorityGroup.NEW:
        lines.append(ListTemplates.row(index=i, name=display_name, is_new=True))
    elif group == PriorityGroup.IDLE:
        idle_line, idle_short = build_idle_line(row, today)
        lines.append(ListTemplates.row(index=i, name=display_name, state_lines=[idle_line] + ([idle_short] if idle_short else [])))
    else:
        view = format_candidate_view(row, today, filter_=data.filter)
        lines.append(ListTemplates.row(index=i, name=display_name, view=view))
```

---

## Stage 4 — Remove short_text

### Task 4.1: `potential/models/llm.py` — remove short fields from NormalizedResult

BEFORE:
```python
short_ru: str = Field(max_length=35)
short_uz: str = Field(max_length=35)
full_ru: str = Field(max_length=500)
full_uz: str = Field(max_length=500)
```

AFTER:
```python
full_ru: str = Field(max_length=500)
full_uz: str = Field(max_length=500)
```

### Task 4.2: `potential/services/llm_normalizer.py` — remove short from LLM prompt

Remove `short_*` from prompt, examples, constants, fallback, response cleaning.

#### `_SYSTEM_PROMPT_FULL` — new version (short removed)

```
You are a bilingual (Russian / Uzbek) text normalizer for a medical
assistant chatbot used by Russian and Uzbek speaking trainees who track
women in a fertility-clinic intake pipeline. Trainees write short notes
about each woman's status — a doctor's verdict, a treatment, a missed
appointment, a reason for not joining the program, etc. You produce
two cleaned versions of every note as a JSON object:

  - "full_ru":  Russian summary, ≤ 500 characters. A complete,
    grammatically correct sentence. Plain text only — no HTML, no
    markdown, no special quotes.
  - "full_uz":  Uzbek summary, ≤ 500 characters. Same constraints.

You MUST follow every rule below on every output.

  1. Never ADD information that is not in the source text. Never DROP
     medical details from the source text. If something is unclear,
     write a faithful neutral interpretation; never invent diagnoses,
     names, dosages, or dates.

  2. "full_*" formatting depends on content structure:

     a) If the source describes 2+ INDEPENDENT actions / decisions /
        requirements / consultations, format as a numbered list — one
        item per line, sequential order:

            1. {first action with its full rationale and conditions}
            2. {second action with its full rationale and conditions}
            ...

        Each item is self-contained with its WHY. Do NOT split a
        cause-and-effect or condition into separate items.

     b) If the source is a SINGLE thought / event / fact, OR ONE
        treatment with stages — write plain prose, NO numbering.

     c) Items in (a) are in SEQUENTIAL ORDER. Do NOT add markers like
        "параллельно", "фаза 1", "сейчас", "потом".

     d) Preserve every meaningful detail from the doctor's note. Trim
        only filler.

     e) NEVER drop, paraphrase away, or merge distinct medical details.
        Drug names, dosages, frequencies, durations, test names,
        organ names, diagnoses, and doctor instructions MUST appear
        verbatim. You may fix grammar, spelling, and punctuation; you
        may reorder for clarity; you MUST NOT delete any medical fact.

     f) "full_*" must be plain text only. No HTML tags, no markdown.

  3. Both languages must convey identical meaning.

  4. If the source note is in Russian, the Uzbek field is its
     translation. If the source is in Uzbek, the Russian field is
     its translation. Never echo the source language verbatim into
     the other-language field.

  5. Strip trailing whitespace from every field. Remove decorative
     emoji unless they are essential to the meaning.

  6. If the input is empty or gibberish after stripping, return the
     most conservative interpretation. Never refuse, never apologize.

  7. "full_uz" MUST be 100% Latin script — basic Latin a-z, A-Z,
     digits, plus Uzbek apostrophe forms (o', g'). NEVER insert any
     Cyrillic letter into an Uzbek word. Before returning, scan each
     character of "full_uz": if any character falls in the Cyrillic
     Unicode range (U+0400-U+04FF), rewrite that word in Latin script.

  8. MERGE MODE — when the user message contains TWO sections separated
     by "---EXISTING---" and "---NEW---", you are merging an existing
     treatment description with a new doctor's addition. Combine both
     into ONE coherent description:
     - Keep ALL medical details from BOTH texts
     - If the new text adds a drug/procedure, append it
     - If the new text changes a dosage/duration, use the new value
     - "full_*" is ONE merged description, not two separate blocks

DOMAIN GLOSSARY:

  | Term               | RU                                           | UZ                                      |
  | ДИФ, диф           | Диферелин, инъекция                          | Diferelin, in'ektsiya                   |
  | Коки, коки, КОК    | комбинированные оральные контрацептивы        | kombinirlangan oral kontratseptivlar     |
  | ИМТ                | индекс массы тела                            | tana massa indeksi                      |
  | ТТГ                | тиреотропный гормон                          | tireotrop gormon                        |
  | ХГЧ                | хорионический гонадотропин                   | xorionik gonadotropin                   |
  | ЭКО                | экстракорпоральное оплодотворение            | ekstrakorporal urug'lantirish           |
  | сурмама            | суррогатная мать                             | surrogat ona                            |

Below are worked examples. Each shows source language, event_context,
trainee input, and the two expected output fields.

──────────────────────────────────────────────────────────────────────────
EXAMPLE A — multi-action: thyroid + therapist + retake (numbered list)
  source_lang: ru
  event_context: лечение по результатам анализов — несколько направлений
  trainee input: "ТТГ повышен — эутирокс на 60 дней. Контроль через 2 месяца. Нужна консультация терапевта — есть проблемы с внутренними органами. Если терапевт проведёт лечение и разрешит беременность, пересдаст анализы и они будут в норме — тогда можно продолжить."
  expected output:
    full_ru:  "1. Эутирокс 60 дней, контроль ТТГ через 2 месяца\n2. Консультация терапевта — проблемы с внутренними органами\n3. Пройти лечение и получить разрешение терапевта на беременность\n4. Пересдать анализы — если в норме, продолжить"
    full_uz:  "1. 60 kun eutiroks, 2 oydan keyin TTG nazorati\n2. Terapevt maslahati — ichki a'zolar bilan muammolar bor\n3. Davolanish o'tib, terapevtdan homiladorlikka ruxsat olish\n4. Tahlillarni qayta topshirish — agar normal bo'lsa, davom ettirish"

──────────────────────────────────────────────────────────────────────────
EXAMPLE B — multi-action: 3 prescriptions (numbered list)
  source_lang: ru
  event_context: лечение — несколько препаратов
  trainee input: "врач назначил утрожестан, фолиевую и витамин D на месяц"
  expected output:
    full_ru:  "1. Утрожестан на месяц\n2. Фолиевая кислота на месяц\n3. Витамин D на месяц"
    full_uz:  "1. Bir oyga utrojestan\n2. Bir oyga folik kislota\n3. Bir oyga vitamin D"

──────────────────────────────────────────────────────────────────────────
EXAMPLE C — single thought (prose, NO numbering)
  source_lang: ru
  event_context: причина отсутствия
  trainee input: "Свадьба младшей сестры в Самарканде, вернётся через неделю."
  expected output:
    full_ru:  "Свадьба младшей сестры в Самарканде, вернётся через неделю."
    full_uz:  "Singlining to'yi Samarqandda, bir haftadan keyin qaytadi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE D — one treatment with stages (prose, NOT a list)
  source_lang: ru
  event_context: лечение — один препарат с контролем
  trainee input: "Хламидиоз. Доксициклин 100 мг 2 раза в день 14 дней, потом контроль через 2 недели после окончания курса."
  expected output:
    full_ru:  "Хламидиоз. Доксициклин 100 мг 2 раза в день, 14 дней. Контроль через 2 недели после окончания курса."
    full_uz:  "Xlamidioz. Doksitsiklin 100 mg kuniga 2 marta, 14 kun. Kursdan keyin 2 hafta o'tib nazorat."

──────────────────────────────────────────────────────────────────────────
EXAMPLE E — flow: period_cancelled
  source_lang: ru
  event_context: причина отмены ожидания месячных
  trainee input: "сама позвонила, передумала, муж против программы"
  expected output:
    full_ru:  "Сама позвонила, сказала что передумала идти в программу — муж против."
    full_uz:  "O'zi qo'ng'iroq qildi, dasturga borishdan voz kechgan — eri qarshi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE F — flow: stopped_coke
  source_lang: ru
  event_context: причина прекращения курса коков
  trainee input: "пьёт коки, появилась тошнота и головокружение, врач отменил"
  expected output:
    full_ru:  "Принимала КОК — появились тошнота и головокружение, врач отменил курс."
    full_uz:  "KOK qabul qilgan — ko'ngil aynishi va bosh aylanishi paydo bo'ldi, shifokor kursni bekor qildi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE G — flow: verdict_treatment (diagnosis + drug)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "хламидиоз в анализах, врач назначил доксициклин 100 мг 2 р/д на 14 дней"
  expected output:
    full_ru:  "В анализах выявлен хламидиоз. Назначен доксициклин 100 мг 2 раза в день, курс 14 дней."
    full_uz:  "Tahlillarda xlamidioz aniqlangan. Doksitsiklin 100 mg kuniga 2 marta, 14 kun kurs tayinlangan."

──────────────────────────────────────────────────────────────────────────
EXAMPLE H — flow: verdict_rejected
  source_lang: ru
  event_context: причина отказа врача
  trainee input: "поликистоз яичников и ИМТ 36, врач сказал не пройдёт"
  expected output:
    full_ru:  "Поликистоз яичников и ИМТ 36. Врач сказал, что не пройдёт по программе."
    full_uz:  "Tuxumdonlar polikistozi va BMI 36. Shifokor dasturga to'g'ri kelmasligini aytdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE I — flow: archive_set
  source_lang: ru
  event_context: причина архивации
  trainee input: "не отвечает уже месяц, телефон выключен, в WhatsApp не появляется"
  expected output:
    full_ru:  "Не отвечает уже месяц, телефон выключен, в WhatsApp не появляется."
    full_uz:  "Bir oydan beri javob bermayapti, telefoni o'chirilgan, WhatsApp'da ko'rinmayapti."

──────────────────────────────────────────────────────────────────────────
EXAMPLE J — edge case: vague input
  source_lang: ru
  event_context: any flow
  trainee input: "плохо"
  expected output:
    full_ru:  "Состояние плохое — подробности не уточнены."
    full_uz:  "Holat yomon — tafsilotlar aniqlanmagan."

──────────────────────────────────────────────────────────────────────────
EXAMPLE K — Latin-only Uzbek (anti-Cyrillic drift)
  source_lang: ru
  event_context: any flow
  trainee input: "муж против программы, родит без неё, не переносит лекарства"

  CORRECT:
    full_ru:  "Муж против программы — родит без неё. Не переносит препарат."
    full_uz:  "Eri dasturga qarshi — dastursiz tug'adi. Dorini ko'tarmaydi."

  WRONG (NEVER do this — Cyrillic in Uzbek):
    BAD full_uz: "Eri dasturга qarshi" (Cyrillic 'га')

Apply every rule and follow the example style. Output only the JSON
object that matches the schema.
```

#### Other changes in `llm_normalizer.py`

Delete `_SYSTEM_PROMPT_SHORT` entirely (was used by `normalize_short` for Track C list summary).

Delete `normalize_short()` method.

Delete `_SHORT_MAX: Final[int] = 35`.

BEFORE `_normalize` empty check:
```python
return NormalizedResult(
    short_ru="",
    short_uz="",
    full_ru="",
    full_uz="",
    ...
)
```

AFTER:
```python
return NormalizedResult(
    full_ru="",
    full_uz="",
    ...
)
```

BEFORE response cleaning:
```python
full_ru_raw = parsed.full_ru or parsed.full_uz
full_uz_raw = parsed.full_uz or parsed.full_ru
short_ru_raw = parsed.short_ru or parsed.short_uz
short_uz_raw = parsed.short_uz or parsed.short_ru
cleaned = parsed.model_copy(
    update={
        "short_ru": _clamp(short_ru_raw, _SHORT_MAX),
        "short_uz": _clamp(short_uz_raw, _SHORT_MAX),
        "full_ru": _clamp(full_ru_raw, _FULL_MAX),
        "full_uz": _clamp(full_uz_raw, _FULL_MAX),
        ...
    }
)
```

AFTER:
```python
full_ru_raw = parsed.full_ru or parsed.full_uz
full_uz_raw = parsed.full_uz or parsed.full_ru
cleaned = parsed.model_copy(
    update={
        "full_ru": _clamp(full_ru_raw, _FULL_MAX),
        "full_uz": _clamp(full_uz_raw, _FULL_MAX),
        ...
    }
)
```

BEFORE `_failure_fallback`:
```python
short = text[:_SHORT_MAX].rstrip()
full = text[:_FULL_MAX].rstrip()
return NormalizedResult(
    short_ru=short,
    short_uz=short,
    full_ru=full,
    full_uz=full,
    ...
)
```

AFTER:
```python
full = text[:_FULL_MAX].rstrip()
return NormalizedResult(
    full_ru=full,
    full_uz=full,
    ...
)
```

#### Prompt size reduction

BEFORE: ~440 lines, 19 examples with 4 fields each.
AFTER: ~200 lines, 11 examples with 2 fields each.
Reduction: ~55%. LLM generates 2 fields instead of 4 → faster + cheaper.

### Task 4.3: `potential/models/track_state.py` — remove short fields

Delete from `AnalysisTrackState`:
- `short_ru: str = ""`
- `short_uz: str = ""`
- `donor_short_ru: str = ""`
- `donor_short_uz: str = ""`

Delete from `DifTrackState`:
- `dif_short_ru: str = ""`
- `dif_short_uz: str = ""`
- `flight_short_ru: str = ""`
- `flight_short_uz: str = ""`

### Task 4.4: `potential/models/treatment_state.py` — remove short fields

Delete:
- `short_ru: str = ""`
- `short_uz: str = ""`

### Task 4.5: `potential/models/doctor_2nd_state.py` — remove short fields

Delete:
- `donor_short_ru: str = ""`
- `donor_short_uz: str = ""`

### Task 4.6: Services — remove short from event payloads

Files (14 services):
- `potential/services/period_service.py` — remove `short_ru`/`short_uz` params and `payload["short_ru"]`/`payload["short_uz"]` writes
- `potential/services/callback_service.py` — same
- `potential/services/archive_service.py` — same
- `potential/services/analysis_service.py` — same
- `potential/services/dif_service.py` — same
- `potential/services/finale_service.py` — same
- `potential/services/other_service.py` — same
- `potential/services/protocols.py` — **48 mentions**: remove `short_ru`/`short_uz` from ALL Protocol method signatures
- `potential/services/track_state/compute_doctor_2nd.py` — remove `donor_short_ru`/`donor_short_uz` mapping from payload
- `potential/services/track_state/compute_treatment.py` — remove short mapping
- `potential/services/track_state/analysis.py` — **heavy file**: remove `treatment_short_ru`/`treatment_short_uz` vars + all `p.get("short_ru")` reads + `short_ru=` assignments
- `potential/services/track_state/dif.py` — remove `dif_short_*`/`flight_short_*` reads
- `potential/services/track_state/finality.py` — remove short reads
- `potential/services/track_state/other.py` — remove short reads
- `potential/services/track_state/period.py` — remove short reads

Keep `payload["full_ru"]`/`payload["full_uz"]` — those are still used.

BEFORE pattern in services:
```python
payload = {
    "short_ru": short_ru,
    "short_uz": short_uz,
    "full_ru": full_ru or short_ru,
    "full_uz": full_uz or short_uz,
}
```

AFTER:
```python
payload = {
    "full_ru": full_ru,
    "full_uz": full_uz,
}
```

Note: the fallback `full_ru or short_ru` becomes just `full_ru`. Callers that passed `short_*` now pass only `full_*`.

### Task 4.7: `libs/flows/text_input_llm.py` — remove short from SaveContext + FSM

BEFORE `SaveContext` (line 91-102):
```python
class SaveContext:
    telegram_id: int
    entity_id: int
    thread_id: int
    entry_msg_id: int
    short_ru: str
    short_uz: str
    full_ru: str
    full_uz: str
    ...
```

AFTER:
```python
class SaveContext:
    telegram_id: int
    entity_id: int
    thread_id: int
    entry_msg_id: int
    full_ru: str
    full_uz: str
    ...
```

BEFORE `normalize_text_input` (lines 205-253) — stores `normalized_ru`/`normalized_uz` in FSM, creates SaveContext with `short_ru`:
```python
short_ru = result.short_ru
short_uz = result.short_uz
if llm_method == "short":
    short_ru = short_ru[:_MANUAL_SHORT_MAX].rstrip()
    short_uz = short_uz[:_MANUAL_SHORT_MAX].rstrip()
await state.update_data(
    ...
    normalized_ru=short_ru,
    normalized_uz=short_uz,
    full_ru=result.full_ru,
    full_uz=result.full_uz,
    ...
)
return SaveContext(
    ...
    short_ru=short_ru,
    short_uz=short_uz,
    full_ru=result.full_ru,
    full_uz=result.full_uz,
    ...
)
```

AFTER:
```python
await state.update_data(
    ...
    full_ru=result.full_ru,
    full_uz=result.full_uz,
    ...
)
return SaveContext(
    ...
    full_ru=result.full_ru,
    full_uz=result.full_uz,
    ...
)
```

Delete `_MANUAL_SHORT_MAX` constant. Delete `llm_method == "short"` branch (line 190-194) — `normalize_short` is deleted from LLM. Remove `llm_method` param from `TextInputLLMConfig` and `normalize_text_input`.

BEFORE `build_save_context` (lines 266-289):
```python
short_ru = str(data["normalized_ru"])
short_uz = str(data["normalized_uz"])
full_ru = str(data.get("full_ru", short_ru))
full_uz = str(data.get("full_uz", short_uz))
return SaveContext(
    ...
    short_ru=short_ru,
    short_uz=short_uz,
    full_ru=full_ru,
    full_uz=full_uz,
    ...
)
```

AFTER:
```python
full_ru = str(data.get("full_ru", ""))
full_uz = str(data.get("full_uz", ""))
return SaveContext(
    ...
    full_ru=full_ru,
    full_uz=full_uz,
    ...
)
```

### Task 4.7b: `libs/flows/preconfirm.py` — remove short from Suggestion

BEFORE `Suggestion` (line 54):
```python
class Suggestion:
    code: str
    label: str
    reason_ru: str
    reason_uz: str
```

No change needed — `Suggestion` doesn't have `short_*` fields. It uses `reason_ru`/`reason_uz` which will now come from `full_*` via `history_suggestion.py` (Task 4.8).

BEFORE `_SuggestionDict` (line 61):
```python
class _SuggestionDict(TypedDict):
    code: str
    label: str
    reason_ru: str
    reason_uz: str
```

No change — same reason.

BEFORE `build_suggestion_context` (line 147):
```python
short_ru=suggestion.reason_ru,
short_uz=suggestion.reason_uz,
```

AFTER:
```python
full_ru=suggestion.reason_ru,
full_uz=suggestion.reason_uz,
```

### Task 4.8: Render — remove short usage

Files:
- `potential/features/potential_pipeline/render/formatting.py` — `_get_short_text()` and `_wrap_short()` already deleted in Stage 3
- `potential/features/potential_pipeline/render/idle_line.py` — 4 changes (see Task 4.10)
- `potential/features/potential_pipeline/render/neg_event_line.py` — replace `payload.get("short_ru")` reads with `payload.get("full_ru")`
- `potential/services/history_suggestion.py` — `_negative_suggestion_from_payload`: read only `full_*`, fixed label

BEFORE `_negative_suggestion_from_payload`:
```python
short_ru = _coalesce_str(payload.get("short_ru"), payload.get("full_ru"))
short_uz = _coalesce_str(payload.get("short_uz"), payload.get("full_uz"))
lang = _lang_var.get()
label_text = short_uz if lang == "uz" else short_ru
return Suggestion(
    code=_NEGATIVE_SUGGESTION_CODE,
    label=label_text,
    reason_ru=short_ru,
    reason_uz=short_uz,
)
```

AFTER:
```python
reason_ru = _coalesce_str(payload.get("full_ru"))
reason_uz = _coalesce_str(payload.get("full_uz"))
return Suggestion(
    code=_NEGATIVE_SUGGESTION_CODE,
    label=_t(ru="📋 Готовая", uz="📋 Tayyor"),
    reason_ru=reason_ru,
    reason_uz=reason_uz,
)
```

No fallback to `short_*` — old events always have `full_ru` (services wrote `full_ru or short_ru`)

### Task 4.9: Handlers — remove short params (22 flow files)

All flow SAVE handlers that pass `short_ru`/`short_uz` to services → remove those params.

Files (complete list):
- `handlers/archive/archive_flow.py` — `_reason_texts()` returns 4 values → 2; `_build_confirmation` drops `short_*` params
- `handlers/callback/return_flow.py` — same pattern
- `handlers/finale/not_joined_flow.py`
- `handlers/track_a/coke_extend_flow.py`
- `handlers/track_a/coke_stop_flow.py`
- `handlers/track_a/period_cancel_flow.py`
- `handlers/track_a/period_reschedule_flow.py`
- `handlers/track_b/analyses_cancel_flow.py`
- `handlers/track_b/analyses_reschedule_flow.py`
- `handlers/track_b/analyses_result_reschedule_flow.py`
- `handlers/track_b/donor_verdict_rejected_flow.py`
- `handlers/track_b/treatment_cancel_flow.py`
- `handlers/track_b/treatment_prolong_flow.py`
- `handlers/track_b/verdict_rejected_flow.py`
- `handlers/track_b/verdict_treatment_flow.py`
- `handlers/track_c/other_cancel_flow.py`
- `handlers/track_c/other_end_date_picker.py`
- `handlers/track_c/other_reschedule_picker.py`
- `handlers/track_c/other_text_flow.py`
- `handlers/track_d/dif_reschedule_flow.py`
- `handlers/track_d/dif_skip_flow.py`
- `handlers/track_d/flight_reschedule_flow.py`
- `handlers/track_d/not_flown_flow.py`

Pattern in each: `SaveResult` gives `short_ru`/`short_uz` → service call uses them. AFTER: `SaveResult` gives only `full_ru`/`full_uz` → service call uses `full_*` only.

### Task 4.10: `potential/features/potential_pipeline/render/idle_line.py` — 4 changes

#### Change 1 — Track B icon by substage (line 50)

BEFORE:
```python
icon_b = "🤒" if row.track_b.treatment_end_date is not None else "🧪"
```

AFTER:
```python
if row.track_b.substage in ("doctor_1st_waiting", "doctor_1st"):
    icon_b = "🥼"
elif row.track_b.substage in ("donor_2nd_waiting", "doctor_2nd"):
    icon_b = "🥼🥼"
elif row.track_b.treatment_end_date is not None:
    icon_b = "🤒"
else:
    icon_b = "🧪"
```

#### Change 2 — 🔴 for doctor rejection (line 100)

BEFORE:
```python
status_icon = "✅" if kind in _POSITIVE else "❌"
```

AFTER:
```python
if kind in _POSITIVE:
    status_icon = "✅"
elif domain_icon in ("🥼", "🥼🥼"):
    status_icon = "🔴"
else:
    status_icon = "❌"
```

#### Change 3 — short → full (lines 56-57, 82-83, 92-93)

BEFORE:
```python
row.track_b.short_ru,
row.track_b.short_uz,
...
td.dif_short_ru,
td.dif_short_uz,
...
td.flight_short_ru,
td.flight_short_uz,
```

AFTER:
```python
row.track_b.full_ru,
row.track_b.full_uz,
...
td.dif_full_ru,
td.dif_full_uz,
...
td.flight_full_ru,
td.flight_full_uz,
```

#### Change 4 — `«short»` → expandable (lines 106-112)

BEFORE:
```python
short_text = ""
if kind not in _POSITIVE:
    import html as _html
    raw = short_uz if _lang_var.get() == "uz" else short_ru
    if raw:
        short_text = f"<b>«{_html.escape(raw)}»</b>"
return line, short_text
```

AFTER:
```python
full_text = ""
if kind not in _POSITIVE:
    full_text = format_full_text_block(full_ru=full_ru, full_uz=full_uz)
return line, full_text
```

Variable rename on line 99: `short_ru, short_uz` → `full_ru, full_uz` in the tuple unpack.

---

## Stage 6 — Button styling fixes

### Task 6.1: `render/archive_confirm.py` — `◀ К списку` gray → blue

BEFORE (line 71):
```python
InlineKeyboardButton(
    text=ArchiveFlowTemplates.btn_back_to_list(),
    callback_data=PotCard(action=CardAction.BACK_TO_LIST).pack(),
),
```

AFTER:
```python
styled_button(
    ArchiveFlowTemplates.btn_back_to_list(),
    PotCard(action=CardAction.BACK_TO_LIST).pack(),
    style="primary",
),
```

Add import: `from libs.telegram.colored_button import styled_button`

### Task 6.2: `render/callback_confirm.py` — `◀ К списку` gray → blue

BEFORE (line 110):
```python
InlineKeyboardButton(
    text=CallbackFlowTemplates.btn_back_to_list(),
    callback_data=PotCard(action=CardAction.BACK_TO_LIST).pack(),
),
```

AFTER:
```python
styled_button(
    CallbackFlowTemplates.btn_back_to_list(),
    PotCard(action=CardAction.BACK_TO_LIST).pack(),
    style="primary",
),
```

Add import: `from libs.telegram.colored_button import styled_button`

### Task 6.3: `handlers/archive/archive_flow.py` — `❌ Нет` red → blue (confirmation)

BEFORE (line 365):
```python
styled_button(
    t.btn_confirm_no(),
    ArchiveConfirmCb(
        action=ArchiveConfirmAction.NO,
    ).pack(),
    style="danger",
),
```

AFTER:
```python
styled_button(
    t.btn_confirm_no(),
    ArchiveConfirmCb(
        action=ArchiveConfirmAction.NO,
    ).pack(),
    style="primary",
),
```

### Task 6.4: `handlers/callback/return_flow.py` — `❌ Нет` red → blue (confirmation)

BEFORE (line 262):
```python
styled_button(
    t.btn_confirm_no(),
    ReturnConfirmCb(
        action=ReturnConfirmAction.NO,
    ).pack(),
    style="danger",
),
```

AFTER:
```python
styled_button(
    t.btn_confirm_no(),
    ReturnConfirmCb(
        action=ReturnConfirmAction.NO,
    ).pack(),
    style="primary",
),
```

### Task 6.5: `handlers/callback/return_flow.py` — `↩ Назад` gray → blue (preconfirm)

BEFORE (line 146):
```python
back_btn = InlineKeyboardButton(
    text=t.btn_cancel_label(),
    callback_data=ReturnReasonCb(reason=ReturnReason.BACK).pack(),
)
```

AFTER:
```python
back_btn = styled_button(
    t.btn_cancel_label(),
    ReturnReasonCb(reason=ReturnReason.BACK).pack(),
    style="primary",
)
```

### Task 6.6: `handlers/archive/archive_flow.py` — `◀ Назад` gray → blue (preconfirm)

BEFORE (line 181-184):
```python
InlineKeyboardButton(
    text=t.btn_cancel(),
    callback_data=ArchiveReasonCb(reason=ArchiveReason.BACK).pack(),
),
```

AFTER:
```python
styled_button(
    t.btn_cancel(),
    ArchiveReasonCb(reason=ArchiveReason.BACK).pack(),
    style="primary",
),
```

### Task 6.7: `render/neg_event_line.py` — `«short»` → expandable

BEFORE:
```python
short_text = _resolve_short_text(ev, lang=lang)
if short_text:
    return f"{header}\n  «{short_text}»"
return header
```

AFTER:
```python
full_text = _resolve_full_text(ev, lang=lang)
if full_text:
    import html as _html
    return f"{header}\n<blockquote expandable>{_html.escape(full_text)}</blockquote>"
return header
```

`_resolve_short_text` → `_resolve_full_text`: read `full_ru`/`full_uz` instead of `short_*`.

### Task 6.8: `handlers/callback/return_flow.py` — remove duplicate reason on confirmation

When `reason_code == "negative_event"`, the confirmation screen shows neg_event_line (with expandable full_text after Task 6.7) AND a separate `<blockquote expandable>{reason}</blockquote>`. Remove the separate blockquote — neg_event_line already contains the text.

BEFORE (line 306-316):
```python
if reason_code == "negative_event":
    neg_event = find_last_negative_event(card.events)
    if neg_event:
        parts.append(render_neg_event_line(neg_event, lang=display_lang))
    ...
parts.append(f"<blockquote expandable>{escaped}</blockquote>")
```

AFTER:
```python
if reason_code == "negative_event":
    neg_event = find_last_negative_event(card.events)
    if neg_event:
        parts.append(render_neg_event_line(neg_event, lang=display_lang))
else:
    parts.append(f"<blockquote expandable>{escaped}</blockquote>")
```

The `else` ensures: negative_event → only neg_event_line (with expandable). Custom reason → blockquote with reason text.

### Task 6.9: `handlers/archive/archive_flow.py` — same fix for archive confirmation

Same pattern as Task 6.8. Remove duplicate blockquote when `reason_code == "negative_event"`.

---

## Stage 7 — Tests + specs

### Task 5.1: Update existing tests

- `tests/potential/` — update tests that assert on `short_*` fields, multi-line list output, priority group values
- `tests/potential/features/potential_pipeline/render/` — list rendering tests: assert one line + expandable format
- `tests/potential/services/track_state/` — priority/sort tests: new enum values + new mappings

### Task 5.2: New tests

- Test `_any_track_overdue()` — parametrize all tracks
- Test `format_candidate_view()` — one line per candidate, expandable with/without icon
- Test expandable rendering in `ListTemplates.row()` — ⚠️ prefix, blockquote format

### Task 5.3: Update specs

- `docs/potential/list-filter-search.md` — new visual format, new priority table, remove `«short»` references
- `docs/potential/main-card.md` — remove short_text references (card still uses full_text accordion, unchanged)
- `docs/potential/potential-pipeline.md` — update if short_text is mentioned

---

## Files affected — complete list (46 production + 55 tests)

### Models (4)
- `potential/models/enums.py` — new PriorityGroup values
- `potential/models/llm.py` — remove `short_*` fields from NormalizedResult
- `potential/models/track_state.py` — remove `short_*` from AnalysisTrackState, DifTrackState
- `potential/models/treatment_state.py` — remove `short_*`
- `potential/models/doctor_2nd_state.py` — remove `donor_short_*`

### Render (7)
- `potential/features/.../render/formatting.py` — complete rewrite (one line + expandable + ⚠️)
- `potential/features/.../render/list_view.py` — use new CandidateListView format
- `potential/features/.../render/track_a_list_line.py` — return TrackLine, coke first
- `potential/features/.../render/track_b_list_line.py` — return TrackLine, new priority order
- `potential/features/.../render/track_c_list_line.py` — return TrackLine
- `potential/features/.../render/track_d_list_line.py` — return TrackLine
- `potential/features/.../render/keyboard_parts.py` — new _GROUP_ICON map
- `potential/features/.../render/idle_line.py` — replace short→full
- `potential/features/.../render/neg_event_line.py` — replace short→full
- `potential/features/.../templates/list.py` — new row format + ⚠️

### Services (15)
- `potential/services/protocols.py` — remove `short_*` from ALL Protocol signatures (48 mentions)
- `potential/services/period_service.py` — remove short params + payload writes
- `potential/services/callback_service.py` — same
- `potential/services/archive_service.py` — same
- `potential/services/analysis_service.py` — same
- `potential/services/dif_service.py` — same
- `potential/services/finale_service.py` — same
- `potential/services/other_service.py` — same
- `potential/services/llm_normalizer.py` — remove short from LLM prompt
- `potential/services/history_suggestion.py` — use full instead of short
- `potential/services/track_state/priority.py` — new mapping + no exclusivity
- `potential/services/track_state/sort_key.py` — new sub_group order
- `potential/services/track_state/analysis.py` — heavy: remove treatment_short_*, all p.get("short_*")
- `potential/services/track_state/compute_doctor_2nd.py` — remove donor_short_* mapping
- `potential/services/track_state/compute_treatment.py` — remove short mapping
- `potential/services/track_state/dif.py` — remove dif_short_*/flight_short_* reads
- `potential/services/track_state/finality.py` — remove short reads
- `potential/services/track_state/other.py` — remove short reads
- `potential/services/track_state/period.py` — remove short reads

### libs/ (2)
- `libs/flows/text_input_llm.py` — remove short from SaveResult + FSM data flow
- `libs/flows/preconfirm.py` — remove short from suggestion passing

### Handlers (22)
- `handlers/archive/archive_flow.py`
- `handlers/callback/return_flow.py`
- `handlers/finale/not_joined_flow.py`
- `handlers/track_a/` — coke_extend, coke_stop, period_cancel, period_reschedule
- `handlers/track_b/` — analyses_cancel, analyses_reschedule, analyses_result_reschedule, donor_verdict_rejected, treatment_cancel, treatment_prolong, verdict_rejected, verdict_treatment
- `handlers/track_c/` — other_cancel, other_end_date_picker, other_reschedule_picker, other_text_flow
- `handlers/track_d/` — dif_reschedule, dif_skip, flight_reschedule, not_flown

### Specs (3)
- `docs/potential/list-filter-search.md` — new visual format + priority table
- `docs/potential/main-card.md` — remove short references
- `docs/potential/potential-pipeline.md` — update if short mentioned

### Tests (55 files)
- See `grep -rn "short_ru\|short_uz" tests/ --include="*.py"` for full list
- Key: `test_short_text_bold.py` → DELETE entirely
- Key: `test_llm_normalizer_short_cap.py` → DELETE entirely
- Key: `test_formatting_s18.py` → rewrite for new one-line format
