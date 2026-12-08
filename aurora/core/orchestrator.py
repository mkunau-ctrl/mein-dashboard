"""Deterministische Zerlegung von Aufträgen in Aufgaben (Etappe E6, T1).

Zerlegt wird nach Vorlagen im Code – ohne LLM und ohne Provider-/Modellnamen.
Jede Stufe wird eine Aufgabe mit eigenem Idempotency Key; dieselbe Zerlegung
zweimal aufgerufen liefert dieselben Aufgaben (keine Doppelausführung).

Abhängigkeiten werden vor dem Anlegen auf Zyklen und unbekannte Verweise
geprüft. ``dependency_report`` findet zusätzlich Aufgaben, die nie laufen
können, weil eine Abhängigkeit abgebrochen oder endgültig gescheitert ist.
"""

from __future__ import annotations

import hashlib
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType

from core.repository import Task, TaskRepository, utc_now
from core.states import TaskStatus, is_terminal
from core.task_manager import TaskManager


class UnknownTemplateError(KeyError):
    """Die Vorlage ist nicht registriert."""


class InvalidTemplateError(ValueError):
    """Die Vorlage verweist auf unbekannte Stufen oder ist uneindeutig."""


class TaskCycleError(ValueError):
    """Die Abhängigkeiten enthalten einen Zyklus."""

    def __init__(self, cycles: Iterable[tuple[str, ...]]) -> None:
        self.cycles = tuple(cycles)
        super().__init__(
            "Zyklische Abhängigkeiten: "
            + ", ".join(" -> ".join(kreis) for kreis in self.cycles)
        )


@dataclass(frozen=True, slots=True)
class TemplateStep:
    """Eine Stufe der Vorlage; ``input_template`` kennt ``{goal}``."""

    key: str
    title: str
    input_template: str
    success_criteria: str = ""
    priority: int = 0
    model_profile: str | None = None
    depends_on: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class TaskTemplate:
    """Benannte, deterministische Zerlegung."""

    name: str
    steps: tuple[TemplateStep, ...]


@dataclass(frozen=True, slots=True)
class DependencyReport:
    """Ergebnis der Abhängigkeitsprüfung."""

    cycles: tuple[tuple[str, ...], ...]
    deadlocked: tuple[str, ...]


DEFAULT_TEMPLATES: Mapping[str, TaskTemplate] = MappingProxyType(
    {
        "standard": TaskTemplate(
            name="standard",
            steps=(
                TemplateStep(
                    key="analyse",
                    title="Analyse",
                    input_template="Analysiere den Auftrag: {goal}",
                    success_criteria="Analyse ist nachvollziehbar",
                    priority=2,
                ),
                TemplateStep(
                    key="umsetzung",
                    title="Umsetzung",
                    input_template="Setze den Auftrag um: {goal}",
                    success_criteria="Ergebnis liegt vor",
                    priority=1,
                    depends_on=("analyse",),
                ),
                TemplateStep(
                    key="pruefung",
                    title="Prüfung",
                    input_template="Prüfe das Ergebnis zum Auftrag: {goal}",
                    success_criteria="Prüfung ist dokumentiert",
                    depends_on=("umsetzung",),
                ),
            ),
        ),
        "recherche": TaskTemplate(
            name="recherche",
            steps=(
                TemplateStep(
                    key="sammeln",
                    title="Sammeln",
                    input_template="Sammle Fakten und Quellen zu: {goal}",
                    success_criteria="Quellen sind belegt",
                    priority=1,
                ),
                TemplateStep(
                    key="zusammenfassen",
                    title="Zusammenfassen",
                    input_template="Fasse die Recherche zusammen: {goal}",
                    success_criteria="Zusammenfassung liegt vor",
                    depends_on=("sammeln",),
                ),
            ),
        ),
    }
)


def find_cycles(
    nodes: Iterable[str], edges: Mapping[str, Iterable[str]]
) -> list[tuple[str, ...]]:
    """Findet stark zusammenhängende Gruppen (Zyklen) im Abhängigkeitsgraph.

    Rückgabe ist sortiert und je Gruppe kanonisch: kleinster Knoten zuerst.
    """
    knoten = sorted(set(nodes) | {ziel for ziele in edges.values() for ziel in ziele})
    index: dict[str, int] = {}
    lowlink: dict[str, int] = {}
    stapel: list[str] = []
    auf_stapel: set[str] = set()
    zaehler = 0
    ergebnis: list[tuple[str, ...]] = []

    def besuche(knoten_id: str) -> None:
        nonlocal zaehler
        index[knoten_id] = zaehler
        lowlink[knoten_id] = zaehler
        zaehler += 1
        stapel.append(knoten_id)
        auf_stapel.add(knoten_id)
        for ziel in sorted(edges.get(knoten_id, ())):
            if ziel not in index:
                besuche(ziel)
                lowlink[knoten_id] = min(lowlink[knoten_id], lowlink[ziel])
            elif ziel in auf_stapel:
                lowlink[knoten_id] = min(lowlink[knoten_id], index[ziel])
        if lowlink[knoten_id] == index[knoten_id]:
            gruppe: list[str] = []
            while True:
                element = stapel.pop()
                auf_stapel.discard(element)
                gruppe.append(element)
                if element == knoten_id:
                    break
            selbstbezug = knoten_id in set(edges.get(knoten_id, ()))
            if len(gruppe) > 1 or selbstbezug:
                kleinster = min(gruppe)
                kreis = (kleinster, *sorted(set(gruppe) - {kleinster}))
                ergebnis.append(kreis)

    for knoten_id in knoten:
        if knoten_id not in index:
            besuche(knoten_id)
    ergebnis.sort()
    return ergebnis


def _plan_key(template: str, goal: str) -> str:
    digest = hashlib.sha256(f"{template}\n{goal}".encode()).hexdigest()
    return f"orch:{template}:{digest[:16]}"


class Orchestrator:
    """Zerlegt Aufträge nach Vorlagen und prüft Abhängigkeiten."""

    def __init__(
        self,
        repository: TaskRepository,
        task_manager: TaskManager,
        *,
        templates: Mapping[str, TaskTemplate] | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._repo = repository
        self._tasks = task_manager
        self._templates = (
            dict(templates) if templates is not None else dict(DEFAULT_TEMPLATES)
        )
        self._clock = clock

    # -- Zerlegung -----------------------------------------------------
    def decompose(
        self,
        goal: str,
        *,
        template: str = "standard",
        creator: str = "orchestrator",
        project_id: str | None = None,
        priority: int = 0,
        idempotency_base: str | None = None,
    ) -> list[Task]:
        """Legt die Stufen der Vorlage als abhängige Aufgaben an."""
        ziel = goal.strip()
        if not ziel:
            raise ValueError("Ziel darf nicht leer sein")
        vorlage = self._templates.get(template)
        if vorlage is None:
            raise UnknownTemplateError(f"Unbekannte Vorlage: {template!r}")
        self._validate(vorlage)
        basis = idempotency_base or _plan_key(vorlage.name, ziel)

        erstellt: dict[str, Task] = {}
        for step in self._topo_order(vorlage):
            erstellt[step.key] = self._tasks.create_task(
                creator=creator,
                input_text=_render(step.input_template, ziel),
                success_criteria=_render(step.success_criteria, ziel),
                priority=priority + step.priority,
                project_id=project_id,
                model_profile=step.model_profile,
                idempotency_key=f"{basis}:{step.key}",
                actor=creator,
            )
            for abhaengig in step.depends_on:
                self._repo.add_dependency(
                    erstellt[step.key].id, erstellt[abhaengig].id
                )
        return [erstellt[step.key] for step in vorlage.steps]

    # -- Prüfung -------------------------------------------------------
    def _validate(self, vorlage: TaskTemplate) -> None:
        schluessel = [step.key for step in vorlage.steps]
        if len(set(schluessel)) != len(schluessel):
            raise InvalidTemplateError(f"Vorlage {vorlage.name!r} hat doppelte Stufen")
        bekannt = set(schluessel)
        kanten: dict[str, set[str]] = {}
        for step in vorlage.steps:
            for abhaengig in step.depends_on:
                if abhaengig not in bekannt:
                    raise InvalidTemplateError(
                        f"Stufe {step.key!r} verweist auf unbekannte Stufe {abhaengig!r}"
                    )
                if abhaengig == step.key:
                    raise InvalidTemplateError(
                        f"Stufe {step.key!r} darf nicht von sich selbst abhängen"
                    )
            kanten[step.key] = set(step.depends_on)
        zyklen = find_cycles(schluessel, kanten)
        if zyklen:
            raise TaskCycleError(zyklen)

    @staticmethod
    def _topo_order(vorlage: TaskTemplate) -> list[TemplateStep]:
        """Stufen so sortiert, dass Abhängigkeiten zuerst entstehen."""
        sortiert: list[TemplateStep] = []
        offen = list(vorlage.steps)
        while offen:
            erledigt = {step.key for step in sortiert}
            for step in offen:
                if all(abhaengig in erledigt for abhaengig in step.depends_on):
                    sortiert.append(step)
                    offen.remove(step)
                    break
            else:  # pragma: no cover – _validate hat Zyklen bereits ausgeschlossen
                raise TaskCycleError([tuple(step.key for step in offen)])
        return sortiert

    def dependency_report(self) -> DependencyReport:
        """Prüft alle vorhandenen Aufgaben auf Zyklen und unlösbare Blockaden."""
        tasks = {task.id: task for task in self._repo.list_tasks()}
        abhaengigkeiten = {
            task_id: self._repo.list_dependencies(task_id) for task_id in tasks
        }
        offen = {
            task_id for task_id, task in tasks.items() if not is_terminal(task.status)
        }
        kanten = {
            task_id: [
                dep for dep in abhaengigkeiten[task_id] if dep in offen
            ]
            for task_id in offen
        }
        zyklen = tuple(find_cycles(offen, kanten))

        blockiert: set[str] = set()
        geaendert = True
        while geaendert:
            geaendert = False
            for task_id in offen - blockiert:
                for dep in abhaengigkeiten[task_id]:
                    dep_task = tasks.get(dep)
                    unloesbar = (
                        dep_task is None
                        or dep_task.status in (TaskStatus.FAILED, TaskStatus.CANCELLED)
                        or dep in blockiert
                    )
                    if unloesbar:
                        blockiert.add(task_id)
                        geaendert = True
                        break

        return DependencyReport(cycles=zyklen, deadlocked=tuple(sorted(blockiert)))


def _render(text: str, ziel: str) -> str:
    return text.replace("{goal}", ziel)
