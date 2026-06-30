"""Dynamic webapp page — embeds form data as JSON in HTML."""

from __future__ import annotations

from pathlib import Path

import structlog
from dishka.integrations.fastapi import DishkaRoute, FromDishka
from fastapi import APIRouter
from fastapi.responses import HTMLResponse

from apps.call_bot.api.routes.webapp.schemas import FormResponse
from apps.call_bot.errors import ContactNotFoundError
from apps.call_bot.services.protocols import PageDataReader

logger = structlog.get_logger(__name__)

_HTML_TEMPLATE = Path("webapp/index.html").read_text()
_MARKER = "<!--__DATA__-->"

if _MARKER not in _HTML_TEMPLATE:
    msg = f"Marker {_MARKER!r} not found in webapp/index.html"
    raise RuntimeError(msg)

router = APIRouter(route_class=DishkaRoute)


@router.get("/webapp", response_class=HTMLResponse)
async def get_webapp_page(
    page_reader: FromDishka[PageDataReader],
    contact_id: int | None = None,
) -> HTMLResponse:
    """Serve webapp HTML with embedded form data.

    Falls back to plain HTML (no embedded data) when contact_id is
    missing, invalid, or the contact is not found.
    """
    if not contact_id or contact_id < 1:
        logger.debug("webapp_page_no_contact_id")
        return HTMLResponse(content=_HTML_TEMPLATE)

    try:
        form_data = await page_reader.get_page_data(contact_id)
    except ContactNotFoundError:
        logger.warning("webapp_page_contact_not_found", contact_id=contact_id)
        return HTMLResponse(content=_HTML_TEMPLATE)
    except Exception:
        # Graceful degradation: DB/service down → serve plain HTML,
        # frontend falls back to API fetch. Log for TelegramErrorHandler alert.
        logger.exception("webapp_page_data_error", contact_id=contact_id)
        return HTMLResponse(content=_HTML_TEMPLATE)

    response = FormResponse.model_validate(form_data, from_attributes=True)
    json_str = response.model_dump_json()
    # Escape </ to prevent </script> injection in HTML context
    safe_json = json_str.replace("</", r"<\/")
    script_tag = f'<script id="__DATA__" type="application/json">{safe_json}</script>'
    html = _HTML_TEMPLATE.replace(_MARKER, script_tag)

    logger.info("webapp_page_served", contact_id=contact_id)
    return HTMLResponse(content=html)
