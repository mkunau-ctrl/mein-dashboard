"""Konfiguration und Pfadprüfung der Brücke (B2-T1)."""

from __future__ import annotations

import os
import sys
from pathlib import Path

import pytest

from bruecke.config import (
    DATABASE_URL_ENV,
    USER_ID_ENV,
    KonfigurationsFehler,
    ProjektPfadFehler,
    arbeitsverzeichnis,
    lade_einstellungen,
    lade_env_dateien,
    parse_env_text,
)

BEISPIEL = """\
# Kommentar
export A=1
B = "zwei"
C='drei'
D=ohne # Restkommentar
E="mit # Raute"
F=
kaputte zeile
"""


def test_parser_liest_werte_und_entfernt_hochkommas() -> None:
    werte = parse_env_text(BEISPIEL)
    assert werte == {
        "A": "1",
        "B": "zwei",
        "C": "drei",
        "D": "ohne",
        "E": "mit # Raute",
        "F": "",
    }


def test_parser_ignoriert_leere_und_kommentarzeilen() -> None:
    assert parse_env_text("\n# nur Kommentar\n   \n") == {}
    assert parse_env_text("KEY=wert\r\n") == {"KEY": "wert"}


def test_parser_nimmt_rest_der_zeile_bei_fehlendem_hochkomma() -> None:
    assert parse_env_text('K="offen') == {"K": "offen"}


def test_dateien_werden_gelesen_umgebung_hat_vorrang(tmp_path: Path) -> None:
    datei = tmp_path / "a.env"
    datei.write_text("A=aus_datei\nB=nur_datei\n", encoding="utf-8")
    werte = lade_env_dateien([datei, tmp_path / "fehlt.env"], {"A": "aus_umgebung"})
    assert werte == {"A": "aus_umgebung", "B": "nur_datei"}


def _env_dateien(tmp_path: Path, bruecke: str, dashboard: str) -> None:
    (tmp_path / ".env.bruecke").write_text(bruecke, encoding="utf-8")
    (tmp_path / ".env").write_text(dashboard, encoding="utf-8")


def test_einstellungen_lesen_beide_dateien(tmp_path: Path) -> None:
    _env_dateien(
        tmp_path,
        f'{DATABASE_URL_ENV}="postgresql://fake:fake@localhost/fake"\n',
        f"{USER_ID_ENV}=00000000-0000-0000-0000-000000000001\n"
        "OPENROUTER_API_KEY=sk-erfunden\n",
    )
    einstellungen = lade_einstellungen(wurzel=tmp_path, env={})
    assert einstellungen.database_url.endswith("/fake")
    assert einstellungen.user_id.endswith("0001")
    assert einstellungen.openrouter_key == "sk-erfunden"
    assert einstellungen.tageslimit == 300


def test_umgebung_schlaegt_datei(tmp_path: Path) -> None:
    _env_dateien(tmp_path, f"{DATABASE_URL_ENV}=aus-datei\n", f"{USER_ID_ENV}=u\n")
    einstellungen = lade_einstellungen(
        wurzel=tmp_path,
        env={
            DATABASE_URL_ENV: "aus-umgebung",
            USER_ID_ENV: "u2",
            "TALKME_OPENROUTER_KEY": "sk-talkme",
            "AURORA_BRUECKE_TAGESLIMIT": "7",
        },
    )
    assert einstellungen.database_url == "aus-umgebung"
    assert einstellungen.user_id == "u2"
    assert einstellungen.openrouter_key == "sk-talkme"
    assert einstellungen.tageslimit == 7


def test_fehlende_einstellungen_nennen_nur_namen(tmp_path: Path) -> None:
    _env_dateien(tmp_path, "", "")
    with pytest.raises(KonfigurationsFehler) as fehler:
        lade_einstellungen(wurzel=tmp_path, env={})
    text = str(fehler.value)
    assert DATABASE_URL_ENV in text and USER_ID_ENV in text
    assert "OPENROUTER_API_KEY" in text
    assert "fake" not in text


def test_ungueltiges_tageslimit_wird_abgelehnt(tmp_path: Path) -> None:
    _env_dateien(tmp_path, f"{DATABASE_URL_ENV}=d\n", f"{USER_ID_ENV}=u\n")
    with pytest.raises(KonfigurationsFehler):
        lade_einstellungen(
            wurzel=tmp_path,
            env={"OPENROUTER_API_KEY": "k", "AURORA_BRUECKE_TAGESLIMIT": "viele"},
        )


def test_arbeitsverzeichnis_findet_unterordner(tmp_path: Path) -> None:
    ziel = tmp_path / "mein-projekt_1"
    ziel.mkdir()
    assert arbeitsverzeichnis(tmp_path, "mein-projekt_1") == ziel.resolve()


@pytest.mark.parametrize(
    "projekt",
    [
        "",
        "..",
        "../aussen",
        r"..\aussen",
        r"C:\Windows",
        "C:/Windows",
        "mit leerzeichen",
        "mit/slash",
        "x" * 61,
        "punkte...",
    ],
)
def test_arbeitsverzeichnis_lehnt_boese_namen_ab(tmp_path: Path, projekt: str) -> None:
    (tmp_path / "unter").mkdir()
    with pytest.raises(ProjektPfadFehler):
        arbeitsverzeichnis(tmp_path, projekt)


def test_arbeitsverzeichnis_lehnt_fehlenden_ordner_ab(tmp_path: Path) -> None:
    with pytest.raises(ProjektPfadFehler):
        arbeitsverzeichnis(tmp_path, "gibtsnicht")


def test_arbeitsverzeichnis_lehnt_datei_ab(tmp_path: Path) -> None:
    (tmp_path / "datei").write_text("x", encoding="utf-8")
    with pytest.raises(ProjektPfadFehler):
        arbeitsverzeichnis(tmp_path, "datei")


def test_arbeitsverzeichnis_lehnt_symlink_ausbruch_ab(tmp_path: Path) -> None:
    aussen = tmp_path.parent / f"{tmp_path.name}-aussen"
    aussen.mkdir()
    link = tmp_path / "link"
    try:
        if sys.platform == "win32":
            link.symlink_to(aussen, target_is_directory=True)
        else:
            link.symlink_to(aussen, target_is_directory=True)
    except OSError:
        pytest.skip("Symlinks sind hier nicht erlaubt")
    try:
        with pytest.raises(ProjektPfadFehler):
            arbeitsverzeichnis(tmp_path, "link")
    finally:
        if link.exists() or link.is_symlink():
            os.unlink(link)
        aussen.rmdir()
