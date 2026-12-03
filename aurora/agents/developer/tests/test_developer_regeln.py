"""Negativ-Tests: Developer nur im Workspace und nur auf eigenem Branch (E7)."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from agents.developer.agent import DeveloperAgent
from agents.developer.tools import BranchNotAllowed, BranchRequired, require_branch
from agents.testing import FakeRouter, agent_verzeichnis, manager_und_repo
from core.permission_manager import PathNotAllowed
from core.sandbox_client import SandboxResult


class _FakeSandbox:
    """Antwortet ohne Dienst; dieser Test prüft nur die Branch-Regel."""

    def laeuft(self, *, max_alter_s: float = 30.0) -> bool:
        return True

    def run(self, projekt: str, befehl, *, timeout_s: float | None = None) -> SandboxResult:
        return SandboxResult(0, "1 passed", "", False, 0.01)


def _developer(tmp_path: Path) -> DeveloperAgent:
    return DeveloperAgent.from_directory(
        agent_verzeichnis("developer"),
        router=FakeRouter(),
        permissions_base_dir=tmp_path,
    )


def test_developer_ausserhalb_workspace_wird_abgelehnt(tmp_path: Path) -> None:
    developer = _developer(tmp_path)

    with pytest.raises(PathNotAllowed):
        developer.write_workspace_file(
            "fremd/app.py", "print('x')", branch="feature/test"
        )
    with pytest.raises(PathNotAllowed):
        developer.write_workspace_file(
            "../ausbruch.py", "print('x')", branch="feature/test"
        )
    with pytest.raises(PathNotAllowed):
        developer.write_workspace_file(
            "C:/Windows/system32/x.py", "print('x')", branch="feature/test"
        )


def test_developer_schreibt_im_freigegebenen_workspace(tmp_path: Path) -> None:
    developer = _developer(tmp_path)

    ziel = developer.write_workspace_file(
        "projects/beispiel/app.py", "print('hallo')\n", branch="feature/test"
    )

    assert ziel.is_file()
    assert ziel.read_text(encoding="utf-8") == "print('hallo')\n"


def test_branch_pflicht_und_geschuetzte_branches(tmp_path: Path) -> None:
    with pytest.raises(BranchRequired):
        require_branch(None)
    with pytest.raises(BranchRequired):
        require_branch("   ")
    for name in ("main", "master", "prototyp"):
        with pytest.raises(BranchNotAllowed):
            require_branch(name)
    assert require_branch("feature/sicher") == "feature/sicher"


def test_geschuetzter_branch_verhindert_den_ganzen_lauf(tmp_path: Path) -> None:
    router = FakeRouter()
    developer = DeveloperAgent.from_directory(
        agent_verzeichnis("developer"),
        router=router,
        permissions_base_dir=tmp_path,
    )
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(
        creator="user:test",
        input_text="branch: main\nSetze die Beispielseite um",
    )

    ergebnis = developer.execute(aufgabe)

    assert ergebnis.success is False
    assert ergebnis.error == "BranchNotAllowed"
    assert router.calls == []


def test_developer_arbeitet_ohne_angabe_auf_eigenem_aufgabenbranch(tmp_path: Path) -> None:
    router = FakeRouter(
        inhalt=json.dumps(
            {"projekt": "demo", "dateien": [], "befehle": [["python", "-m", "pytest", "-q"]]}
        )
    )
    developer = DeveloperAgent.from_directory(
        agent_verzeichnis("developer"),
        router=router,
        permissions_base_dir=tmp_path,
        workspace_root=tmp_path / "ws",
        sandbox=_FakeSandbox(),
    )
    manager, _ = manager_und_repo()
    aufgabe = manager.create_task(creator="user:test", input_text="Setze um")

    ergebnis = developer.execute(aufgabe)

    assert ergebnis.success is True
    branch = str(ergebnis.data["branch"])
    assert branch.startswith("aurora/")
    assert branch.lower() not in {"main", "master", "prototyp"}
