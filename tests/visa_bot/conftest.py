"""visa_bot test fixtures and data factories."""

from datetime import date
from typing import Any
from uuid import UUID

from supabase import AsyncClient
from visa_bot.common.constants import DB_SCHEMA
from visa_bot.models.extension import Extension
from visa_bot.models.girl import Girl
from visa_bot.models.passport import Passport
from visa_bot.models.program import Program
from visa_bot.models.stay import Stay


async def delete_all_visa(supabase: AsyncClient) -> None:
    """Delete all visa_bot data. Girls CASCADE deletes everything."""
    await (
        supabase.schema(DB_SCHEMA)
        .table("girls")
        .delete()
        .neq("id", "00000000-0000-0000-0000-000000000000")
        .execute()
    )


async def create_test_girl(
    supabase: AsyncClient,
    *,
    first_name: str = "Тест",
    last_name: str = "Тестова",
    patronymic: str | None = None,
    date_of_birth: date = date(1995, 5, 15),
    current_country: str = "ua",
    status: str = "active",
) -> Girl:
    """Create a test girl in visa_bot.girls."""
    data: dict[str, Any] = {
        "first_name": first_name,
        "last_name": last_name,
        "date_of_birth": date_of_birth.isoformat(),
        "current_country": current_country,
        "status": status,
    }
    if patronymic:
        data["patronymic"] = patronymic
    response = await supabase.schema(DB_SCHEMA).table("girls").insert(data).execute()
    return Girl.model_validate(response.data[0])


async def create_test_passport(
    supabase: AsyncClient,
    girl_id: UUID,
    *,
    passport_number: str = "FE123456",
    full_name: str = "TEST TESTOVA",
    valid_until: date = date(2030, 12, 31),
    is_current: bool = True,
) -> Passport:
    """Create a test passport in visa_bot.passports."""
    data = {
        "girl_id": str(girl_id),
        "passport_number": passport_number,
        "full_name": full_name,
        "valid_until": valid_until.isoformat(),
        "is_current": is_current,
    }
    response = (
        await supabase.schema(DB_SCHEMA).table("passports").insert(data).execute()
    )
    return Passport.model_validate(response.data[0])


async def create_test_stay(
    supabase: AsyncClient,
    girl_id: UUID,
    passport_id: UUID,
    *,
    country: str = "ua",
    entry_date: date = date(2026, 1, 15),
    exit_date: date | None = None,
    source: str = "manual",
) -> Stay:
    """Create a test stay in visa_bot.stays."""
    data: dict[str, Any] = {
        "girl_id": str(girl_id),
        "passport_id": str(passport_id),
        "country": country,
        "entry_date": entry_date.isoformat(),
        "source": source,
    }
    if exit_date:
        data["exit_date"] = exit_date.isoformat()
    response = await supabase.schema(DB_SCHEMA).table("stays").insert(data).execute()
    return Stay.model_validate(response.data[0])


async def create_test_extension(
    supabase: AsyncClient,
    girl_id: UUID,
    passport_id: UUID,
    *,
    country: str = "ua",
    type_: str = "dms_extension",
    end_date: date = date(2026, 6, 15),
) -> Extension:
    """Create a test extension in visa_bot.extensions."""
    data = {
        "girl_id": str(girl_id),
        "passport_id": str(passport_id),
        "country": country,
        "type": type_,
        "end_date": end_date.isoformat(),
    }
    response = (
        await supabase.schema(DB_SCHEMA).table("extensions").insert(data).execute()
    )
    return Extension.model_validate(response.data[0])


async def create_test_program(
    supabase: AsyncClient,
    girl_id: UUID,
    *,
    program_number: int = 1,
    status: str = "active",
) -> Program:
    """Create a test program in visa_bot.programs."""
    data = {
        "girl_id": str(girl_id),
        "program_number": program_number,
        "status": status,
    }
    response = await supabase.schema(DB_SCHEMA).table("programs").insert(data).execute()
    return Program.model_validate(response.data[0])
