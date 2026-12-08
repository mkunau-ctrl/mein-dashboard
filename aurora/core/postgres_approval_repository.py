"""Postgres-Speicher für Freigaben (Etappe E4, T2).

Gleicher Vertrag wie ``InMemoryApprovalRepository``. Erwartet
``001_schema.sql`` (Tabelle ``approvals``).
"""

from __future__ import annotations

import psycopg
from psycopg import errors
from psycopg.rows import dict_row

from core.approvals import Approval, ApprovalStatus

_SPALTEN = """
    id::text AS id, requested_by, action_class, status, task_id::text AS task_id,
    decided_by, decision_reason, expires_at, decided_at, created_at
"""


def _from_row(row: dict) -> Approval:
    return Approval(
        id=row["id"],
        requested_by=row["requested_by"],
        action_class=row["action_class"],
        status=ApprovalStatus(row["status"]),
        task_id=row["task_id"],
        decided_by=row["decided_by"],
        decision_reason=row["decision_reason"],
        expires_at=row["expires_at"],
        decided_at=row["decided_at"],
        created_at=row["created_at"],
    )


class PostgresApprovalRepository:
    """Speichert Freigaben in PostgreSQL."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def close(self) -> None:
        return None

    def add(self, approval: Approval) -> Approval:
        try:
            with self._connect() as conn:
                row = conn.execute(
                    f"""
                    INSERT INTO approvals (
                        id, task_id, requested_by, action_class, status, decided_by,
                        decision_reason, expires_at, decided_at, created_at, updated_at
                    )
                    VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
                    RETURNING {_SPALTEN}
                    """,
                    (
                        approval.id,
                        approval.task_id,
                        approval.requested_by,
                        approval.action_class,
                        approval.status.value,
                        approval.decided_by,
                        approval.decision_reason,
                        approval.expires_at,
                        approval.decided_at,
                        approval.created_at,
                        approval.created_at,
                    ),
                ).fetchone()
        except errors.UniqueViolation as fehler:
            raise ValueError(f"Freigabe existiert bereits: {approval.id}") from fehler
        if row is None:  # pragma: no cover - RETURNING liefert immer eine Zeile
            raise RuntimeError("Anlegen lieferte keine Zeile")
        return _from_row(row)

    def get(self, approval_id: str) -> Approval | None:
        with self._connect() as conn:
            row = conn.execute(
                f"SELECT {_SPALTEN} FROM approvals WHERE id = %s",
                (approval_id,),
            ).fetchone()
        return _from_row(row) if row is not None else None

    def update(self, approval: Approval) -> Approval:
        with self._connect() as conn:
            row = conn.execute(
                f"""
                UPDATE approvals
                SET status = %s, decided_by = %s, decision_reason = %s,
                    expires_at = %s, decided_at = %s, updated_at = now()
                WHERE id = %s
                RETURNING {_SPALTEN}
                """,
                (
                    approval.status.value,
                    approval.decided_by,
                    approval.decision_reason,
                    approval.expires_at,
                    approval.decided_at,
                    approval.id,
                ),
            ).fetchone()
        if row is None:
            raise KeyError(f"Unbekannte Freigabe: {approval.id}")
        return _from_row(row)

    def list_approvals(
        self,
        *,
        status: ApprovalStatus | None = None,
        task_id: str | None = None,
    ) -> list[Approval]:
        bedingungen: list[str] = []
        werte: list[object] = []
        if status is not None:
            bedingungen.append("status = %s")
            werte.append(status.value)
        if task_id is not None:
            bedingungen.append("task_id = %s")
            werte.append(task_id)
        where = f"WHERE {' AND '.join(bedingungen)}" if bedingungen else ""
        with self._connect() as conn:
            rows = conn.execute(
                f"""
                SELECT {_SPALTEN} FROM approvals
                {where}
                ORDER BY created_at, id
                """,
                werte,
            ).fetchall()
        return [_from_row(row) for row in rows]
