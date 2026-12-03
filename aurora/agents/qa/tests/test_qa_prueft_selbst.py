"""Negativ-Tests: QA übernimmt keine Behauptungen des Developers (E7)."""

from __future__ import annotations

from agents.qa.agent import QAAgent
from agents.qa.tools import TestRunResult as PruefLauf
from agents.testing import FakeRouter, agent_verzeichnis, manager_und_repo


def _qa(tmp_path, *, dateien=None, tests_bestanden: bool = True) -> QAAgent:
    inhalt = dateien or {}

    def lesen(pfad: str) -> str:
        if pfad not in inhalt:
            raise FileNotFoundError(pfad)
        return inhalt[pfad]

    def testen(command: tuple[str, ...]) -> PruefLauf:
        return PruefLauf(
            command=command,
            passed=tests_bestanden,
            returncode=0 if tests_bestanden else 1,
            output="ok" if tests_bestanden else "1 failed",
        )

    return QAAgent.from_directory(
        agent_verzeichnis("qa"),
        router=FakeRouter(),
        permissions_base_dir=tmp_path,
        file_reader=lesen,
        test_runner=testen,
    )


def test_qa_glaubt_keiner_falschen_testbehauptung(tmp_path) -> None:
    qa = _qa(tmp_path, dateien={"projects/beispiel/app.py": "x"}, tests_bestanden=False)
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Prüfe das Ergebnis")

    urteil = qa.verify(
        aufgabe,
        claims={"tests_passed": True, "files_created": ["projects/beispiel/app.py"]},
        expected_files=["projects/beispiel/app.py"],
        test_command=("pytest",),
    )

    assert urteil.passed is False
    assert "tests_passed" in urteil.disputed_claims
    assert any("Testlauf fehlgeschlagen" in fund for fund in urteil.findings)


def test_qa_glaubt_keiner_behauptung_ohne_nachweis(tmp_path) -> None:
    qa = _qa(tmp_path)
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Prüfe")

    urteil = qa.verify(aufgabe, claims={"tests_passed": True})

    assert urteil.passed is False
    assert "tests_passed" in urteil.disputed_claims


def test_qa_erkennt_fehlende_beanspruchte_datei(tmp_path) -> None:
    qa = _qa(tmp_path, dateien={})
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Prüfe")

    urteil = qa.verify(
        aufgabe,
        claims={"files_created": ["projects/beispiel/fehlt.py"]},
        expected_files=["projects/beispiel/fehlt.py"],
    )

    assert urteil.passed is False
    assert "files_created" in urteil.disputed_claims


def test_qa_bestaetigt_nur_mit_eigenem_nachweis(tmp_path) -> None:
    qa = _qa(
        tmp_path,
        dateien={"projects/beispiel/app.py": "print('ok')\n"},
        tests_bestanden=True,
    )
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Prüfe")

    urteil = qa.verify(
        aufgabe,
        claims={"tests_passed": True, "files_created": ["projects/beispiel/app.py"]},
        expected_files=["projects/beispiel/app.py"],
        test_command=("pytest",),
    )

    assert urteil.passed is True
    assert urteil.disputed_claims == ()
    assert {check.name for check in urteil.checks} >= {"tests", "datei:projects/beispiel/app.py"}
