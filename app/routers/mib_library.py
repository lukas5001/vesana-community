"""JSON-API der MIB-Bibliothek.

Lesen ist öffentlich wie die Icon-Bibliothek: ausgeliefert werden
Schnittstellen-Fakten (OIDs, Namen, Typen, Wertelisten) — der Originaltext nur
bei erlaubender Lizenz. Instanzen rufen serverseitig, der Browser eines Kunden
spricht nie direkt mit dem Hub.

Veröffentlichen/Entfernen gibt es über HTTP nicht — nur am Server per
``python -m app.publish_mib`` bzw. ``python -m app.kurator`` (2026-12-08).

Vorschläge von Instanzen (``/api/v1/mib-submissions``) gibt es seit dem Umbau
zur Vesana-Bibliothek (2026-11-07) nicht mehr — die Bibliothek pflegt nur der
Hersteller.
"""

from __future__ import annotations

import json
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response
from fastapi.responses import PlainTextResponse
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.db import get_db
from app.services import mib_library as lib

router = APIRouter(tags=["mib-library"])
DbDep = Annotated[Session, Depends(get_db)]


class MibListResponse(BaseModel):
    items: list[dict[str, Any]]
    total: int


@router.get("/api/v1/mibs", response_model=MibListResponse)
def list_mibs(
    db: DbDep,
    q: str | None = Query(None, max_length=128),
    enterprise: str | None = Query(
        None, max_length=64, description="exakter Hersteller-Zweig 1.3.6.1.4.1.<n>"
    ),
    oid: str | None = Query(
        None, max_length=600, description="liefert Module, deren Hersteller-Zweig diese OID enthält"
    ),
    limit: int = Query(50, ge=1, le=200),
    offset: int = Query(0, ge=0),
) -> MibListResponse:
    rows = lib.search(db, q=q, enterprise=enterprise, oid=oid)
    return MibListResponse(
        items=[lib.summary(r) for r in rows[offset : offset + limit]], total=len(rows)
    )


@router.get("/api/v1/mibs/{module}")
def get_mib(
    module: str, request: Request, db: DbDep, revision: str | None = Query(None, max_length=32)
) -> Response:
    row = lib.get_module(db, module, revision)
    etag = f'"{row.sha256}"'
    if request.headers.get("if-none-match") == etag:
        return Response(status_code=304, headers={"ETag": etag})
    body = {**lib.summary(row), "directory": row.directory}
    return Response(
        content=json.dumps(body),
        media_type="application/json",
        headers={"ETag": etag, "Cache-Control": "public, max-age=3600"},
    )


@router.get("/api/v1/mibs/{module}/source", response_class=PlainTextResponse)
def get_mib_source(
    module: str, db: DbDep, revision: str | None = Query(None, max_length=32)
) -> PlainTextResponse:
    row = lib.get_module(db, module, revision)
    if not row.license_allows_source or not row.source_text:
        raise HTTPException(status_code=404, detail="source text not available for this module")
    return PlainTextResponse(
        row.source_text,
        headers={
            "X-Content-Type-Options": "nosniff",
            "Content-Disposition": f'inline; filename="{row.module}.mib"',
        },
    )
