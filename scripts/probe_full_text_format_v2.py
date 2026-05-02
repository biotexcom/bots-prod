"""S14 PROBE — test new prompt v2 with numbered-list `full_*` formatting.

Standalone research script. Does NOT modify production prompt. Calls
Anthropic API directly with v2 system prompt (new rules: `short_*` cap
20 → 25, `full_*` numbered list when 2+ independent actions, prose for
single thought, preserve WHY context inside each item).

Tests 13 cases:
  - 5 multi-action medical (expect numbered list)
  - 4 single-thought (expect prose)
  - 4 ambiguous / edge (interpret with judgement)

Run from project root:
  ENV=test uv run python scripts/probe_full_text_format_v2.py
"""

# ruff: noqa: T201, E501
# T201 — print() is intentional (research output to stdout)
# E501 — long Russian/Uzbek strings deliberately not wrapped

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Final, Literal

from anthropic import AsyncAnthropic
from pydantic import BaseModel, ConfigDict

from libs.config import get_settings


class ProbeResult(BaseModel):
    model_config = ConfigDict(frozen=True)

    short_ru: str
    short_uz: str
    full_ru: str
    full_uz: str


_MODEL: Final[str] = "claude-sonnet-4-5-20250929"
_MAX_TOKENS: Final[int] = 1024
_REQUEST_TIMEOUT_SECS: Final[float] = 30.0


_SYSTEM_PROMPT_V2: Final[str] = """\
You are a bilingual (Russian / Uzbek) text normalizer for a medical
assistant chatbot used by Russian and Uzbek speaking trainees who track
women in a fertility-clinic intake pipeline. Trainees write short notes
about each woman's status — a doctor's verdict, a treatment, a missed
appointment, a reason for not joining the program, etc. You produce
four cleaned versions of every note as a JSON object:

  - "short_ru": Russian summary, ≤ 25 characters total. Lowercase,
    no quotes, no trailing punctuation. Suitable as a single-line label.
  - "short_uz": Uzbek summary, ≤ 25 characters. Latin script only,
    with Uzbek apostrophe forms (o', g').
  - "full_ru":  Russian body, ≤ 500 characters. Plain text only —
    no HTML, no markdown.
  - "full_uz":  Uzbek body, ≤ 500 characters. Same constraints.

You MUST follow every rule below on every output. Be deterministic and
confident — your output must always satisfy these rules without
exception.

  1. Never add information that is not in the source text. If something
     is unclear, write a faithful neutral interpretation; never invent
     diagnoses, names, dosages, or dates.

  2. "short_*" must be ≤ 25 characters total (every character counts,
     including spaces and punctuation). Summarize the trainee's note so
     any reader instantly understands the situation in one or two
     words. Always pick the MOST INFORMATIVE phrase. When the input
     contains BOTH a generic state ("передумала", "отказалась",
     "побочки") AND a specific reason ("муж против", "плохо
     переносила", "тошнит", "нет денег"), return ONLY the specific
     reason — the generic state is implied by the flow context. For
     colloquial complaints, prefer a clinical interpretation over the
     verbatim quote. Mid-word truncation at exactly 25 chars is
     acceptable when it preserves meaningful information.

  3. "full_*" formatting depends on content structure:

     a) If the source describes 2+ INDEPENDENT actions / decisions /
        requirements / consultations, format as a numbered list:

            1. {first action with its full rationale and conditions}
            2. {second action with its full rationale and conditions}
            3. {third action ...}

        Each numbered item is a self-contained step that includes its
        WHY (the reason / condition / context) inline. Do NOT split a
        cause-and-effect or condition into separate items: "treatment
        + if doctor allows + then continue" is a SINGLE item ("Pass
        treatment and get doctor's permission for pregnancy"), not
        three. Items reflect SEPARATE workflow actions, not sentence
        boundaries.

     b) If the source describes a SINGLE thought / event / fact / one
        treatment with stages — write it as plain prose, NO numbering,
        one or more sentences as needed.

     c) Items in the numbered list are in SEQUENTIAL ORDER (do first →
        do later → do last). Do NOT add markers like "параллельно",
        "фаза 1", "сейчас", "потом" — just numbered order.

     d) Preserve every meaningful detail from the doctor's note.
        Missing dosages, missing duration, missing diagnoses are
        worse than redundant detail. Trim only filler ("Добрый день",
        weather, off-topic small-talk).

  4. "full_*" must be plain text only. No HTML tags, no markdown.

  5. Both languages must convey identical meaning. The "short" version
     is a compression of the "full" version, not a different
     statement.

  6. If the source is in Russian, the Uzbek fields are translation. If
     the source is in Uzbek, the Russian fields are translation.

  7. Strip trailing whitespace. Remove decorative emoji unless they
     are essential.

  8. If the input is empty or gibberish after stripping, return the
     most conservative interpretation. Never refuse, never apologize.

  9. "short_uz" and "full_uz" MUST be 100% Latin script — basic Latin
     a-z, A-Z, digits, plus Uzbek apostrophe forms (o', g'). NEVER
     insert any Cyrillic letter into an Uzbek word.

Below are 6 worked examples — 3 multi-action (numbered list expected)
and 3 single-thought (prose expected). Follow the same style and
constraints when normalizing new inputs.

──────────────────────────────────────────────────────────────────────
EXAMPLE 1 — multi-action medical (4 numbered items expected)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "ТТГ повышен — эутирокс на 60 дней. Контроль через 2
  месяца. Необходима консультация терапевта — есть проблемы с
  внутренними органами. Если терапевт проведёт лечение и разрешит
  беременность, пересдаст анализы и они будут в норме — тогда можно
  продолжить."
  expected output:
    short_ru: "нужен терапевт"
    short_uz: "terapevt kerak"
    full_ru: |
      1. Эутирокс 60 дней, контроль ТТГ через 2 месяца
      2. Консультация терапевта — проблемы с внутренними органами
      3. Пройти лечение и получить разрешение терапевта на беременность
      4. Пересдать анализы — если в норме, продолжить
    full_uz: |
      1. Eutiroks 60 kun, TTG nazorati 2 oydan keyin
      2. Terapevt konsultatsiyasi — ichki a'zolarda muammolar
      3. Davolanish va terapevtdan homiladorlikka ruxsat olish
      4. Tahlillarni qayta topshirish — agar normal bo'lsa, davom etish

──────────────────────────────────────────────────────────────────────
EXAMPLE 2 — multi-action: 2 parallel infections (2 items)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "У неё хламидиоз и микоплазма по анализам. Лечить
  оба параллельно — азитромицин 1 г однократно, доксициклин 100 мг
  2 раза в день 7 дней."
  expected output:
    short_ru: "хламидиоз + микоплазма"
    short_uz: "xlamidioz + mikoplazma"
    full_ru: |
      1. Хламидиоз — азитромицин 1 г однократно
      2. Микоплазма — доксициклин 100 мг 2 раза в день, 7 дней
    full_uz: |
      1. Xlamidioz — azitromitsin 1 g bir marta
      2. Mikoplazma — doksitsiklin 100 mg kuniga 2 marta, 7 kun

──────────────────────────────────────────────────────────────────────
EXAMPLE 3 — multi-action verdict (3 items)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "У неё большие проблемы с инфекциями и очень плохая
  цитология! Немедленно к гинекологу! Лечение! После лечения пересдача
  инфекций и цитологии. Не раньше, чем через 2-3 месяца."
  expected output:
    short_ru: "инфекции + цитология"
    short_uz: "infeksiyalar + sitologiya"
    full_ru: |
      1. Срочно к гинекологу — инфекции и плохая цитология
      2. Пройти лечение у гинеколога
      3. Через 2-3 месяца пересдать анализы на инфекции и цитологию
    full_uz: |
      1. Shoshilinch ginekologga — infeksiyalar va yomon sitologiya
      2. Ginekolog davolashidan o'tish
      3. 2-3 oydan keyin infeksiya va sitologiya tahlillarini qayta topshirish

──────────────────────────────────────────────────────────────────────
EXAMPLE 4 — single thought (prose, no numbering)
  source_lang: ru
  event_context: причина временной паузы (Track C)
  trainee input: "Свадьба младшей сестры в Самарканде, вернётся через
  неделю."
  expected output:
    short_ru: "свадьба сестры"
    short_uz: "singlisining to'yi"
    full_ru: "Свадьба младшей сестры в Самарканде, вернётся через неделю."
    full_uz: "Samarqandda singlisining to'yi, bir haftadan keyin qaytadi."

──────────────────────────────────────────────────────────────────────
EXAMPLE 5 — single treatment with stages (prose, NOT a list)
  source_lang: ru
  event_context: лечение по результатам анализов
  trainee input: "Хламидиоз. Доксициклин 100 мг 2 раза в день 14
  дней, потом контроль через 2 недели после окончания курса."
  expected output:
    short_ru: "хламидиоз"
    short_uz: "xlamidioz"
    full_ru: "Хламидиоз. Доксициклин 100 мг 2 раза в день, 14 дней. Контроль через 2 недели после окончания курса."
    full_uz: "Xlamidioz. Doksitsiklin 100 mg kuniga 2 marta, 14 kun. Kursdan 2 hafta keyin nazorat."

──────────────────────────────────────────────────────────────────────
EXAMPLE 6 — single thought, with reason (prose)
  source_lang: ru
  event_context: причина отмены ожидания месячных
  trainee input: "сама позвонила, передумала, муж против программы"
  expected output:
    short_ru: "муж против"
    short_uz: "eri qarshi"
    full_ru: "Сама позвонила, сказала что передумала идти в программу — муж против."
    full_uz: "O'zi qo'ng'iroq qildi, dasturga borishdan voz kechgan — eri qarshi."
"""


@dataclass(frozen=True, slots=True)
class Case:
    label: str
    source_lang: Literal["ru", "uz"]
    event_context: str
    text: str
    expected: str  # "list-N" or "prose"


CASES: list[Case] = [
    # ============================================================
    # MULTI-ACTION (numbered list expected)
    # ============================================================
    Case(
        "[M-1] User's main case — ТТГ + терапевт + условие",
        "ru",
        "лечение по результатам анализов",
        "ТТГ повышен — эутирокс на 60 дней. Контроль через 2 месяца. "
        "+ Необходима консультация терапевта — есть проблемы с внутренними органами. "
        "Если терапевт проведёт лечение и разрешит беременность, пересдаст анализы "
        "и они будут в норме — тогда можно продолжить.",
        "list-4",
    ),
    Case(
        "[M-2] User-1 verdict_treatment — много инфекций",
        "ru",
        "лечение по результатам анализов",
        "Добрый день. У пациентки много венерических инфекций. "
        "Все лечит у гинеколога. И повторяет после лечения",
        "list-2",
    ),
    Case(
        "[M-3] User-3 verdict_treatment — терапевт + условие",
        "ru",
        "лечение по результатам анализов",
        "Ей необходима консультация терапевта. У нее проблемы с внутренними органами. "
        "Если терапевт ее полечит и разрешит беременность, она пересдаст анализы и "
        "они будут в норме, тогда ок.",
        "list-3",
    ),
    Case(
        "[M-4] User-4 verdict_treatment — гинеколог + цитология",
        "ru",
        "лечение по результатам анализов",
        "У нее большие проблемы с инфекциями и очень плохая цитология! "
        "Немедленно к гинекологу! Лечение! После лечения пересдача инфекций и цитологии. "
        "Не раньше, чем через 2-3 месяца.",
        "list-3",
    ),
    Case(
        "[M-5] Кесарево + обследование + УЗИ",
        "ru",
        "причина отказа врача (не подходит для программы)",
        "Кесарево 2 раза, абсолютное противопоказание. Нужно повторное обследование "
        "у гинеколога и УЗИ малого таза для оценки рубцов.",
        "list-2",
    ),
    Case(
        "[M-6] 2 параллельные инфекции — chlamydia + mycoplasma",
        "ru",
        "лечение по результатам анализов",
        "Хламидиоз и микоплазма по анализам. Назначены параллельно: азитромицин 1 г "
        "однократно при хламидиозе, доксициклин 100 мг 2 р/д 7 дней при микоплазме.",
        "list-2",
    ),
    # ============================================================
    # SINGLE THOUGHT (prose expected)
    # ============================================================
    Case(
        "[P-1] Свадьба сестры",
        "ru",
        "причина временной паузы",
        "Свадьба младшей сестры в Самарканде, вернётся через неделю.",
        "prose",
    ),
    Case(
        "[P-2] Передумала после мамы",
        "ru",
        "причина отмены ожидания месячных",
        "Сама позвонила, сказала что передумала после разговора с мамой.",
        "prose",
    ),
    Case(
        "[P-3] Хламидиоз — единое лечение с этапом контроля",
        "ru",
        "лечение по результатам анализов",
        "Хламидиоз. Доксициклин 100 мг 2 раза в день 14 дней, потом контроль через "
        "2 недели после окончания курса.",
        "prose",
    ),
    Case(
        "[P-4] Аллергия + замена препарата",
        "ru",
        "лечение по результатам анализов",
        "Аллергия на пенициллин. Заменили на азитромицин 500 мг в день, курс 10 дней.",
        "prose",
    ),
    # ============================================================
    # AMBIGUOUS / EDGE
    # ============================================================
    Case(
        "[A-1] Long with noise + signal at end",
        "ru",
        "лечение по результатам анализов",
        "Сегодня была сложная погода, пациентка пришла промокшая, муж довёз. Долго "
        "рассказывала про новости из родни — у её сестры родился второй ребёнок. "
        "Спрашивала про разные программы. По делу: показала анализы — гипотиреоз "
        "субклинический, ТТГ 8.2, АТ-ТПО 320. Эндокринолог назначит эутирокс 50 мкг "
        "утром, контроль через 8 недель.",
        "prose",  # one diagnosis with one treatment, despite the noise
    ),
    Case(
        "[A-2] Edge — vague input",
        "ru",
        "лечение по результатам анализов",
        "плохо",
        "prose",
    ),
    Case(
        "[A-3] UZ source — chlamydia 14 days",
        "uz",
        "лечение по результатам анализов",
        "Tahlillarda yuqori miqdorda chlamydia trachomatis aniqlandi. Doktor 14 kun "
        "davomida doxiciklin 100 mg kuniga 2 marta tayinladi. Davolanishdan 4 hafta "
        "keyin qayta tahlil topshiriladi",
        "prose",
    ),
]


def _section(title: str, ch: str = "=", width: int = 92) -> str:
    return ch * width + "\n" + title + "\n" + ch * width


async def normalize_one(
    client: AsyncAnthropic,
    case: Case,
) -> tuple[ProbeResult | None, int, str | None]:
    """Call Anthropic with v2 prompt. Returns (result, latency_ms, error_msg)."""
    started = time.perf_counter()
    try:
        async with asyncio.timeout(_REQUEST_TIMEOUT_SECS):
            response = await client.messages.parse(
                model=_MODEL,
                max_tokens=_MAX_TOKENS,
                system=[
                    {
                        "type": "text",
                        "text": _SYSTEM_PROMPT_V2,
                        "cache_control": {"type": "ephemeral"},
                    }
                ],
                messages=[
                    {
                        "role": "user",
                        "content": (
                            f"source_lang: {case.source_lang}\n"
                            f"event_context: {case.event_context or '(generic)'}\n"
                            f"trainee_input:\n{case.text}"
                        ),
                    }
                ],
                output_format=ProbeResult,
            )
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        if response.stop_reason == "refusal":
            return (None, elapsed_ms, "refusal")
        parsed = response.parsed_output  # type: ignore[attr-defined]
        if not isinstance(parsed, ProbeResult):
            return (None, elapsed_ms, f"unexpected shape: {type(parsed).__name__}")
        return (parsed, elapsed_ms, None)
    except Exception as e:
        elapsed_ms = int((time.perf_counter() - started) * 1000)
        return (None, elapsed_ms, f"{type(e).__name__}: {e}")


async def main() -> None:
    settings = get_settings()
    if not settings.anthropic_api_key:
        print("ERROR: ANTHROPIC_API_KEY not set (check .env.test)")
        return

    client = AsyncAnthropic(
        api_key=settings.anthropic_api_key,
        timeout=_REQUEST_TIMEOUT_SECS,
    )

    print(_section("S14 PROBE v2 — full_* formatting (numbered list vs prose)"))
    print(f"Model:           {_MODEL}")
    print(f"Total cases:     {len(CASES)}")
    print("Prompt:          v2 with new rule 3 (numbered list when 2+ items, prose otherwise)")
    print("                 short_* cap 25 chars (was 20)")
    print("                 6 worked examples (3 list, 3 prose)")
    print()

    total_start = time.perf_counter()
    failures = 0

    for i, case in enumerate(CASES, 1):
        result, elapsed_ms, err = await normalize_one(client, case)

        marker = "✗" if err else "✓"
        print("─" * 92)
        print(f"[{i:2d}/{len(CASES)}] {case.label}")
        print(
            f"      lang: {case.source_lang}  |  expected: {case.expected}  |  "
            f"latency: {elapsed_ms}ms  |  {marker}"
        )
        print(f"      event_context: {case.event_context}")
        print()
        print(f"  ┌─ INPUT ({len(case.text)} chars) " + "─" * 50)
        for line in case.text.split("\n"):
            print(f"  │ {line}")
        print()
        if err:
            print(f"  ├─ ERROR: {err}")
            failures += 1
        else:
            assert result is not None
            print("  ├─ OUTPUT")
            print(f"  │ short_ru: «{result.short_ru}»  ({len(result.short_ru)} chars)")
            print(f"  │ short_uz: «{result.short_uz}»  ({len(result.short_uz)} chars)")
            print(f"  │ full_ru ({len(result.full_ru)} chars):")
            for line in result.full_ru.split("\n"):
                print(f"  │   {line}")
            print(f"  │ full_uz ({len(result.full_uz)} chars):")
            for line in result.full_uz.split("\n"):
                print(f"  │   {line}")
        print(f"  └─" + "─" * 88)
        print()

    total_elapsed_s = time.perf_counter() - total_start
    avg_ms = total_elapsed_s / len(CASES) * 1000

    print(_section("SUMMARY", ch="="))
    print(f"Cases:    {len(CASES)} total")
    print(f"          {len(CASES) - failures} succeeded ({(len(CASES) - failures) / len(CASES):.0%})")
    print(f"          {failures} failed ({failures / len(CASES):.0%})")
    print(f"Time:     {total_elapsed_s:.1f}s total  |  {avg_ms:.0f}ms avg per call")
    print()
    print("Manual checks to do on output:")
    print("  - Multi-action cases ([M-1..M-6]): numbered list with proper count?")
    print("  - Prose cases ([P-1..P-4]): plain text, no numbering?")
    print("  - Edge case [A-1] with noise: detected as one treatment (prose)?")
    print("  - short_* fields: ≤25 chars, no Cyrillic in UZ?")
    print("  - full_*: context preserved, no invented info?")


if __name__ == "__main__":
    asyncio.run(main())
