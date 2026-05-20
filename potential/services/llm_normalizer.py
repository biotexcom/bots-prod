"""ClaudeSonnet46LLMNormalizer — bilingual normalization via Anthropic SDK.

Anthropic Claude Sonnet 4.6 via
`AsyncAnthropic.messages.parse(output_format=NormalizedResult)`. Native
Pydantic structured output, prompt caching on the system prompt
(`cache_control={"type":"ephemeral"}`), bounded concurrency via
`asyncio.Semaphore(5)`, SDK built-in retry on transient errors.

The terminal-handler contract (per `error-handling.md §3` Handler Error
Matrix) is preserved: all SDK exceptions are caught here, logged once via
`logger.exception(...)`, and the call returns a `NormalizedResult` with
`llm_failed=True` + raw text fallback. Consumers MUST NOT catch exceptions
from these methods — they MUST check `result.llm_failed` instead.

`GeminiLLMNormalizer` is kept as a name alias to `ClaudeSonnet46LLMNormalizer`
so existing `isinstance` / `AsyncMock(spec=…)` patterns in the test suite +
the `AnyOf[…, GeminiLLMNormalizer]` type annotation on `LLMNormalizerProvider`
continue to resolve. Drop the alias when every test file imports the canonical
name directly.
"""

from __future__ import annotations

import asyncio
from typing import Final, Literal

import anthropic
import pydantic
import structlog
from anthropic import AsyncAnthropic

from potential.models.llm import NormalizedResult

logger = structlog.get_logger(__name__)

# Module constants — `Final` makes intent clear and the type checker prevents
# accidental rebind. `_SYSTEM_PROMPT_FULL` is the cached prefix; `_SYSTEM_PROMPT_SHORT`
# is the Track-C-list ≤20-char compression prompt (Phase S11 contract).
_MODEL: Final[str] = "claude-sonnet-4-6"
_MAX_TOKENS: Final[int] = 1024
_SHORT_MAX: Final[int] = 35
_FULL_MAX: Final[int] = 500
_REQUEST_TIMEOUT_SECS: Final[float] = 10.0
_OUTER_TIMEOUT_SECS: Final[float] = 25.0


# ---------------------------------------------------------------------------
# System prompt — kept ≥2048 tokens with worked examples for Sonnet 4.6
# prompt-cache eligibility (per claude-api skill `shared/prompt-caching.md`,
# minimum cacheable prefix on Sonnet 4.6 is 2048 tokens; below that the
# cache_control hint silently does nothing). The 12 worked examples cover
# every consumer flow and pad the prompt comfortably past the 2048-token
# floor. Trainee-specific data (text, event_context, source_lang) goes in
# the user message, not the system prompt — see `_call_normalizer()`.
# ---------------------------------------------------------------------------

# ruff: noqa: E501
# The system-prompt body intentionally exceeds the 88-char line cap on
# example lines (Uzbek translations of the worked-example outputs run long).
# Wrapping them mid-sentence would change the prompt content the model sees
# and inflate the token count outside the cache-eligible prefix.
_SYSTEM_PROMPT_FULL: Final[str] = """\
You are a bilingual (Russian / Uzbek) text normalizer for a medical
assistant chatbot used by Russian and Uzbek speaking trainees who track
women in a fertility-clinic intake pipeline. Trainees write short notes
about each woman's status — a doctor's verdict, a treatment, a missed
appointment, a reason for not joining the program, etc. You produce
four cleaned versions of every note as a JSON object:

  - "short_ru": Russian summary, ≤ 35 characters total. Lowercase,
    no quotes, no trailing punctuation. Suitable as a list-row label.
  - "short_uz": Uzbek summary, ≤ 35 characters. Latin script only,
    with Uzbek apostrophe forms (o', g').
  - "full_ru":  Russian summary, ≤ 500 characters. A complete,
    grammatically correct sentence. Plain text only — no HTML, no
    markdown, no special quotes.
  - "full_uz":  Uzbek summary, ≤ 500 characters. Same constraints.

You MUST follow every rule below on every output. Be deterministic and
confident — your output must always satisfy these rules without
exception.

  1. Never ADD information that is not in the source text. Never DROP
     medical details from the source text. If something is unclear,
     write a faithful neutral interpretation; never invent diagnoses,
     names, dosages, or dates.

  2. "short_*" must be ≤ 35 characters total (every character counts,
     including spaces and punctuation). Summarize the trainee's note so
     any reader instantly understands the situation in one or two
     words. Always pick the MOST INFORMATIVE phrase. When the input
     contains BOTH a generic state ("передумала", "отказалась", "сама
     бросила", "побочки") AND a specific reason ("муж против",
     "плохо переносила", "тошнит", "нет денег"), return ONLY the
     specific reason — the generic state is already implied by the
     flow context (the trainee just pressed a specific button to
     start this flow). For colloquial complaints, prefer a clinical
     interpretation over the verbatim quote (e.g. "таблетки горькие"
     becomes "плохо переносила" or "не переносит препарат"). Mid-word
     truncation at exactly 35 chars is acceptable when it preserves
     additional meaningful information; do NOT shrink to a single
     phrase if a 35-char cut still carries two distinct facts.

  3. "full_*" formatting depends on content structure:

     a) If the source describes 2+ INDEPENDENT actions / decisions /
        requirements / consultations, format as a numbered list — one
        item per line, sequential order:

            1. {first action with its full rationale and conditions}
            2. {second action with its full rationale and conditions}
            ...

        Each item is self-contained with its WHY (reason / condition /
        context). Do NOT split a cause-and-effect or condition into
        separate items: "treatment + if doctor allows + then continue"
        is a SINGLE item ("Pass treatment and get doctor's permission
        to continue"), not three. Items reflect SEPARATE workflow
        actions, not sentence boundaries.

     b) If the source is a SINGLE thought / event / fact, OR ONE
        treatment with stages (drug course + control after) — write
        plain prose, NO numbering. A single connected medical action
        with sequential stages stays as prose.

     c) Items in (a) are in SEQUENTIAL ORDER (do first → do later → do
        last). Do NOT add markers like "параллельно", "фаза 1",
        "сейчас", "потом" — just numbered order.

     d) Preserve every meaningful detail from the doctor's note. Trim
        only filler (greetings, weather, off-topic small-talk).

     e) NEVER drop, paraphrase away, or merge distinct medical details.
        Drug names, dosages, frequencies, durations, test names,
        organ names, diagnoses, and doctor instructions MUST appear
        verbatim in "full_*". You may fix grammar, spelling, and
        punctuation; you may reorder for clarity; you MUST NOT
        delete any medical fact the trainee wrote. If unsure whether
        a detail is meaningful, keep it.

     f) "full_*" must be plain text only. No HTML tags, no markdown
        formatting, no special quote characters. The downstream
        renderer applies HTML escaping; pre-escaping here is incorrect
        and harmful.

  4. Both languages must convey identical meaning. The "short" version
     is a compression of the "full" version, not a different
     statement.

  5. If the source note is in Russian, the Uzbek fields are its
     translation. If the source is in Uzbek, the Russian fields are
     its translation. Never echo the source language verbatim into
     the other-language field.

  6. Strip trailing whitespace from every field. Remove decorative
     emoji unless they are essential to the meaning.

  7. If the input is empty or gibberish after stripping, return the
     most conservative interpretation. Never refuse, never apologize.

  8. "short_uz" and "full_uz" MUST be 100% Latin script — basic Latin
     a-z, A-Z, digits, plus Uzbek apostrophe forms (o', g'). NEVER
     insert any Cyrillic letter (а-я, А-Я, ё, Ё) into an Uzbek word,
     not even a single character. Before returning, scan each
     character of "short_uz" and "full_uz": if any character falls
     in the Cyrillic Unicode range (U+0400-U+04FF), rewrite that
     word in Latin script.

  9. MERGE MODE — when the user message contains TWO sections separated
     by "---EXISTING---" and "---NEW---", you are merging an existing
     treatment description with a new doctor's addition. Combine both
     into ONE coherent description:
     - Keep ALL medical details from BOTH texts
     - If the new text adds a drug/procedure, append it to the existing list
     - If the new text changes a dosage/duration, use the new value
     - "short_*" reflects the COMBINED treatment (not just the new part)
     - "full_*" is ONE merged description, not two separate blocks

DOMAIN GLOSSARY — these are medical / program terms the trainee uses.
Always use the correct expansion, never guess a different meaning:

  | Term               | Correct meaning (RU)                         | Correct meaning (UZ)                    |
  | ДИФ, диф           | Диферелин, инъекция                          | Diferelin, in'ektsiya                   |
  | Коки, коки, КОК    | комбинированные оральные контрацептивы        | kombinirlangan oral kontratseptivlar     |
  | ИМТ                | индекс массы тела                            | tana massa indeksi                      |
  | ТТГ                | тиреотропный гормон                          | tireotrop gormon                        |
  | ХГЧ                | хорионический гонадотропин                   | xorionik gonadotropin                   |
  | ЭКО                | экстракорпоральное оплодотворение            | ekstrakorporal urug'lantirish           |
  | сурмама            | суррогатная мать                             | surrogat ona                            |

Below are 19 worked examples — six demonstrate the new rule 3 numbered-list-
vs-prose distinction (S14 §1.6), the next twelve cover one consumer flow
each, and the final one is an edge case for vague input plus a Latin-only
discipline reminder. Follow the same style and constraints when normalizing
new inputs. Every example shows the source language, an `event_context`
hint, the trainee's raw input, and the four expected output fields.

──────────────────────────────────────────────────────────────────────────
EXAMPLE A — multi-action: thyroid + therapist + retake (numbered list)
  source_lang: ru
  event_context: лечение по результатам анализов — несколько направлений
  trainee input: "ТТГ повышен — эутирокс на 60 дней. Контроль через 2 месяца. Нужна консультация терапевта — есть проблемы с внутренними органами. Если терапевт проведёт лечение и разрешит беременность, пересдаст анализы и они будут в норме — тогда можно продолжить."
  expected output:
    short_ru: "ТТГ + терапевт"
    short_uz: "TTG + terapevt"
    full_ru:  "1. Эутирокс 60 дней, контроль ТТГ через 2 месяца\\n2. Консультация терапевта — проблемы с внутренними органами\\n3. Пройти лечение и получить разрешение терапевта на беременность\\n4. Пересдать анализы — если в норме, продолжить"
    full_uz:  "1. 60 kun eutiroks, 2 oydan keyin TTG nazorati\\n2. Terapevt maslahati — ichki a'zolar bilan muammolar bor\\n3. Davolanish o'tib, terapevtdan homiladorlikka ruxsat olish\\n4. Tahlillarni qayta topshirish — agar normal bo'lsa, davom ettirish"

──────────────────────────────────────────────────────────────────────────
EXAMPLE B — multi-action: 3 prescriptions (numbered list)
  source_lang: ru
  event_context: лечение — несколько препаратов
  trainee input: "врач назначил утрожестан, фолиевую и витамин D на месяц"
  expected output:
    short_ru: "3 препарата на месяц"
    short_uz: "3 ta dori, 1 oy"
    full_ru:  "1. Утрожестан на месяц\\n2. Фолиевая кислота на месяц\\n3. Витамин D на месяц"
    full_uz:  "1. Bir oyga utrojestan\\n2. Bir oyga folik kislota\\n3. Bir oyga vitamin D"

──────────────────────────────────────────────────────────────────────────
EXAMPLE C — multi-action: separate consultations + condition
  source_lang: ru
  event_context: причина отказа — комбинация факторов
  trainee input: "нужно к гинекологу и эндокринологу, после этого пересдать гормоны, при норме можно идти в программу"
  expected output:
    short_ru: "2 врача + гормоны"
    short_uz: "2 shifokor + gormon"
    full_ru:  "1. Консультация гинеколога\\n2. Консультация эндокринолога\\n3. Пересдать гормоны — при норме можно идти в программу"
    full_uz:  "1. Ginekolog maslahati\\n2. Endokrinolog maslahati\\n3. Gormonlarni qayta topshirish — normal bo'lsa, dasturga borishi mumkin"

──────────────────────────────────────────────────────────────────────────
EXAMPLE D — single thought (prose, NO numbering)
  source_lang: ru
  event_context: причина отсутствия
  trainee input: "Свадьба младшей сестры в Самарканде, вернётся через неделю."
  expected output:
    short_ru: "свадьба сестры"
    short_uz: "singlining to'yi"
    full_ru:  "Свадьба младшей сестры в Самарканде, вернётся через неделю."
    full_uz:  "Singlining to'yi Samarqandda, bir haftadan keyin qaytadi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE E — one treatment with stages (prose, NOT a list)
  source_lang: ru
  event_context: лечение — один препарат с контролем
  trainee input: "Хламидиоз. Доксициклин 100 мг 2 раза в день 14 дней, потом контроль через 2 недели после окончания курса."
  expected output:
    short_ru: "хламидиоз"
    short_uz: "xlamidioz"
    full_ru:  "Хламидиоз. Доксициклин 100 мг 2 раза в день, 14 дней. Контроль через 2 недели после окончания курса."
    full_uz:  "Xlamidioz. Doksitsiklin 100 mg kuniga 2 marta, 14 kun. Kursdan keyin 2 hafta o'tib nazorat."

──────────────────────────────────────────────────────────────────────────
EXAMPLE F — single fact (prose)
  source_lang: ru
  event_context: причина переноса визита
  trainee input: "забыла паспорт, переоформит на следующей неделе"
  expected output:
    short_ru: "забыла паспорт"
    short_uz: "pasportni unutdi"
    full_ru:  "Забыла паспорт — переоформит визит на следующей неделе."
    full_uz:  "Pasportni unutgan — keyingi haftada qayta belgilaydi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 1 — flow: period_cancelled (Track A — woman cancelled cycle)
  source_lang: ru
  event_context: причина отмены ожидания месячных
  trainee input: "сама позвонила, передумала, муж против программы"
  expected output:
    short_ru: "муж против"
    short_uz: "eri qarshi"
    full_ru:  "Сама позвонила, сказала что передумала идти в программу — муж против."
    full_uz:  "O'zi qo'ng'iroq qildi, dasturga borishdan voz kechgan — eri qarshi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 2 — flow: stopped_coke (Track A — stopped contraceptive course)
  source_lang: ru
  event_context: причина прекращения курса коков
  trainee input: "пьёт коки, появилась тошнота и головокружение, врач отменил"
  expected output:
    short_ru: "побочки"
    short_uz: "yon ta'sir"
    full_ru:  "Принимала КОК — появились тошнота и головокружение, врач отменил курс."
    full_uz:  "KOK qabul qilgan — ko'ngil aynishi va bosh aylanishi paydo bo'ldi, shifokor kursni bekor qildi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 3 — flow: analysis_no_show (Track B — missed analyses appointment)
  source_lang: ru
  event_context: причина неявки на анализы
  trainee input: "ребёнок заболел, температура 38.5, не с кем оставить"
  expected output:
    short_ru: "ребёнок болеет"
    short_uz: "bola kasal"
    full_ru:  "Ребёнок заболел, температура 38.5, не с кем оставить."
    full_uz:  "Bolasi kasal, harorati 38.5, qoldirishga odam yo'q."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 4 — flow: verdict_treatment (Track B — diagnosis with drug protocol)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "хламидиоз в анализах, врач назначил доксициклин 100 мг 2 р/д на 14 дней"
  expected output:
    short_ru: "хламидиоз"
    short_uz: "xlamidioz"
    full_ru:  "В анализах выявлен хламидиоз. Назначен доксициклин 100 мг 2 раза в день, курс 14 дней."
    full_uz:  "Tahlillarda xlamidioz aniqlangan. Doksitsiklin 100 mg kuniga 2 marta, 14 kun kurs tayinlangan."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 5 — flow: verdict_rejected (Track B — "не подходит для программы")
  source_lang: ru
  event_context: причина отказа врача (не подходит для программы)
  trainee input: "поликистоз яичников и ИМТ 36, врач сказал не пройдёт"
  expected output:
    short_ru: "поликистоз, ИМТ 36"
    short_uz: "polikistoz, BMI 36"
    full_ru:  "Поликистоз яичников и ИМТ 36. Врач сказал, что не пройдёт по программе."
    full_uz:  "Tuxumdonlar polikistozi va BMI 36. Shifokor dasturga to'g'ri kelmasligini aytdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 6 — flow: treatment_prolong (Track B — adding drug to active treatment)
  source_lang: ru
  event_context: уточнение к продлению лечения
  trainee input: "врач добавил витамин Д ещё на месяц"
  expected output:
    short_ru: "+ витамин Д"
    short_uz: "+ vitamin D"
    full_ru:  "Врач добавил витамин Д ещё на месяц."
    full_uz:  "Shifokor yana bir oyga vitamin D qo'shdi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 7 — flow: treatment_cancel (Track B — patient stopped treatment)
  source_lang: ru
  event_context: причина отмены лечения
  trainee input: "сама бросила, таблетки горькие, плохо переносила"
  expected output:
    short_ru: "плохо переносила"
    short_uz: "yomon ko'tardi"
    full_ru:  "Бросила лечение сама — плохо переносила препарат, говорит таблетки горькие."
    full_uz:  "Davolanishni o'zi tashladi — preparatni yomon ko'tardi, tabletkalar achchiq deydi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 8 — flow: other_set (Track C — temporary external blocker)
  source_lang: ru
  event_context: что мешает пройти программу прямо сейчас
  trainee input: "уехала к родителям в Самарканд, вернётся через 2 недели"
  expected output:
    short_ru: "уехала к родне"
    short_uz: "qarindoshlarda"
    full_ru:  "Уехала к родителям в Самарканд, вернётся через 2 недели."
    full_uz:  "Samarqandga ota-onasinikiga ketgan, 2 haftadan keyin qaytadi."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 9 — flow: other_cancelled (Track C — UZ source, blocker resolved)
  source_lang: uz
  event_context: nima uchun Boshqa holat yopildi
  trainee input: "qaytib keldi, ish sabab edi, endi davom ettiraman"
  expected output:
    short_ru: "вернулась"
    short_uz: "qaytdi"
    full_ru:  "Вернулась — причина была работа. Готова продолжить."
    full_uz:  "Qaytib keldi — sabab ish edi. Davom ettirishga tayyor."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 10 — flow: not_joined_program (final — financial / family hardship)
  source_lang: ru
  event_context: причина отказа идти в программу
  trainee input: "не могут позволить — муж потерял работу, переезжают к родителям"
  expected output:
    short_ru: "муж без работы"
    short_uz: "eri ishsiz"
    full_ru:  "Не могут позволить себе участие — муж потерял работу, семья переезжает к родителям."
    full_uz:  "Dasturda ishtirok eta olmaydilar — eri ishini yo'qotgan, oila ota-onasinikiga ko'chmoqda."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 11 — flow: archive_set (manual archive — long-term no contact)
  source_lang: ru
  event_context: причина архивации
  trainee input: "не отвечает уже месяц, телефон выключен, в WhatsApp не появляется"
  expected output:
    short_ru: "не отвечает"
    short_uz: "javob bermayapti"
    full_ru:  "Не отвечает уже месяц, телефон выключен, в WhatsApp не появляется."
    full_uz:  "Bir oydan beri javob bermayapti, telefoni o'chirilgan, WhatsApp'da ko'rinmayapti."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 12 — flow: returned_to_queue (callback — patient initiates reconnection)
  source_lang: ru
  event_context: причина возврата в обзвон
  trainee input: "сама написала, ситуация в семье улучшилась, готова попробовать"
  expected output:
    short_ru: "сама написала"
    short_uz: "o'zi yozdi"
    full_ru:  "Сама написала — ситуация в семье улучшилась, готова попробовать ещё раз."
    full_uz:  "O'zi yozdi — oilaviy ahvol yaxshilandi, yana bir marta urinib ko'rishga tayyor."

──────────────────────────────────────────────────────────────────────────
EXAMPLE 13 — edge case: vague input (don't invent details)
  source_lang: ru
  event_context: any flow with vague trainee input
  trainee input: "плохо"
  expected output:
    short_ru: "плохо"
    short_uz: "yomon"
    full_ru:  "Состояние плохое — подробности не уточнены."
    full_uz:  "Holat yomon — tafsilotlar aniqlanmagan."


──────────────────────────────────────────────────────────────────────────
EXAMPLE 14 — Latin-only Uzbek (anti-Cyrillic drift prevention)

This example is about character-set discipline only. The Uzbek output
MUST contain ZERO Cyrillic letters. The model has a known drift toward
inserting Russian letters into Uzbek suffixes (-ga, -da, -siz, -ni,
-dan, -ku, -ga, -dir). Catch and rewrite before returning.

  source_lang: ru
  event_context: any flow
  trainee input: "муж против программы, родит без неё, не переносит лекарства"

  CORRECT output (every char Latin a-z, A-Z, apostrophe, digit, space):
    short_ru: "муж против"
    short_uz: "eri qarshi"
    full_ru:  "Муж против программы — родит без неё. Не переносит препарат."
    full_uz:  "Eri dasturga qarshi — dastursiz tug'adi. Dorini ko'tarmaydi."

  WRONG outputs the model sometimes generates (NEVER do this):
    BAD short_uz: "eri qaршi"             (Cyrillic 'ши' inside Latin word)
    BAD full_uz:  "Eri dasturга qarshi"   (Cyrillic 'га' suffix)
    BAD full_uz:  "u dastursиз tug'adi"   (Cyrillic 'сиз' suffix)
    BAD full_uz:  "tabletkaни ko'tarmadi" (Cyrillic 'ни' suffix)
    BAD full_uz:  "Bemorда dorini berdi"  (Cyrillic 'да' inside Latin word)

  Detection rule before returning: scan every character of short_uz and
  full_uz. If any character falls in U+0400-U+04FF (Cyrillic block),
  find that word and rewrite it entirely in Latin transliteration.

──────────────────────────────────────────────────────────────────────────

Apply every rule and follow the example style on every output. Output
only the JSON object that matches the schema.
"""

_SYSTEM_PROMPT_SHORT: Final[str] = """\
You compress a short medical / everyday phrase to a maximum of 35 characters
per language (letters, digits, spaces only — no quotes, no punctuation
chains). The input is a Russian or Uzbek note from a trainee tracking a
woman in a fertility clinic intake pipeline. Return four fields:

  - short_ru — Russian variant, ≤ 35 chars, lowercase noun phrase
  - short_uz — Uzbek variant, ≤ 35 chars, lowercase noun phrase (Latin)
  - full_ru  — Russian variant, ≤ 500 chars, complete sentence
  - full_uz  — Uzbek variant, ≤ 500 chars, complete sentence

For the Track-C summary use case the consumer renders only short_*. Both
short and full must agree in meaning; produce the full version even when
only the short is rendered downstream.

Examples:
  IN: "ходит на курсы массажа" → short_ru="массаж", short_uz="massaj",
      full_ru="Ходит на курсы массажа.", full_uz="Massaj kursiga qatnaydi."
  IN: "лежит в больнице" → short_ru="в больнице", short_uz="kasalxonada",
      full_ru="Лежит в больнице.", full_uz="Kasalxonada yotibdi."
  IN: "у нас гости из Самарканда" → short_ru="гости", short_uz="mehmonlar",
      full_ru="Гости из Самарканда.", full_uz="Samarqanddan mehmonlar."

Hard cap: 35 chars per short_* field. No commentary.
"""


# ---------------------------------------------------------------------------
# Phase S13 sub-scope D — three narrow exception buckets feed the trainee-
# facing 3-category error banner: 🔴 transient (try again) / 🚫 system
# (admin needed) / ⚠️ content (rephrase). The plumbing returns
# NormalizedResult(llm_failed=True, error_category=…) so consumers route to
# the right banner without inspecting exception types.
#
# Order of catch matters: BadRequestError is a subclass of APIStatusError,
# which is in the same hierarchy as the transient subclasses. The except
# blocks below are ordered most-specific → most-generic.
# ---------------------------------------------------------------------------
_TRANSIENT_EXCEPTIONS: Final[tuple[type[BaseException], ...]] = (
    anthropic.APIConnectionError,
    anthropic.APITimeoutError,
    anthropic.RateLimitError,
    anthropic.InternalServerError,
    TimeoutError,  # asyncio.timeout(_OUTER_TIMEOUT_SECS) outer cap (PM-S12-14)
)
_SYSTEM_EXCEPTIONS: Final[tuple[type[BaseException], ...]] = (
    anthropic.AuthenticationError,
    anthropic.PermissionDeniedError,
    anthropic.NotFoundError,
)
_CONTENT_EXCEPTIONS: Final[tuple[type[BaseException], ...]] = (
    anthropic.BadRequestError,  # 400 + 413 (RequestTooLarge)
    pydantic.ValidationError,
)


class ClaudeSonnet46LLMNormalizer:
    """Anthropic Claude Sonnet 4.6 adapter implementing `LLMNormalizer` Protocol.

    Concrete Strategy — swappable per architecture §14.4 fallback plan.
    Uses `messages.parse()` for native Pydantic structured output + prompt
    caching on the system prefix.
    """

    __slots__ = ("_client", "_semaphore")

    def __init__(
        self,
        *,
        api_key: str,
        max_concurrency: int = 5,
    ) -> None:
        if not api_key:
            msg = "ClaudeSonnet46LLMNormalizer requires a non-empty Anthropic API key"
            raise ValueError(msg)
        # Bound per-request: SDK default is 10min (way too long for trainee UI).
        # 10s × max_retries=2 = 30s worst-case before SDK gives up; outer
        # asyncio.timeout(25) below caps the total even tighter.
        self._client = AsyncAnthropic(
            api_key=api_key,
            timeout=_REQUEST_TIMEOUT_SECS,
        )
        # Bounded concurrency — prevents a stampede when many trainees type
        # into 12 flow instances at once.
        self._semaphore = asyncio.Semaphore(max_concurrency)

    async def normalize_bilingual(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
        event_context: str = "",
    ) -> NormalizedResult:
        """4-field bilingual normalization (full prompt with worked examples)."""
        return await self._normalize(
            text,
            source_lang=source_lang,
            event_context=event_context,
            system_prompt=_SYSTEM_PROMPT_FULL,
            log_event_prefix="llm_call",
        )

    async def normalize_short(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
    ) -> NormalizedResult:
        """Phase S11 — Track C list-mode summary (≤20-char clamp)."""
        return await self._normalize(
            text,
            source_lang=source_lang,
            event_context="",
            system_prompt=_SYSTEM_PROMPT_SHORT,
            log_event_prefix="llm_short_call",
        )

    async def _normalize(
        self,
        text: str,
        *,
        source_lang: Literal["ru", "uz"],
        event_context: str,
        system_prompt: str,
        log_event_prefix: str,
    ) -> NormalizedResult:
        stripped = text.strip()
        if not stripped:
            return NormalizedResult(
                short_ru="",
                short_uz="",
                full_ru="",
                full_uz="",
                original_lang=source_lang,
                normalized_by_llm=False,
                llm_failed=False,
            )

        started = asyncio.get_running_loop().time()

        # try block contains ONLY the network call — minimal scope per
        # `try-except` skill §2. Refusal check + success-path build live
        # below the try, never at risk of by-catch.
        try:
            async with asyncio.timeout(_OUTER_TIMEOUT_SECS), self._semaphore:
                response = await self._client.messages.parse(
                    model=_MODEL,
                    max_tokens=_MAX_TOKENS,
                    system=[
                        {
                            "type": "text",
                            "text": system_prompt,
                            "cache_control": {"type": "ephemeral"},
                        }
                    ],
                    messages=[
                        {
                            "role": "user",
                            "content": (
                                f"source_lang: {source_lang}\n"
                                f"event_context: {event_context or '(generic)'}\n"
                                f"trainee_input:\n{stripped}"
                            ),
                        }
                    ],
                    output_format=NormalizedResult,
                )
        except asyncio.CancelledError:
            raise
        except _CONTENT_EXCEPTIONS as e:
            # 400 / 413 / Pydantic schema mismatch — trainee re-phrases.
            # INFO log: not retryable, but not infra; user-input issue.
            # exc_info=False keeps the noise low; type name suffices.
            logger.info(
                f"{log_event_prefix}_content_error",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
                event_context=event_context[:50],
            )
            return _failure_fallback(stripped, source_lang, category="content")
        except _SYSTEM_EXCEPTIONS as e:
            # 401/403/404 — admin needs to fix config. ERROR log: pages oncall.
            logger.error(
                f"{log_event_prefix}_system_error",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
                event_context=event_context[:50],
                exc_info=True,
            )
            return _failure_fallback(stripped, source_lang, category="system")
        except _TRANSIENT_EXCEPTIONS as e:
            # 429/500/529/connection/timeout — recoverable. WARNING log: visible
            # in TelegramErrorHandler aggregate but doesn't auto-escalate.
            logger.warning(
                f"{log_event_prefix}_transient_error",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
                event_context=event_context[:50],
                exc_info=True,
            )
            return _failure_fallback(stripped, source_lang, category="transient")
        except anthropic.APIError as e:
            # Catch-all for SDK error subclasses we haven't explicitly listed
            # (e.g. ConflictError, UnprocessableEntityError, future additions).
            # Default to transient so trainee gets the "try again" banner; log
            # at WARNING with exc_info so a future SDK release that adds a new
            # subclass shows up in the error topic and we can recategorize it.
            logger.warning(
                f"{log_event_prefix}_unknown_sdk_error",
                error=type(e).__name__,
                text_length=len(stripped),
                source_lang=source_lang,
                event_context=event_context[:50],
                exc_info=True,
            )
            return _failure_fallback(stripped, source_lang, category="transient")

        # PM-S12-13 — Claude safety refusal: parsed_output may be partial or
        # not match the schema. PM-S13-7: classify as `content` so trainee
        # gets the ⚠️ "переформулируй" banner (re-phrasing might help).
        if response.stop_reason == "refusal":
            logger.info(
                "llm_call_safety_refusal",
                log_event_prefix=log_event_prefix,
                text_length=len(stripped),
                source_lang=source_lang,
            )
            return _failure_fallback(stripped, source_lang, category="content")

        parsed = response.parsed_output
        if not isinstance(parsed, NormalizedResult):
            # Defensive: structured-output succeeded but the SDK returned an
            # unexpected shape (older SDK fallback path). Classify as transient
            # — likely SDK version mismatch, not a content issue.
            logger.warning(
                f"{log_event_prefix}_invalid_shape",
                text_length=len(stripped),
                source_lang=source_lang,
                parsed_type=type(parsed).__name__,
            )
            return _failure_fallback(stripped, source_lang, category="transient")

        latency_ms = int((asyncio.get_running_loop().time() - started) * 1000)
        # Review-pr F4 — symmetric cross-lang fallback. If LLM emits empty
        # full_ru with populated full_uz (UZ source), russian users see empty
        # body without this guard. Mirror for short_*.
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
                "original_lang": source_lang,
                "normalized_by_llm": True,
                "llm_failed": False,
            }
        )
        usage = response.usage
        logger.info(
            f"{log_event_prefix}_succeeded",
            text_length=len(stripped),
            source_lang=source_lang,
            latency_ms=latency_ms,
            cache_read_tokens=getattr(usage, "cache_read_input_tokens", 0),
            cache_creation_tokens=getattr(usage, "cache_creation_input_tokens", 0),
            output_tokens=getattr(usage, "output_tokens", 0),
        )
        return cleaned


def _clamp(value: str, max_len: int) -> str:
    """Strip + clamp the LLM-emitted plain text.

    Renderer is responsible for `html.escape()` at the embedding boundary
    (per C1 review finding + CLAUDE.md S12 HTML-safety rule). This helper
    only strips trailing whitespace and clamps by character count. The
    system prompt's rule #2 instructs the LLM to summarize so any cut
    happens cleanly at a word boundary or preserves both pieces of
    information at the 35-char limit (S14 §1.5 — was 20 in S11–S13).
    """
    return value.rstrip()[:max_len].rstrip()


def _failure_fallback(
    text: str,
    source_lang: Literal["ru", "uz"],
    *,
    category: Literal["transient", "system", "content"] | None = None,
) -> NormalizedResult:
    """Phase S13 sub-scope D: `category` lets consumers route to a banner.

    Default `None` for back-compat with any test that still calls this
    helper without the keyword.
    """
    short = text[:_SHORT_MAX].rstrip()
    full = text[:_FULL_MAX].rstrip()
    return NormalizedResult(
        short_ru=short,
        short_uz=short,
        full_ru=full,
        full_uz=full,
        original_lang=source_lang,
        normalized_by_llm=False,
        llm_failed=True,
        error_category=category,
    )


# Name alias kept so `isinstance(mock, GeminiLLMNormalizer)` /
# `AsyncMock(spec=GeminiLLMNormalizer)` in the test suite continue to resolve
# and the `AnyOf[…, GeminiLLMNormalizer]` annotation on `LLMNormalizerProvider`
# stays compatible with downstream injection. Drop the alias when every test
# file imports the canonical name directly.
GeminiLLMNormalizer = ClaudeSonnet46LLMNormalizer
