"""Tests for the profile library (pure logic + DB-backed API)."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

from app.schemas import (
    CheckPreview,
    ProfileSummary,
    check_preview_from_bundle,
)
from app.services.bundle_check import validate_bundle
from app.services.ranking import RECENCY_BOOST, trending_score
from app.telemetry_checks import AGENT_TELEMETRY_CHECK_TYPES

from .conftest import requires_db

NOW = datetime(2026, 5, 30, 12, 0, 0, tzinfo=UTC)


# --------------------------------------------------------------------------- #
# Pure-logic tests (no DB)
# --------------------------------------------------------------------------- #
def test_trending_score_is_deterministic() -> None:
    kwargs = dict(import_count=5, download_count=10, updated_at=NOW, now=NOW)
    assert trending_score(**kwargs) == trending_score(**kwargs)


def test_trending_score_weights_imports_above_downloads() -> None:
    old = NOW - timedelta(days=90)  # no recency boost either way
    imports_heavy = trending_score(import_count=10, download_count=0, updated_at=old, now=NOW)
    downloads_heavy = trending_score(import_count=0, download_count=10, updated_at=old, now=NOW)
    assert imports_heavy > downloads_heavy


def test_trending_score_monotonic_in_imports() -> None:
    old = NOW - timedelta(days=90)
    lo = trending_score(import_count=1, download_count=0, updated_at=old, now=NOW)
    hi = trending_score(import_count=2, download_count=0, updated_at=old, now=NOW)
    assert hi > lo


def test_trending_score_recency_boost_applies_within_window() -> None:
    recent = NOW - timedelta(days=5)
    old = NOW - timedelta(days=90)
    fresh = trending_score(import_count=0, download_count=0, updated_at=recent, now=NOW)
    stale = trending_score(import_count=0, download_count=0, updated_at=old, now=NOW)
    assert fresh - stale == RECENCY_BOOST


def test_check_preview_masks_secret_values() -> None:
    bundle = {
        "checks": [
            {
                "name": "DB ping",
                "check_type": "postgres",
                "config": {"password": "s3cret", "host": "10.0.0.5"},
            }
        ]
    }
    preview = check_preview_from_bundle(bundle)
    assert len(preview) == 1
    c = preview[0]
    assert c.name == "DB ping"
    assert c.check_type == "postgres"
    labels = {s.key: s.value for s in c.settings}
    # 🔒 Security: the secret VALUE must never appear; the Password setting is
    # listed but masked. Non-secret settings (Host) are shown.
    assert "s3cret" not in repr(c.model_dump())
    assert labels.get("Password") == "•••"
    assert labels.get("Host") == "10.0.0.5"


def test_check_preview_surfaces_settings() -> None:
    bundle = {
        "checks": [
            {
                "name": "CPU load",
                "check_type": "snmp",
                "oid": "1.3.6.1.4",  # top-level field
                "interval_seconds": 60,
                "description": "CPU via SNMP",
                "config": {
                    "port": 161,
                    "snmp_community": "public",  # secret → masked, still listed
                },
            }
        ]
    }
    c = check_preview_from_bundle(bundle)[0]
    assert c.description == "CPU via SNMP"
    labels = {s.key: s.value for s in c.settings}
    assert labels.get("OID") == "1.3.6.1.4"  # top-level setting surfaces
    assert labels.get("Interval Seconds") == "60"
    assert labels.get("Port") == "161"  # config setting surfaces
    assert labels.get("SNMP Community") == "•••"  # secret masked but listed


def test_check_preview_handles_type_alias_and_bad_data() -> None:
    bundle = {
        "checks": [
            {"name": "A", "type": "http"},  # 'type' alias
            {"name": "B"},  # missing type -> skipped
            "not-a-dict",  # skipped
            {"check_type": "ping"},  # missing name -> skipped
        ]
    }
    preview = check_preview_from_bundle(bundle)
    assert preview == [CheckPreview(name="A", check_type="http")]


def test_check_preview_carries_security_level() -> None:
    """Vesana #4589: die Sicherheitsstufe je Check kommt in der Vorschau mit, damit die
    Instanz das Abzeichen schon vor der Installation zeigt. Unlesbares fällt weg."""
    bundle = {
        "checks": [
            {
                "name": "ABB",
                "check_type": "api_script",
                "security": {"level": "high", "reason": " Admin ohne 2FA "},
            },
            {"name": "Ping", "check_type": "ping"},
            {"name": "Kaputt", "check_type": "ping", "security": {"level": "extra", "reason": "x"}},
            {"name": "Leer", "check_type": "ping", "security": {"level": "low", "reason": "  "}},
        ]
    }
    by_name = {c.name: c for c in check_preview_from_bundle(bundle)}
    assert by_name["ABB"].security is not None
    assert by_name["ABB"].security.model_dump() == {"level": "high", "reason": "Admin ohne 2FA"}
    assert by_name["Ping"].security is None
    assert by_name["Kaputt"].security is None
    assert by_name["Leer"].security is None


def test_check_preview_empty_for_missing_or_malformed_bundle() -> None:
    assert check_preview_from_bundle(None) == []
    assert check_preview_from_bundle({}) == []
    assert check_preview_from_bundle({"checks": "nope"}) == []


def test_profile_summary_serialization() -> None:
    summary = ProfileSummary(
        id="abc",
        name="UniFi Switch",
        vendor="Ubiquiti",
        category="Network",
        icon="🔌",
        tier="official",
        approved=True,
        download_count=3,
        import_count=7,
        tags=["snmp", "network"],
        requires_snmp=True,
        vesana_min_version="0.30.0",
        latest_version_tag="1.0.0",
        updated_at=NOW,
    )
    data = summary.model_dump()
    assert data["name"] == "UniFi Switch"
    assert data["vote_score"] == 0  # read-only until C4
    assert data["tags"] == ["snmp", "network"]
    assert data["requires_snmp"] is True
    assert data["latest_version_tag"] == "1.0.0"


# --------------------------------------------------------------------------- #
# DB-backed tests (require Postgres via DATABASE_URL_TEST)
# --------------------------------------------------------------------------- #
def _envelope(tag: str) -> dict:
    """Eine Hülle wie vom Signier-Werkzeug — der Hub prüft sie nie, er reicht sie nur durch."""
    return {
        "format": "vesana-library-sig/1",
        "key_id": "test-key",
        "sig": f"sig-{tag}",
        "payload": '{"schema_version":1}',
    }


def _make_profile(
    db,
    *,
    name: str,
    tier: str = "official",
    vendor: str = "Acme",
    category: str = "Network",
    import_count: int = 0,
    download_count: int = 0,
    approved: bool = True,
    review_status: str = "approved",
    updated_at: datetime | None = None,
    created_at: datetime | None = None,
    version_tag: str = "1.0.0",
    checks: list[dict] | None = None,
    signed: bool = True,
    released_all_at: datetime | None | str = "past",
):
    from app.models.community_profile import CommunityProfile
    from app.models.community_profile_version import CommunityProfileVersion

    profile = CommunityProfile(
        name=name,
        tier=tier,
        vendor=vendor,
        category=category,
        description_md=f"Description for {name}",
        import_count=import_count,
        download_count=download_count,
        approved=approved,
        review_status=review_status,
        tags=["sample"],
    )
    if created_at is not None:
        profile.created_at = created_at
    if updated_at is not None:
        profile.updated_at = updated_at
    db.add(profile)
    db.flush()
    version = CommunityProfileVersion(
        profile_id=profile.id,
        version_tag=version_tag,
        bundle_json={
            "schema_version": 1,
            "checks": checks or [{"name": "Ping", "check_type": "ping", "config": {"secret": "x"}}],
        },
        changelog_md="Initial.",
        is_current=True,
        signed_envelope=_envelope(version_tag) if signed else None,
        released_all_at=(
            datetime.now(UTC) - timedelta(minutes=1)
            if released_all_at == "past"
            else released_all_at
        ),
    )
    db.add(version)
    db.flush()
    profile.latest_version_id = version.id
    db.commit()
    pid, vid = profile.id, version.id
    return pid, vid


def _seed(rows):
    """Open a session on the (test-bound) engine, run ``rows(session)``."""
    from app.db import SessionLocal

    with SessionLocal() as db:
        return rows(db)


@requires_db
def test_list_returns_official_profiles(db_app_client) -> None:
    _seed(lambda db: _make_profile(db, name="UniFi Switch", tier="official", vendor="Ubiquiti"))

    r = db_app_client.get("/api/v1/profiles")
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    names = [item["name"] for item in body["items"]]
    assert "UniFi Switch" in names
    item = body["items"][0]
    assert item["tier"] == "official"
    assert item["vote_score"] == 0
    assert item["latest_version_tag"] == "1.0.0"


@requires_db
def test_list_filters_by_tier(db_app_client) -> None:
    def rows(db):
        _make_profile(db, name="Official One", tier="official")
        _make_profile(db, name="Beta One", tier="beta", approved=False)

    _seed(rows)

    r = db_app_client.get("/api/v1/profiles", params={"tier": "beta"})
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["name"] == "Beta One"
    assert body["items"][0]["tier"] == "beta"


@requires_db
def test_list_filters_by_vendor(db_app_client) -> None:
    def rows(db):
        _make_profile(db, name="A", vendor="Ubiquiti")
        _make_profile(db, name="B", vendor="Synology")

    _seed(rows)

    r = db_app_client.get("/api/v1/profiles", params={"vendor": "Synology"})
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["vendor"] == "Synology"


@requires_db
def test_sort_newest_vs_trending_differ(db_app_client) -> None:
    old = datetime(2026, 1, 1, tzinfo=UTC)
    recent = datetime(2026, 5, 29, tzinfo=UTC)

    def rows(db):
        # "Popular Old" has tons of imports but is old (no recency boost).
        _make_profile(
            db,
            name="Popular Old",
            import_count=100,
            created_at=old,
            updated_at=old,
            version_tag="1.0.0",
        )
        # "Fresh New" is brand new with no engagement.
        _make_profile(
            db,
            name="Fresh New",
            import_count=0,
            created_at=recent,
            updated_at=recent,
            version_tag="2.0.0",
        )

    _seed(rows)

    newest = db_app_client.get("/api/v1/profiles", params={"sort": "newest"}).json()
    trending = db_app_client.get("/api/v1/profiles", params={"sort": "trending"}).json()

    assert newest["items"][0]["name"] == "Fresh New"
    assert trending["items"][0]["name"] == "Popular Old"


@requires_db
def test_detail_returns_description_and_check_preview(db_app_client) -> None:
    pid, _ = _seed(
        lambda db: _make_profile(
            db,
            name="Detail Me",
            checks=[
                {
                    "name": "HTTP up",
                    "check_type": "http",
                    "config": {"token": "secret"},
                }
            ],
        )
    )

    r = db_app_client.get(f"/api/v1/profiles/{pid}")
    assert r.status_code == 200
    body = r.json()
    assert body["description_md"] == "Description for Detail Me"
    assert body["uploader"] == "Vesana Team"
    # Die Vorschau trägt seit v0.9.0 ALLE Einstellungen des Checks mit,
    # Secret-Werte maskiert — der Test stand noch auf der alten, nackten Form.
    assert [(c["name"], c["check_type"]) for c in body["check_preview"]] == [("HTTP up", "http")]
    assert body["check_preview"][0]["settings"] == [{"key": "Token", "value": "\u2022\u2022\u2022"}]


@requires_db
def test_bundle_returns_json_and_increments_download_count(db_app_client) -> None:
    pid, vid = _seed(lambda db: _make_profile(db, name="Bundle Me", download_count=0))

    r = db_app_client.get(f"/api/v1/profiles/{pid}/versions/{vid}/bundle")
    assert r.status_code == 200
    bundle = r.json()
    assert bundle["schema_version"] == 1
    assert "checks" in bundle

    # download_count incremented and reflected in the detail view.
    detail = db_app_client.get(f"/api/v1/profiles/{pid}").json()
    assert detail["download_count"] == 1


@requires_db
def test_detail_404_for_unknown_id(db_app_client) -> None:
    r = db_app_client.get("/api/v1/profiles/does-not-exist")
    assert r.status_code == 404
    assert r.json()["detail"] == "Profile not found"


@requires_db
def test_bundle_404_for_unknown_version(db_app_client) -> None:
    pid, _ = _seed(lambda db: _make_profile(db, name="Has Versions"))

    r = db_app_client.get(f"/api/v1/profiles/{pid}/versions/nope/bundle")
    assert r.status_code == 404


@requires_db
def test_pending_community_upload_is_not_browseable(db_app_client) -> None:
    # Supply-chain hardening (2026-10-17): an unreviewed community upload must
    # NOT appear in the public catalog. Any instance may upload and the scanner
    # never blocks, so "visible while pending" let anyone list malicious content.
    def rows(db):
        _make_profile(db, name="Approved Com", tier="community", review_status="approved")
        _make_profile(db, name="Pending Com", tier="community", review_status="pending")
        _make_profile(db, name="Rejected Com", tier="community", review_status="rejected")

    _seed(rows)

    body = db_app_client.get("/api/v1/profiles", params={"limit": 100}).json()
    names = {item["name"] for item in body["items"]}
    assert names == {"Approved Com"}
    assert body["total"] == 1


@requires_db
def test_pending_community_detail_and_bundle_are_404(db_app_client) -> None:
    # The sharp end of the hole: the bundle endpoint served raw script bodies of
    # any version of a visible profile. A pending profile must be invisible AND
    # its bundle unreachable (detail + versions + bundle all 404).
    pid, vid = _seed(
        lambda db: _make_profile(
            db, name="Poison Pending", tier="community", review_status="pending"
        )
    )

    assert db_app_client.get(f"/api/v1/profiles/{pid}").status_code == 404
    assert db_app_client.get(f"/api/v1/profiles/{pid}/versions").status_code == 404
    assert db_app_client.get(f"/api/v1/profiles/{pid}/versions/{vid}/bundle").status_code == 404


@requires_db
def test_approving_a_community_upload_makes_it_visible(db_app_client) -> None:
    # Fail-closed, then opened by review: once an admin approves, browse/detail/
    # bundle all work again — the same seam the review workflow flips.
    pid, vid = _seed(
        lambda db: _make_profile(
            db, name="Later Approved", tier="community", review_status="pending"
        )
    )
    assert db_app_client.get(f"/api/v1/profiles/{pid}").status_code == 404

    from app.db import SessionLocal
    from app.models.community_profile import CommunityProfile

    with SessionLocal() as db:
        profile = db.get(CommunityProfile, pid)
        profile.review_status = "approved"
        profile.approved = True
        db.commit()

    assert db_app_client.get(f"/api/v1/profiles/{pid}").status_code == 200
    assert db_app_client.get(f"/api/v1/profiles/{pid}/versions/{vid}/bundle").status_code == 200


@requires_db
def test_curated_tiers_bypass_review_status(db_app_client) -> None:
    # Curated official/beta profiles are seeded by the Vesana team and must stay
    # visible regardless of review_status — the approval gate is only for the
    # community tier.
    def rows(db):
        _make_profile(db, name="Official Pending", tier="official", review_status="pending")
        _make_profile(db, name="Beta Pending", tier="beta", review_status="pending")

    _seed(rows)

    body = db_app_client.get("/api/v1/profiles", params={"limit": 100}).json()
    names = {item["name"] for item in body["items"]}
    assert names == {"Official Pending", "Beta Pending"}


@requires_db
def test_seed_is_idempotent(db_app_client) -> None:
    from sqlalchemy import func, select

    from app.db import SessionLocal
    from app.models.community_profile import CommunityProfile
    from app.seed import seed

    with SessionLocal() as db:
        first = seed(db)
    with SessionLocal() as db:
        second = seed(db)
    assert first == second

    # Re-running seed must not duplicate profiles.
    with SessionLocal() as db:
        assert db.execute(select(func.count()).select_from(CommunityProfile)).scalar_one() == first

    # Seed-Versionen sind unsigniert — die Bibliothek liefert sie an niemanden aus.
    for channel in ("tester", "stable"):
        body = db_app_client.get(
            "/api/v1/profiles", params={"limit": 100}, headers={"X-Vesana-Channel": channel}
        ).json()
        assert body["total"] == 0


# --------------------------------------------------------------------------- #
# Agent telemetry is never a listed check
# --------------------------------------------------------------------------- #
def test_check_preview_drops_agent_telemetry_checks() -> None:
    """The six background telemetry checks must not appear as checks.

    Real-world trigger: "Windows Server Base Checks" advertised 17 checks, six of
    which were telemetry the user can neither pick nor act on. 28 current hub
    bundles still carry them, so the preview filters on DISPLAY.
    """
    bundle = {
        "checks": [
            {"name": "CPU", "check_type": "agent_cpu"},
            {"name": "Agent Overview", "check_type": "agent_overview"},
            {"name": "Agent Hardware", "check_type": "agent_hardware", "is_telemetry": True},
            # Echter Check, vom Autor faelschlich als Telemetrie markiert
            # („Proxmox VE (API)" v1 tut das) — MUSS sichtbar bleiben.
            {"name": "Uptime (Tage)", "check_type": "http_json", "is_telemetry": True},
            {"name": "Agent Inventar", "type": "agent_inventory"},  # legacy `type` key
            {"name": "Ping", "check_type": "ping"},
        ]
    }
    preview = check_preview_from_bundle(bundle)
    assert [c.name for c in preview] == ["CPU", "Uptime (Tage)", "Ping"]


def test_check_preview_drops_every_canonical_telemetry_type() -> None:
    bundle = {"checks": [{"name": t, "check_type": t} for t in AGENT_TELEMETRY_CHECK_TYPES]}
    assert check_preview_from_bundle(bundle) == []


def test_upload_validation_strips_telemetry_from_the_stored_bundle() -> None:
    """Ingest side: a bundle that still carries telemetry is stored without it."""
    bundle = {
        "schema_version": 1,
        "profile": {"name": "Windows Server Base Checks", "vendor": "microsoft"},
        "checks": [
            {"name": "CPU", "check_type": "agent_cpu"},
            {"name": "Agent Overview", "check_type": "agent_overview", "is_telemetry": True},
        ],
    }
    stored = validate_bundle(bundle)
    assert [c["name"] for c in stored["checks"]] == ["CPU"]
    # The caller's dict is not mutated — validation returns a new bundle.
    assert len(bundle["checks"]) == 2
