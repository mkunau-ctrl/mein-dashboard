"""Orchestrator-Agent: deterministische Zerlegung und Rollenauswahl (E7)."""

from __future__ import annotations

from agents.base import BaseAgent
from agents.orchestrator.tools import agent_identity_for_task
from core.orchestrator import Orchestrator
from core.repository import Task, TaskRepository
from core.task_manager import TaskManager


class OrchestratorAgent(BaseAgent):
    """Zerlegt Aufträge über die festen Vorlagen des Core."""

    def __init__(
        self,
        *,
        orchestrator: Orchestrator,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._orchestrator = orchestrator

    @classmethod
    def with_tasks(
        cls,
        *,
        repository: TaskRepository,
        task_manager: TaskManager,
        **kwargs: object,
    ) -> OrchestratorAgent:
        """Baut den Agenten samt Core-Orchestrator (ohne LLM-Zwang)."""
        return cls(
            orchestrator=Orchestrator(repository, task_manager),
            **kwargs,
        )  # type: ignore[arg-type]

    def decompose(
        self,
        goal: str,
        *,
        template: str = "standard",
        creator: str = "agent:orchestrator",
        project_id: str | None = None,
        idempotency_base: str | None = None,
    ) -> list[Task]:
        """Legt die Stufen der Vorlage als abhängige Aufgaben an."""
        return self._orchestrator.decompose(
            goal,
            template=template,
            creator=creator,
            project_id=project_id,
            idempotency_base=idempotency_base,
        )

    @staticmethod
    def assign(task: Task) -> str:
        """Liefert die deterministisch gewählte Agentenidentität."""
        return agent_identity_for_task(task)
