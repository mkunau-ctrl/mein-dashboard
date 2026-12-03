"""Sicherheit der QA-Werkzeuge: Programm-Allowlist, saubere Umgebung, redigierte Ausgabe."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

from agents.qa.tools import EvidenceError, run_command, saubere_umgebung


def test_beliebiger_befehl_wird_abgelehnt(tmp_path: Path) -> None:
    for befehl in (["curl", "http://example.invalid"], ["rm", "-rf", "x"], ["powershell", "-c", "1"], ["bash", "-c", "1"]):
        with pytest.raises(EvidenceError):
            run_command(befehl, cwd=tmp_path)


def test_pfad_tricks_im_programmnamen_umgehen_die_allowlist_nicht(tmp_path: Path) -> None:
    with pytest.raises(EvidenceError):
        run_command(["/tmp/evil/curl"], cwd=tmp_path)


def test_erlaubtes_programm_laeuft_und_wertet_rueckgabewert(tmp_path: Path) -> None:
    ok = run_command([sys.executable, "-c", "raise SystemExit(0)"], cwd=tmp_path)
    fehler = run_command([sys.executable, "-c", "raise SystemExit(3)"], cwd=tmp_path)
    assert ok.passed and not fehler.passed and fehler.returncode == 3


def test_kindprozess_erbt_keine_schluessel(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("OPENROUTER_API_KEY", "sk-test-geheim-0123456789")
    monkeypatch.setenv("DATABASE_URL", "postgresql://u:pw@h/db")
    code = "import os; print(os.environ.get('OPENROUTER_API_KEY')); print(os.environ.get('DATABASE_URL'))"
    ergebnis = run_command([sys.executable, "-c", code], cwd=tmp_path)
    assert "sk-test-geheim" not in ergebnis.output
    assert "postgresql://" not in ergebnis.output
    assert ergebnis.output.split() == ["None", "None"]


def test_ausgabe_wird_redigiert(tmp_path: Path) -> None:
    code = "print('Authorization: Bearer abcdefghijklmnop1234567890')"
    ergebnis = run_command([sys.executable, "-c", code], cwd=tmp_path)
    assert "abcdefghijklmnop1234567890" not in ergebnis.output


def test_saubere_umgebung_filtert_geheimnamen() -> None:
    sauber = saubere_umgebung({"PATH": "x", "MY_API_KEY": "a", "PASSWORD": "b", "TEMP": "t", "FOO": "c"})
    assert sauber == {"PATH": "x", "TEMP": "t"}


def test_leere_modellantwort_ist_kein_erfolg(tmp_path) -> None:
    """Im Echtlauf lieferte ein Denk-Modell nach 1024 Token keinen Text, die Aufgabe galt trotzdem als erledigt."""
    from agents.qa.agent import QAAgent
    from agents.testing import FakeRouter, agent_verzeichnis, manager_und_repo
    from core.repository import Task

    qa = QAAgent.from_directory(
        agent_verzeichnis("qa"), router=FakeRouter(inhalt="   \n"), permissions_base_dir=tmp_path
    )
    manager, _ = manager_und_repo()
    task = manager.create_task(creator="user:test", input_text="prüfe", success_criteria="x")
    ergebnis = qa.execute(task if isinstance(task, Task) else task)
    assert ergebnis.success is False
    assert ergebnis.error == "EmptyModelAnswer"


def test_ausgabelimit_laesst_denk_modellen_platz() -> None:
    from pathlib import Path

    import yaml

    wurzel = Path(__file__).resolve().parents[3]
    for name in ("ceo", "qa", "research", "developer", "security"):
        cfg = yaml.safe_load((wurzel / "agents" / name / "config.yaml").read_text(encoding="utf-8"))
        assert cfg["limits"]["max_output_tokens"] >= 4096, name
