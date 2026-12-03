"""Postgres-Speicher für Berechtigungsregeln (Etappe E4, T1).

Gleicher Vertrag wie ``InMemoryPermissionRepository``. Erwartet
``001_schema.sql`` (Tabelle ``permissions``).
"""

from __future__ import annotations

from datetime import datetime

import psycopg
from psycopg.rows import dict_row

from core.permission_repository import PermissionRule, _validate

_SPALTEN = """
    id::text AS id, agent_name, action_class, resource, allowed, created_at
"""


def _from_row(row: dict) -> PermissionRule:
    return PermissionRule(
        id=row["id"],
        agent_name=row["agent_name"],
        action_class=row["action_class"],
        resource=row["resource"],
        allowed=row["allowed"],
        created_at=row["created_at"],
    )


class PostgresPermissionRepository:
    """Speichert dynamische Berechtigungsregeln in PostgreSQL."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def close(self) -> None:
        return None

    def set_rule(self, rule: PermissionRule, *, now: datetime) -> PermissionRule:
        _validate(rule)  # gleiche Prüfung wie In-Memory (leere Felder, allowed muss bool sein)
        with self._connect() as conn:
            row = conn.execute(
                f"""
                INSERT INTO permissions (agent_name, action_class, resource, allowed, updated_at)
                VALUES (%s, %s, %s, %s, %s)
                ON CONFLICT (agent_name, action_class, resource)
                DO UPDATE SET allowed = EXCLUDED.allowed, updated_at = EXCLUDED.updated_at
                RETURNING {_SPALTEN}
                """,
                (
                    rule.agent_name,
                    rule.action_class,
                    rule.resource,
                    rule.allowed,
                    now,
                ),
            ).fetchone()
        if row is None:  # pragma: no cover - RETURNING liefert immer eine Zeile
            raise RuntimeError("Upsert lieferte keine Zeile")
        return _from_row(row)

    def get_rule(
        self, agent_name: str, action_class: str, resource: str
    ) -> PermissionRule | None:
        with self._connect() as conn:
            row = conn.execute(
                f"""
                SELECT {_SPALTEN} FROM permissions
                WHERE agent_name = %s AND action_class = %s AND resource = %s
                """,
                (agent_name, action_class, resource),
            ).fetchone()
        return _from_row(row) if row is not None else None

    def list_rules(self, agent_name: str | None = None) -> list[PermissionRule]:
        with self._connect() as conn:
            if agent_name is None:
                rows = conn.execute(
                    f"""
                    SELECT {_SPALTEN} FROM permissions
                    ORDER BY agent_name, action_class, resource
                    """
                ).fetchall()
            else:
                rows = conn.execute(
                    f"""
                    SELECT {_SPALTEN} FROM permissions
                    WHERE agent_name = %s
                    ORDER BY agent_name, action_class, resource
                    """,
                    (agent_name,),
                ).fetchall()
        return [_from_row(row) for row in rows]

    def delete_rule(self, agent_name: str, action_class: str, resource: str) -> bool:
        with self._connect() as conn:
            cursor = conn.execute(
                """
                DELETE FROM permissions
                WHERE agent_name = %s AND action_class = %s AND resource = %s
                """,
                (agent_name, action_class, resource),
            )
            geloescht = cursor.rowcount > 0
        return geloescht
