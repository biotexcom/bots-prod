# Phase S43 — emoji context indicators on flow prompts (design)

## Goal

Add track emoji to «Введите текст...» and «Выбери дату» prompts so the manager always knows which track the screen belongs to.

## Rule

Emoji ALWAYS shown — static, no conditions, no DB queries.

## Emoji mapping

| Track | Emoji | LLM prompt | Calendar prompt |
|---|---|---|---|
| Analyses | 🧪 | `«🧪 Введите текст...»` | `«🧪 Выбери дату»` |
| Doctor 1st | 🥼 | `«🥼 Введите текст...»` | `«🥼 Выбери дату»` |
| Doctor 2nd | 🥼🥼 | — | `«🥼🥼 Выбери дату»` |
| Doctor rejected | 🔴 🥼 | `«🔴 🥼 Введите текст...»` | `«🔴 🥼 Выбери дату»` |
| Treatment | 🤒 | `«🤒 Введите текст...»` | `«🤒 Выбери дату»` |
| Period | 🌙 | `«🌙 Введите текст...»` | `«🌙 Выбери дату»` |
| Coke | 💊 | `«💊 Введите текст...»` | `«💊 Выбери дату»` |
| Other | 📋 | `«📋 Введите текст...»` | `«📋 Выбери дату»` |
| DIF | 💉 | `«💉 Введите текст...»` | `«💉 Выбери дату»` |
| Flight | ✈️ | `«✈️ Введите текст...»` | `«✈️ Выбери дату»` |
| Archive | 📦 | `«📦 Введите текст...»` | — |
| Return to queue | ↩️ | `«↩️ Введите текст...»` | — |
| Finale (joined) | ✈️ | — | `«✈️ Выбери дату»` |
| Finale (not joined) | ✈️ | `«✈️ Введите текст...»` | `«✈️ Выбери дату»` |

## Implementation approach — static prompts, no framework changes

Each flow replaces `prompt_text=flow_prompt_text_input` (LLM) or `title_text=...` (calendar) with a per-track static prompt function. No `dynamic_prompt`, no DB queries, no framework changes.

### Template helpers (`libs/templates/flows.py`)

Add per-track prompt functions:

```python
def flow_prompt_analyses(tid: int, eid: int, lang: str) -> str:
    return _t(ru="«🧪 Введите текст...»", uz="«🧪 Matn kiriting...»")

def flow_prompt_doctor(tid: int, eid: int, lang: str) -> str:
    return _t(ru="«🥼 Введите текст...»", uz="«🥼 Matn kiriting...»")

def flow_prompt_treatment(tid: int, eid: int, lang: str) -> str:
    return _t(ru="«🤒 Введите текст...»", uz="«🤒 Matn kiriting...»")

# ... same pattern for all tracks
```

And per-track date picker prompts in `FlowPrompts`:

```python
@staticmethod
def date_picker_analyses() -> str:
    return _t(ru="«🧪 Выбери дату»", uz="«🧪 Sanani tanlang»")

@staticmethod
def date_picker_doctor() -> str:
    return _t(ru="«🥼 Выбери дату»", uz="«🥼 Sanani tanlang»")

# ... same pattern for all tracks
```

### Flow file changes — one-line replacement per flow

**LLM flows** — replace `prompt_text=flow_prompt_text_input` with per-track function:

```python
# BEFORE
config = TextInputLLMConfig(
    ...
    prompt_text=flow_prompt_text_input,
    ...
)

# AFTER
config = TextInputLLMConfig(
    ...
    prompt_text=flow_prompt_analyses,
    ...
)
```

**Calendar flows** — replace `FlowPrompts.date_picker()` with per-track method in `title_text` or in `show_stage2_calendar` callers.

### Full file list

**Track A (🌙/💊):**

| File | Type | Emoji |
|---|---|---|
| `track_a/period_cancel_flow.py` | LLM+cal | 🌙 |
| `track_a/period_reschedule_flow.py` | LLM+cal | 🌙 |
| `track_a/period_started_picker.py` | cal | 🌙 |
| `track_a/period_waiting_picker.py` | cal | 🌙 |
| `track_a/coke_extend_flow.py` | LLM+cal | 💊 |
| `track_a/coke_finish_picker.py` | cal | 💊 |
| `track_a/coke_start_picker.py` | cal | 💊 |
| `track_a/coke_stop_flow.py` | LLM+cal | 💊 |

**Track B (🧪/🥼/🤒):**

| File | Type | Emoji |
|---|---|---|
| `track_b/analyses_cancel_flow.py` | LLM+cal | 🧪 |
| `track_b/analyses_picker.py` | cal | 🧪 |
| `track_b/analyses_reschedule_flow.py` | LLM+cal | 🧪 |
| `track_b/analyses_submit.py` | cal | 🧪 |
| `track_b/doctor_1st_entry_picker.py` | cal | 🥼 |
| `track_b/doctor_2nd_entry_picker.py` | cal | 🥼🥼 |
| `track_b/donor_verdict_ok.py` | cal | 🥼🥼 |
| `track_b/donor_verdict_rejected_flow.py` | LLM+cal | 🔴 🥼 |
| `track_b/treatment_cancel_flow.py` | LLM+cal | 🤒 |
| `track_b/treatment_done_picker.py` | cal | 🤒 |
| `track_b/treatment_prolong_flow.py` | LLM+cal | 🤒 |
| `track_b/verdict_ok.py` | cal | 🥼 |
| `track_b/verdict_rejected_flow.py` | LLM+cal | 🔴 🥼 |
| `track_b/verdict_treatment_flow.py` | LLM+cal | 🤒 |

**Track C (📋):**

| File | Type | Emoji |
|---|---|---|
| `track_c/other_text_flow.py` | LLM | 📋 |
| `track_c/other_cancel_flow.py` | LLM+cal | 📋 |
| `track_c/other_complete.py` | cal | 📋 |
| `track_c/other_reschedule_picker.py` | LLM+cal | 📋 |

**Track D (💉/✈️):**

| File | Type | Emoji |
|---|---|---|
| `track_d/dif_entry_picker.py` | cal | 💉 |
| `track_d/dif_ok_picker.py` | cal | 💉 |
| `track_d/dif_reschedule_flow.py` | LLM+cal | 💉 |
| `track_d/dif_skip_flow.py` | LLM+cal | 💉 |
| `track_d/flight_entry_picker.py` | cal | ✈️ |
| `track_d/flight_reschedule_flow.py` | LLM+cal | ✈️ |
| `track_d/fly_ok_picker.py` | cal | ✈️ |
| `track_d/not_flown_flow.py` | LLM+cal | ✈️ |

**Non-track flows:**

| File | Type | Emoji |
|---|---|---|
| `archive/archive_flow.py` | LLM | 📦 |
| `callback/return_flow.py` | LLM | ↩️ |
| `finale/joined_handler.py` | cal | ✈️ |
| `finale/not_joined_flow.py` | LLM+cal | ✈️ |

### `show_stage2_calendar` — prompt parameter

`show_stage2_calendar` (`flow_screen.py:153`) currently hardcodes `FlowPrompts.date_picker()`:

```python
text = f"{header_block}\n\n{FlowPrompts.date_picker()}"
```

Add optional `date_prompt: str | None = None` parameter:

```python
text = f"{header_block}\n\n{date_prompt or FlowPrompts.date_picker()}"
```

Compound flows pass their per-track date prompt. No framework change — just one optional parameter.

### `flow_prompt_text_input` — drift-lock update

`test_unified_prompt_drift.py` currently asserts all LLM flows use `flow_prompt_text_input`. After S43, each flow uses its own per-track prompt. Update the drift-lock to verify each flow uses a prompt from the approved set (`flow_prompt_analyses`, `flow_prompt_doctor`, etc.).

## Files affected

| File | Change |
|---|---|
| `libs/templates/flows.py` | Add ~12 per-track prompt functions (LLM + calendar) |
| `potential/features/potential_pipeline/render/flow_screen.py` | Add `date_prompt` param to `show_stage2_calendar` |
| 39 flow files (see tables above) | Replace generic prompt with per-track prompt |
| `tests/.../test_unified_prompt_drift.py` | Update drift-lock for new prompt functions |
