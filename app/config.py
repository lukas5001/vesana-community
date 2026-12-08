"""Application settings for vesana-community (Vesana-Bibliothek).

Loaded from environment variables (and an optional ``.env`` file) via
pydantic-settings. Der Dienst ist rein lesend: er braucht nur die Datenbank.
Kein Sitzungsschlüssel, kein Admin-Konto, kein Portal-Schlüssel — es gibt
nichts, wofür sie gebraucht würden (2026-12-08).
"""

from __future__ import annotations

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # Tabellen liegen im Schema ``community`` einer eigenen Postgres.
    DATABASE_URL: str = "postgresql+psycopg://community:community@localhost:5432/community"


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings instance."""
    return Settings()
