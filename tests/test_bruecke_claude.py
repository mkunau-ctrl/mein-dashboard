"""Claude-Lauf gegen ein Fake-Skript statt ``claude`` (B2-T3)."""

from __future__ import annotations

import json
import shutil
import sys
import threading
import time
from pathlib import Path

import pytest

from bruecke.claude_lauf import (
    AUSGABE_MAX,
    ClaudeErgebnis,
    ClaudeLaufFehler,
    FakeClaudeLauf,
    SubprocessClaudeLauf,
)

SKRIPT = """\
import json, os, sys, time
from pathlib import Path
ordner = Path(os.environ["FAKE_CLAUDE_ORDNER"])
(ordner / "argv.json").write_text(json.dumps(sys.argv[1:]), encoding="utf-8")
(ordner / "stdin.txt").write_text(sys.stdin.read(), encoding="utf-8")
modus = os.environ.get("FAKE_CLAUDE_MODUS", "ok")
if modus == "schlafen":
    time.sleep(30)
if modus == "keinjson":
    print("das ist kein json")
elif modus == "gross":
    print(json.dumps({"result": "x" * 70000, "session_id": "s-gross"}))
else:
    print(json.dumps(json.loads(os.environ["FAKE_CLAUDE_ANTWORT"])))
"""


@pytest.fixture
def fake(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> tuple[Path, Path]:
    ordner = tmp_path / "fake"
    ordner.mkdir()
    skript = ordner / "fake_claude.py"
    skript.write_text(SKRIPT, encoding="utf-8")
    monkeypatch.setenv("FAKE_CLAUDE_ORDNER", str(ordner))
    monkeypatch.setenv(
        "FAKE_CLAUDE_ANTWORT",
        json.dumps({"result": "Plan: Schritt 1.", "session_id": "s-1", "is_error": False}),
    )
    return ordner, skript


def _lauf(skript: Path, timeout: float = 20.0) -> SubprocessClaudeLauf:
    return SubprocessClaudeLauf([sys.executable, str(skript)], timeout=timeout)


def test_erfolg_argumente_und_prompt_ueber_stdin(
    fake: tuple[Path, Path], tmp_path: Path
) -> None:
    ordner, skript = fake
    marke = "PROMPT-MARKE-12345"
    ergebnis = _lauf(skript).fuehre_aus(f"Bitte plane: {marke}", tmp_path)
    assert ergebnis == ClaudeErgebnis(text="Plan: Schritt 1.", session_id="s-1")
    argv = json.loads((ordner / "argv.json").read_text(encoding="utf-8"))
    assert argv == ["-p", "--output-format", "json", "--permission-mode", "plan"]
    assert marke not in json.dumps(argv)
    assert (ordner / "stdin.txt").read_text(encoding="utf-8") == f"Bitte plane: {marke}"


def test_session_id_wird_als_resume_uebergeben(
    fake: tuple[Path, Path], tmp_path: Path
) -> None:
    ordner, skript = fake
    _lauf(skript).fuehre_aus("weiter", tmp_path, resume="abc-123")
    argv = json.loads((ordner / "argv.json").read_text(encoding="utf-8"))
    assert argv[-2:] == ["--resume", "abc-123"]


def test_is_error_wird_gemeldet(
    fake: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ordner, skript = fake
    monkeypatch.setenv(
        "FAKE_CLAUDE_ANTWORT",
        json.dumps({"result": "Limit erreicht", "session_id": "s-2", "is_error": True}),
    )
    ergebnis = _lauf(skript).fuehre_aus("x", tmp_path)
    assert ergebnis.is_error is True and ergebnis.text == "Limit erreicht"


def test_riesige_ausgabe_wird_gekuerzt(
    fake: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ordner, skript = fake
    monkeypatch.setenv("FAKE_CLAUDE_MODUS", "gross")
    ergebnis = _lauf(skript).fuehre_aus("x", tmp_path)
    assert len(ergebnis.text) == AUSGABE_MAX


def test_kein_json_ist_fehler(
    fake: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ordner, skript = fake
    monkeypatch.setenv("FAKE_CLAUDE_MODUS", "keinjson")
    with pytest.raises(ClaudeLaufFehler):
        _lauf(skript).fuehre_aus("x", tmp_path)


def test_zeitlimit_beendet_den_prozess(
    fake: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    _ordner, skript = fake
    monkeypatch.setenv("FAKE_CLAUDE_MODUS", "schlafen")
    beginn = time.monotonic()
    with pytest.raises(ClaudeLaufFehler) as fehler:
        _lauf(skript, timeout=0.7).fuehre_aus("x", tmp_path)
    assert "Zeitlimit" in str(fehler.value)
    assert time.monotonic() - beginn < 15


def test_abbrechen_beendet_laufenden_prozess(
    fake: tuple[Path, Path], tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    ordner, skript = fake
    monkeypatch.setenv("FAKE_CLAUDE_MODUS", "schlafen")
    lauf = _lauf(skript, timeout=30.0)
    fehler: list[Exception] = []

    def arbeite() -> None:
        try:
            lauf.fuehre_aus("x", tmp_path)
        except Exception as ausnahme:  # noqa: BLE001 – Test sammelt den Fehler
            fehler.append(ausnahme)

    thread = threading.Thread(target=arbeite, daemon=True)
    thread.start()
    grenze = time.monotonic() + 10
    while not (ordner / "argv.json").exists() and time.monotonic() < grenze:
        time.sleep(0.05)
    lauf.abbrechen()
    thread.join(timeout=10)
    assert not thread.is_alive()
    assert fehler and isinstance(fehler[0], ClaudeLaufFehler)


def test_fehlendes_claude_binary(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    monkeypatch.setattr(shutil, "which", lambda _name: None)
    lauf = SubprocessClaudeLauf()
    with pytest.raises(ClaudeLaufFehler):
        lauf.fuehre_aus("x", tmp_path)


def test_fake_claude_lauf_skriptbar(tmp_path: Path) -> None:
    fake_lauf = FakeClaudeLauf([ClaudeErgebnis(text="ok", session_id="s")])
    assert fake_lauf.fuehre_aus("p", tmp_path, resume="r").session_id == "s"
    fake_lauf.abbrechen()
    assert fake_lauf.aufrufe[0]["resume"] == "r"
    assert fake_lauf.abgebrochen == 1


def test_umgebung_ohne_schluessel_und_umleitungen() -> None:
    from bruecke.claude_lauf import bereinigte_umgebung

    sauber = bereinigte_umgebung(
        {
            "PATH": "p",
            "USERPROFILE": "u",
            "FAKE_CLAUDE_ORDNER": "o",
            "OPENROUTER_API_KEY": "geheim",
            "ANTHROPIC_BASE_URL": "https://x",
            "ANTHROPIC_API_KEY": "geheim",
            "AURORA_BRUECKE_DATABASE_URL": "geheim",
            "DATABASE_URL": "geheim",
            "GITHUB_TOKEN": "geheim",
            "TALKME_OPENROUTER_KEY": "geheim",
            "CLAUDE_CODE_OAUTH_TOKEN": "bleibt",
        }
    )
    assert sauber == {
        "PATH": "p",
        "USERPROFILE": "u",
        "FAKE_CLAUDE_ORDNER": "o",
        "CLAUDE_CODE_OAUTH_TOKEN": "bleibt",
    }
