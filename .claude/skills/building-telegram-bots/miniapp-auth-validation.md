# Server-Side initData Validation

## Contents

- [HMAC-SHA-256 Validation](#hmac-sha-256-validation)
- [Ed25519 Signature Validation](#ed25519-signature-validation)
- [auth_date Expiry Check](#auth-date-expiry-check)
- [Python Implementation](#python-implementation)

---

## HMAC-SHA-256 Validation

This is the standard validation method — your server uses the bot token to verify that initData came from Telegram.

### Algorithm (step by step)

1. **Parse** the `initData` query string into key-value pairs
2. **Extract** the `hash` value and remove it from the pairs
3. **Remove** the `signature` field if present (Bot API 8.0+)
4. **Sort** remaining pairs alphabetically by key
5. **Build** the data-check-string: join as `key=value` pairs separated by `\n` (0x0A)
6. **Compute** the secret key: `HMAC-SHA256(key="WebAppData", msg=bot_token)`
7. **Compute** the hash: `HMAC-SHA256(key=secret_key, msg=data_check_string)`
8. **Compare** the computed hash (hex) with the extracted `hash` value

### CRITICAL: HMAC argument order

The #1 source of bugs is getting the key/message arguments backwards.

```
Step 6: secret_key = HMAC-SHA256(key="WebAppData", msg=bot_token)
                                  ^^^^             ^^^^
                                  KEY is the       MESSAGE is the
                                  literal string   bot token

Step 7: hash = HMAC-SHA256(key=secret_key, msg=data_check_string)
```

In Python's `hmac` module: `hmac.new(key, msg, digestmod)`
- Step 6: `hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256)`
- Step 7: `hmac.new(secret_key, data_check_string.encode(), hashlib.sha256)`

### Data-check-string format

```
auth_date=1234567890
query_id=AAHdF6IQAAAAAN0XohDhrOrc
user={"id":123456789,"first_name":"John","last_name":"Doe","username":"johndoe","language_code":"en"}
```

- Fields sorted alphabetically by key name
- Each field on its own line (`\n` separator)
- `hash` and `signature` fields are EXCLUDED
- Values are URL-decoded (use the decoded value, not the percent-encoded form)
- The `user` field value is a JSON string (as-is from the query string, after URL decoding)

---

## Ed25519 Signature Validation

Available from Bot API 8.0+. Allows third-party servers (not the bot owner) to validate initData without knowing the bot token.

### Public Keys (hex-encoded)

| Environment | Public Key |
|-------------|-----------|
| Test | `40055058a4ee38156a06562e52eece92a771bcd8346a8c4615cb7376eddf72ec` |
| Production | `e7bf03a2fa4602af4580703d88dda5bb59f32ed8b02a56c187fe7d34caed242d` |

### Algorithm

1. **Parse** initData, extract `signature` field
2. **Base64url decode** the signature
3. **Build** data-check-string: `"<bot_id>:WebAppData\n"` + sorted key=value pairs (excluding `hash` and `signature`)
4. **Verify** Ed25519 signature against the data-check-string using Telegram's public key

Note the data-check-string format differs from HMAC: it starts with `bot_id:WebAppData\n`.

---

## auth_date Expiry Check

Telegram recommends checking `auth_date` to prevent replay attacks. A reasonable window is 5 minutes (300 seconds) for interactive forms, or up to 1 hour for less sensitive operations.

```python
import time

MAX_AUTH_AGE = 300  # 5 minutes

auth_date = int(parsed_data["auth_date"])
if time.time() - auth_date > MAX_AUTH_AGE:
    raise ValueError("initData expired")
```

---

## Python Implementation

### Complete validation function

```python
import hashlib
import hmac
import time
from urllib.parse import parse_qs, unquote


def validate_init_data(
    init_data: str,
    bot_token: str,
    *,
    max_age: int = 300,
) -> dict[str, str]:
    """Validate Telegram WebApp initData.

    Args:
        init_data: Raw initData query string from Telegram.WebApp.initData
        bot_token: Your bot's token from BotFather
        max_age: Maximum age in seconds (0 = no expiry check)

    Returns:
        Parsed and validated data as dict

    Raises:
        ValueError: If validation fails
    """
    # Parse query string
    parsed = dict(
        (k, v[0])
        for k, v in parse_qs(init_data, keep_blank_values=True).items()
    )

    # Extract and remove hash
    received_hash = parsed.pop("hash", None)
    if not received_hash:
        raise ValueError("Missing hash in initData")

    # Remove signature if present (not part of HMAC check)
    parsed.pop("signature", None)

    # Check auth_date expiry
    auth_date_str = parsed.get("auth_date")
    if not auth_date_str:
        raise ValueError("Missing auth_date in initData")

    if max_age > 0:
        auth_date = int(auth_date_str)
        if time.time() - auth_date > max_age:
            raise ValueError("initData expired")

    # Build data-check-string: sorted key=value pairs joined by \n
    data_check_string = "\n".join(
        f"{k}={v}" for k, v in sorted(parsed.items())
    )

    # Compute secret key: HMAC-SHA256(key="WebAppData", msg=bot_token)
    secret_key = hmac.new(
        b"WebAppData",
        bot_token.encode(),
        hashlib.sha256,
    ).digest()

    # Compute hash: HMAC-SHA256(key=secret_key, msg=data_check_string)
    computed_hash = hmac.new(
        secret_key,
        data_check_string.encode(),
        hashlib.sha256,
    ).hexdigest()

    # Compare (constant-time)
    if not hmac.compare_digest(computed_hash, received_hash):
        raise ValueError("Invalid initData hash")

    # Restore hash for completeness
    parsed["hash"] = received_hash
    return parsed
```

### Extract user from validated data

```python
import json


def get_user_from_init_data(validated_data: dict[str, str]) -> dict:
    """Extract user object from validated initData."""
    user_json = validated_data.get("user")
    if not user_json:
        raise ValueError("No user in initData")
    return json.loads(user_json)
```

---
