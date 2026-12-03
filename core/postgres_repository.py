"""Postgres-Implementierung des Aufgaben-Repositories (Etappe E2, T4).

Gleiche Schnittstelle wie ``InMemoryTaskRepository``. ``claim_next`` nutzt
``SELECT … FOR UPDATE SKIP LOCKED``, damit mehrere Worker exklusiv
reservieren können; Aufgabe und Ereignis werden in einer Transaktion
geschrieben.

Die Klasse erwartet das Schema aus ``001_schema.sql``. Pro Operation wird
eine kurze Verbindung geöffnet (kein Pooling; das genügt für Etappe E2).
"""

from __future__ import annotations

from decimal import Decimal

import psycopg
from psycopg.rows import dict_row

from core.repository import Task, TaskEvent
from core.states import TaskStatus, require_transition

_TASK_SPALTEN = """
    id, project_id, creator, assignee, parent_id, priority, status, input_text,
    success_criteria, model_profile, task_class, retry_count, max_retries,
    cost_eur, budget_reference, approval_status, result_ref, idempotency_key,
    created_at, updated_at
"""

_EREIGNIS_SPALTEN = """
    id, task_id, event_type, from_status, to_status, actor, detail, created_at
"""

_INSERT_TASK = f"""
    INSERT INTO tasks ({_TASK_SPALTEN})
    VALUES (
        %(id)s::uuid, %(project_id)s::uuid, %(creator)s, %(assignee)s,
        %(parent_id)s::uuid, %(priority)s, %(status)s, %(input_text)s,
        %(success_criteria)s,
        %(model_profile)s, %(task_class)s, %(retry_count)s, %(max_retries)s,
        %(cost_eur)s, %(budget_reference)s, %(approval_status)s, %(result_ref)s,
        %(idempotency_key)s, %(created_at)s, %(updated_at)s
    )
    ON CONFLICT (idempotency_key) DO NOTHING
    RETURNING {_TASK_SPALTEN}
"""

_UPDATE_TASK = f"""
    UPDATE tasks SET
        project_id = %(project_id)s::uuid,
        creator = %(creator)s,
        assignee = %(assignee)s,
        parent_id = %(parent_id)s::uuid,
        priority = %(priority)s,
        status = %(status)s,
        input_text = %(input_text)s,
        success_criteria = %(success_criteria)s,
        model_profile = %(model_profile)s,
        task_class = %(task_class)s,
        retry_count = %(retry_count)s,
        max_retries = %(max_retries)s,
        cost_eur = %(cost_eur)s,
        budget_reference = %(budget_reference)s,
        approval_status = %(approval_status)s,
        result_ref = %(result_ref)s,
        idempotency_key = %(idempotency_key)s,
        updated_at = %(updated_at)s
    WHERE id = %(id)s::uuid
    RETURNING {_TASK_SPALTEN}
"""

_NAECHSTE_AUFGABE = """
    SELECT * FROM tasks t
    WHERE t.status IN ('QUEUED', 'RETRY_PENDING')
      AND NOT EXISTS (
          SELECT 1
          FROM task_dependencies d
          JOIN tasks abhaengig ON abhaengig.id = d.depends_on_task_id
          WHERE d.task_id = t.id
            AND abhaengig.status <> 'COMPLETED'
      )
    ORDER BY t.priority DESC, t.created_at ASC
    FOR UPDATE SKIP LOCKED
    LIMIT 1
"""


def _task_from_row(row: dict) -> Task:
    return Task(
        id=str(row["id"]),
        creator=row["creator"],
        input_text=row["input_text"],
        success_criteria=row["success_criteria"],
        project_id=str(row["project_id"]) if row["project_id"] else None,
        assignee=row["assignee"],
        parent_id=str(row["parent_id"]) if row["parent_id"] else None,
        priority=row["priority"],
        status=TaskStatus(row["status"]),
        model_profile=row["model_profile"],
        task_class=row["task_class"],
        retry_count=row["retry_count"],
        max_retries=row["max_retries"],
        cost_eur=float(row["cost_eur"]),
        budget_reference=row["budget_reference"],
        approval_status=row["approval_status"],
        result_ref=row["result_ref"],
        idempotency_key=row["idempotency_key"],
        created_at=row["created_at"],
        updated_at=row["updated_at"],
    )


def _event_from_row(row: dict) -> TaskEvent:
    return TaskEvent(
        id=row["id"],
        task_id=str(row["task_id"]),
        event_type=row["event_type"],
        from_status=row["from_status"],
        to_status=row["to_status"],
        actor=row["actor"],
        detail=row["detail"],
        created_at=row["created_at"],
    )


def _task_werte(task: Task) -> dict[str, object]:
    return {
        "id": task.id,
        "project_id": task.project_id,
        "creator": task.creator,
        "assignee": task.assignee,
        "parent_id": task.parent_id,
        "priority": task.priority,
        "status": task.status.value,
        "input_text": task.input_text,
        "success_criteria": task.success_criteria,
        "model_profile": task.model_profile,
        "task_class": task.task_class,
        "retry_count": task.retry_count,
        "max_retries": task.max_retries,
        "cost_eur": Decimal(str(task.cost_eur)),
        "budget_reference": task.budget_reference,
        "approval_status": task.approval_status,
        "result_ref": task.result_ref,
        "idempotency_key": task.idempotency_key,
        "created_at": task.created_at,
        "updated_at": task.updated_at,
    }


class PostgresTaskRepository:
    """Speichert Aufgaben in PostgreSQL (Tabelle ``tasks``)."""

    def __init__(self, dsn: str) -> None:
        self._dsn = dsn

    def _connect(self):
        return psycopg.connect(self._dsn, row_factory=dict_row)

    def close(self) -> None:
        """Kein Verbindungspool, daher nichts zu schließen (Symmetrie zur Fixture)."""
        return None

    # -- Aufgaben ------------------------------------------------------
    def add_task(self, task: Task, event: TaskEvent | None = None) -> Task:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(_INSERT_TASK, _task_werte(task))
            row = cur.fetchone()
            eingefuegt = row is not None
            if not eingefuegt:
                if task.idempotency_key is None:
                    raise RuntimeError(f"Aufgabe {task.id} konnte nicht angelegt werden")
                cur.execute(
                    f"SELECT {_TASK_SPALTEN} FROM tasks WHERE idempotency_key = %s",
                    (task.idempotency_key,),
                )
                row = cur.fetchone()
            if row is None:  # pragma: no cover – nur bei inkonsistenter DB möglich
                raise RuntimeError("Idempotency Key ohne passende Aufgabe")
            if event is not None and eingefuegt:
                self._insert_event(cur, event)
            return _task_from_row(row)

    def get_task(self, task_id: str) -> Task | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(f"SELECT {_TASK_SPALTEN} FROM tasks WHERE id = %s::uuid", (task_id,))
            row = cur.fetchone()
            return _task_from_row(row) if row else None

    def find_by_idempotency_key(self, key: str) -> Task | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT {_TASK_SPALTEN} FROM tasks WHERE idempotency_key = %s", (key,)
            )
            row = cur.fetchone()
            return _task_from_row(row) if row else None

    def list_tasks(self, status: TaskStatus | str | None = None) -> list[Task]:
        with self._connect() as conn, conn.cursor() as cur:
            if status is None:
                cur.execute(f"SELECT {_TASK_SPALTEN} FROM tasks ORDER BY created_at, id")
            else:
                cur.execute(
                    f"SELECT {_TASK_SPALTEN} FROM tasks WHERE status = %s "
                    "ORDER BY created_at, id",
                    (TaskStatus(status).value,),
                )
            return [_task_from_row(row) for row in cur.fetchall()]

    def update_task(self, task: Task, event: TaskEvent | None = None) -> Task:
        if event is not None and event.from_status and event.to_status:
            require_transition(event.from_status, event.to_status)
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM tasks WHERE id = %s::uuid FOR UPDATE", (task.id,)
            )
            if cur.fetchone() is None:
                raise KeyError(f"Unbekannte Aufgabe: {task.id}")
            cur.execute(_UPDATE_TASK, _task_werte(task))
            row = cur.fetchone()
            if row is None:  # pragma: no cover
                raise KeyError(f"Unbekannte Aufgabe: {task.id}")
            if event is not None:
                self._insert_event(cur, event)
            return _task_from_row(row)

    # -- Abhängigkeiten ------------------------------------------------
    def add_dependency(self, task_id: str, depends_on_task_id: str) -> None:
        if task_id == depends_on_task_id:
            raise ValueError("Eine Aufgabe darf nicht von sich selbst abhängen")
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT count(*) AS anzahl FROM tasks WHERE id IN (%s::uuid, %s::uuid)",
                (task_id, depends_on_task_id),
            )
            if cur.fetchone()["anzahl"] != 2:
                raise KeyError("Beide Aufgaben müssen existieren")
            cur.execute(
                "INSERT INTO task_dependencies (task_id, depends_on_task_id) "
                "VALUES (%s::uuid, %s::uuid) ON CONFLICT DO NOTHING",
                (task_id, depends_on_task_id),
            )

    def list_dependencies(self, task_id: str) -> list[str]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT depends_on_task_id::text AS dep FROM task_dependencies "
                "WHERE task_id = %s::uuid ORDER BY depends_on_task_id",
                (task_id,),
            )
            return [row["dep"] for row in cur.fetchall()]

    # -- Ereignisse ----------------------------------------------------
    def add_event(self, event: TaskEvent) -> TaskEvent:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                "SELECT 1 FROM tasks WHERE id = %s::uuid", (event.task_id,)
            )
            if cur.fetchone() is None:
                raise KeyError(f"Unbekannte Aufgabe: {event.task_id}")
            return self._insert_event(cur, event)

    def list_events(self, task_id: str) -> list[TaskEvent]:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(
                f"SELECT {_EREIGNIS_SPALTEN} FROM task_events "
                "WHERE task_id = %s::uuid ORDER BY id",
                (task_id,),
            )
            return [_event_from_row(row) for row in cur.fetchall()]

    def _insert_event(self, cur, event: TaskEvent) -> TaskEvent:
        cur.execute(
            """
            INSERT INTO task_events
                (task_id, event_type, from_status, to_status, actor, detail, created_at)
            VALUES (%s::uuid, %s, %s, %s, %s, %s, %s)
            RETURNING id
            """,
            (
                event.task_id,
                event.event_type,
                event.from_status,
                event.to_status,
                event.actor,
                event.detail,
                event.created_at,
            ),
        )
        neue_id = cur.fetchone()["id"]
        return TaskEvent(
            id=neue_id,
            task_id=event.task_id,
            event_type=event.event_type,
            from_status=event.from_status,
            to_status=event.to_status,
            actor=event.actor,
            detail=event.detail,
            created_at=event.created_at,
        )

    # -- Reservierung --------------------------------------------------
    def claim_next(self, agent: str, now) -> Task | None:
        with self._connect() as conn, conn.cursor() as cur:
            cur.execute(_NAECHSTE_AUFGABE)
            row = cur.fetchone()
            if row is None:
                return None
            alt = TaskStatus(row["status"])
            cur.execute(
                f"""
                UPDATE tasks SET status = 'ASSIGNED',
                    assignee = COALESCE(assignee, %s), updated_at = %s
                WHERE id = %s
                RETURNING {_TASK_SPALTEN}
                """,
                (agent, now, row["id"]),
            )
            neu = cur.fetchone()
            if neu is None:  # pragma: no cover
                return None
            self._insert_event(
                cur,
                TaskEvent(
                    task_id=str(row["id"]),
                    event_type="status_change",
                    from_status=alt.value,
                    to_status=TaskStatus.ASSIGNED.value,
                    actor=agent,
                    detail="claimed",
                    created_at=now,
                ),
            )
            return _task_from_row(neu)
