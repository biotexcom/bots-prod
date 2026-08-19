# Pydantic v2 Validation Patterns for FastAPI

## Contents

- [ConfigDict Options](#configdict-options)
- [field_validator with Custom Error Codes](#field-validator-with-custom-error-codes)
- [Auth Schema Patterns](#auth-schema-patterns)

## ConfigDict Options

| Option | When to use | Example |
|--------|-------------|---------|
| `frozen=True` | All response schemas, read-only models | `ConfigDict(frozen=True)` |
| `from_attributes=True` | Response schemas that serialize frozen dataclasses | `ConfigDict(frozen=True, from_attributes=True)` |
| `populate_by_name=True` | Models with `Field(alias=...)` that also accept Python names | External API models (camelCase aliases) |
| `extra="allow"` | Models for external APIs where unknown fields should be preserved | `CallData` from Unitalk (future-proof) |

### Response schemas (GET endpoints)

```python
class FormResponse(BaseModel):
    model_config = ConfigDict(frozen=True, from_attributes=True)
    name: str | None = None
    age: int | None = None
    phones: list[PhoneResponse] = []
```

Always `frozen=True` — response schemas are read-only. Add `from_attributes=True` when the source is a frozen dataclass (service layer returns).

### Request schemas (PUT/POST endpoints)

```python
class FormUpdateRequest(BaseModel):
    name: str | None = None
    age: int | None = Field(None, ge=0, le=100)
    height: int | None = Field(None, ge=0, le=250)
    weight: int | None = Field(None, ge=0, le=200)
    city: City | None = None
    blood_type: BloodType | None = None
    phones: list[PhoneInput]
```

No `frozen` — Pydantic needs to mutate during validation. No `from_attributes` — parsing from JSON dict, not dataclass. Use `Field()` for numeric range constraints. Use domain enums directly for strict value validation.

### External API models

```python
class CallData(BaseModel):
    model_config = ConfigDict(frozen=True, populate_by_name=True, extra="allow")
    seconds_full_time: int = Field(alias="secondsFullTime")
    seconds_talk: int = Field(alias="secondsTalk")
```

`extra="allow"` preserves unknown fields from the external API — future-proofs against schema changes. `populate_by_name=True` lets you construct with either `seconds_full_time=5` or `secondsFullTime=5`.

## field_validator with Custom Error Codes

Pydantic `field_validator` raises `ValueError` with a string message. FastAPI wraps these in standard 422 responses. The string becomes the error detail — use it as an error code, not a human message:

```python
class FormUpdateRequest(BaseModel):
    name: str | None = None

    @field_validator("name", mode="before")
    @classmethod
    def validate_name(cls, v: str | None) -> str | None:
        if v is None:
            return None
        v = v.strip()
        if not v:
            return None
        if len(v) < 3 or len(v) > 100:
            raise ValueError("name_length_invalid")

        # Check alphabet consistency — no mixed Cyrillic+Latin
        has_cyrillic = bool(re.search(r"[а-яА-ЯёЁ]", v))
        has_latin = bool(re.search(r"[a-zA-Z]", v))
        if has_cyrillic and has_latin:
            raise ValueError("name_mixed_alphabets")

        words = v.split()
        if len(words) > 3:
            raise ValueError("name_too_many_words")

        return v.title()  # normalize to Title Case
```

### Error code conventions

- Snake_case string codes: `"name_length_invalid"`, `"age_out_of_range"`, `"invalid_phone_format"`
- Frontend maps codes to bilingual messages — no translated text in API
- Pydantic's default 422 format wraps your `ValueError` message in the standard structure:
  ```json
  {
    "detail": [
      {
        "type": "value_error",
        "loc": ["body", "name"],
        "msg": "Value error, name_length_invalid",
        "input": "ab"
      }
    ]
  }
  ```

### Service-level validation

Business rules that span multiple fields or require DB access belong in the service, not in Pydantic validators:

```python
# In service — raises domain exception, not ValueError
class ContactFormService:
    async def _validate_phones(self, phones: list[PhoneUpdate]) -> None:
        if len(phones) > 5:
            raise PhoneValidationError("too_many_phones")

        primary_count = sum(1 for p in phones if p.is_primary)
        if primary_count != 1:
            raise PhoneValidationError("exactly_one_primary")

        for phone in phones:
            parsed = phonenumbers.parse(phone.phone, phone.country_code)
            if not phonenumbers.is_valid_number(parsed):
                raise PhoneValidationError("invalid_phone")
```

The route handler catches `PhoneValidationError` and converts to `HTTPException(422, detail=exc.message)`.

### Validation placement rule

| What | Where | Mechanism |
|------|-------|-----------|
| Field format (length, range, regex) | Pydantic schema | `Field()`, `field_validator` |
| Enum membership | Pydantic schema | Use domain enum as type annotation |
| Cross-field rules | Service | Domain exception |
| DB-dependent rules (uniqueness, FK) | Service + DB constraint | Domain exception + DB error handling |

## Auth Schema Patterns

Auth schemas are simple frozen models that carry validated identity:

```python
class TelegramUser(BaseModel):
    model_config = ConfigDict(frozen=True)
    id: int
    first_name: str
    last_name: str | None = None
    username: str | None = None
    language_code: str | None = None
```

The auth dependency (`get_telegram_user`) creates this from validated initData. Endpoints receive it as a typed parameter:

```python
@router.get("/form/{contact_id}")
async def get_form(
    contact_id: int,
    user: TelegramUser = Depends(get_telegram_user),
    ...
```

This pattern separates auth validation (in the dependency) from business logic (in the service). The service receives `telegram_id: int` — a primitive, not the auth schema.
