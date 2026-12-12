# Changelog

## Unveröffentlicht — Sicherheitsstufe in der Check-Vorschau (Vesana #4589)

- `check_preview` liefert je Check die Sicherheitsstufe (`security: {level, reason}`)
  aus dem Bundle mit. Vesana zeigt damit das Abzeichen schon bei einem noch nicht
  installierten Bibliotheksprofil. Unlesbare Angaben fallen weg wie beim Import in Vesana.

## Unveröffentlicht — Profil-Prüfung: fünf Fehlalarme/Lücken (Vesana #5046–#5050)

- awk-Programme werden mit `--` übergeben: ein Programmtext mit führendem `-`
  (`-f/etc/passwd`) wird nicht mehr als Option gelesen.
- Hinter dem awk-Programm stehende Zuweisungen (`FS=':'`) und quotierte Dateipfade
  gelten nicht mehr als Programm.
- Python-Here-Documents mit `<<-` und Tab-Einrückung werden wie die Shell gelesen.
- `-AsHashtable` gilt nur bei `ConvertFrom-Json` als PowerShell-7-Parameter
  (`Group-Object -AsHashTable` gibt es in 5.1).
- Statuswerte werden je Check-Typ so gelesen wie im Collector (`snmp_string`: nur
  `value_map`; `snmp_oid`/`snmp_table_state`: nur ok/warn/crit_values); Felder, die
  der Typ nicht liest, melden `snmp_zuordnung_wirkungslos`.
- Neuer Fingerabdruck `96aca35d…`; Kopie in Vesana `tools/hub_lint/profile_lint/`.

## 0.17.0 — Nur lesend

Lukas 2026-12-08: die alte Community ist tot, Profile legt nur noch Vesana an,
eine Oberfläche braucht es nicht — Angriffsfläche minimieren.

- Admin-Bereich komplett entfernt: `/admin*` (Anmeldung, 2FA, Profile,
  Instanzen, Icons, MIBs, Protokoll) und die JSON-API `/api/v1/admin/*`.
  Kein schreibender HTTP-Weg mehr — jede Route ist `GET`/`HEAD`
  (🔒 `tests/test_nur_lesend.py`).
- Keine Swagger-/ReDoc-Seiten, kein `/openapi.json`, keine Sitzung, kein Cookie,
  `/lang` weg. Strengere Kopfzeilen (`default-src 'none'`, `X-Robots-Tag`).
- Migration `0017`: Tabellen `admin_accounts`, `admin_audit_log`, `instances`,
  `used_login_tokens`, `questions`, `answers`, `profile_comments`, `votes`,
  `moderation_reports`, `community_events`, `mib_submissions` gelöscht
  (vorher `pg_dump`).
- Pflege nur noch am Server: `python -m app.kurator` (Profile/MIBs entfernen
  und wiederherstellen, Übersichten), `python -m app.publish_mib` (ohne
  Protokoll-Tabelle).
- Konfiguration: nur noch `DATABASE_URL`. Abhängigkeiten `pyjwt`,
  `cryptography`, `jinja2`, `python-multipart`, `itsdangerous`, `segno` raus.

## 0.16.1 — Anbindung in der Detail-Vorschau

- `GET /api/v1/profiles/{id}` trägt `connection`: die Anbindung
  (`profile.connection`) der ausgelieferten Version — welche Zugangsdaten das
  Gerät braucht (SNMP/SSH/API, Rechte, Einrichtung) und der Link zur Anleitung.
  Die Instanz zeigt sie im Host-Assistenten schon vor dem Import; auf einer
  frischen Installation kamen die Hinweise bisher nie an. Nur ein JSON-Objekt
  bis 8 KB wird durchgereicht, geprüft wird auf der Instanz. Additiv, ältere
  Instanzen ignorieren das Feld.

## 0.16.0 — Vesana-Bibliothek

Der Hub wird zur Vesana-Bibliothek: ein schreibgeschützter, vom Hersteller
kuratierter, signierter Profil-Katalog, den Instanzen abrufen.

- Migration `0016`: je Profil-Version `signed_envelope` (JSONB, vom externen
  Signier-Werkzeug geschrieben, der Hub rechnet nie Signaturen) und
  `released_all_at` (ab wann der Stable-Kanal sie sieht; Bestand = `created_at`).
- Kanäle über `X-Vesana-Channel: tester|stable` (fehlt/unbekannt ⇒ stable).
  Ausgeliefert wird nur, was signiert ist und für den Kanal freigegeben
  (Tester sofort, Stable ab `released_all_at`) — Liste, Detail, Versionen,
  `match-rules` und das alte `/bundle` folgen derselben Regel. Antwortformen
  bleiben gleich.
- Neu: `GET /api/v1/profiles/{id}/versions/{vid}/signed` liefert die
  gespeicherte signierte Hülle (zählt als Download).
- Entfallen: öffentliche Website, Q&A, Uploads, Abstimmungen/Kommentare,
  Benachrichtigungen, Instanz-Anmeldung (SSO/API-Token), MIB-Vorschläge von
  Instanzen; im Admin Review, Moderation, Fragen und MIB-Vorschläge. `/`
  leitet auf github.com/vesana-org/community. Tabellen und Daten bleiben.
- Achtung Betrieb: bis das Signier-Werkzeug Hüllen schreibt, sieht keine
  Instanz ein Profil.

## 0.15.0 — Profil-Prüfung beim Hochladen

- Jedes hochgeladene Profil (API und Formular, auch eine neue Version eines
  bestehenden Profils) läuft durch die Profil-Prüfung `app/profile_lint/`:
  Script-Rümpfe (`bash -n`/`dash -n`, awk-Programme, `python3 -c` und
  Python-Here-Documents, grep-Muster, PowerShell gegen 5.1), Ziel-Shell der
  SSH-Scripts (Cisco, FortiOS, HP ProVision, RouterOS haben kein bash), SNMP
  gegen die MIB-Typen der Bibliothek plus der Standard-MIBs (Prozent auf
  Byte-/Zählergrößen, Zähler mit absoluter Grenze, Aufzählung als
  `snmp_counter`, TimeTicks ohne Dauer-Format, Einzelkern auf hrProcessorLoad,
  Textspalte als Status, Zuordnung gegen die Aufzählung der MIB), SSL ohne
  `warn_days`/`crit_days`.
- Ein Fehler (sicherer Defekt: Syntaxfehler, Wert immer 0/gleich, Prozent auf
  Bytes) weist den Upload mit 422 bzw. im Formular mit Klartext ab. Warnungen
  und Hinweise blockieren nie: die API-Antwort trägt sie in `lint`, die
  Admin-Prüfung zeigt Fehler und Warnungen live über dem Checks-Reiter.
- OIDs ohne auflösbare MIB heißen „nicht prüfbar", nie „ok".
- `GET /api/v1/profile-lint` nennt Version und Fingerabdruck der Prüfung —
  Vesana trägt eine byte-gleiche Kopie für die Nachtschicht und vergleicht.
- Keine Migration.

## 0.14.1

- Ein entschiedener oder zurückgezogener MIB-Vorschlag hält sein Verzeichnis
  jetzt als echtes SQL NULL statt als JSON-Wert `null` (Inhalt war schon
  vorher weg).

## 0.14.0 — MIBs aus Instanzen vorschlagen

- Instanzen schlagen eine selbst hochgeladene MIB vor:
  `POST /api/v1/mib-submissions` (Bearer-Token der Instanz) mit dem
  übersetzten Verzeichnis, der Lizenz-Angabe, Bezugsquelle, Notiz und auf
  Wunsch dem Originaltext. `GET` listet die eigenen Vorschläge samt Ergebnis
  (bei Ablehnung mit Grund), `DELETE …/{id}` zieht einen offenen zurück.
- Bis zur Freigabe sieht niemand den Vorschlag. Dieselbe Datei zweimal ergibt
  keinen zweiten Vorschlag, höchstens 20 offene je Instanz, eine Revision, die
  schon in der Bibliothek liegt, wird mit 409 `already_in_library` abgewiesen.
- Admin → MIBs zeigt die Warteschlange; die Prüfseite zeigt den Anfang des
  Originaltexts (Lizenz/Copyright), die Objekte und was die Bibliothek vom
  Modul schon hat. Freigeben veröffentlicht über denselben Dienst wie der
  Kurator-Befehl — mit der Lizenz, die der Admin festlegt, nicht mit der
  Angabe des Einsenders. Ablehnen nennt der Instanz den Grund. Admin-Protokoll
  `mib.submission.approve`/`mib.submission.reject`, Aufgaben-Kachel in der
  Übersicht, Zähler am Reiter. Gleiches über die Admin-API
  (`/api/v1/admin/mib-submissions`).
- Nach der Entscheidung (oder dem Zurückziehen) werden Verzeichnis und
  Originaltext des Vorschlags gelöscht.
- Migration `0015_mib_submissions`.

## 0.13.0 — MIB-Bibliothek auf der Seite

- Neue Seite **MIBs** (`/mibs`, Menüpunkt): alle Module der Bibliothek mit
  Hersteller-Zweig, Objektzahl, Inhalt (mit Beschreibungen / nur
  Verzeichnis) und den Profilen, die sie nennen. Die Suche findet Module UND
  Objekte („in welcher MIB steht upsAdvBatteryCapacity?", auch per OID).
  Profile nennen MIBs, die die Bibliothek nicht hat ⇒ eigener Kasten.
- Modulseite `/mibs/{modul}`: Objekte mit OID (kopierbar), Art, Typ, Einheit
  und Wertelisten; Filter nach Art, Suche, Blättern (200 je Seite);
  Lizenz, Prüfdatum, Bezugsquelle, Original-Download nur bei erlaubender
  Lizenz; wie man die MIB in Vesana nutzt.
- Profilseite verlinkt ihre MIBs.
- `has_source` in der API stimmt jetzt: erlaubt die Lizenz den Text, liegt
  aber keiner vor, versprach die Liste einen Download, den `/source` mit 404
  beantwortete.
- Admin: Reiter **MIBs** — Bestand inkl. entfernter Module, Entfernen und
  Wiederherstellen (Admin-Protokoll `mib.remove`/`mib.restore`), genannte
  aber fehlende MIBs, SNMP-Profile ohne MIB-Verweis, Kurator-Befehl.
- Öffentlicher MIB-Upload bleibt bewusst aus (Hersteller-Lizenzen); die Seite
  sagt das und verweist auf den Upload in der eigenen Instanz bzw. Q&A.

## 0.12.1 — Kurator-Befehl für die MIB-Bibliothek

- `python -m app.publish_mib --curator <name> [--dry-run] < eintraege.json`
  legt Verzeichnisse über denselben Dienst ab wie die Admin-API
  (Formatprüfung, Lizenz-Linie) und schreibt `mib.publish` ins
  Admin-Protokoll. Nötig, weil die JSON-API bei aktivem zweiten Faktor nur ein
  Bearer-Token annimmt.

## 0.12.0 — MIB-Bibliothek

- Neue Tabelle `mib_modules` (Migration 0014): kuratierte Objekt-Verzeichnisse
  von MIB-Modulen (Format 1 des Vesana-Verzeichnisses, `app/mib_directory.py`
  = Kopie von Vesanas `shared/mib/directory.py`). Instanzen holen sie, wenn
  ein Profil sie verweist, wenn im Tab „MIBs" gesucht wird oder ein Scan einen
  Hersteller-Zweig ohne lokale MIB trifft.
- Öffentlich lesbar: `GET /api/v1/mibs` (Suche `q`, `enterprise`, `oid` =
  sysObjectID), `GET /api/v1/mibs/{module}` (neueste Revision, ETag),
  `GET /api/v1/mibs/{module}/source` (nur bei Lizenz mit Weitergabe).
- Veröffentlichen nur über die Admin-API (`POST/DELETE /api/v1/admin/mibs`,
  Admin-Protokoll `mib.publish`/`mib.remove`). Erlaubt die Lizenz keine
  Weitergabe, entfernt der Hub Originaltext UND Beschreibungen vor dem
  Speichern — auch wenn sie mitgeschickt werden.
- Bundles dürfen `mibs: [{module, revision}]` tragen (höchstens 50 Verweise,
  Form geprüft); die Profilseite nennt die MIBs eines Profils.

## 0.11.2 — Inline-Styles raus (CSP)

- `style-src 'self'` verwirft `style="…"`-Attribute im Browser still — die
  Abstände auf Profil-, Fragen- und Konto-Seite und im Admin griffen nie.
  Alle Inline-Styles durch Hilfsklassen ersetzt; Quell-Anker
  `test_no_inline_scripts_or_styles_in_templates` verbietet sie jetzt.

## 0.11.1 — 2FA-QR-Code war nicht scannbar

- Das QR-SVG kam mit festen `width`/`height` ohne `viewBox`; das CSS zwang es
  auf 220 px, der Pfad blieb bei 244 Einheiten und wurde abgeschnitten — kein
  Finder-Muster, keine App konnte ihn lesen. Jetzt `omitsize=True` (viewBox),
  der Code skaliert mit dem Rahmen.
- Anker: `test_qr_svg_rendered_at_css_size_is_decodable` rastert das SVG in
  der Template-Größe und dekodiert es (zxing-cpp + cairosvg, skippt ohne).

## 0.11.0 — Admin-Portal: Neubau + zweiter Faktor

Der Admin-Bereich ist komplett neu — eigene Shell im Vesana-Design (Seitenleiste
Ink/Oxblood, hell + dunkel, DE/EN, mobil), neun Sektionen statt fünf flacher
Tabellen, und zum ersten Mal ein zweiter Faktor für das Admin-Konto.

### Sektionen

- **Übersicht** = „Was braucht dich" (Review-Eingang, offene Meldungen, Fragen
  ohne Antwort, fehlender 2FA), Kennzahlen, Aktivitätsstrom über alle Tabellen,
  letzte Admin-Aktionen, Systemstand (Version, Datenbank-Revision, Icons).
- **Review** mit Detailseite: Bundle-Inspektion (Checks mit Einstellungen,
  mitgelieferte Scripts als Quelltext mit markierten Fundstellen des
  Script-Gates, Versionen, Uploader) — nie mehr blind freigeben.
- **Profile**: Suche, Facetten (Stufe, Kategorie, Hersteller, Review-Status,
  Team/Community, mit Scripts, Gelöschte), Sortierung, Seiten. Detailseite mit
  Metadaten-Editor (Name, Hersteller, Kategorie, Symbol, Tags, Beschreibung,
  Mindestversion, Voraussetzungen), Versionen (andere Version aktuell setzen —
  mit Warnung, dass jede importierende Instanz ein Update sieht), Kommentare
  (entfernen/wiederherstellen), Verlauf, Löschen + **Wiederherstellen**.
- **Moderation**: Link zum gemeldeten Ziel, Name des Meldenden, Zähler je Status.
- **Fragen & Antworten** (neu): schließen mit Grund / wieder öffnen,
  Team-Kennzeichnung für Fragen und Antworten, Antworten löschen.
- **Instanzen**: Suche, aktiv/gesperrt, Detailseite mit Uploads, Beiträgen,
  Sperren **mit Grund** (`instances.blocked_reason/blocked_at`), Entsperren,
  gewählten Namen zurücksetzen.
- **Icons** (neu): Bibliotheksstand je Quelle, Suche, Hersteller ohne Logo.
- **Protokoll** (neu): Tabelle `admin_audit_log` — jede Admin-Aktion und jede
  Anmeldung mit Ziel, Details, IP; filterbar; Verlauf je Profil/Instanz/Frage.
- **Sicherheit** (neu): TOTP einrichten (QR + Schlüssel, scharf erst nach dem
  ersten gültigen Code), zehn Backup-Codes (nur als HMAC gespeichert, einmal
  sichtbar), neue Codes erzeugen, Abschalten nur mit Passwort + Code,
  Anmelde-Verlauf, Notfall-Hinweis.

### Sicherheit

- **Zweiter Faktor (TOTP, RFC 6238)** für die Admin-Anmeldung: Passwort →
  Code-Seite → Sitzung. Replay-Schutz über `totp_last_counter` (ein Code gilt
  genau einmal), Backup-Codes werden verbraucht. Geheimnis AES-GCM-verschlüsselt
  (Schlüssel per HKDF aus `SECRET_KEY`). Tabelle `admin_accounts`.
- **CSRF-Token** an jedem Admin-Formular (`require_csrf`), Sitzung wird beim
  Login frisch gesetzt, **Idle-Ablauf** (`COMMUNITY_ADMIN_IDLE_MINUTES`, 480).
- Die Maschinen-API (`X-Admin-Authorization`) akzeptiert Benutzer+Passwort nur
  noch, solange KEIN zweiter Faktor aktiv ist — sonst nur `Bearer
  <COMMUNITY_ADMIN_API_TOKEN>`. Vorher hätte die API 2FA still umgangen.
- Bestätigungen laufen über einen eigenen `<dialog>` statt `window.confirm`.

### Technik

- Migration **0011** (`admin_accounts`, `admin_audit_log`,
  `instances.blocked_reason/blocked_at`) — additiv.
- Neue Abhängigkeit `segno` (QR als Inline-SVG, reines Python).
- Alt-CSS des C8-Admins (`.admin-*`, Alias-Tokens) entfernt; neu `admin.css`
  + `admin.js`; Texte in `app/i18n_admin.py`.
- Tests: `tests/test_admin_rework.py` (RFC-6238-Vektoren, Replay, Backup-Codes,
  Verschlüsselung, CSRF, Login-Ablauf mit/ohne 2FA, API-Policy, Protokoll,
  alle Seiten, Quell-Anker: CSRF an jedem Formular, keine Popups, i18n je Aktion).

## 0.10.1 — Besucher-Tor: Website nur mit Vesana-Sitzung

- Alle HTML-Seiten (`/`, `/p/*`, `/questions*`, `/upload`, `/account`, `/icons`)
  verlangen eine Instanz-Sitzung (SSO-Deep-Link aus der App). Ohne Sitzung:
  Tor-Seite (403, `X-Robots-Tag: noindex`), zweisprachig, ohne Navigation.
- Frei bleiben: Maschinen-API `/api/v1/*` (Instanzen holen Profile/Bundles/
  Icons serverseitig, auch alte Versionen ohne Token), `/auth`, `/logout`,
  `/lang/*`, `/health`, `/static/*`, Admin (eigene Anmeldung). `/robots.txt`
  sperrt Crawler aus.
- Umsetzung: Router-Dependency `app/auth/gate.py::require_visitor` auf dem
  Seiten-Router + Exception-Handler in `main.py`. Tests: `tests/test_visitor_gate.py`.

## 0.10.0 — Register: Neubau der Oberfläche im Vesana-Design

Komplett neue Oberfläche für community.vesana.org. Der Hub ist jetzt ein
Verzeichnis („Register") in der Vesana-Marke — Oxblood/Cream/Ink, Geist +
Inter + Geist Mono (selbst gehostet), hell und dunkel.

### Aufbau

- Startseite = Bibliothek. Der Willkommens-Kasten (`index.html`) ist weg,
  der Anmelde-Zustand steht in der Kopfzeile.
- Register-Zeilen statt Kacheln: Profil · Stufe · Voraussetzung · Version ·
  Downloads nebeneinander; Karten-Ansicht umschaltbar (Cookie `view`).
- Facetten: Kategorie, Hersteller, Sortierung (Trend/Downloads/Neueste/Name),
  Chips für Stufe und Voraussetzung (`?req=agent|collector|snmp|ssh|api_token`).
  Sofortsuche ohne Reload bleibt (`community.js`).
- Profilseite: Kopf mit Icon/Logo, Seitenspalte „Einbauen / Voraussetzungen /
  Kennzahlen", Reiter Checks (nach Ausführungsfamilie gruppiert, Einstellungen
  aufklappbar) · Versionen · Kommentare · Fragen. Pfadleiste statt „← Zurück".
- Neue Seite `/icons`: die Icon-Bibliothek (5.295 Icons) durchsuchen, Slug kopieren.
- Icons: der Slug (`server`, `shield`, …) wird als Symbol gerendert, nie mehr als
  Text; Hersteller-Logos kommen aus der Icon-Bibliothek, wo sie existieren.
- Hell/Dunkel: System-Vorgabe, Umschalter in der Kopfzeile, `?theme=` als
  teilbarer Link; kein hartes `data-theme="dark"` mehr.
- `question.html` vollständig übersetzt (war englisch hart kodiert); Stufen und
  Statusse bleiben englisch (official/beta/community, Accepted).

### Technik

- `community.css` neu geschrieben (Tokens + Alias-Tokens für den Admin-Bereich,
  dessen Templates unverändert weiterlaufen). Fonts unter `/static/fonts`.
- `app/i18n.py::label()` + Template-Helfer `lbl()`/`href()`; neue Schlüssel
  `reg.*`, `cat.*`, `sort.*`, `icons.*`, `detail.tab_*`.
- `ProfileFilters` kennt `requires_ssh`/`requires_api_token`; Sortierung `name`.
- Quell-Anker `tests/test_templates_source.py`: Übersetzungen vollständig und
  symmetrisch, kein Icon-Slug als Text, kein Inline-Script (CSP), Font-Dateien
  vorhanden, keine fremde Farbe.

## 0.7.0 — Admin panel

Added the community admin panel (C8): a server-rendered HTML console plus a
matching JSON API for review, moderation, instances, approvals and stats.

### Highlights

- HTML admin at `/admin` (`/admin/review`, `/admin/moderation`,
  `/admin/instances`, `/admin/profiles`) — gated by `require_admin` HTTP Basic
  (the app's OWN `.env` creds `COMMUNITY_ADMIN_USER` / `COMMUNITY_ADMIN_PASSWORD`,
  NOT instance SSO), so the browser shows a Basic-auth prompt. Each section is
  themed via CSS tokens + `color-mix` (no bare `color:#fff`) and fully escaped;
  attacker-influenced content (report reasons, script findings, names) is never
  marked safe.
- Dashboard with overview stats: instances (total / blocked), profiles (total,
  by tier, pending), downloads/imports totals, votes, questions (total / open),
  open reports and events.
- Review-Queue page reuses the C3 review service (`list_for_review` / `approve` /
  `reject`) — script findings + `has_scripts` shown prominently; HTML forms post
  to `require_admin` handlers that 303 back.
- Moderation: open reports with a SAFE target preview (a removed comment shows
  `[entfernt]`; no downvote reasons or secrets are ever leaked). Resolve via
  `dismiss` (status → `dismissed`) or `remove` (acts on the target — comment
  `is_removed`, question `is_closed` + `closed_reason='removed by moderator'`,
  answer deleted, profile `is_removed` — and status → `resolved`).
- Instances: list active instances with their uploaded-profile count;
  block/unblock toggles `is_blocked` (the auth layer already rejects blocked
  instances on every request).
- Profiles: promote a beta/community profile to `official` (also sets `approved`
  + `review_status='approved'` + `approved_by='admin'`).
- AdminFlag-gated JSON API (`X-Admin-Authorization` Basic, same seam as C3/C4):
  `GET /api/v1/admin/reports`, `POST /api/v1/admin/reports/{id}/resolve`,
  `GET /api/v1/admin/instances`, `POST /api/v1/admin/instances/{uuid}/block`,
  `POST /api/v1/admin/profiles/{id}/promote`, `GET /api/v1/admin/stats`. The
  existing C3 review-queue endpoints are reused, not redefined. Every endpoint
  returns 401 without the admin header.
- NO new migration: the moderation `status` column (`open` → `resolved` /
  `dismissed`) is reused as the resolution state, and every stat reuses existing
  columns. Migrations `0001`–`0006` are untouched.

## 0.6.0 — Community notifications (events + poll)

- New `community_events` table (migration `0006_community_events`) and
  `CommunityEvent` model: a per-instance notification feed. `instance_uuid` is
  the recipient; `payload_json` (JSONB) holds only small render data.
- `app.services.notifications.enqueue` now inserts a real event in the SAME
  transaction as the triggering action; it skips self-notifications
  (`recipient == actor`) and missing recipients (e.g. official/beta profiles
  with no uploader).
- Emit events for: a comment on a profile (`profile_comment`), a reply to a
  comment (`comment_reply`), a new answer (`qa_answer`), an accepted answer
  (`answer_accepted`), and upload approve/reject (`profile_approved` /
  `profile_rejected`).
- New endpoints: `GET /api/v1/notifications` (`?unread_only`, `?limit`, plus an
  `unread_count`) and `POST /api/v1/notifications/mark-read` (`{ids: [...]}` or
  `{all: true}`). Every query is scoped to the caller's own instance — a caller
  can never read or mark another instance's events.
- Payloads carry only non-sensitive render data (ids + display strings); never
  secrets, tokens, or downvote reasons.

## 0.5.0 — Community upload + review queue

Added self-hoster profile uploads with a heuristic script-gate, immediate
"waiting for review" visibility, owner-scoped versioning and an admin review
queue.

### Highlights

- `POST /api/v1/profiles/upload` (Bearer auth): an instance uploads a Vesana
  profile bundle (`schema_version` 1). Creates a `tier='community'` profile with
  `review_status='pending'` (immediately visible, badged) plus a current version
  row, or — when the SAME uploader re-uploads a profile with the same
  (name, vendor) — adds a new immutable version, flips `is_current`, updates
  `latest_version_id`/`updated_at` and resets `review_status` to `pending`.
- MODERATE-BEFORE-SHOW = NO: community uploads are visible right away with a
  "🔄 Warte auf Review" badge until approved; only `rejected` + removed profiles
  are hidden. `review_status` ('pending' | 'approved' | 'rejected') is the source
  of truth; the legacy `approved` bool is mirrored from it.
- Upload constraints: `schema_version` must be 1 (400), `profile.name` required
  (400), serialized bundle ≤ 500KB (413); re-using a `version_tag` on a profile
  you already own is a 409 (versions are immutable).
- Heuristic script-gate (NOT a sandbox): flags `has_scripts` when a check
  references a script via `check_config.script_id`, and records `script_findings`
  for dangerous markers (`rm -rf`, `Invoke-Expression`, `curl | bash`, `eval(`,
  `os.system`, …) found in any check_config string or a top-level `scripts` list.
- Admin review queue (`X-Admin-Authorization` Basic): `GET /api/v1/admin/
  review-queue` (pending by default, `?status=all|approved|rejected`),
  `POST /api/v1/admin/review/{id}/approve`,
  `POST /api/v1/admin/review/{id}/reject` (stores `rejection_reason`).
- Browse + detail surface `review_status` + `has_scripts`: a pending badge, a
  persistent community warning ("Scripts laufen auf deinen Agents/Collectoren;
  nicht von Vesana geprüft") and an extra script-findings note. Themed via
  CSS tokens + `color-mix` (no bare `color: #fff`), escaped.
- Notification seam fires `profile.approved` / `profile.rejected` (no-op until
  C6); no notifications table.
- Alembic migration `0005_upload_review` (adds `review_status`,
  `rejection_reason`, `has_scripts`, `script_findings`); bumped to 0.5.0.

## 0.4.0 — Q&A portal

Added a community Q&A portal: questions and answers with voting, accepted
answers, similar-question search and profile linking.

### Highlights

- `questions` + `answers` tables (Alembic `0004_qa_portal`), both with cached
  `vote_score` recomputed via the unified `votes` table (`target_type`
  `question` / `answer`).
- Questions carry a cached `answer_count` (recomputed on answer create/delete),
  optional `tags`, an optional `profile_id` link (SET NULL on profile delete),
  and a self-referential `duplicate_of_id`.
- Voting on questions and answers reuses the unified votes service (one vote per
  instance per target, re-voting upserts, `±1` only).
- Exactly one answer per question may be accepted: only the question author may
  accept; accepting flips any previously accepted answer false in one
  transaction, also guarded by a Postgres partial unique index
  (`uq_answers_one_accepted`).
- Answers sort accepted-first, then by `vote_score`, then oldest first.
- Similar-question search (`GET /api/v1/questions/similar?title=`, ILIKE top 5).
- Filters (open / answered / unanswered / accepted / tag) + search over
  title/body/tags + sort (newest / votes / active).
- Admin-only duplicate close: closed questions stay visible but accept no new
  answers (409). Reporting questions/answers reuses `moderation_reports`.
- "Vesana Team" badge stamped on a question/answer only when the author posts
  with valid admin credentials (`X-Admin-Authorization`); never self-settable.
- Server-rendered, read-only pages: `/questions` (list + filters + search +
  sort, closed + Vesana-Team badges) and `/questions/{id}` (escaped markdown,
  accepted-first answers with ✅ badge, closed/duplicate notice). The profile
  detail page gains a "Zugehörige Fragen" section.
- Notification seam fires `answer.created` / `answer.accepted` (no-op until C6).
- Alembic migration `0004_qa_portal`; bumped to 0.4.0.

## 0.3.0 — Voting & comments

Added voting and one-level threaded comments for community profiles.

### Highlights

- Unified `votes` table for profiles and comments: one vote per instance per target, re-voting upserts (no duplicates), `±1` only.
- Cached `vote_score` on profiles and comments, recomputed in the same transaction as every vote change.
- Threaded comments (`profile_comments`, exactly one reply level): create, edit/delete your own within 24h, soft delete keeps thread structure.
- "Helpful" tag set by the profile uploader or an admin; helpful comments sort to the top.
- Optional, private downvote reasons (stored, never exposed in public views).
- `moderation_reports` table + report endpoint (consumed by C8).
- Comment thread server-rendered on the profile detail page.
- Notification seam (`app/services/notifications.py`, no-op until C6).
- Alembic migration `0003_voting_comments`; bumped to 0.3.0.

All notable changes to vesana-community are documented here. This project uses
its own version scheme, independent of the main Vesana product.

## 0.1.0 — Foundation

- Scaffold of the standalone FastAPI app (sibling to Vesana + the licence portal).
- Dedicated Postgres schema `community`; `instances` and `used_login_tokens`
  tables with an initial Alembic migration.
- Portal-JWT SSO auth:
  - `GET /auth?token=` browser single sign-on (session cookie).
  - `POST /api/v1/auth/exchange` (login JWT → API token).
  - `POST /api/v1/auth/refresh` (Bearer API token → fresh API token).
  - Login JWTs verified with the portal's Ed25519 public key (EdDSA, no
    roundtrip); single-use enforcement via `used_login_tokens(jti)`.
  - Stateless HS256 API tokens signed with the app's own `SECRET_KEY`; blocked
    instances rejected per request.
- `GET /health` liveness endpoint.
- Dark-theme HTML shell (Jinja2 templates + Vesana-style CSS tokens).
- CI (ruff check / ruff format --check / pytest on Python 3.12), Dockerfile
  (non-root, `python:3.12-slim`), and docker-compose for local dev.
