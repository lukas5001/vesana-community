"""Projekt CZ (12/2026): die Detail-Vorschau reicht ``profile.connection`` durch.

Die Instanz zeigt damit im Host-Assistenten schon VOR dem Import, welche
Zugangsdaten ein Gerät braucht — auf einer frischen Installation ist noch kein
Profil installiert, die Hinweise kämen sonst nie an.
"""

from __future__ import annotations

from app.schemas import ProfileDetail, connection_from_bundle
from app.schemas.profile import CONNECTION_MAX_BYTES

CONN = {
    "kind": "network",
    "snmp": {"help": "SNMP v2c or v3, read-only.", "help_de": "SNMP v2c oder v3, nur lesend."},
    "setup_url": "https://docs.vesana.org/en/integrationen/snmp-geraete/",
}


def test_connection_wird_aus_dem_bundle_gelesen():
    assert connection_from_bundle({"profile": {"name": "x", "connection": CONN}}) == CONN


def test_ohne_anbindung_none():
    assert connection_from_bundle(None) is None
    assert connection_from_bundle({}) is None
    assert connection_from_bundle({"profile": {"name": "x"}}) is None
    assert connection_from_bundle({"profile": {"connection": {}}}) is None
    assert connection_from_bundle({"profile": {"connection": "cloud"}}) is None
    assert connection_from_bundle({"profile": "kaputt"}) is None


def test_uebergrosse_anbindung_wird_nicht_durchgereicht():
    gross = {"snmp": {"help": "x" * (CONNECTION_MAX_BYTES + 1)}}
    assert connection_from_bundle({"profile": {"connection": gross}}) is None


def test_detail_schema_traegt_das_feld():
    assert "connection" in ProfileDetail.model_fields


def test_detail_endpunkt_setzt_das_feld():
    src = open("app/routers/profiles.py", encoding="utf-8").read()
    assert "connection=connection_from_bundle(bundle)" in src
