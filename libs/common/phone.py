"""Phone helpers shared across projects (DRY — see AD1 design §2a/§2)."""

from __future__ import annotations


def normalize_phone(raw: str) -> str:
    """Strip leading ``+``, spaces and dashes → digit-only storage/lookup form.

    Canonical home for the ``lstrip("+").replace(" ", "").replace("-", "")``
    string that is already copy-pasted in three call-sites
    (``contact_phone_repo``, ``add_contact``, ``call_service``). Those are
    migration targets for a SEPARATE phase — behaviour is identical.

    ``contact_phones`` stores digits WITHOUT ``+``, so
    ``normalize_phone(parse_uz_phone(raw))`` yields the stored form.
    """
    return raw.lstrip("+").replace(" ", "").replace("-", "")
