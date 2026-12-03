"""Postgres-Speicher für Audit-Ereignisse (Etappe E4, T3).

Gleicher Vertrag wie ``InMemoryAuditStore``: nur anhängen und lesen.
Migration ``003_audit_unveraenderlich.sql`` verbietet UPDATE und DELETE
zusätzlich per Trigger. Erwartet ``001_schema.sql``.
"""

from __future__ import annotations

import psycopg
from psycopg.rows import dict_row
from psycopg.types.json import Jsonb

from core.audit import AuditEvent

_SPALTEN = "id, actor, action, target, result, detail, created_at"


def _from_row(row: dict) -> AuditEvent:
    return AuditEvent(
        id=row["id"],
        actor=row["actor"],
        action=row["action"],
        target=row["target"],
        result=row["result"],
        detail=row["detail"],
        created_at=row["created_at"],
    )


class PostgresAuditRepository:
    """Hängt Audit-Ereignisse in PostgreSQL an."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def close(self) -> None:
        return None

    def append(self, event: AuditEvent) -> AuditEvent:
        if not event.actor or not event.action:
            raise ValueError("actor und action dürfen nicht leer sein")
        detail = Jsonb(event.detail) if event.detail is not None else None
        with self._connect() as conn:
            row = conn.execute(
                f"""
                INSERT INTO audit_logs (actor, action, target, result, detail, created_at)
                VALUES (%s, %s, %s, %s, %s, %s)
                RETURNING {_SPALTEN}
                """,
                (event.actor, event.action, event.target, event.result, detail, event.created_at),
            ).fetchone()
        if row is None:  # pragma: no cover - RETURNING liefert immer eine Zeile
            raise RuntimeError("Anhängen lieferte keine Zeile")
        return _from_row(row)

    def list_events(self, *, limit: int = 100, actor: str | None = None) -> list[AuditEvent]:
        if limit <= 0:
            raise ValueError("limit muss positiv sein")
        where = "WHERE actor = %s" if actor is not None else ""
        werte: list[object] = [actor] if actor is not None else []
        werte.append(limit)
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT {_SPALTEN} FROM audit_logs
                {where}
                ORDER BY created_at DESC, id DESC
                LIMIT %s
                """,
                werte,
            ).fetchall()
        return [_from_row(row) for row in rows]
