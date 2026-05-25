# Track Actions

The `event_context` field tells you what action the manager is performing. Use it to understand the tone and expected content of the normalized text.

## Track A — Menstrual Cycle & Contraceptives

| event_context | Meaning |
|---|---|
| причина отмены ожидания месячных | Why the woman cancelled waiting for her menstrual cycle |
| причина переноса месячных | Why the menstrual cycle appointment was rescheduled |
| причина прекращения курса коков | Why the contraceptive (KOK) course was stopped |
| причина продления коков | Why the contraceptive course was extended |

## Track B — Medical Tests & Treatment

| event_context | Meaning |
|---|---|
| лечение по результатам анализов | Doctor prescribed treatment after test results |
| причина отказа врача | Doctor rejected the woman (not suitable for program) |
| изменение лечения | Treatment was modified or extended |
| причина отмены лечения | Why treatment was cancelled |
| причина переноса анализов | Why analysis appointment was rescheduled |
| причина неявки на анализы | Why the woman missed the analysis appointment |
| причина переноса повторных анализов | Why the repeat analysis was rescheduled |
| причина отказа 2-го врача | Second doctor rejected the woman |

## Track C — Other Blockers

| event_context | Meaning |
|---|---|
| что мешает пройти программу | What prevents the woman from proceeding with the program right now |
| причина отмены Другое | Why the "Other" blocker status was cancelled |
| причина переноса Другое | Why the "Other" blocker appointment was rescheduled |

## Track D — DIF Injection & Flight

| event_context | Meaning |
|---|---|
| причина переноса ДИФ | Why the Diferelin injection was rescheduled |
| причина отмены ДИФ | Why the Diferelin injection was cancelled |
| причина переноса вылета | Why the flight was rescheduled |
| причина отмены вылета | Why the flight was cancelled |

## Terminal Actions

| event_context | Meaning |
|---|---|
| причина архивации | Why the woman was moved to archive |
| причина возврата в обзвон | Why the woman was returned to the call queue |
