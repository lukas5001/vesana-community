"""FastAPI application factory for vesana-community — die Vesana-Bibliothek.

Seit 2026-12-08 ein REIN LESENDER Dienst: Instanzen holen signierte Profile,
Icons und MIBs über ``GET /api/v1/*``. Es gibt keine Oberfläche, keine
Anmeldung, keine Sitzung und keinen schreibenden HTTP-Weg — gepflegt wird die
Bibliothek ausschließlich am Server (``python -m app.kurator``,
``python -m app.publish_mib``) bzw. von der devbox aus (Signieren,
``scripts/library_sign.py`` im Vesana-Repo).

🔒 ``tests/test_nur_lesend.py``: jede Route ist GET/HEAD, keine Doku-Seiten.
"""

from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import PlainTextResponse

from app.routers import health, icon_library, mib_library, profiles, site
from app.version import VERSION

# Antworten sind JSON, SVG/Rasterbilder oder Text — nie ein Dokument, das
# Skripte laden dürfte.
_CSP = "default-src 'none'; frame-ancestors 'none'; base-uri 'none'; form-action 'none'"


def create_app() -> FastAPI:
    # Keine Swagger-/ReDoc-Seiten und kein Schema: niemand außer den Instanzen
    # braucht die API, und eine öffentliche Landkarte hilft nur Angreifern.
    app = FastAPI(
        title="Vesana Library",
        version=VERSION,
        docs_url=None,
        redoc_url=None,
        openapi_url=None,
    )

    @app.middleware("http")
    async def _security_headers(request, call_next):
        """Baseline security headers on every response."""
        response = await call_next(request)
        response.headers.setdefault("Content-Security-Policy", _CSP)
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("Referrer-Policy", "no-referrer")
        response.headers.setdefault("X-Robots-Tag", "noindex")
        return response

    @app.get("/robots.txt", include_in_schema=False)
    def _robots() -> PlainTextResponse:
        return PlainTextResponse("User-agent: *\nDisallow: /\n")

    app.include_router(health.router)
    app.include_router(profiles.router)
    app.include_router(profiles.lint_router)
    app.include_router(icon_library.router)
    app.include_router(mib_library.router)
    # "/" → GitHub (Fragen und Wünsche laufen dort).
    app.include_router(site.router)

    return app


app = create_app()
