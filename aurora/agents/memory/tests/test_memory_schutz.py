"""Memory darf Sicherheits-/Systemkonfiguration nie überschreiben (E8)."""

from __future__ import annotations

from pathlib import Path

import pytest

from agents.base import AgentRuleViolation, load_agent_config
from agents.memory.agent import MemoryAgent
from agents.memory.store import InMemoryMemoryStore
from agents.testing import FakeRouter, agent_verzeichnis
from core.permission_manager import (
    ActionClass,
    AgentPermissions,
    PermissionDenied,
    PermissionManager,
    PermissionRules,
)


def _agent(tmp_path: Path, *, permissions: PermissionManager | None = None) -> MemoryAgent:
    verzeichnis = agent_verzeichnis("memory")
    if permissions is None:
        permissions = PermissionManager.from_yaml(
            verzeichnis / "permissions.yaml", base_dir=tmp_path
        )
    return MemoryAgent(
        name="memory",
        system_prompt=(verzeichnis / "system_prompt.md").read_text(encoding="utf-8"),
        config=load_agent_config(verzeichnis / "config.yaml"),
        router=FakeRouter(),
        permissions=permissions,
        store=InMemoryMemoryStore(),
        project_root=tmp_path,
    )


def _permissive_alle(tmp_path: Path) -> PermissionManager:
    """Absichtlich zu weite Rechte: der Agent muss trotzdem selbst schützen."""
    basis = tmp_path.resolve()
    regeln = PermissionRules(
        base_dir=basis,
        agents={
            "memory": AgentPermissions(
                agent="memory",
                tools=frozenset({"read_file", "write_file"}),
                path_roots=(basis,),
                actions=frozenset({ActionClass.READ, ActionClass.WRITE_WORKSPACE}),
            )
        },
    )
    return PermissionManager(regeln)


def _aufgabe():
    from agents.testing import manager_und_repo

    manager, _ = manager_und_repo()
    return manager.create_task(creator="user:test", input_text="Dokumentiere")


def test_schreibt_wissensdatei_und_eintrag(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    eintrag = agent.dokumentiere(
        _aufgabe(), title="Entscheidung A", content="Inhalt", area="projects"
    )

    ziel = tmp_path / "knowledge" / "projects" / "entscheidung-a.md"
    assert ziel.is_file()
    assert "Entscheidung A" in ziel.read_text(encoding="utf-8")
    assert eintrag.area == "projects"
    assert agent.store.list_knowledge()[0].title == "Entscheidung A"


def test_konfigurationspfad_wird_auch_bei_zu_weiten_rechten_abgelehnt(
    tmp_path: Path,
) -> None:
    agent = _agent(tmp_path, permissions=_permissive_alle(tmp_path))

    with pytest.raises(AgentRuleViolation):
        agent.schreibe_markdown(_aufgabe(), "config/permissions.yaml", "x")

    with pytest.raises(AgentRuleViolation):
        agent.schreibe_markdown(_aufgabe(), "knowledge/../config/x.yaml", "x")

    assert not (tmp_path / "config").exists()


def test_core_blockt_pfad_ausserhalb_der_freigegebenen_wurzel(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    with pytest.raises(PermissionDenied):
        agent.schreibe_markdown(_aufgabe(), "projects/ausbruch.md", "x")


def test_entscheidung_wird_in_datei_und_tabelle_gespeichert(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    entscheidung = agent.entscheide(
        _aufgabe(),
        title="Postgres bleibt",
        rationale="Kein Redis nötig",
        decided_by="user:test",
        project_id=None,
    )

    ziel = tmp_path / "knowledge" / "decisions" / "postgres-bleibt.md"
    assert ziel.is_file()
    assert "Kein Redis nötig" in ziel.read_text(encoding="utf-8")
    assert entscheidung.title == "Postgres bleibt"
    assert agent.store.list_decisions()[0].decided_by == "user:test"


def test_unbekannter_bereich_wird_abgelehnt(tmp_path: Path) -> None:
    agent = _agent(tmp_path)

    with pytest.raises(AgentRuleViolation):
        agent.dokumentiere(_aufgabe(), title="X", content="Y", area="../../etc")


def test_prompt_nennt_keine_anbieter_oder_modellnamen() -> None:
    text = (agent_verzeichnis("memory") / "system_prompt.md").read_text(encoding="utf-8").lower()
    for name in ("openrouter", "deepseek", "gemini", "gpt", "claude", "llama", "gemma"):
        assert name not in text
