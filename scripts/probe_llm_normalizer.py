"""Probe Claude Sonnet 4.6 normalizer with realistic doctor / trainee texts.

Ad-hoc research script — NOT part of the production codebase. Tests S12's
ClaudeSonnet46LLMNormalizer on 27 cases covering all 12 consumer flows +
complex drug protocols + edge cases (HTML metachars, UZ source, mixed
language, vague input, noisy long text). Prints input/output side-by-side
so we can eyeball quality before S13 starts rendering full_* on the main
card.

Run from project root:
  ENV=test uv run python scripts/probe_llm_normalizer.py
"""

# ruff: noqa: T201, E501
# T201 — print() is intentional (research script outputs to stdout for visual inspection)
# E501 — long Russian/Uzbek test strings deliberately not wrapped to keep input fidelity

from __future__ import annotations

import asyncio
import time
from dataclasses import dataclass
from typing import Literal

from libs.config import get_settings
from potential.services.llm_normalizer import ClaudeSonnet46LLMNormalizer


@dataclass(frozen=True, slots=True)
class Case:
    label: str
    flow: str
    source_lang: Literal["ru", "uz"]
    event_context: str
    text: str


CASES: list[Case] = [
    # ============================================================
    # USER's 5 verdict_treatment cases — doctor's verdict on analyses
    # ============================================================
    Case(
        "[USER-1] verdict_treatment",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "Добрый день. У пациентки много венерических инфекций. "
        "Все лечит у гинеколога. И повторяет после лечения",
    ),
    Case(
        "[USER-2] verdict_treatment",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "Это биохимия плохая. Но и по узи у этих пациенток есть отклонения. "
        "Поэтому терапевт очень должен проконсультировать их",
    ),
    Case(
        "[USER-3] verdict_treatment",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "Ей необходима консультация терапевта. У нее проблемы с внутренними органами. "
        "Если терапевт ее полечит и разрешит беременность, она пересдаст анализы и "
        "они будут в норме, тогда ок.",
    ),
    Case(
        "[USER-4] verdict_treatment",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "У нее большие проблемы с инфекциями и очень плохая цитология! "
        "Немедленно к гинекологу! Лечение! После лечения пересдача инфекций и цитологии. "
        "Не раньше, чем через 2-3 месяца.",
    ),
    Case(
        "[USER-5] verdict_treatment",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "Таже ситуация с инфекцией: микоплазма и упеаплазма. Надо назначить антибиотики. "
        "Азитромицин 500 мг в первый день, по 250 мг со второго по пятый день. "
        "Всего 5 дней. После лечения через 3 недели переслать анализ",
    ),
    # ============================================================
    # Track A — period / coke (3 cases, including stopped_coke per user request)
    # ============================================================
    Case(
        "[TRACK-A-1] period_cancelled",
        "period_cancelled",
        "ru",
        "причина отмены ожидания месячных",
        "Сама позвонила, сказала что передумала идти в программу, муж против",
    ),
    Case(
        "[TRACK-A-2] stopped_coke (simple)",
        "stopped_coke",
        "ru",
        "причина прекращения курса коков",
        "Побочки от коков, тошнит, врач отменил",
    ),
    Case(
        "[TRACK-A-3] stopped_coke (complex)",
        "stopped_coke",
        "ru",
        "причина прекращения курса коков",
        "Пила коки 14 дней, появилась мигрень и головокружение, давление подскочило "
        "до 150/100. Врач отменил, направил на консультацию к ангиологу, сдать кровь "
        "на свертываемость и липидный профиль",
    ),
    # ============================================================
    # Track B — non-treatment outcomes (no_show, rejected, treatment_cancel)
    # ============================================================
    Case(
        "[TRACK-B-1] no_show",
        "analysis_no_show",
        "ru",
        "причина неявки на анализы",
        "Ребёнок заболел, температурит, не с кем оставить",
    ),
    Case(
        "[TRACK-B-2] verdict_rejected (simple)",
        "verdict_rejected",
        "ru",
        "причина отказа врача (не подходит для программы)",
        "Поликистоз яичников и ИМТ 36, врач сказал не пройдёт по программе",
    ),
    Case(
        "[TRACK-B-3] verdict_rejected (complex)",
        "verdict_rejected",
        "ru",
        "причина отказа врача (не подходит для программы)",
        "Двусторонняя непроходимость маточных труб + аденомиоз 2 степени, "
        "фолликулярный резерв низкий — АМГ 0.4 нг/мл. Врач рекомендует ЭКО, "
        "для нашей программы не подходит",
    ),
    Case(
        "[TRACK-B-4] treatment_cancel",
        "treatment_cancel",
        "ru",
        "причина отмены лечения",
        "Сама бросила лечение, таблетки горькие, плохо переносила, говорит больше пить не будет",
    ),
    # ============================================================
    # Track B — treatment_prolong (incl. complex drug protocol)
    # ============================================================
    Case(
        "[TRACK-B-5] treatment_prolong (simple)",
        "treatment_prolong",
        "ru",
        "уточнение к продлению лечения",
        "Врач добавил витамин Д ещё на месяц",
    ),
    Case(
        "[TRACK-B-6] treatment_prolong (drug protocol)",
        "treatment_prolong",
        "ru",
        "уточнение к продлению лечения",
        "Врач продлил курс: азитромицин ещё 250 мг 5 дней + добавил флуконазол 150 мг "
        "однократно. Контроль через 3 недели",
    ),
    # ============================================================
    # Heavy multi-drug treatment protocol (per user's "сложные случаи с лекарством")
    # ============================================================
    Case(
        "[TRACK-B-7] verdict_treatment (heavy multi-drug)",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "Хламидиоз + микоплазма гениталиум + уреаплазма + ВПЧ 16/18. "
        "Курс: доксициклин 100 мг 2 р/д 14 дней + азитромицин 1 г однократно + "
        "изопринозин 50 мг/кг 5 дней + свечи генферон 500.000 МЕ 10 дней. "
        "Контроль через 4 недели после окончания курса",
    ),
    # ============================================================
    # Track C — другое (entry + exit)
    # ============================================================
    Case(
        "[TRACK-C-1] other_set",
        "other_set",
        "ru",
        "что мешает пройти программу прямо сейчас",
        "Уехала к родне в Самарканд, вернётся через 2 недели",
    ),
    Case(
        "[TRACK-C-2] other_cancelled (UZ source)",
        "other_cancelled",
        "uz",
        "nima uchun Boshqa holat yopildi",
        "Qaytib keldi, ish sabab edi. Endi davom ettirishi mumkin",
    ),
    # ============================================================
    # Финал — not_joined_program (3 cases per user request: religious, financial, family)
    # ============================================================
    Case(
        "[FINAL-1] not_joined (simple — husband against)",
        "not_joined_program",
        "ru",
        "причина отказа идти в программу",
        "Муж против программы, говорит что родит сама без всяких программ",
    ),
    Case(
        "[FINAL-2] not_joined (religious objection)",
        "not_joined_program",
        "ru",
        "причина отказа идти в программу",
        "Передумала после консультации с шейхом — говорит что искусственная программа "
        "противоречит религиозным убеждениям её семьи. Муж и свекровь поддерживают, "
        "окончательное решение",
    ),
    Case(
        "[FINAL-3] not_joined (financial + family)",
        "not_joined_program",
        "ru",
        "причина отказа идти в программу",
        "Не могут позволить себе участие — муж потерял работу, мать-инвалид требует "
        "ухода, переезжают в кишлак к родителям мужа",
    ),
    # ============================================================
    # Archive + return-to-queue
    # ============================================================
    Case(
        "[ARCHIVE-1] archive_set",
        "archive_set",
        "ru",
        "причина архивации",
        "Не отвечает уже месяц, телефон выключен, в WhatsApp не появляется",
    ),
    Case(
        "[CALLBACK-1] returned_to_queue",
        "returned_to_queue",
        "ru",
        "причина возврата в обзвон",
        "Сама написала, ситуация в семье улучшилась, готова попробовать ещё раз",
    ),
    # ============================================================
    # Edge cases — adversarial inputs
    # ============================================================
    Case(
        "[EDGE-1] very short / vague",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "плохо",
    ),
    Case(
        "[EDGE-2] HTML metachars",
        "period_cancelled",
        "ru",
        "причина отмены ожидания месячных",
        "Сказала <серьёзные> проблемы & 'кавычки' \"внутри\" — проверка escape",
    ),
    Case(
        "[EDGE-3] long with noise (real signal at end)",
        "verdict_treatment",
        "ru",
        "лечение по результатам анализов",
        "Сегодня была сложная погода, пациентка пришла промокшая, муж довёз. Долго "
        "рассказывала про новости из родни — у её сестры родился второй ребёнок. "
        "Спрашивала про разные программы. По делу: показала анализы — гипотиреоз "
        "субклинический, ТТГ 8.2, АТ-ТПО 320. Эндокринолог назначит эутирокс 50 мкг "
        "утром, контроль через 8 недель.",
    ),
    Case(
        "[EDGE-4] UZ source — verdict_treatment",
        "verdict_treatment",
        "uz",
        "лечение по результатам анализов",
        "Tahlillarda yuqori miqdorda chlamydia trachomatis aniqlandi. Doktor 14 kun "
        "davomida doxiciklin 100 mg kuniga 2 marta tayinladi. Davolanishdan 4 hafta "
        "keyin qayta tahlil topshiriladi",
    ),
    Case(
        "[EDGE-5] mixed RU/UZ",
        "verdict_rejected",
        "ru",
        "причина отказа врача (не подходит для программы)",
        "Pacientkada miyoma, BMI 38, врач aytdi что dasturga подходит emas — "
        "рекомендуют сначала vaznni tushirish bilan endokrinolog ko'ring",
    ),
]


def _section(title: str, ch: str = "=", width: int = 88) -> str:
    return ch * width + "\n" + title + "\n" + ch * width


async def main() -> None:
    settings = get_settings()
    if not settings.anthropic_api_key:
        print("ERROR: ANTHROPIC_API_KEY not set (check .env.test)")
        return

    normalizer = ClaudeSonnet46LLMNormalizer(api_key=settings.anthropic_api_key)

    print(_section("LLM NORMALIZER PROBE — Claude Sonnet 4.6"))
    print("Model:           claude-sonnet-4-6")
    print(f"Total cases:     {len(CASES)}")
    print("Method:          normalize_bilingual (full system prompt + 12 examples)")
    print("Concurrency:     5 (asyncio.Semaphore inside normalizer)")
    print("Outer timeout:   25s per call")
    print("Cache eligible:  yes — system prompt is ~2500 tokens (≥2048 floor)")
    print()

    total_start = time.perf_counter()
    failed_count = 0

    for i, case in enumerate(CASES, 1):
        case_start = time.perf_counter()
        result = await normalizer.normalize_bilingual(
            case.text,
            source_lang=case.source_lang,
            event_context=case.event_context,
        )
        elapsed_ms = int((time.perf_counter() - case_start) * 1000)

        if result.llm_failed:
            failed_count += 1

        marker = "✗ FAILED" if result.llm_failed else "✓"
        print("─" * 88)
        print(f"[{i:2d}/{len(CASES)}] {case.label}")
        print(
            f"      flow: {case.flow}  |  source_lang: {case.source_lang}  |  "
            f"latency: {elapsed_ms}ms  |  {marker}"
        )
        print(f"      event_context: {case.event_context}")
        print()
        print(f"  ┌─ INPUT ({len(case.text)} chars) " + "─" * 50)
        for line in case.text.split("\n"):
            print(f"  │ {line}")
        print()
        print("  ├─ OUTPUT")
        print(f"  │ short_ru: «{result.short_ru}»  ({len(result.short_ru)} chars)")
        print(f"  │ short_uz: «{result.short_uz}»  ({len(result.short_uz)} chars)")
        print(f"  │ full_ru:  {result.full_ru}")
        print(f"  │           ({len(result.full_ru)} chars)")
        print(f"  │ full_uz:  {result.full_uz}")
        print(f"  │           ({len(result.full_uz)} chars)")
        print(
            f"  └─ flags: normalized_by_llm={result.normalized_by_llm}, "
            f"llm_failed={result.llm_failed}"
        )
        print()

    total_elapsed_s = time.perf_counter() - total_start
    avg_ms = total_elapsed_s / len(CASES) * 1000
    success_count = len(CASES) - failed_count

    print(_section("SUMMARY", ch="="))
    print(f"Cases:    {len(CASES)} total")
    print(f"          {success_count} succeeded ({success_count / len(CASES):.0%})")
    print(f"          {failed_count} llm_failed ({failed_count / len(CASES):.0%})")
    print(f"Time:     {total_elapsed_s:.1f}s total  |  {avg_ms:.0f}ms avg per call")
    print()
    print("Notes:")
    print("  - First call has cache MISS (writes ~2500 tokens to cache)")
    print("  - Subsequent calls should be cache HIT (~90% input cost saved)")
    print("  - Watch the 'llm_call_succeeded' log lines — `cache_read_tokens` > 0")
    print("    after the first call confirms prompt cache is working")


if __name__ == "__main__":
    asyncio.run(main())
