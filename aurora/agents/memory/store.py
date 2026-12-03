"""Dauerhafter Memory-Speicher (Etappe E8).

Markdown-Dateien liegen unter ``knowledge/``; die Tabellen ``knowledge`` und
``decisions`` (aus ``001_schema.sql``) sind die strukturierte Ablage. Es sind
alle benötigten Spalten vorhanden, deshalb ist keine Migration 005 nötig.

Die Postgres-Implementierung öffnet – wie die übrigen Repositories – pro
Operation eine kurze Verbindung. DB-Tests laufen nur mit
``AURORA_TEST_DB_URL`` und werden nicht vom Worker ausgeführt.
"""

from __future__ import annotations

import threading
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime
from typing import Protocol, runtime_checkable


def _jetzt() -> datetime:
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class KnowledgeEntry:
    """Ein Wissenseintrag (Tabelle ``knowledge`` plus Markdown-Datei)."""

    title: str
    content: str
    area: str
    source: str = ""
    tags: tuple[str, ...] = ()
    project_id: str | None = None
    id: str | None = None
    created_at: datetime = field(default_factory=_jetzt)


@dataclass(frozen=True, slots=True)
class DecisionRecord:
    """Eine Projektentscheidung (Tabelle ``decisions`` plus Markdown-Datei)."""

    title: str
    rationale: str
    decided_by: str
    project_id: str | None = None
    task_id: str | None = None
    id: str | None = None
    created_at: datetime = field(default_factory=_jetzt)


@runtime_checkable
class MemoryStore(Protocol):
    """Speicher-Schnittstelle; Tests nutzen die In-Memory-Variante."""

    def save_knowledge(self, entry: KnowledgeEntry) -> KnowledgeEntry: ...

    def list_knowledge(self, *, project_id: str | None = None) -> list[KnowledgeEntry]: ...

    def save_decision(self, decision: DecisionRecord) -> DecisionRecord: ...

    def list_decisions(self, *, project_id: str | None = None) -> list[DecisionRecord]: ...


class InMemoryMemoryStore:
    """Einfacher, threadsicherer Speicher für Tests und den In-Memory-Betrieb."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._wissen: list[KnowledgeEntry] = []
        self._entscheidungen: list[DecisionRecord] = []

    def save_knowledge(self, entry: KnowledgeEntry) -> KnowledgeEntry:
        with self._lock:
            gespeichert = replace(entry, id=entry.id or f"mem-{len(self._wissen) + 1}")
            self._wissen.append(gespeichert)
            return gespeichert

    def list_knowledge(self, *, project_id: str | None = None) -> list[KnowledgeEntry]:
        with self._lock:
            if project_id is None:
                return list(self._wissen)
            return [eintrag for eintrag in self._wissen if eintrag.project_id == project_id]

    def save_decision(self, decision: DecisionRecord) -> DecisionRecord:
        with self._lock:
            gespeichert = replace(
                decision, id=decision.id or f"mem-d-{len(self._entscheidungen) + 1}"
            )
            self._entscheidungen.append(gespeichert)
            return gespeichert

    def list_decisions(self, *, project_id: str | None = None) -> list[DecisionRecord]:
        with self._lock:
            if project_id is None:
                return list(self._entscheidungen)
            return [
                eintrag
                for eintrag in self._entscheidungen
                if eintrag.project_id == project_id
            ]


class PostgresMemoryStore:
    """Speichert Wissen und Entscheidungen in PostgreSQL."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        import psycopg
        from psycopg.rows import dict_row

        return psycopg.connect(self._dsn, row_factory=dict_row)

    def save_knowledge(self, entry: KnowledgeEntry) -> KnowledgeEntry:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO knowledge (project_id, title, content, source, tags) "
                "VALUES (%s, %s, %s, %s, %s) "
                "RETURNING id::text AS id, created_at",
                (
                    entry.project_id,
                    entry.title,
                    entry.content,
                    entry.source or None,
                    list(entry.tags),
                ),
            )
            row = cur.fetchone()
        return replace(entry, id=row["id"], created_at=row["created_at"])

    def list_knowledge(self, *, project_id: str | None = None) -> list[KnowledgeEntry]:
        query = (
            "SELECT id::text AS id, project_id::text AS project_id, title, content, "
            "source, tags, created_at FROM knowledge"
        )
        parameter: tuple[object, ...] = ()
        if project_id is not None:
            query += " WHERE project_id = %s"
            parameter = (project_id,)
        query += " ORDER BY created_at"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, parameter)
            return [
                KnowledgeEntry(
                    id=row["id"],
                    title=row["title"],
                    content=row["content"],
                    area="",
                    source=row["source"] or "",
                    tags=tuple(row["tags"] or ()),
                    project_id=row["project_id"],
                    created_at=row["created_at"],
                )
                for row in cur.fetchall()
            ]

    def save_decision(self, decision: DecisionRecord) -> DecisionRecord:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "INSERT INTO decisions (project_id, task_id, title, rationale, decided_by) "
                "VALUES (%s, %s, %s, %s, %s) RETURNING id::text AS id, created_at",
                (
                    decision.project_id,
                    decision.task_id,
                    decision.title,
                    decision.rationale,
                    decision.decided_by,
                ),
            )
            row = cur.fetchone()
        return replace(decision, id=row["id"], created_at=row["created_at"])

    def list_decisions(self, *, project_id: str | None = None) -> list[DecisionRecord]:
        query = (
            "SELECT id::text AS id, project_id::text AS project_id, "
            "task_id::text AS task_id, title, rationale, decided_by, created_at "
            "FROM decisions"
        )
        parameter: tuple[object, ...] = ()
        if project_id is not None:
            query += " WHERE project_id = %s"
            parameter = (project_id,)
        query += " ORDER BY created_at"
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(query, parameter)
            return [
                DecisionRecord(
                    id=row["id"],
                    title=row["title"],
                    rationale=row["rationale"],
                    decided_by=row["decided_by"],
                    project_id=row["project_id"],
                    task_id=row["task_id"],
                    created_at=row["created_at"],
                )
                for row in cur.fetchall()
            ]
