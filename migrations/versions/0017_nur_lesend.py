"""Bibliothek nur lesend: Tabellen der alten Community und des Admin-Bereichs weg

Revision ID: 0017_nur_lesend
Revises: 0016_library_signing_channels
Create Date: 2026-12-08

Lukas 2026-12-08: „das alte system ist tot … alles soll secure sein". Der Hub
hat keine Oberfläche, keine Anmeldung und keinen schreibenden HTTP-Weg mehr.
Was nur dafür existierte, verschwindet samt Daten:

* ``admin_accounts`` (Passwort-/TOTP-Daten), ``admin_audit_log``
* ``instances`` (Instanz-Anmeldung, Secret-Hashes, API-Tokens),
  ``used_login_tokens`` (SSO)
* ``questions``, ``answers``, ``profile_comments``, ``votes``,
  ``moderation_reports``, ``community_events``, ``mib_submissions``

Vorher ``pg_dump`` nach ``/root/backups/`` (Deploy-Schritt, nicht hier).
Wiederholbar (``IF EXISTS``). Kein Rückweg — die Daten liegen im Dump.
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "0017_nur_lesend"
down_revision: str | None = "0016_library_signing_channels"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

SCHEMA = "community"

# Reihenfolge: abhängige zuerst (answers → questions, comments → sich selbst).
TABLES = (
    "answers",
    "questions",
    "profile_comments",
    "votes",
    "moderation_reports",
    "community_events",
    "mib_submissions",
    "used_login_tokens",
    "instances",
    "admin_audit_log",
    "admin_accounts",
)


def upgrade() -> None:
    for table in TABLES:
        op.execute(f"DROP TABLE IF EXISTS {SCHEMA}.{table} CASCADE")


def downgrade() -> None:
    raise NotImplementedError("Rückweg nur über den pg_dump vor 0017 (/root/backups/)")
