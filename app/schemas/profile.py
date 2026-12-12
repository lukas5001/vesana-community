"""Pydantic schemas for community profiles (browse + detail + JSON API)."""

from __future__ import annotations

import json
from datetime import datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from app.telemetry_checks import strip_telemetry_checks

# Tier of a profile. ``official`` / ``beta`` are curated by the Vesana team;
# ``community`` profiles are uploaded by self-hosters.
ProfileTier = str

# Display name used for official/beta profiles whose uploader is the Vesana team.
VESANA_TEAM_UPLOADER = "Vesana Team"


class CheckParam(BaseModel):
    """One human-readable setting of a check: a humanised label + a value."""

    key: str  # humanised label, e.g. "SNMP Version"
    value: str  # display value; secret values are masked to ``•••``


# Sicherheitsstufe je Check (Vesana #4372/#4589): dieselbe Form wie im Vesana-Bundle
# (`shared/check_security.py`): ``{"level": low|elevated|high, "reason": "..."}``.
SECURITY_LEVELS = ("low", "elevated", "high")
SECURITY_REASON_MAX = 500


class CheckSecurityPreview(BaseModel):
    level: str
    reason: str


def security_from_bundle(value: Any) -> CheckSecurityPreview | None:
    """Tolerant wie Vesanas ``parse_bundle_security``: Unlesbares ⇒ ``None``."""
    if not isinstance(value, dict):
        return None
    level = value.get("level")
    reason = value.get("reason")
    if level not in SECURITY_LEVELS or not isinstance(reason, str):
        return None
    reason = reason.strip()
    if not reason or len(reason) > SECURITY_REASON_MAX:
        return None
    return CheckSecurityPreview(level=level, reason=reason)


class CheckPreview(BaseModel):
    """A single check on a profile — like viewing a service in the Vesana app.

    Surfaces the check name, type and ALL of its settings (top-level fields such
    as ``oid`` plus the ``config`` dict, merged and humanised). Secret-VALUED
    settings are masked to ``•••`` (the setting is still listed so the user knows
    it exists); nested structures are skipped. An uploaded bundle can therefore
    never leak credentials through the public preview.
    """

    name: str
    check_type: str
    description: str | None = None
    settings: list[CheckParam] = Field(default_factory=list)
    # Sicherheitsstufe des Checks (None = nichts zu sagen) — die Vesana-Instanz zeigt
    # damit das Abzeichen schon vor der Installation (#4589).
    security: CheckSecurityPreview | None = None


class VersionSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: str
    version_tag: str
    is_current: bool
    created_at: datetime
    changelog_md: str | None = None


class ProfileSummary(BaseModel):
    """List-item view of a profile (no heavy/derived fields)."""

    id: str
    name: str
    vendor: str | None = None
    category: str | None = None
    icon: str | None = None
    tier: str
    approved: bool
    # Review workflow (C3): 'pending' | 'approved' | 'rejected'. Drives the
    # "🔄 Warte auf Review" badge in browse/detail.
    review_status: str = "approved"
    # Heuristic script-gate flag (C3); true if any check references a script.
    has_scripts: bool = False
    vote_score: int = 0
    download_count: int = 0
    import_count: int = 0
    tags: list[str] = []
    requires_agent: bool = False
    requires_collector: bool = False
    requires_snmp: bool = False
    requires_ssh: bool = False
    requires_api_token: bool = False
    # Geräte-API-KONTO (Benutzer + Passwort) — Migration 0012, Vesana #1497.
    requires_device_api: bool = False
    vesana_min_version: str | None = None
    latest_version_tag: str | None = None
    # Id of the current version — a consumer (e.g. the Vesana import proxy) needs
    # it to fetch /versions/{id}/bundle; the tag alone is not addressable.
    latest_version_id: str | None = None
    updated_at: datetime


class ProfileListResponse(BaseModel):
    items: list[ProfileSummary]
    total: int


class ProfileDetail(ProfileSummary):
    """Full detail view of a profile."""

    description_md: str | None = None
    created_at: datetime
    uploader: str
    current_changelog_md: str | None = None
    check_preview: list[CheckPreview] = []
    # Hinweise für den Host-Assistenten der Instanz (``profile.connection`` des
    # ausgelieferten Bundles): welche Zugangsdaten das Gerät braucht und wie man
    # sie anlegt. Die Instanz zeigt sie schon VOR dem Import — gerade auf einer
    # frischen Installation, wo noch kein Profil installiert ist.
    connection: dict[str, Any] | None = None


#: Obergrenze für die durchgereichte Anbindung (sie ist eine Handvoll Sätze).
CONNECTION_MAX_BYTES = 8192


def connection_from_bundle(bundle: dict[str, Any] | None) -> dict[str, Any] | None:
    """``profile.connection`` eines Bundles, oder ``None``.

    Nur ein JSON-Objekt unter der Größengrenze wird durchgereicht. Geprüft und
    ausgegeben wird es auf der Instanz (``shared/profile_connection.py``, die
    Oberfläche rendert Klartext, Links nur ``https://``)."""
    if not isinstance(bundle, dict):
        return None
    prof = bundle.get("profile")
    conn = prof.get("connection") if isinstance(prof, dict) else None
    if not isinstance(conn, dict) or not conn:
        return None
    try:
        if len(json.dumps(conn)) > CONNECTION_MAX_BYTES:
            return None
    except (TypeError, ValueError):
        return None
    return conn


# Config keys whose VALUE must never be shown (credentials etc.) — redacted.
# Setting KEYS whose VALUE is masked to ``•••``. The setting is STILL listed (so
# the user knows the check uses e.g. an SNMP community) — only the value hides.
_SECRET_KEY_HINTS = (
    "password",
    "secret",
    "token",
    "community",
    "credential",
    "auth",
    "passphrase",
    "apikey",
    "api_key",
    "private",
    "key",
)
# Structural keys that are not user-facing settings — plus profile-row
# metadata (ordering, auto-add, telemetry flag, confirmation cadence) that
# says nothing about WHAT the check measures. Thresholds/interval/mode stay.
_SKIP_KEYS = {
    "name",
    "check_type",
    "type",
    "config",
    "description",
    "id",
    "check_id",
    "profile_check_id",
    "profile_id",
    "auto_add",
    "sort_order",
    "is_telemetry",
    "confirmation_attempts",
    "confirmation_interval_seconds",
}
_MAX_SETTINGS = 20
_MAX_VALUE_LEN = 160
_ACRONYMS = {
    "oid": "OID",
    "snmp": "SNMP",
    "url": "URL",
    "uri": "URI",
    "ip": "IP",
    "http": "HTTP",
    "https": "HTTPS",
    "ssh": "SSH",
    "tls": "TLS",
    "ssl": "SSL",
    "dns": "DNS",
    "poe": "PoE",
    "id": "ID",
    "cpu": "CPU",
    "ram": "RAM",
    "api": "API",
    "tcp": "TCP",
    "udp": "UDP",
    "mac": "MAC",
    "wmi": "WMI",
}


def _looks_secret(key: str) -> bool:
    k = key.lower()
    return any(h in k for h in _SECRET_KEY_HINTS)


def _humanize(key: str) -> str:
    words = key.replace("-", " ").replace("_", " ").split()
    parts = [_ACRONYMS.get(w.lower(), w[:1].upper() + w[1:]) for w in words]
    return " ".join(parts) or key


def _setting_value(value: Any) -> str | None:
    if value is None or isinstance(value, (dict, list)):
        return None
    if isinstance(value, bool):
        return "yes" if value else "no"
    text = str(value).strip()
    if not text:
        return None
    if len(text) > _MAX_VALUE_LEN:
        text = text[:_MAX_VALUE_LEN] + "…"
    return text


def _collect_settings(check: dict, config: dict) -> list[CheckParam]:
    """Merge top-level check fields + config into humanised, masked settings.

    Mirrors how a service is shown in the Vesana app: every configured setting is
    listed (humanised label). Secret-valued settings are masked; nested values
    and structural keys are skipped.
    """
    out: list[CheckParam] = []
    seen: set[str] = set()
    for source in (check, config):
        if not isinstance(source, dict):
            continue
        for key, value in source.items():
            if not isinstance(key, str):
                continue
            kl = key.lower()
            if kl in _SKIP_KEYS or kl in seen:
                continue
            if _looks_secret(key):
                seen.add(kl)
                out.append(CheckParam(key=_humanize(key), value="•••"))
            else:
                sval = _setting_value(value)
                if sval is None:
                    continue
                seen.add(kl)
                out.append(CheckParam(key=_humanize(key), value=sval))
            if len(out) >= _MAX_SETTINGS:
                return out
    return out


def check_preview_from_bundle(bundle: dict[str, Any] | None) -> list[CheckPreview]:
    """Derive a safe, informative per-check settings view from a profile bundle.

    Shows every configured setting of each check (top-level fields like ``oid``
    plus the ``config`` dict, humanised), with secret VALUES masked. An untrusted
    uploaded bundle can never leak credentials. Malformed/missing data degrades
    gracefully to an empty list.

    Agent telemetry checks are dropped: they run invisibly in the background in
    every Vesana instance and must never be listed as checks — not on the website
    and not in the API preview the Vesana app renders. Already-stored bundles
    still contain them, so filtering happens on DISPLAY too, not only on ingest
    (see ``app/telemetry_checks.py``).
    """
    if not isinstance(bundle, dict):
        return []
    checks = bundle.get("checks")
    if not isinstance(checks, list):
        return []

    preview: list[CheckPreview] = []
    for check in strip_telemetry_checks(checks):
        if not isinstance(check, dict):
            continue
        name = check.get("name")
        check_type = check.get("check_type") or check.get("type")
        if not isinstance(name, str) or not isinstance(check_type, str):
            continue
        config = check.get("config") if isinstance(check.get("config"), dict) else {}
        desc = check.get("description")
        preview.append(
            CheckPreview(
                name=name,
                check_type=check_type,
                description=(desc.strip() if isinstance(desc, str) and desc.strip() else None),
                settings=_collect_settings(check, config),
                security=security_from_bundle(check.get("security")),
            )
        )
    return preview
