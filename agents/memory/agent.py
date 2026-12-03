"""Memory-Agent: Markdown-Wissen und Entscheidungen, ohne Systemkonfiguration (E8)."""

from __future__ import annotations

from pathlib import Path

from agents.base import AgentRuleViolation, BaseAgent
from agents.memory.store import (
    DecisionRecord,
    InMemoryMemoryStore,
    KnowledgeEntry,
    MemoryStore,
)
from agents.memory.tools import (
    ENTSCHEIDUNGSBEREICH,
    WISSENSBEREICHE,
    decision_markdown,
    knowledge_markdown,
    pruefe_geschuetzten_pfad,
    schreibe_atomar,
    slugify,
)
from core.permission_manager import ActionClass
from core.repository import Task


class MemoryAgent(BaseAgent):
    """Schreibt ausschließlich unter ``knowledge/`` nach Core-Prüfung."""

    def __init__(
        self,
        *,
        store: MemoryStore | None = None,
        project_root: Path | None = None,
        **kwargs: object,
    ) -> None:
        super().__init__(**kwargs)  # type: ignore[arg-type]
        self._store: MemoryStore = store or InMemoryMemoryStore()
        self._root = Path(project_root) if project_root is not None else Path.cwd()

    @property
    def store(self) -> MemoryStore:
        return self._store

    def schreibe_markdown(self, task: Task, pfad: str, text: str) -> Path:
        """Schreibt eine Markdown-Datei nach doppelter Pfadprüfung.

        1. Der Agent lehnt Ausbrüche und System-/Sicherheitskonfiguration ab.
        2. Der Core prüft Werkzeug, Aktion und Pfadwurzel.
        """
        relativ = pruefe_geschuetzten_pfad(pfad)
        sicherer_pfad = self.check_action(
            ActionClass.WRITE_WORKSPACE, resource=str(relativ), tool="write_file"
        )
        if sicherer_pfad is None:
            raise AgentRuleViolation("Schreiben lieferte keinen geprüften Pfad")
        schreibe_atomar(sicherer_pfad, text)
        return sicherer_pfad

    def dokumentiere(
        self,
        task: Task,
        *,
        title: str,
        content: str,
        area: str = "projects",
        tags: tuple[str, ...] = (),
        source: str = "",
        project_id: str | None = None,
    ) -> KnowledgeEntry:
        """Legt einen Wissenseintrag als Markdown und in ``knowledge`` ab."""
        if area not in WISSENSBEREICHE:
            raise AgentRuleViolation(f"Unbekannter Wissensbereich: {area!r}")
        eintrag = KnowledgeEntry(
            title=title,
            content=content,
            area=area,
            source=source,
            tags=tuple(tags),
            project_id=project_id,
        )
        pfad = f"knowledge/{area}/{slugify(title)}.md"
        self.schreibe_markdown(task, pfad, knowledge_markdown(eintrag))
        return self._store.save_knowledge(eintrag)

    def entscheide(
        self,
        task: Task,
        *,
        title: str,
        rationale: str,
        decided_by: str | None = None,
        project_id: str | None = None,
    ) -> DecisionRecord:
        """Legt eine Entscheidung als Markdown und in ``decisions`` ab."""
        entscheidung = DecisionRecord(
            title=title,
            rationale=rationale,
            decided_by=decided_by or self.identity,
            project_id=project_id,
            task_id=task.id,
        )
        pfad = f"knowledge/{ENTSCHEIDUNGSBEREICH}/{slugify(title)}.md"
        self.schreibe_markdown(task, pfad, decision_markdown(entscheidung))
        return self._store.save_decision(entscheidung)

    def markiere_veraltet(
        self,
        task: Task,
        *,
        pfad: str,
        grund: str,
    ) -> Path:
        """Hängt einen sichtbaren Veraltet-Hinweis an eine Wissensdatei an."""
        relativ = pruefe_geschuetzten_pfad(pfad)
        if not relativ.parts or relativ.parts[0] != "knowledge":
            raise AgentRuleViolation("Nur Wissensdateien unter knowledge/ sind erlaubt")
        sicherer_pfad = self.check_action(
            ActionClass.WRITE_WORKSPACE, resource=str(relativ), tool="write_file"
        )
        if sicherer_pfad is None:
            raise AgentRuleViolation("Schreiben lieferte keinen geprüften Pfad")
        alt = sicherer_pfad.read_text(encoding="utf-8")
        hinweis = f"\n> **Veraltet:** {grund.strip()}\n"
        schreibe_atomar(sicherer_pfad, alt + hinweis)
        return sicherer_pfad
