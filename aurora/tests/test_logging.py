"""Tests für JSON-Logging und Secret-Redaction (Etappe E1, T3)."""

from __future__ import annotations

import json
import logging

import pytest

from core.logging import JsonFormatter, redact, setup_logging


@pytest.mark.parametrize(
    ("text", "geheim"),
    [
        ("Aufruf mit sk-or-v1-abcdef1234", "abcdef1234"),
        ("Header: Bearer abc.def-123_xyz", "abc.def-123_xyz"),
        ('api_key="supersecret123"', "supersecret123"),
        ("password=hunter2", "hunter2"),
        ('{"password": "geheimwert"}', "geheimwert"),
        ("AURORA_API_TOKEN=token-abc-123456", "token-abc-123456"),
    ],
)
def test_redact_entfernt_geheimnisse(text: str, geheim: str) -> None:
    ergebnis = redact(text)

    assert geheim not in ergebnis
    assert "[REDACTED]" in ergebnis


def test_redact_laesst_normalen_text_unveraendert() -> None:
    text = "Aufgabe 42 abgeschlossen, Dauer 1.5 s"

    assert redact(text) == text


def _logdatei_lesen(pfad) -> list[dict]:
    return [json.loads(zeile) for zeile in pfad.read_text(encoding="utf-8").splitlines()]


def test_json_log_redigiert_nachricht_und_extra(tmp_path) -> None:
    logdatei = tmp_path / "aurora.log"
    logger = setup_logging(level="INFO", log_file=logdatei, console=False, logger_name="aurora.test1")
    try:
        logger.info("Schluessel sk-or-v1-abcdef1234 geladen", extra={"api_key": "sk-or-v1-abcdef1234"})
    finally:
        for handler in logger.handlers:
            handler.close()
        logger.handlers.clear()

    eintraege = _logdatei_lesen(logdatei)
    assert len(eintraege) == 1
    eintrag = eintraege[0]
    assert eintrag["level"] == "INFO"
    assert eintrag["logger"] == "aurora.test1"
    assert "abcdef1234" not in logdatei.read_text(encoding="utf-8")
    assert eintrag["api_key"] == "[REDACTED]"  # sensibler Feldname: ganzer Wert verdeckt


def test_json_format_enthaelt_pflichtfelder() -> None:
    record = logging.LogRecord("aurora.test2", logging.WARNING, __file__, 1, "Meldung", (), None)
    daten = json.loads(JsonFormatter().format(record))

    assert set(daten) >= {"ts", "level", "logger", "message"}
    assert daten["message"] == "Meldung"
    assert daten["level"] == "WARNING"


def test_rotation_erzeugt_backupdatei(tmp_path) -> None:
    logdatei = tmp_path / "rotierend.log"
    logger = setup_logging(
        level="INFO",
        log_file=logdatei,
        max_bytes=400,
        backup_count=2,
        console=False,
        logger_name="aurora.test3",
    )
    try:
        for nummer in range(60):
            logger.info("Zeile %03d mit etwas Fuelltext fuer die Rotation", nummer)
    finally:
        for handler in logger.handlers:
            handler.close()
        logger.handlers.clear()

    assert logdatei.is_file()
    assert (tmp_path / "rotierend.log.1").is_file()


# --- Nachbesserung nach Sicherheitsprüfung (Chef) ---------------------------


def test_url_mit_zugangsdaten_wird_maskiert() -> None:
    text = redact("verbinde postgresql://aurora:geheim123@db:5432/aurora")
    assert "geheim123" not in text
    assert "postgresql://aurora:" in text


def test_basic_auth_header_wird_maskiert() -> None:
    assert "dXNlcjpwYXNzd29yZA==" not in redact("Authorization: Basic dXNlcjpwYXNzd29yZA==")


def test_sensible_feldnamen_in_extra_werden_komplett_verdeckt() -> None:
    from core.logging import _redact_value

    assert _redact_value("harmlos aussehend", "database_url") == "[REDACTED]"
    assert _redact_value({"password": "x", "name": "a"})["password"] == "[REDACTED]"
    assert _redact_value({"name": "a"})["name"] == "a"


def test_nicht_text_werte_werden_gefiltert() -> None:
    from core.logging import _redact_value

    assert "sk-abc123456" not in _redact_value(b"key sk-abc123456")
    assert "sk-abc123456" not in _redact_value(ValueError("sk-abc123456"))
    assert _redact_value(5) == 5


@pytest.mark.parametrize(
    "url, geheimnis",
    [
        ("redis://:pw1234geheim@h:6379/0", "pw1234geheim"),
        ("postgresql://u:p/w9876geheim@h:5432/db", "p/w9876geheim"),
        ("postgresql://u:p@ss5555geheim@h/db", "p@ss5555geheim"),
        ("postgresql://u:normal7777geheim@h/db", "normal7777geheim"),
    ],
)
def test_url_passwort_sonderfaelle(url: str, geheimnis: str) -> None:
    ergebnis = redact(f"verbinde {url} jetzt")
    assert geheimnis not in ergebnis
    assert "@" in ergebnis
    assert "jetzt" in ergebnis


@pytest.mark.parametrize(
    "text",
    [
        "http://a:" + "@" * 200_000,
        "http://a:" + "x" * 200_000,
        "a" * 200_000,
        "password" + ":" * 200_000,
        "Bearer " + "a" * 200_000,
    ],
)
def test_redact_hat_zeitgrenze_bei_boesartigen_eingaben(text: str) -> None:
    import time

    start = time.perf_counter()
    redact(text)
    assert time.perf_counter() - start < 1.5


def test_sehr_langes_url_passwort_wird_maskiert() -> None:
    geheim = "G" * 5000
    assert geheim not in redact(f"db postgresql://u:{geheim}@h/x ende")


def test_url_passwort_mit_anfuehrungszeichen() -> None:
    assert "ge'he\"im" not in redact("url postgresql://u:ge'he\"im@h/x ende")


def test_url_mit_langer_query_und_ohne_passwort_bleibt_lesbar() -> None:
    text = "https://beispiel.example/pfad?" + "a=b&" * 200
    assert redact(text) == text


def test_kuerzung_schneidet_kein_geheimnis_durch() -> None:
    from core.logging import MAX_REDACT_LAENGE

    fuellung = ("wort " * (MAX_REDACT_LAENGE // 5))[: MAX_REDACT_LAENGE - 20]
    text = fuellung + " postgresql://u:geheimespasswort@h/x " + "z" * 500
    ergebnis = redact(text)
    assert "geheimespasswort" not in ergebnis
    assert "postgresql://u:geh" not in ergebnis


def test_text_ohne_wortgrenze_wird_verworfen() -> None:
    from core.logging import MAX_REDACT_LAENGE

    assert redact("a" * (MAX_REDACT_LAENGE + 10)) == "[gekürzt]"
