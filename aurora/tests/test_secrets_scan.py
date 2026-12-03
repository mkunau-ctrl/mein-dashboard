"""Tests für den Secret-Scanner (Etappe E4, T5).

Alle Muster sind erfunden. Der Scanner darf ein Geheimnis nie im Klartext
zurückgeben, auch nicht in der Vorschau.
"""

from __future__ import annotations

from dataclasses import FrozenInstanceError
from pathlib import Path

import pytest

from core.secrets_scan import (
    SecretFinding,
    contains_secret,
    main,
    scan_file,
    scan_text,
)

# Erfundene Werte, keine echten Schlüssel.
FAELLE = [
    ("sk-test-1234567890abcdef", "openai_key"),
    ("sk-ant-test-1234567890abcdef", "anthropic_key"),
    ("ghp_abcdefghijklmnopqrstuvwxyz0123456789", "github_token"),
    ("AKIAABCDEFGHIJKLMNOP", "aws_access_key"),
    ("xoxb-1234567890-abcdefghij", "slack_token"),
    ("-----BEGIN RSA PRIVATE KEY-----", "private_key"),
    ("Bearer abcdefghijklmnopqrstuvwxyz", "bearer_token"),
    ("password=streng-geheim-123", "password_assignment"),
]


@pytest.mark.parametrize("text, art", FAELLE)
def test_bekannte_muster_werden_gefunden(text: str, art: str) -> None:
    funde = scan_text(f"harmlos davor\n{text}\nharmlos danach")
    assert funde, f"{art} nicht erkannt"
    assert any(fund.kind == art for fund in funde)


def test_vorschau_enthaelt_kein_klartext_geheimnis() -> None:
    for text, _ in FAELLE:
        for fund in scan_text(text):
            assert text not in fund.preview
            assert "streng-geheim" not in fund.preview


def test_harmloser_text_hat_keine_funde() -> None:
    assert scan_text("Ein ganz normaler Satz über Tests und Dateien.") == []
    assert not contains_secret("nur text")


def test_zeile_wird_angegeben() -> None:
    funde = scan_text("Zeile 1\nZeile 2\napi_key=sk-test-1234567890abcdef\n")
    assert len(funde) == 1
    assert funde[0].line == 3


def test_ueberlappende_muster_werden_einmal_gemeldet() -> None:
    funde = scan_text("api_key=sk-test-1234567890abcdef")
    assert len(funde) == 1


def test_scan_text_verlangt_text() -> None:
    with pytest.raises(TypeError):
        scan_text(b"bytes")  # type: ignore[arg-type]


def test_datei_wird_gescannt(tmp_path: Path) -> None:
    datei = tmp_path / "notiz.txt"
    datei.write_text("Zeile 1\nghp_abcdefghijklmnopqrstuvwxyz0123456789\n", encoding="utf-8")
    funde = scan_file(datei)
    assert [fund.kind for fund in funde] == ["github_token"]
    assert funde[0].line == 2


def test_saubere_datei(tmp_path: Path) -> None:
    datei = tmp_path / "sauber.txt"
    datei.write_text("nur harmloser text\n", encoding="utf-8")
    assert scan_file(datei) == []


def test_binaerdatei_wird_uebersprungen(tmp_path: Path) -> None:
    datei = tmp_path / "daten.bin"
    datei.write_bytes(b"\x00\x01sk-test-1234567890abcdef\x00")
    assert scan_file(datei) == []


def test_fehlende_datei(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        scan_file(tmp_path / "gibt-es-nicht.txt")


def test_cli_exitcode_und_ausgabe(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    sauber = tmp_path / "sauber.txt"
    sauber.write_text("harmlos\n", encoding="utf-8")
    assert main([str(sauber)]) == 0

    schmutzig = tmp_path / "schmutzig.txt"
    schmutzig.write_text("AKIAABCDEFGHIJKLMNOP\n", encoding="utf-8")
    assert main([str(schmutzig)]) == 1
    ausgabe = capsys.readouterr().out
    assert "aws_access_key" in ausgabe
    assert "AKIAABCDEFGHIJKLMNOP" not in ausgabe


def test_finding_ist_unveraenderlich() -> None:
    fund = SecretFinding(kind="x", start=0, end=1, line=1, preview="…")
    with pytest.raises(FrozenInstanceError):
        fund.kind = "y"  # type: ignore[misc]
