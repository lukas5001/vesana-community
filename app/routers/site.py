"""Was von der öffentlichen Website übrig bleibt: ``/`` leitet auf GitHub.

Fragen, Wünsche und Rückmeldungen zu Profilen laufen im öffentlichen Repo
``vesana-org/community``. Eine Website, Sprachwahl oder Anmeldung gibt es nicht.
"""

from __future__ import annotations

from fastapi import APIRouter, status
from fastapi.responses import RedirectResponse

router = APIRouter(include_in_schema=False)

COMMUNITY_URL = "https://github.com/vesana-org/community"


@router.get("/")
def root() -> RedirectResponse:
    return RedirectResponse(url=COMMUNITY_URL, status_code=status.HTTP_302_FOUND)
