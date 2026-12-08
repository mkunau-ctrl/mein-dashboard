"""Plan-Prüfer: validiert einen LLM-Plan und legt Teilaufgaben an (E14, T1).

Der Orchestrator-Agent liefert einen Plan als Text. Dieses Modul parst ihn
tolerant gegenüber Textumrahmung, prüft den **Inhalt** aber streng und legt
daraus deterministisch die Teilaufgaben an. Kein Agent legt Aufgaben an –
nur dieser Prüfer, und nur aus einem validierten Plan.

Regeln (E14):
* höchstens ``AURORA_PLAN_MAX_STEPS`` (Standard 6) Schritte,
* nur die erlaubten Agenten; nie ``orchestrator``, ``ceo`` oder ``monitor``,
* eindeutige IDs, bekannte Abhängigkeiten, keine Zyklen,
* Auftragstext nicht leer und höchstens 8000 Zeichen,
* Gesamtschätzung höchstens ``AURORA_PLAN_MAX_COST_EUR`` (Standard 0.30),
* höchstens ``AURORA_MAX_OPEN_TASKS`` offene Aufgaben (sonst ``TASK_LIMIT``),
* idempotent über ``plan:<eltern-id>:<schritt-id>``,
* automatischer letzter Schritt ``zusammenfassung`` (Agent ``ceo``).
"""

from __future__ import annotations

import json
import math
import os
import re
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime
from types import MappingProxyType

from core.orchestrator import find_cycles
from core.repository import Task, TaskRepository, utc_now
from core.states import is_terminal
from core.task_manager import TaskManager

ERLAUBTE_AGENTEN = frozenset(
    {"research", "developer", "qa", "memory", "visual", "security"}
)
#: Diese Rollen dürfen nie im Plan stehen (keine Rekursion, kein Monitor).
VERBOTENE_AGENTEN = frozenset({"orchestrator", "ceo", "monitor"})
ZUSAMMENFASSUNG_ID = "zusammenfassung"
ZUSAMMENFASSUNG_AGENT = "ceo"
MAX_AUFTRAG_ZEICHEN = 8000

MAX_STEPS_ENV = "AURORA_PLAN_MAX_STEPS"
MAX_COST_ENV = "AURORA_PLAN_MAX_COST_EUR"
MAX_OPEN_TASKS_ENV = "AURORA_MAX_OPEN_TASKS"
DEFAULT_MAX_STEPS = 6
DEFAULT_MAX_COST_EUR = 0.30
DEFAULT_MAX_OPEN_TASKS = 30

_ZAUN = re.compile(r"```(?:json)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)


class PlanRejectedError(ValueError):
    """Der Plan erfüllt eine verbindliche Regel nicht.

    ``blocked`` ist nur beim globalen Aufgabenlimit gesetzt; dann wird die
    Elternaufgabe ``BLOCKED`` (Grund ``TASK_LIMIT``) statt ``FAILED``.
    """

    def __init__(self, grund: str, *, blocked: bool = False) -> None:
        super().__init__(grund)
        self.grund = grund
        self.blocked = blocked


@dataclass(frozen=True, slots=True)
class PlanStep:
    """Ein validierter Schritt aus dem Plan des Orchestrators."""

    id: str
    agent: str
    auftrag: str
    kriterium: str = ""
    abhaengig_von: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Expansion:
    """Ergebnis des Expandierens: angelegte Aufgaben je Schritt-ID."""

    parent_id: str
    tasks: Mapping[str, Task]
    summary_id: str = ZUSAMMENFASSUNG_ID

    @property
    def summary(self) -> Task:
        return self.tasks[self.summary_id]


# -- Umgebung --------------------------------------------------------------
def _umgebung(env: Mapping[str, str] | None) -> Mapping[str, str]:
    return env if env is not None else os.environ


def _ganzzahl(env: Mapping[str, str] | None, name: str, standard: int) -> int:
    roh = _umgebung(env).get(name)
    if roh is None or not str(roh).strip():
        return standard
    try:
        wert = int(str(roh).strip())
    except (TypeError, ValueError) as fehler:
        raise ValueError(f"{name} muss eine ganze Zahl sein") from fehler
    if wert < 1:
        raise ValueError(f"{name} muss mindestens 1 sein")
    return wert


def _geld(env: Mapping[str, str] | None, name: str, standard: float) -> float:
    roh = _umgebung(env).get(name)
    if roh is None or not str(roh).strip():
        return standard
    try:
        wert = float(str(roh).strip())
    except (TypeError, ValueError) as fehler:
        raise ValueError(f"{name} muss eine Zahl sein") from fehler
    if not math.isfinite(wert) or wert < 0:
        raise ValueError(f"{name} muss eine nichtnegative Zahl sein")
    return wert


def plan_max_steps(env: Mapping[str, str] | None = None) -> int:
    return _ganzzahl(env, MAX_STEPS_ENV, DEFAULT_MAX_STEPS)


def plan_max_cost_eur(env: Mapping[str, str] | None = None) -> float:
    return _geld(env, MAX_COST_ENV, DEFAULT_MAX_COST_EUR)


def max_open_tasks(env: Mapping[str, str] | None = None) -> int:
    return _ganzzahl(env, MAX_OPEN_TASKS_ENV, DEFAULT_MAX_OPEN_TASKS)


# -- Parsen ----------------------------------------------------------------
def _json_aus_text(text: str) -> object:
    """Findet das erste JSON-Objekt, auch hinter ```-Zäunen oder Fließtext."""
    rest = text.strip()
    zaun = _ZAUN.search(rest)
    if zaun is not None:
        rest = zaun.group(1).strip()
    try:
        return json.loads(rest)
    except (json.JSONDecodeError, TypeError):
        pass

    start = rest.find("{")
    ende = rest.rfind("}")
    if start < 0 or ende <= start:
        raise PlanRejectedError("Die Antwort enthält kein JSON-Objekt")
    try:
        return json.loads(rest[start : ende + 1])
    except json.JSONDecodeError as fehler:
        raise PlanRejectedError(
            f"Die Antwort enthält kein gültiges JSON ({fehler.msg})"
        ) from fehler


def _text(wert: object, feld: str) -> str:
    if not isinstance(wert, str) or not wert.strip():
        raise PlanRejectedError(f"{feld} muss ein nichtleerer Text sein")
    return wert.strip()


def _agent(wert: object) -> str:
    name = _text(wert, "agent").lower()
    if name.startswith("agent:"):
        name = name[len("agent:") :].strip()
    if not name:
        raise PlanRejectedError("agent muss ein nichtleerer Text sein")
    if name in VERBOTENE_AGENTEN or name not in ERLAUBTE_AGENTEN:
        raise PlanRejectedError(f"Agent {name!r} ist im Plan nicht erlaubt")
    return name


def _abhaengigkeiten(wert: object) -> tuple[str, ...]:
    if wert is None:
        return ()
    if not isinstance(wert, list):
        raise PlanRejectedError("abhaengig_von muss eine Liste sein")
    ziele: list[str] = []
    for eintrag in wert:
        ziel = _text(eintrag, "abhaengig_von")
        if ziel not in ziele:
            ziele.append(ziel)
    return tuple(ziele)


def parse_plan(
    text: str, *, max_steps: int = DEFAULT_MAX_STEPS
) -> list[PlanStep]:
    """Parst einen Plan; tolerant gegen Rahmen, streng gegen Inhalt."""
    if not isinstance(text, str):
        raise TypeError("text muss ein str sein")
    daten = _json_aus_text(text)
    if not isinstance(daten, Mapping):
        raise PlanRejectedError("Der Plan muss ein JSON-Objekt sein")
    roh_schritte = daten.get("schritte")
    if not isinstance(roh_schritte, list):
        raise PlanRejectedError("Der Plan braucht eine Liste 'schritte'")
    if not roh_schritte:
        raise PlanRejectedError("Der Plan enthält keine Schritte")
    if len(roh_schritte) > max_steps:
        raise PlanRejectedError(
            f"Zu viele Schritte: {len(roh_schritte)} (höchstens {max_steps})"
        )

    schritte: list[PlanStep] = []
    gesehen: set[str] = set()
    for eintrag in roh_schritte:
        if not isinstance(eintrag, Mapping):
            raise PlanRejectedError("Jeder Schritt muss ein JSON-Objekt sein")
        schritt_id = _text(eintrag.get("id"), "id")
        if schritt_id == ZUSAMMENFASSUNG_ID:
            raise PlanRejectedError(
                f"Die ID {ZUSAMMENFASSUNG_ID!r} ist reserviert"
            )
        if schritt_id in gesehen:
            raise PlanRejectedError(f"Doppelte Schritt-ID: {schritt_id!r}")
        gesehen.add(schritt_id)

        auftrag = _text(eintrag.get("auftrag"), f"auftrag von {schritt_id}")
        if len(auftrag) > MAX_AUFTRAG_ZEICHEN:
            raise PlanRejectedError(
                f"Auftrag von {schritt_id} ist zu lang "
                f"({len(auftrag)} Zeichen, höchstens {MAX_AUFTRAG_ZEICHEN})"
            )
        kriterium = eintrag.get("kriterium", "")
        if kriterium is None:
            kriterium = ""
        if not isinstance(kriterium, str):
            raise PlanRejectedError(f"kriterium von {schritt_id} muss ein Text sein")

        schritte.append(
            PlanStep(
                id=schritt_id,
                agent=_agent(eintrag.get("agent")),
                auftrag=auftrag,
                kriterium=kriterium.strip(),
                abhaengig_von=_abhaengigkeiten(eintrag.get("abhaengig_von")),
            )
        )

    _pruefe_graph(schritte)
    return schritte


def _pruefe_graph(schritte: Sequence[PlanStep]) -> None:
    bekannt = {schritt.id for schritt in schritte}
    kanten: dict[str, set[str]] = {}
    for schritt in schritte:
        for abhaengig in schritt.abhaengig_von:
            if abhaengig not in bekannt:
                raise PlanRejectedError(
                    f"Schritt {schritt.id!r} hängt von unbekannter ID "
                    f"{abhaengig!r} ab"
                )
        kanten[schritt.id] = set(schritt.abhaengig_von)
    zyklen = find_cycles(bekannt, kanten)
    if zyklen:
        raise PlanRejectedError(
            "Zyklische Abhängigkeiten: "
            + ", ".join(" -> ".join(kreis) for kreis in zyklen)
        )


def _topo(schritte: Sequence[PlanStep]) -> list[PlanStep]:
    erledigt: set[str] = set()
    offen = list(schritte)
    sortiert: list[PlanStep] = []
    while offen:
        for schritt in offen:
            if all(dep in erledigt for dep in schritt.abhaengig_von):
                sortiert.append(schritt)
                offen.remove(schritt)
                erledigt.add(schritt.id)
                break
        else:  # pragma: no cover – _pruefe_graph hat Zyklen ausgeschlossen
            raise PlanRejectedError("Zyklische Abhängigkeiten")
    return sortiert


# -- Expandieren -----------------------------------------------------------
class PlanExpander:
    """Prüft einen Plan und legt die Teilaufgaben idempotent an."""

    def __init__(
        self,
        repository: TaskRepository,
        task_manager: TaskManager,
        *,
        estimate_cost: Callable[[str, str], float | None],
        max_steps: int | None = None,
        max_cost_eur: float | None = None,
        max_open: int | None = None,
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._repo = repository
        self._tasks = task_manager
        self._estimate_cost = estimate_cost
        self._max_steps = max_steps if max_steps is not None else plan_max_steps()
        self._max_cost_eur = (
            max_cost_eur if max_cost_eur is not None else plan_max_cost_eur()
        )
        self._max_open = max_open if max_open is not None else max_open_tasks()
        self._clock = clock

    def expand(self, parent: Task, plan_text: str) -> Expansion:
        """Validiert den Plan und legt alle Schritte samt Zusammenfassung an."""
        schritte = parse_plan(plan_text, max_steps=self._max_steps)
        self._pruefe_kosten(parent, schritte)
        self._pruefe_limit()

        erstellt: dict[str, Task] = {}
        for schritt in _topo(schritte):
            aufgabe = self._tasks.create_task(
                creator=parent.creator,
                input_text=schritt.auftrag,
                success_criteria=schritt.kriterium,
                priority=parent.priority,
                project_id=parent.project_id,
                assignee=schritt.agent,
                parent_id=parent.id,
                idempotency_key=f"plan:{parent.id}:{schritt.id}",
                actor="plan_expander",
            )
            for abhaengig in schritt.abhaengig_von:
                self._repo.add_dependency(aufgabe.id, erstellt[abhaengig].id)
            erstellt[schritt.id] = aufgabe

        zusammenfassung = self._tasks.create_task(
            creator=parent.creator,
            input_text=self._zusammenfassungs_auftrag(parent),
            success_criteria="Alle Schritte sind zusammengefasst",
            priority=parent.priority,
            project_id=parent.project_id,
            assignee=ZUSAMMENFASSUNG_AGENT,
            parent_id=parent.id,
            idempotency_key=f"plan:{parent.id}:{ZUSAMMENFASSUNG_ID}",
            depends_on=[aufgabe.id for aufgabe in erstellt.values()],
            actor="plan_expander",
        )
        erstellt[ZUSAMMENFASSUNG_ID] = zusammenfassung
        return Expansion(
            parent_id=parent.id,
            tasks=MappingProxyType(erstellt),
            summary_id=ZUSAMMENFASSUNG_ID,
        )

    # -- Prüfungen -----------------------------------------------------
    def _pruefe_kosten(self, parent: Task, schritte: Sequence[PlanStep]) -> None:
        positionen = [
            (schritt.agent, schritt.auftrag) for schritt in schritte
        ]
        positionen.append(
            (ZUSAMMENFASSUNG_AGENT, self._zusammenfassungs_auftrag(parent))
        )
        summe = 0.0
        for agent, auftrag in positionen:
            try:
                wert = self._estimate_cost(agent, auftrag)
            except Exception as fehler:  # noqa: BLE001 – ohne Schätzung kein Plan
                raise PlanRejectedError(
                    f"Kosten nicht schätzbar: {type(fehler).__name__}"
                ) from fehler
            if wert is None or not math.isfinite(float(wert)) or float(wert) < 0:
                raise PlanRejectedError("Kosten nicht schätzbar")
            summe += float(wert)
        if summe > self._max_cost_eur:
            raise PlanRejectedError(
                "Kostenschätzung "
                f"{summe:.2f} EUR über Grenze {self._max_cost_eur:.2f} EUR"
            )

    def _pruefe_limit(self) -> None:
        offen = [
            aufgabe
            for aufgabe in self._repo.list_tasks()
            if not is_terminal(aufgabe.status)
        ]
        if len(offen) >= self._max_open:
            raise PlanRejectedError(
                f"TASK_LIMIT: {len(offen)} offene Aufgaben, "
                f"höchstens {self._max_open}",
                blocked=True,
            )

    @staticmethod
    def _zusammenfassungs_auftrag(parent: Task) -> str:
        return (
            "Fasse die Ergebnisse aller Schritte zu einer Antwort zusammen.\n"
            f"Ziel des Auftrags: {parent.input_text.strip()}"
        )


__all__ = [
    "DEFAULT_MAX_COST_EUR",
    "DEFAULT_MAX_OPEN_TASKS",
    "DEFAULT_MAX_STEPS",
    "ERLAUBTE_AGENTEN",
    "Expansion",
    "MAX_AUFTRAG_ZEICHEN",
    "MAX_COST_ENV",
    "MAX_OPEN_TASKS_ENV",
    "MAX_STEPS_ENV",
    "PlanExpander",
    "PlanRejectedError",
    "PlanStep",
    "VERBOTENE_AGENTEN",
    "ZUSAMMENFASSUNG_AGENT",
    "ZUSAMMENFASSUNG_ID",
    "max_open_tasks",
    "parse_plan",
    "plan_max_cost_eur",
    "plan_max_steps",
]
