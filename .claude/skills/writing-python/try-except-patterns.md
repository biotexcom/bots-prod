# Try/except — common patterns to flag

## Contents

- [`except KeyError` on a dict access](#except-keyerror-on-a-dict-access)
- [`except AttributeError` on attribute access](#except-attributeerror-on-attribute-access)
- [`except TypeError` as a type switch](#except-typeerror-as-a-type-switch)
- [`except ValueError` on a conversion](#except-valueerror-on-a-conversion)
- [`except Exception` in the middle of logic](#except-exception-in-the-middle-of-logic)

## Common Patterns to Flag

These are patterns that are frequently wrong. Not all instances are bugs — some
are intentional and appropriate — but each one deserves scrutiny.

### `except KeyError` on a dict access

```python
# Suspect — by-catch risk from any KeyError in compute_value()
try:
    value = cache[compute_key(item)]
except KeyError:
    value = compute_value(item)
    cache[compute_key(item)] = value
```

Fix: use `key = compute_key(item)` then `if key in cache:` / `else:`, or
`cache.get(key)`, or `cache.setdefault(key, ...)`.

### `except AttributeError` on attribute access

```python
# Suspect — catches AttributeError from anywhere inside some_method()
try:
    result = obj.some_method()
except AttributeError:
    result = fallback()
```

Fix: use `if hasattr(obj, "some_method"):` or check the type. If the intent
is duck-typing, use a protocol or ABC.

### `except TypeError` as a type switch

```python
# Suspect — TypeError from bugs in process() is silenced
try:
    return process(items)
except TypeError:
    return process([items])
```

Fix: use `isinstance()` to check the type explicitly.

### `except ValueError` on a conversion

The answer depends on whether the function being called documents this
exception as part of its validation API:

```python
# Correct — int() is a parser. ValueError is how it reports invalid input.
# This is appropriate when text comes from outside the system.
try:
    n = int(text)
except ValueError:
    n = 0

# Correct — json.loads is a parser. JSONDecodeError (a ValueError subclass)
# is its validation API. There is no way to check validity without parsing.
try:
    data = json.loads(raw)
except json.JSONDecodeError:
    data = None

# Correct — datetime.strptime does validation as parsing.
try:
    dt = datetime.strptime(s, "%Y-%m-%d")
except ValueError:
    dt = None
```

```python
# Suspect — text comes from internal logic. Why is it ever non-numeric?
# The ValueError signals a bug upstream, not invalid external input.
try:
    n = int(record.count_field)
except ValueError:
    n = 0
```

The question is: **is the value being parsed something the system received from
outside (user input, file content, API response), or something the system
produced internally?** For external input, the parser's exception is the
expected validation mechanism. For internal values, a ValueError means something
is already wrong upstream and catching it hides the real problem.

### `except Exception` in the middle of logic

```python
# Almost always wrong — silences all bugs in the entire block
try:
    result = complex_operation(data)
except Exception:
    logger.error("operation failed")
    result = None
```

Fix: identify the specific exceptions that `complex_operation` can raise from
external state, and catch only those.
