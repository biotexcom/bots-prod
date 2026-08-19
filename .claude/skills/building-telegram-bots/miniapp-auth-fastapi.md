# initData validation wired into FastAPI

## FastAPI Integration

### Dependency for route protection

```python
from fastapi import Depends, HTTPException, Request

from libs.config import Settings


async def verify_telegram_init_data(
    request: Request,
    settings: Settings = Depends(get_settings),
) -> dict[str, str]:
    """FastAPI dependency that validates Telegram initData.

    Reads initData from either:
    - Authorization header: "tma <initData>"
    - Query parameter: ?initData=<value>
    """
    # Try Authorization header first (recommended for API calls)
    auth_header = request.headers.get("Authorization", "")
    if auth_header.startswith("tma "):
        init_data = auth_header[4:]
    else:
        # Fall back to query parameter
        init_data = request.query_params.get("initData", "")

    if not init_data:
        raise HTTPException(status_code=401, detail="Missing initData")

    try:
        return validate_init_data(init_data, settings.bot_token)
    except ValueError as e:
        raise HTTPException(status_code=401, detail=str(e)) from e


# Usage in route:
@router.get("/api/contact/{contact_id}")
async def get_contact(
    contact_id: int,
    init_data: dict = Depends(verify_telegram_init_data),
    repo: ContactByIdReader = Depends(get_repo),
):
    user = get_user_from_init_data(init_data)
    # user["id"] is the Telegram user ID
    contact = await repo.get_by_id(contact_id)
    return contact.model_dump()
```

### JavaScript side — sending initData

```javascript
// When making API calls from the Mini App, include initData in the header
const tg = window.Telegram.WebApp;

async function apiCall(path, options = {}) {
  const response = await fetch(path, {
    ...options,
    headers: {
      ...options.headers,
      "Authorization": `tma ${tg.initData}`,
      "Content-Type": "application/json",
    },
  });
  if (!response.ok) {
    if (response.status === 401) {
      tg.showAlert("Session expired. Please reopen the app.");
      tg.close();
      return;
    }
    throw new Error(`API error: ${response.status}`);
  }
  return response.json();
}
```

### Common validation mistakes

1. **Wrong HMAC argument order** — `hmac.new(bot_token, "WebAppData", ...)` is WRONG. The key is `"WebAppData"`, the message is `bot_token`
2. **Not URL-decoding values** — `parse_qs` handles this, but manual parsing often doesn't
3. **Including `hash` in data-check-string** — it must be excluded before sorting
4. **String comparison instead of `hmac.compare_digest`** — vulnerable to timing attacks
5. **Not checking `auth_date`** — allows replay attacks with old initData
6. **Sorting by value instead of key** — must sort alphabetically by key name
7. **Re-serializing JSON fields** — the `user` field is URL-encoded JSON with possible escaped slashes (`\/`). Use the original decoded string from `parse_qs`, NOT `json.dumps(json.loads(user_json))`. Re-serialization changes formatting and breaks the hash
