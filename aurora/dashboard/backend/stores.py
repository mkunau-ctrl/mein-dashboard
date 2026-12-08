"""Lese-Speicher für die API (Etappe E9, T1).

Für Projekte, Wissen, Agenten, Logs und Systemzustand gibt es im Core noch
keine Speicher. Hier stehen schlanke, nur lesende Ports mit je einer
In-Memory-Variante (Tests) und einer Postgres-Variante (Betrieb). Die API
bekommt sie injiziert; Tests brauchen weder Datenbank noch Netz.
"""

from __future__ import annotations

import logging
import threading
from collections import deque
from dataclasses import dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import yaml
from psycopg.rows import dict_row

from core.logging import redact

_log = logging.getLogger(__name__)


# -- Projekte ---------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class Project:
    id: str
    name: str
    path: str | None = None
    status: str = "active"
    description: str | None = None
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@runtime_checkable
class ProjectRepository(Protocol):
    def list_projects(self) -> list[Project]: ...


class InMemoryProjectRepository:
    def __init__(self, projekte: list[Project] | None = None) -> None:
        self._projekte = list(projekte or [])
        self._lock = threading.RLock()

    def list_projects(self) -> list[Project]:
        with self._lock:
            return sorted(self._projekte, key=lambda projekt: projekt.name)


class PostgresProjectRepository:
    """Nur lesender Zugriff auf ``projects``."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        import psycopg

        return psycopg.connect(self._dsn, row_factory=dict_row)

    def list_projects(self) -> list[Project]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id::text AS id, name, path, status, description, created_at "
                "FROM projects ORDER BY name"
            )
            return [
                Project(
                    id=row["id"],
                    name=row["name"],
                    path=row["path"],
                    status=row["status"],
                    description=row["description"],
                    created_at=row["created_at"],
                )
                for row in cur.fetchall()
            ]

    def close(self) -> None:
        return None


# -- Wissen ----------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class KnowledgeEntry:
    id: str
    title: str
    content: str = ""
    source: str | None = None
    tags: list[str] = field(default_factory=list)
    created_at: datetime = field(default_factory=lambda: datetime.now(UTC))


@runtime_checkable
class KnowledgeRepository(Protocol):
    def list_entries(self, *, limit: int = 100) -> list[KnowledgeEntry]: ...


class InMemoryKnowledgeRepository:
    def __init__(self, eintraege: list[KnowledgeEntry] | None = None) -> None:
        self._eintraege = list(eintraege or [])
        self._lock = threading.RLock()

    def list_entries(self, *, limit: int = 100) -> list[KnowledgeEntry]:
        if limit <= 0:
            raise ValueError("limit muss positiv sein")
        with self._lock:
            sortiert = sorted(
                self._eintraege,
                key=lambda eintrag: (eintrag.created_at, eintrag.id),
                reverse=True,
            )
            return sortiert[:limit]


class PostgresKnowledgeRepository:
    """Nur lesender Zugriff auf ``knowledge``."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        import psycopg

        return psycopg.connect(self._dsn, row_factory=dict_row)

    def list_entries(self, *, limit: int = 100) -> list[KnowledgeEntry]:
        if limit <= 0:
            raise ValueError("limit muss positiv sein")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT id::text AS id, title, content, source, tags, created_at "
                "FROM knowledge ORDER BY created_at DESC, id DESC LIMIT %s",
                (limit,),
            )
            return [
                KnowledgeEntry(
                    id=row["id"],
                    title=row["title"],
                    content=row["content"],
                    source=row["source"],
                    tags=list(row["tags"] or []),
                    created_at=row["created_at"],
                )
                for row in cur.fetchall()
            ]

    def close(self) -> None:
        return None


# -- Agenten ---------------------------------------------------------------
@dataclass(frozen=True, slots=True)
class AgentInfo:
    name: str
    description: str = ""
    task_class: str = ""
    complex_task: bool = False
    limits: dict[str, Any] = field(default_factory=dict)
    status: str = "konfiguriert"


@runtime_checkable
class AgentRegistry(Protocol):
    def list_agents(self) -> list[AgentInfo]: ...


class InMemoryAgentRegistry:
    def __init__(self, agenten: list[AgentInfo] | None = None) -> None:
        self._agenten = sorted(agenten or [], key=lambda agent: agent.name)

    def list_agents(self) -> list[AgentInfo]:
        return list(self._agenten)


class ConfigAgentRegistry:
    """Liest nur die ungefährlichen Felder aus ``agents/*/config.yaml``.

    Prompts, Werkzeuge und Geheimnisse werden nicht ausgegeben.
    """

    def __init__(self, wurzel: str | Path = "agents") -> None:
        self._wurzel = Path(wurzel)

    def list_agents(self) -> list[AgentInfo]:
        if not self._wurzel.is_dir():
            return []
        agenten: list[AgentInfo] = []
        for pfad in sorted(self._wurzel.glob("*/config.yaml")):
            try:
                daten = yaml.safe_load(pfad.read_text(encoding="utf-8")) or {}
            except (OSError, yaml.YAMLError) as fehler:
                _log.warning("Agentenkonfiguration %s unlesbar: %s", pfad.name, type(fehler))
                continue
            if not isinstance(daten, dict):
                continue
            name = daten.get("agent") or pfad.parent.name
            limits = daten.get("limits")
            agenten.append(
                AgentInfo(
                    name=str(name),
                    description=str(daten.get("beschreibung") or ""),
                    task_class=str(daten.get("task_class") or ""),
                    complex_task=bool(daten.get("complex_task", False)),
                    limits=dict(limits) if isinstance(limits, dict) else {},
                )
            )
        return agenten


# -- Logs ------------------------------------------------------------------
@runtime_checkable
class LogReader(Protocol):
    def read(self, limit: int) -> list[str]: ...


class InMemoryLogReader:
    def __init__(self, zeilen: list[str] | None = None) -> None:
        self._zeilen = list(zeilen or [])

    def read(self, limit: int) -> list[str]:
        if limit <= 0:
            return []
        return [redact(zeile) for zeile in self._zeilen[-limit:]]


class FileLogReader:
    """Liest die letzten Zeilen einer Logdatei und redigiert jede Zeile."""

    def __init__(self, pfad: str | Path = "logs/aurora.log") -> None:
        self._pfad = Path(pfad)

    def read(self, limit: int) -> list[str]:
        if limit <= 0:
            return []
        if not self._pfad.is_file():
            return []
        zeilen: deque[str] = deque(maxlen=limit)
        try:
            with self._pfad.open("r", encoding="utf-8", errors="replace") as datei:
                for zeile in datei:
                    zeilen.append(redact(zeile.rstrip("\n")))
        except OSError as fehler:
            _log.warning("Logdatei nicht lesbar: %s", type(fehler).__name__)
            return []
        return list(zeilen)


# -- Systemzustand ---------------------------------------------------------
@runtime_checkable
class HealthProvider(Protocol):
    def snapshot(self) -> dict[str, str]: ...


class StaticHealthProvider:
    def __init__(self, komponenten: dict[str, str] | None = None) -> None:
        self._komponenten = dict(komponenten or {"api": "ok"})

    def snapshot(self) -> dict[str, str]:
        return dict(self._komponenten)

    @property
    def overall(self) -> str:
        werte = {str(wert).lower() for wert in self._komponenten.values()}
        return "ok" if werte <= {"ok", "bereit"} else "degraded"


class PostgresHealthProvider:
    """Prüft die Datenbankverbindung ohne Details nach außen zu geben."""

    def __init__(self, dsn: str, *, timeout_seconds: int = 2) -> None:
        self._dsn = dsn
        self._timeout = timeout_seconds

    def snapshot(self) -> dict[str, str]:
        import psycopg

        try:
            with psycopg.connect(self._dsn, connect_timeout=self._timeout) as conn:
                conn.execute("SELECT 1")
        except Exception:  # noqa: BLE001 – nur der Zustand, nie die Meldung
            return {"postgres": "fehler"}
        return {"postgres": "ok"}
