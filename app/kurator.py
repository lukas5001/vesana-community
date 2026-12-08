"""Kurator-Befehle der Vesana-Bibliothek — ersetzen die frühere Admin-Oberfläche.

Läuft NUR am Server, im laufenden Container (2026-12-08: der Hub hat keinen
schreibenden HTTP-Weg mehr, keine Anmeldung, keine Oberfläche):

    K="docker exec vesana-community-community-1 python -m app.kurator"
    $K profile [--alle]
    $K profil-entfernen <profil-id>
    $K profil-wiederherstellen <profil-id>
    $K mibs
    $K mib-entfernen <MODUL> [--revision R]
    $K mib-wiederherstellen <MODUL>

Neue Profilversionen kommen weiter per SQL + ``scripts/library_sign.py`` (devbox),
neue MIBs per ``python -m app.publish_mib``, Icons per ``python -m app.sync_icon_library``.
Ein entferntes Profil sieht keine Instanz mehr; installierte Kopien bleiben,
wo sie sind (der Hub kann nichts löschen, was eine Instanz schon hat).
"""

from __future__ import annotations

import argparse
import json
import sys

from fastapi import HTTPException
from sqlalchemy import select

from app.db import SessionLocal
from app.models.community_profile import CommunityProfile
from app.services import mib_library as mibs


def _profile(db, profile_id: str) -> CommunityProfile:
    row = db.get(CommunityProfile, profile_id)
    if row is None:
        raise SystemExit(f"Profil {profile_id} nicht gefunden")
    return row


def cmd_profile(args) -> int:
    with SessionLocal() as db:
        stmt = select(CommunityProfile).order_by(CommunityProfile.name)
        if not args.alle:
            stmt = stmt.where(CommunityProfile.is_removed.is_(False))
        for p in db.execute(stmt).scalars():
            mark = " [entfernt]" if p.is_removed else ""
            print(f"{p.id}  {p.name} ({p.vendor or '-'}){mark}")
    return 0


def _set_removed(profile_id: str, removed: bool) -> int:
    with SessionLocal() as db:
        row = _profile(db, profile_id)
        if row.is_removed == removed:
            print(f"unverändert: {row.name} ist schon {'entfernt' if removed else 'sichtbar'}")
            return 0
        row.is_removed = removed
        db.commit()
        print(f"{'entfernt' if removed else 'wiederhergestellt'}: {row.name}")
    return 0


def cmd_mibs(_args) -> int:
    with SessionLocal() as db:
        print(json.dumps(mibs.admin_overview(db), indent=2, default=str, ensure_ascii=False))
    return 0


def cmd_mib_remove(args) -> int:
    with SessionLocal() as db:
        try:
            rows = mibs.remove(db, args.modul, args.revision)
        except HTTPException as exc:
            raise SystemExit(f"{args.modul}: {exc.detail}") from None
        db.commit()
        print(f"entfernt: {args.modul} ({len(rows)} Revision(en))")
    return 0


def cmd_mib_restore(args) -> int:
    with SessionLocal() as db:
        try:
            rows = mibs.restore(db, args.modul)
        except HTTPException as exc:
            raise SystemExit(f"{args.modul}: {exc.detail}") from None
        db.commit()
        print(f"wiederhergestellt: {args.modul} ({len(rows)} Revision(en))")
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(prog="python -m app.kurator")
    sub = ap.add_subparsers(dest="befehl", required=True)
    p = sub.add_parser("profile", help="Profile auflisten")
    p.add_argument("--alle", action="store_true", help="auch entfernte")
    p.set_defaults(fn=cmd_profile)
    p = sub.add_parser("profil-entfernen")
    p.add_argument("profil_id")
    p.set_defaults(fn=lambda a: _set_removed(a.profil_id, True))
    p = sub.add_parser("profil-wiederherstellen")
    p.add_argument("profil_id")
    p.set_defaults(fn=lambda a: _set_removed(a.profil_id, False))
    p = sub.add_parser("mibs", help="MIB-Übersicht (auch entfernte, fehlende)")
    p.set_defaults(fn=cmd_mibs)
    p = sub.add_parser("mib-entfernen")
    p.add_argument("modul")
    p.add_argument("--revision")
    p.set_defaults(fn=cmd_mib_remove)
    p = sub.add_parser("mib-wiederherstellen")
    p.add_argument("modul")
    p.set_defaults(fn=cmd_mib_restore)
    args = ap.parse_args(argv)
    return args.fn(args)


if __name__ == "__main__":
    sys.exit(main())
