# Zeiterfassung (`v1.5.0`)

Schlanke, lizenzkostenfreie Desktop-Zeiterfassung auf Basis von Python, PySide6 und SQLite (inkl. Migrations- und Verbindungsmaske für PostgreSQL).

## Funktionsumfang (`v1.5.0`)

- **SQLite-Betrieb mit Netzwerk-Fallback:** Lokaler oder zentraler Ordner (Laufwerk / UNC) mit automatischem Rückfall auf `data/`, falls eine Freigabe beim Start nicht erreichbar ist.
- **QR-Scan & Scanner-Schutz:**
  - Eigenes Scan-Feld auf der Tageserfassung mit 30-Sekunden-Doppelbuchungssperre pro Personalnummer.
  - Akustisches Feedback für reguläre Buchungen (`ok`) sowie abweichender Signalton bei Hinweisen/Fehlern.
  - Hinweisbanner inklusive direktem Sprung-Button bei noch offenen Diensten früherer Tage.
  - Buchungen ab dem 3. Scan am selben Tag landen im fiktiven Bereich **„in Klärung“** (tiefrot mit weißer Schrift in Tageserfassung, Monatsübersicht, Audit-Log und Monats-PDF), bis ein echter Bereich zugeordnet wird.
- **Konfigurierbare Autopause & gestaffeltes Rolling-Backup:**
  - Aktivierung sowie Minutenwerte für **> 6 Std.** und **> 9 Std.** frei einstellbar.
  - Automatisches tägliches Hintergrund-Backup in `backups/` mit gestaffelter Aufbewahrung (14 Tage täglich, 8 Wochen wöchentlich, 6–12 Monate monatlich).
- **Branding & PDF-Exporte:**
  - Firmenname und Firmenlogo (PNG/JPG) unter **Einstellungen & Orte** konfigurierbar.
  - Anzeige in der linken Seitenleiste sowie oben rechts in Monatsübersicht und Einzel-Arbeitszeitnachweis.
  - 12-mm-QR-Streifen-Export für Brother P-Touch TZe-Band.
- **Flexibler CSV-Export-Composer:**
  - Benannte Export-Vorlagen (z. B. *Disponic*, *Standard*).
  - Zwei Modi: **Einzelbuchungen** oder **Monatssummen**.
  - Spaltenauswahl, eigene Spaltennamen (Doppelklick), Feld **Fester Wert / Leer**, Trennzeichen (`;` / `,`), Datumsformat (`DD.MM.YYYY` / `YYYY-MM-DD`), Zeitformat (`HH:MM` / Dezimalstunden) und Kopfzeile an/aus.
- **Feiertagslogik & Audit-Log:**
  - Zuordnung über **Bereich → Standort → Bundesland** (alle 16 Bundesländer).
  - Nachvollziehbares Änderungsprotokoll mit Vorher-/Nachher-Werten.
- **PostgreSQL-Vorbereitung & Cross-Platform-Build:**
  - Dauerhafte Verbindungsmaske (Host, Port, Datenbank, Benutzer, Passwort, SSL-Modus, Backend-Auswahl) sowie SQLite-nach-PostgreSQL-Migration.
  - GitHub-Actions-Workflow für Windows (`windows-latest`) und Linux (`ubuntu-latest`).
