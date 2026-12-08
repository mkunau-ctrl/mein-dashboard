"""Developer-Agent: Workspace, eigener Branch, Tests in der Sandbox (E15, T4).

Der Agent schreibt nur in einem freigegebenen Projekt-Workspace, committet
dort auf einem eigenen Branch und führt Befehle **ausschließlich** über den
Sandbox-Client aus. Fremden Code führt der Worker nie selbst aus.

Scheitert das Parsen oder eine Regel, ist das ein klarer Fehler – es gibt
keinen Teilerfolg. Die Testausgabe ist nicht vertrauenswürdig und wird nur
gehüllt weitergegeben.
"""

from __future__ import annotations

import os
from collections.abc import Mapping, Sequence
from dataclasses import replace
from pathlib import Path
from typing import Any

from agents.base import AgentResult, AgentRuleViolation, BaseAgent
from agents.developer.auftrag import (
    DeveloperAntwortFehler,
    parse_developer_auftrag,
    projekt_aus_text,
)
from agents.developer.tools import branch_for_task, require_branch
from core.permission_manager import ActionClass
from core.repository import Task
from core.sandbox_client import (
    SandboxClient,
    SandboxCommandRejected,
    SandboxResultRejected,
    SandboxUnavailable,
)
from core.untrusted import wrap_untrusted
from core.workspace import (
    WorkspaceError,
    git_committen,
    projekt_verzeichnis,
    schreibe_dateien,
    workspace_wurzel,
)
from sandbox.runner import DEFAULT_JOBS, JOBS_ENV


class SandboxNichtEingerichtet(AgentRuleViolation):
    """Ohne Sandbox-Einrichtung startet der Developer nicht."""


class DeveloperAgent(BaseAgent):
    """Schreibt im Workspace, committet auf eigenem Branch, testet in der Sandbox."""

    def __init__(
        self,
        *,
        workspace_root: str | Path | None = None,
        sandbox: SandboxClient | None = None,
        **kwargs: Any,
    ) -> None:
        super().__init__(**kwargs)
        self._workspace_root = (
            Path(workspace_root) if workspace_root is not None else None
        )
        self._sandbox = sandbox

    def branch_for(self, task: Task) -> str:
        """Branch aus ``branch: …`` oder einen sicheren Aufgabenbranch."""
        return branch_for_task(task.id, task.project_id, task.input_text)

    def _hole_sandbox(self) -> SandboxClient:
        if self._sandbox is None:
            jobs = Path(os.environ.get(JOBS_ENV, DEFAULT_JOBS))
            if not jobs.is_dir():
                raise SandboxNichtEingerichtet(
                    f"Sandbox-Einrichtung fehlt: {jobs}"
                )
            self._sandbox = SandboxClient.aus_umgebung()
        return self._sandbox

    def _pruefe_aufgabe(self, task: Task) -> None:
        # Ungültige oder geschützte Branches verhindern den Lauf vollständig.
        self.branch_for(task)
        self._hole_sandbox()

    def _zusatz_nachrichten(self, task: Task) -> Sequence[Mapping[str, str]]:
        return ({"role": "user", "content": f"Arbeitsbranch: {self.branch_for(task)}"},)

    def _ergebnis_anreichern(self, ergebnis: AgentResult, task: Task) -> AgentResult:
        if not ergebnis.success:
            return ergebnis
        return replace(
            ergebnis,
            data={**ergebnis.data, "branch": self.branch_for(task)},
        )

    def _sandbox_gesperrt(self, task: Task, grund: str) -> AgentResult:
        ergebnis = AgentResult(
            success=False,
            summary="SANDBOX_UNAVAILABLE",
            error=f"SANDBOX_UNAVAILABLE: {grund}",
            blocked=True,
            data={"klasse": self._config.routen_name},
        )
        self._melde(task, ergebnis)
        self._audit_eintrag(task, ergebnis)
        return ergebnis

    def execute(self, task: Task) -> AgentResult:
        """Modellaufruf, dann Dateien, Git und Sandbox – alles oder nichts."""
        # Regelverstöße (Branch) zuerst, wie in der Basisklasse.
        try:
            self.branch_for(task)
        except AgentRuleViolation as fehler:
            return self._fehler(task, fehler)
        # Kein bezahlter Aufruf, wenn die Sandbox nicht läuft (Echtlauf: 3 vergebliche Aufrufe).
        try:
            if not self._hole_sandbox().laeuft():
                return self._sandbox_gesperrt(task, "kein Lebenszeichen des Runners")
        except SandboxNichtEingerichtet as fehler:
            return self._sandbox_gesperrt(task, str(fehler))
        ergebnis = super().execute(task)
        if not ergebnis.success:
            return ergebnis

        try:
            auftrag = parse_developer_auftrag(ergebnis.summary)
            erwartet = projekt_aus_text(task.input_text)
            if erwartet is not None and erwartet != auftrag.projekt:
                raise DeveloperAntwortFehler(
                    f"Projekt im Auftrag ({erwartet!r}) passt nicht zur Antwort "
                    f"({auftrag.projekt!r})"
                )
            wurzel = (
                self._workspace_root
                if self._workspace_root is not None
                else workspace_wurzel()
            )
            workspace = projekt_verzeichnis(wurzel, auftrag.projekt)
            geschrieben = schreibe_dateien(workspace, auftrag.dateien)
            branch = self.branch_for(task)
            pfade = [ziel.relative_to(workspace).as_posix() for ziel in geschrieben]
            commit = (
                git_committen(
                    workspace, pfade, branch=branch, task_id=task.id
                )
                if pfade
                else None
            )
            sandbox = self._hole_sandbox()
            laeufe = [
                (befehl, sandbox.run(auftrag.projekt, list(befehl)))
                for befehl in auftrag.befehle
            ]
        except SandboxUnavailable as fehler:
            # Modellkosten sind angefallen, ein Retry würde sie nur verdoppeln.
            return self._sandbox_gesperrt(task, type(fehler).__name__)
        except (
            AgentRuleViolation,
            WorkspaceError,
            SandboxCommandRejected,
            SandboxResultRejected,
            OSError,
        ) as fehler:
            return self._fehler(task, fehler)

        befehle = [
            {
                "befehl": list(befehl),
                "returncode": lauf.returncode,
                "timed_out": lauf.timed_out,
                "dauer_s": lauf.dauer_s,
                "stdout": lauf.stdout,
                "stderr": lauf.stderr,
            }
            for befehl, lauf in laeufe
        ]
        zeilen = [
            f"Projekt: {auftrag.projekt}",
            f"Branch: {branch}",
            f"Dateien: {len(pfade)} ({', '.join(pfade) or '-'})",
            f"Commit: {commit or '-'}",
        ]
        for eintrag in befehle:
            zeilen.append(
                f"Befehl {' '.join(eintrag['befehl'])}: rc={eintrag['returncode']} "
                f"dauer={eintrag['dauer_s']}s timeout={eintrag['timed_out']}"
            )
        if laeufe:
            letzter = laeufe[-1][1]
            ausgabe = (letzter.stdout + letzter.stderr).strip() or "(keine Ausgabe)"
            zeilen.append(
                wrap_untrusted(ausgabe, quelle=f"sandbox:{auftrag.projekt}")
            )

        final = replace(
            ergebnis,
            summary="\n".join(zeilen),
            data={
                **ergebnis.data,
                "projekt": auftrag.projekt,
                "branch": branch,
                "dateien": pfade,
                "commit": commit,
                "befehle": befehle,
            },
            untrusted=bool(laeufe),
        )
        self._melde(task, final)
        self._audit_eintrag(task, final)
        return final

    # -- Kompatible Einzeloperationen aus E7 ---------------------------
    def write_workspace_file(
        self,
        path: str,
        content: str,
        *,
        branch: str,
        tool: str = "write_file",
    ) -> Path:
        """Schreibt eine Datei nur nach Prüfung durch den Core.

        ``branch`` ist Pflicht; ``main``/``master``/``prototyp`` werden
        abgelehnt. Ein Pfad außerhalb der freigegebenen Wurzeln löst
        ``PathNotAllowed`` aus.
        """
        require_branch(branch)
        ziel = self.check_action(
            ActionClass.WRITE_WORKSPACE, resource=path, tool=tool
        )
        if ziel is None:
            raise AgentRuleViolation("Schreiben lieferte keinen geprüften Pfad")
        ziel.parent.mkdir(parents=True, exist_ok=True)
        ziel.write_text(content, encoding="utf-8")
        return ziel

    def write_for_task(self, task: Task, path: str, content: str) -> Path:
        """Schreibt im Kontext einer Aufgabe auf deren Branch."""
        return self.write_workspace_file(path, content, branch=self.branch_for(task))
