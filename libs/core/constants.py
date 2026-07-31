from typing import Final

# The trainee call-list hard cap. Single source of truth — call_bot re-exports
# this so libs/ad_intake can enforce the cap without importing a feature project
# (monorepo boundary). A trainee holds at most this many status='assigned'
# (unprocessed) contacts; a processed contact becomes 'called' and frees a slot.
BATCH_SIZE: Final[int] = 10

# Fixed key for pg_advisory_xact_lock — serializes the count→assign critical
# section of ad-intake so two concurrent webhooks cannot both fill the last slot.
AD_ASSIGN_ADVISORY_LOCK_KEY: Final[int] = 778_866_001

# Namespace for the per-NUMBER advisory locks (libs/repositories/phone_guard.py)
# — the second int of pg_advisory_xact_lock(ns, hashtext(digits)) is the number
# itself, so two savers of ONE number serialize while everybody else runs free.
PHONE_GUARD_LOCK_NS: Final[int] = 778_866_002
