"""Textpruefungen der Betriebsskripte (Etappe E11, T1).

Die Shell- und PowerShell-Skripte werden nur gelesen: der Worker fuehrt
kein Docker, kein WSL und keinen Task Scheduler aus. Geprueft werden die
Sicherheitszusagen (set -euo pipefail, LF, keine ungepruefte Loeschung,
Datenbanknamenschutz, -WhatIf, keine Admin-Rechte).
"""

from __future__ import annotations

from pathlib import Path

WURZEL = Path(__file__).resolve().parent.parent
SCRIPTS = WURZEL / "scripts"
BACKUP = SCRIPTS / "backup.sh"
RESTORE = SCRIPTS / "restore_test.sh"
HEALTH = SCRIPTS / "health.py"
AUTOSTART = SCRIPTS / "autostart.ps1"
BRUECKE_DIENST = SCRIPTS / "bruecke_dienst.py"
BRUECKE_START = SCRIPTS / "bruecke-start.ps1"
BETRIEB = WURZEL / "docs" / "BETRIEB.md"


def test_alle_betriebsdateien_existieren() -> None:
    for datei in (BACKUP, RESTORE, HEALTH, AUTOSTART, BETRIEB):
        assert datei.is_file(), f"{datei} fehlt"


def test_shellskripte_haben_lf_und_strikte_fehlerbehandlung() -> None:
    for datei in (BACKUP, RESTORE):
        roh = datei.read_bytes()
        assert b"\r\n" not in roh, f"{datei.name} hat CRLF-Zeilenenden"
        text = roh.decode("utf-8")
        assert text.startswith("#!/usr/bin/env bash")
        assert "set -euo pipefail" in text


def test_keine_ungepruefte_rekursive_loeschung() -> None:
    for datei in (BACKUP, RESTORE):
        text = datei.read_text(encoding="utf-8")
        assert "rm -rf" not in text, f"{datei.name} enthaelt rm -rf"
        # Loeschungen muessen auf eine vorher gepruefte, konkrete Variable zeigen.
        for zeile in text.splitlines():
            if "rm -f" in zeile:
                assert '"$TEMP"' in zeile or '"$TEST_DB"' in zeile


def test_backup_sichert_im_container_und_komprimiert() -> None:
    text = BACKUP.read_text(encoding="utf-8")
    assert "aurora-postgres-1" in text
    assert "exec" in text and "pg_dump" in text
    assert "gzip -9" in text
    assert "gzip -t" in text
    assert "chmod 600" in text
    assert "umask 077" in text
    assert "$HOME/aurora-backups" in text
    assert "AURORA_BACKUP_RETENTION_DAYS:-14" in text
    assert "AURORA_BACKUP_DIR" in text


def test_backup_loescht_erst_nach_erfolgreichem_schreiben() -> None:
    text = BACKUP.read_text(encoding="utf-8")
    # Neue Datei entsteht als .part, wird geprueft und erst dann umbenannt.
    assert ".part" in text
    assert "trap aufraeumen EXIT" in text
    assert "mv -- \"$TEMP\" \"$ZIEL\"" in text
    # Aufbewahrung kommt nach dem mv und ist an das Muster gebunden.
    assert text.index("mv --") < text.index("-delete")
    assert "-name 'aurora-*.sql.gz'" in text
    assert "-mtime" in text


def test_restore_schuetzt_datenbanknamen() -> None:
    text = RESTORE.read_text(encoding="utf-8")
    assert "AURORA_RESTORE_TEST_DB" in text
    assert "aurora_restore_*" in text
    assert '[ "$TEST_DB" != "$QUELLE_DB" ]' in text
    assert "postgres | template0 | template1" in text
    assert "*[!a-z0-9_]*" in text


def test_restore_loescht_nur_die_wegwerf_datenbank() -> None:
    text = RESTORE.read_text(encoding="utf-8")
    assert 'DROP DATABASE IF EXISTS \\"$TEST_DB\\"' in text
    for zeile in text.splitlines():
        if "DROP DATABASE" in zeile and not zeile.lstrip().startswith("#"):
            assert "$TEST_DB" in zeile
            assert "$QUELLE_DB" not in zeile
    assert "trap aufraeumen EXIT" in text


def test_restore_vergleicht_zeilenzahlen_aller_tabellen() -> None:
    text = RESTORE.read_text(encoding="utf-8")
    assert "gzip -t" in text
    assert "sort -nr" in text
    assert "pg_stat_user_tables" in text
    assert "query_to_xml" in text
    assert 'QUELL_ZAEHLUNG="$(zaehle_tabellen "$QUELLE_DB")"' in text
    assert 'TEST_ZAEHLUNG="$(zaehle_tabellen "$TEST_DB")"' in text
    assert "diff -u" in text


def test_health_prueft_die_geforderten_punkte() -> None:
    text = HEALTH.read_text(encoding="utf-8")
    for begriff in (
        "/health",
        "pg_isready",
        "heartbeat",
        "docker",
        "disk_usage",
        "meminfo",
        "HEAD",
        "budget",
    ):
        assert begriff.lower() in text.lower(), f"{begriff} fehlt in health.py"
    assert "json.dumps" in text
    assert "EXIT_CODES" in text
    # Keine Authentifizierung im Provider-Check.
    assert "Authorization" not in text
    assert "OPENROUTER_API_KEY" not in text


def test_autostart_unterstuetzt_whatif_und_entfernen() -> None:
    text = AUTOSTART.read_text(encoding="utf-8")
    assert "SupportsShouldProcess" in text
    assert "ShouldProcess" in text
    assert "WhatIf" in text
    assert "AURORA-Start" in text
    assert "AtLogOn" in text
    assert "'sleep', 'infinity'" in text
    assert "Unregister-ScheduledTask" in text
    assert "-Entfernen" in text
    assert "LogonType Interactive" in text


def test_autostart_ohne_admin_und_ohne_energieaenderungen() -> None:
    text = AUTOSTART.read_text(encoding="utf-8")
    assert "RunLevel Limited" in text
    # Die Doku erwaehnt "kein RunLevel Highest"; der Parameter selbst darf nie
    # gesetzt werden.
    assert "-RunLevel Highest" not in text
    assert "RunAsAdministrator" not in text
    for verboten in (
        "powercfg",
        "Set-MpPreference",
        "bcdedit",
        "Set-ExecutionPolicy",
        "reg add",
        "New-ItemProperty",
        "shutdown.exe",
    ):
        assert verboten.lower() not in text.lower(), f"{verboten} darf nicht vorkommen"


def test_betrieb_dokumentiert_grenzen_und_ungeprueftes() -> None:
    text = BETRIEB.read_text(encoding="utf-8")
    assert "Standby" in text
    assert "sleep infinity" in text
    assert "ungeprüft" in text.lower() or "ungeprueft" in text.lower()
    assert "restore_test.sh" in text
    assert "health.py" in text
    assert "AURORA_BACKUP_RETENTION_DAYS" in text


def test_autostart_laeuft_auch_im_akkubetrieb() -> None:
    """Laptop: ohne diese Schalter startet/stoppt Windows die Aufgabe im Akkubetrieb nicht/zu früh."""
    from pathlib import Path

    text = (Path(__file__).resolve().parents[1] / "scripts" / "autostart.ps1").read_text(
        encoding="utf-8"
    )
    assert "-AllowStartIfOnBatteries" in text
    assert "-DontStopIfGoingOnBatteries" in text


def test_bruecke_skripte_existieren_und_starten_ohne_autostart() -> None:
    for datei in (BRUECKE_DIENST, BRUECKE_START):
        assert datei.is_file(), f"{datei} fehlt"
    dienst = BRUECKE_DIENST.read_text(encoding="utf-8")
    assert "runpy.run_module" in dienst
    assert "bruecke.start" in dienst
    assert "bruecke.log" in (WURZEL / "bruecke" / "start.py").read_text(encoding="utf-8")
    assert "signal.signal" in (WURZEL / "bruecke" / "start.py").read_text(
        encoding="utf-8"
    )
    start = BRUECKE_START.read_text(encoding="utf-8")
    assert r".venv\Scripts\python.exe" in start
    assert "scripts.bruecke_dienst" in start
    assert r"logs\bruecke.log" in start
    assert "WindowStyle Hidden" in start
    # Kein Autostart: weder geplante Aufgabe noch Run-Eintrag.
    for verboten in ("Register-ScheduledTask", "schtasks", "New-ItemProperty"):
        assert verboten not in start


def test_bruecke_ohne_einstellungen_beendet_mit_code_2(
    tmp_path, monkeypatch, capsys
) -> None:
    from bruecke.start import main

    monkeypatch.chdir(tmp_path)
    monkeypatch.delenv("AURORA_BRUECKE_DATABASE_URL", raising=False)
    monkeypatch.delenv("AURORA_DASHBOARD_USER_ID", raising=False)
    assert main() == 2
    fehler = capsys.readouterr().err
    assert "Fehlende Einstellungen" in fehler
    assert "AURORA_BRUECKE_DATABASE_URL" in fehler
    # Keine Werte, keine Netzverbindung.
    assert "postgresql://" not in fehler
