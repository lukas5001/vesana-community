"""SQLAlchemy models package.

All models must be imported here so that Alembic autogenerate and
``Base.metadata.create_all`` (and the test fixtures) can discover every table.

Die Bibliothek kennt nur noch Profile (mit Versionen), Icons und MIBs. Konten,
Instanz-Anmeldung, Q&A, Kommentare, Stimmen, Meldungen und Einreichungen sind
mit dem Abbau der Oberfläche (2026-12-08) samt Tabellen entfallen.
"""

from app.models.community_profile import CommunityProfile
from app.models.community_profile_version import CommunityProfileVersion
from app.models.library_icon import LibraryIcon
from app.models.mib_module import MibModule

__all__ = [
    "CommunityProfile",
    "CommunityProfileVersion",
    "LibraryIcon",
    "MibModule",
]
