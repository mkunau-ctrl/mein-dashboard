"""Tests: deterministische Zerlegung und Rollenauswahl des Orchestrators (E7)."""

from __future__ import annotations

from agents.base import load_agent_config
from agents.orchestrator.agent import OrchestratorAgent
from agents.testing import FakeRouter, agent_verzeichnis, manager_und_repo
from core.orchestrator import Orchestrator


def _orchestrator() -> tuple[OrchestratorAgent, object]:
    manager, repository = manager_und_repo()
    verzeichnis = agent_verzeichnis("orchestrator")
    agent = OrchestratorAgent(
        orchestrator=Orchestrator(repository, manager),
        name="orchestrator",
        system_prompt=(verzeichnis / "system_prompt.md").read_text(encoding="utf-8"),
        config=load_agent_config(verzeichnis / "config.yaml"),
        router=FakeRouter(),
    )
    return agent, repository


def test_zerlegung_erzeugt_abhaengige_aufgaben() -> None:
    agent, repository = _orchestrator()

    aufgaben = agent.decompose("Beispielseite bauen", idempotency_base="test")

    assert [a.idempotency_key.rsplit(":", 1)[-1] for a in aufgaben] == [
        "analyse",
        "umsetzung",
        "pruefung",
    ]
    umsetzung = aufgaben[1]
    pruefung = aufgaben[2]
    assert repository.list_dependencies(umsetzung.id) == [aufgaben[0].id]
    assert repository.list_dependencies(pruefung.id) == [umsetzung.id]


def test_rollenauswahl_ist_deterministisch() -> None:
    agent, _ = _orchestrator()
    aufgaben = agent.decompose("Beispielseite bauen", idempotency_base="test2")

    assert [agent.assign(a) for a in aufgaben] == [
        "agent:research",
        "agent:developer",
        "agent:qa",
    ]


def test_doppelte_zerlegung_erzeugt_keine_duplikate() -> None:
    agent, _ = _orchestrator()

    erste = agent.decompose("Beispielseite bauen", idempotency_base="gleich")
    zweite = agent.decompose("Beispielseite bauen", idempotency_base="gleich")

    assert [a.id for a in erste] == [a.id for a in zweite]
