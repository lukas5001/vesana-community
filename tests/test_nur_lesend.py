"""🔒 Die Bibliothek ist ein rein lesender Dienst (Lukas 2026-12-08: „komplett
weg damit, wir wollen Angriffsflächen minimieren … alles soll secure sein").

Kein schreibender HTTP-Weg, keine Anmeldung, keine Sitzung, keine Oberfläche,
keine öffentliche API-Landkarte. Gepflegt wird nur am Server (``app.kurator``,
``app.publish_mib``, ``app.sync_icon_library``) bzw. per SQL + Signieren von der
devbox. Wer hier eine Route mit POST/PUT/PATCH/DELETE einführt, macht diesen
Anker rot — das ist Absicht.
"""

from __future__ import annotations

import ast
from pathlib import Path

APP = Path(__file__).resolve().parents[1] / "app"


def _routen(routes, prefix: str = ""):
    """Alle Routen samt Methoden — auch durch eingebundene Router hindurch
    (FastAPI ≥ 0.140 kopiert sie nicht mehr in ``app.routes``)."""
    for route in routes:
        inner = getattr(route, "original_router", None)
        if inner is not None:
            ctx = getattr(route, "include_context", None)
            yield from _routen(inner.routes, prefix + (getattr(ctx, "prefix", "") or ""))
        else:
            yield prefix + getattr(route, "path", ""), set(getattr(route, "methods", None) or ())


def test_jede_route_ist_nur_lesend() -> None:
    from app.main import create_app

    routen = list(_routen(create_app().routes))
    schreibend = [(p, sorted(m)) for p, m in routen if m - {"GET", "HEAD"}]
    assert schreibend == []
    # und es gibt sie wirklich: die Instanzen brauchen diese Lesewege
    pfade = {p for p, _ in routen}
    for noetig in (
        "/api/v1/profiles",
        "/api/v1/profiles/match-rules",
        "/api/v1/profiles/{profile_id}/versions/{version_id}/signed",
        "/api/v1/icon-library",
        "/api/v1/icon-library/{slug}/file",
        "/api/v1/mibs",
        "/api/v1/mibs/{module}",
        "/api/v1/profile-lint",
        "/health",
    ):
        assert noetig in pfade, noetig


def test_keine_doku_seiten_und_kein_schema(client) -> None:
    for pfad in ("/docs", "/redoc", "/openapi.json", "/docs/oauth2-redirect"):
        assert client.get(pfad).status_code == 404, pfad


def test_keine_sitzung_und_kein_cookie(client) -> None:
    from app.main import create_app

    app = create_app()
    namen = {m.cls.__name__ for m in app.user_middleware}
    assert "SessionMiddleware" not in namen
    r = client.get("/health")
    assert "set-cookie" not in r.headers
    assert r.headers["x-robots-tag"] == "noindex"
    assert "default-src 'none'" in r.headers["content-security-policy"]


def test_kein_code_fuer_anmeldung_formulare_oder_vorlagen() -> None:
    """Quelltext-Anker: keine Templates, kein Formular-Parsing, kein Passwort/TOTP."""
    verboten_imports = {"jinja2", "jwt", "segno", "itsdangerous", "multipart"}
    verboten_namen = {"Form", "Jinja2Templates", "SessionMiddleware", "OAuth2PasswordBearer"}
    for datei in APP.rglob("*.py"):
        baum = ast.parse(datei.read_text(encoding="utf-8"))
        for knoten in ast.walk(baum):
            if isinstance(knoten, ast.Import):
                for a in knoten.names:
                    assert a.name.split(".")[0] not in verboten_imports, (datei, a.name)
            elif isinstance(knoten, ast.ImportFrom) and knoten.module:
                assert knoten.module.split(".")[0] not in verboten_imports, (datei, knoten.module)
                for a in knoten.names:
                    assert a.name not in verboten_namen, (datei, a.name)
    assert not (APP / "templates").exists()
    assert not (APP / "static").exists()
    assert not (APP / "auth").exists()
