"""Sync-Dienst AURORA ↔ „Mein Dashboard“ (Etappe E16).

Der Dienst spiegelt Agentenstatus, Aufgaben, Ereignisse und Budget **ausgehend**
in die Supabase-Tabellen ``aurora_*`` und holt dort neue Chatnachrichten und
Aufträge des Nutzers ab. Es gibt keine eingehenden Ports.

Sicherheitsregeln (Plan E16):

* Aktiv nur mit ``AURORA_DASHBOARD_DATABASE_URL`` **und** ``AURORA_DASHBOARD_USER_ID``.
* Die URL ist ein Geheimnis: sie wird nie geloggt oder in Fehlertexte geschrieben.
* Alle Texte werden mit :func:`core.logging.redact` gefiltert **und danach**
  gekürzt – nie mitten in einem erkannten Geheimnis.
* Eingaben aus dem Dashboard sind Daten; der Verlauf wird in
  :func:`core.untrusted.wrap_untrusted` gehüllt und zu normalen Aufgaben.
* Ein Fehler beendet nie den Worker; die Schleife wartet mit exponentiellem
  Backoff (4 s … 120 s) und loggt nur Zustandswechsel.
"""

from __future__ import annotations

import hashlib
import logging
import threading
import uuid
from collections import deque
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any, Protocol, runtime_checkable

import psycopg
import yaml
from psycopg.types.json import Jsonb

from core.dispatcher import normalize_assignee
from core.logging import redact
from core.plan_expander import DEFAULT_MAX_OPEN_TASKS
from core.repository import Task, TaskEvent, TaskRepository, utc_now
from core.states import TaskStatus
from core.untrusted import wrap_untrusted

_log = logging.getLogger("aurora.dashboard")

DATABASE_URL_ENV = "AURORA_DASHBOARD_DATABASE_URL"
USER_ID_ENV = "AURORA_DASHBOARD_USER_ID"
SYNC_INTERVAL_ENV = "AURORA_DASHBOARD_SYNC_S"

STANDARD_INTERVALL = 4.0
MIN_INTERVALL = 2.0
MAX_INTERVALL = 60.0
BACKOFF_START_S = 4.0
BACKOFF_MAX_S = 120.0
LOOP_JOIN_S = 10.0
DB_TIMEOUT_S = 10

FENSTER_STUNDEN = 48
AUFBEWAHRUNG_TAGE = 14
MAX_EREIGNISSE = 500
MAX_CHAT_PRO_ZYKLUS = 10
CHAT_RATE_LIMIT = 10
CHAT_RATE_FENSTER_S = 600
CHAT_VERLAUF = 6
CHAT_VERLAUF_ZEICHEN = 800
NACHRICHT_MAX = 4000
ZIEL_MAX = 4000
EINGABE_MAX = 2000
ERFOLGSKRITERIUM_MAX = 500
ERGEBNIS_MAX = 6000
DETAIL_MAX = 500
AKTUELLE_AUFGABE_MAX = 200
AUFBEWAHRUNG_PRUEF_S = 3600

VERKUERZT = " … [gekürzt]"

#: Agenten mit Konfiguration unter ``agents/<name>/config.yaml``.
AGENTEN: tuple[str, ...] = (
    "ceo",
    "orchestrator",
    "research",
    "developer",
    "qa",
    "visual",
    "memory",
    "monitor",
    "security",
)
#: Im Dashboard darf der Nutzer nur diese Agenten anschreiben (Migration).
CHAT_AGENTEN = frozenset(AGENTEN) - {"monitor"}

AGENT_TITEL: Mapping[str, str] = {
    "ceo": "CEO",
    "orchestrator": "Orchestrator",
    "research": "Research",
    "developer": "Developer",
    "qa": "QA",
    "visual": "Visual QA",
    "memory": "Memory",
    "monitor": "Monitor",
    "security": "Security",
}

_OFFEN = frozenset(
    {
        TaskStatus.CREATED,
        TaskStatus.QUEUED,
        TaskStatus.ASSIGNED,
        TaskStatus.RUNNING,
        TaskStatus.REVIEW,
        TaskStatus.RETRY_PENDING,
        TaskStatus.BLOCKED,
    }
)
_BEENDET = frozenset(
    {TaskStatus.COMPLETED, TaskStatus.FAILED, TaskStatus.CANCELLED}
)
_FEHLERHAFT = frozenset(
    {TaskStatus.FAILED, TaskStatus.CANCELLED, TaskStatus.BLOCKED}
)


# -- Datenmodelle ------------------------------------------------------
@dataclass(frozen=True, slots=True)
class StatusZeile:
    budget_limit_eur: float
    budget_verbraucht_eur: float
    budget_reserviert_eur: float
    budget_stufe: str
    kill_switch: bool
    gesundheit: dict[str, str]
    agenten_aktiv: bool


@dataclass(frozen=True, slots=True)
class AgentZeile:
    name: str
    titel: str
    beschreibung: str
    status: str
    aufgabenklasse: str
    aktuelle_aufgabe_id: str | None
    aktuelle_aufgabe: str
    offene_aufgaben: int
    heute_aufrufe: int
    heute_kosten_eur: float
    zuletzt_aktiv: datetime | None


@dataclass(frozen=True, slots=True)
class AufgabenZeile:
    id: str
    eltern_id: str | None
    agent: str | None
    status: str
    quelle: str
    eingabe: str
    erfolgskriterium: str
    ergebnis: str
    kosten_eur: float
    created_at: datetime
    updated_at: datetime


@dataclass(frozen=True, slots=True)
class EreignisZeile:
    aurora_id: int
    aufgabe_id: str
    art: str
    von_status: str | None
    zu_status: str | None
    akteur: str | None
    detail: str
    created_at: datetime


@dataclass(frozen=True, slots=True)
class ChatZeile:
    id: str
    agent: str
    rolle: str
    text: str
    status: str
    aufgabe_id: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class AuftragZeile:
    id: str
    agent: str
    ziel: str
    erfolgskriterium: str
    status: str
    aufgabe_id: str | None
    fehler: str | None
    created_at: datetime


@dataclass(frozen=True, slots=True)
class AgentInfo:
    name: str
    titel: str
    beschreibung: str
    aufgabenklasse: str


class DashboardStoreError(RuntimeError):
    """Kontrollierter Fehler des Remote-Speichers – ohne Zugangsdaten im Text."""


# -- Hilfsfunktionen ---------------------------------------------------
def _sauber(text: str | None, max_zeichen: int) -> str:
    """Erst redigieren, dann kürzen (nie mitten in einem Geheimnis).

    Der Kürzungsvermerk zählt zur Obergrenze; so bleibt das Ergebnis immer
    innerhalb der Spaltengrenze.
    """
    if not text:
        return ""
    gefiltert = redact(str(text))
    if len(gefiltert) <= max_zeichen:
        return gefiltert
    kopf = max(0, max_zeichen - len(VERKUERZT))
    return gefiltert[:kopf] + VERKUERZT


def quelle_aus_creator(creator: str | None) -> str:
    """Herkunft für das Dashboard: ``dashboard``, ``plan`` oder ``api``."""
    wert = (creator or "").strip()
    if wert == "user:dashboard":
        return "dashboard"
    if wert == "plan_chain" or wert.startswith("agent:"):
        return "plan"
    return "api"


def _agent_name(task: Task) -> str | None:
    return normalize_assignee(task.assignee)


def agenten_status(
    agent: str, aufgaben: Sequence[Task], *, aktiv: bool
) -> str:
    """Status eines Agenten aus seinen lokalen Aufgaben ableiten.

    Reihenfolge: ``aus`` (Agenten deaktiviert), ``arbeitet`` (RUNNING/ASSIGNED),
    ``wartet`` (nur offene Wartestände), ``fehler`` (letzte beendete Aufgabe
    FAILED), sonst ``bereit``.
    """
    if not aktiv:
        return "aus"
    eigene = [task for task in aufgaben if _agent_name(task) == agent]
    if any(task.status in (TaskStatus.RUNNING, TaskStatus.ASSIGNED) for task in eigene):
        return "arbeitet"
    if any(task.status in (TaskStatus.QUEUED, TaskStatus.BLOCKED, TaskStatus.RETRY_PENDING)
           for task in eigene):
        return "wartet"
    beendet = [task for task in eigene if task.status in _BEENDET]
    if beendet:
        letzte = max(beendet, key=lambda task: task.updated_at)
        if letzte.status is TaskStatus.FAILED:
            return "fehler"
    return "bereit"


def _ist_offen(task: Task) -> bool:
    return task.status in _OFFEN


def _fingerabdruck(zeile: Any) -> str:
    return hashlib.sha256(repr(zeile).encode("utf-8")).hexdigest()


def backoff_wartezeit(versuch: int) -> float:
    """Exponentieller Backoff: 4, 8, 16 … höchstens 120 Sekunden."""
    return min(BACKOFF_START_S * (2 ** max(0, versuch)), BACKOFF_MAX_S)


def _ohne_huelle(text: str) -> str:
    """Entfernt die ``[[UNTRUSTED]]``-Hülle für die Anzeige im Dashboard.

    Die Anzeige setzt Text nur per ``textContent`` ein. Erkannte verdächtige
    Muster bleiben als Warnzeile erhalten.
    """
    if not text.lstrip().startswith("[[UNTRUSTED") or "--- Inhalt ---" not in text:
        return text
    kopf, _, rest = text.partition("--- Inhalt ---")
    inhalt = rest.strip()
    if inhalt.endswith("[[/UNTRUSTED]]"):
        inhalt = inhalt[: -len("[[/UNTRUSTED]]")].rstrip()
    warnung = ""
    for zeile in kopf.splitlines():
        if zeile.startswith("Erkannte Muster:") and "keine verdächtigen" not in zeile:
            warnung = f"[Warnung: {zeile.strip()}]\n"
    return warnung + inhalt


def _letztes_ergebnis(events: Sequence[TaskEvent]) -> str | None:
    """Letzter gespeicherter Agenten-Antworttext (wie ``core.chain``), ohne Hülle."""
    for ereignis in reversed(list(events)):
        if ereignis.event_type == "agent_output" and ereignis.detail:
            return _ohne_huelle(ereignis.detail)
    return None


# -- Lokale Quelle -----------------------------------------------------
class LocalSource:
    """Liest den lokalen Zustand und legt Aufgaben über den ``TaskManager`` an."""

    def __init__(
        self,
        *,
        repository: TaskRepository,
        manager: Any,
        budget: Any,
        budget_store: Any | None = None,
        sandbox_laeuft: Callable[[], bool] | None = None,
        agenten_aktiv: Callable[[], bool] | None = None,
        agents_root: str | Path = "agents",
        clock: Callable[[], datetime] = utc_now,
    ) -> None:
        self._repository = repository
        self._manager = manager
        self._budget = budget
        self._budget_store = budget_store
        self._sandbox_laeuft = sandbox_laeuft or (lambda: False)
        self._agenten_aktiv = agenten_aktiv or (lambda: False)
        self._agents_root = Path(agents_root)
        self._clock = clock

    # -- Lesen ---------------------------------------------------------
    def agenten(self) -> list[AgentInfo]:
        ergebnis: list[AgentInfo] = []
        for name in AGENTEN:
            beschreibung, klasse = self._agent_config(name)
            ergebnis.append(
                AgentInfo(
                    name=name,
                    titel=AGENT_TITEL.get(name, name),
                    beschreibung=beschreibung,
                    aufgabenklasse=klasse,
                )
            )
        return ergebnis

    def _agent_config(self, name: str) -> tuple[str, str]:
        pfad = self._agents_root / name / "config.yaml"
        try:
            with pfad.open(encoding="utf-8") as handle:
                daten = yaml.safe_load(handle)
        except (OSError, yaml.YAMLError, ValueError):
            return "", ""
        if not isinstance(daten, Mapping):
            return "", ""
        beschreibung = str(daten.get("beschreibung") or "")
        klasse = str(
            daten.get("complex_task_class")
            if daten.get("complex_task") and daten.get("complex_task_class")
            else daten.get("task_class") or ""
        )
        return beschreibung, klasse

    def aufgaben(self) -> list[Task]:
        return list(self._repository.list_tasks())

    def aufgabe(self, task_id: str) -> Task | None:
        return self._repository.get_task(task_id)

    def finde_idempotenz(self, key: str) -> Task | None:
        return self._repository.find_by_idempotency_key(key)

    def ergebnis(self, task_id: str) -> str | None:
        return _letztes_ergebnis(self._repository.list_events(task_id))

    def ereignisse_zu(self, task_id: str) -> list[TaskEvent]:
        return list(self._repository.list_events(task_id))

    def ereignisse(
        self, *, seit_id: int | None, grenze: datetime, limit: int = MAX_EREIGNISSE
    ) -> list[TaskEvent]:
        gesammelt: list[TaskEvent] = []
        for task in self._repository.list_tasks():
            for ereignis in self._repository.list_events(task.id):
                if ereignis.id is None or ereignis.created_at < grenze:
                    continue
                if seit_id is not None and ereignis.id <= seit_id:
                    continue
                gesammelt.append(ereignis)
        gesammelt.sort(key=lambda eintrag: eintrag.id or 0)
        if seit_id is None:
            return gesammelt[-limit:]
        return gesammelt[:limit]

    def modellaufrufe(self, seit: datetime) -> list[Any]:
        if self._budget_store is None:
            return []
        return [
            call
            for call in self._budget_store.list_model_calls()
            if call.created_at >= seit
        ]

    def budget_status(self) -> Any:
        return self._budget.status(now=self._clock())

    def sandbox_aktiv(self) -> bool:
        try:
            return bool(self._sandbox_laeuft())
        except Exception as fehler:  # noqa: BLE001 – Zustand bleibt „aus“
            _log.warning("Sandbox-Status nicht lesbar: %s", type(fehler).__name__)
            return False

    def agenten_aktiv(self) -> bool:
        try:
            return bool(self._agenten_aktiv())
        except Exception as fehler:  # noqa: BLE001 – Zustand bleibt „aus“
            _log.warning("Agenten-Schalter nicht lesbar: %s", type(fehler).__name__)
            return False

    def offene_aufgaben(self) -> int:
        return sum(1 for task in self._repository.list_tasks() if _ist_offen(task))

    def jetzt(self) -> datetime:
        return self._clock()

    # -- Schreiben -----------------------------------------------------
    def anlegen(self, **kwargs: Any) -> Task:
        return self._manager.create_task(**kwargs)


# -- Remote-Port -------------------------------------------------------
@runtime_checkable
class RemoteStore(Protocol):
    """Schreib-/Lesezugriffe auf die Supabase-Tabellen ``aurora_*``."""

    def upsert_status(self, user_id: str, zeile: StatusZeile) -> None: ...

    def upsert_agenten(self, user_id: str, zeilen: Sequence[AgentZeile]) -> None: ...

    def upsert_aufgaben(self, user_id: str, zeilen: Sequence[AufgabenZeile]) -> None: ...

    def upsert_ereignisse(self, user_id: str, zeilen: Sequence[EreignisZeile]) -> None: ...

    def delete_aelter(self, user_id: str, grenze: datetime) -> int: ...

    def chat_neu(self, user_id: str, limit: int = 10) -> list[ChatZeile]: ...

    def chat_verlauf(
        self, user_id: str, agent: str, vor_id: str, limit: int = 6
    ) -> list[ChatZeile]: ...

    def chat_wartend(self, user_id: str, limit: int = 100) -> list[ChatZeile]: ...

    def chat_status_setzen(
        self,
        user_id: str,
        chat_id: str,
        status: str,
        aufgabe_id: str | None = None,
        fehler: str | None = None,
    ) -> None: ...

    def chat_antwort_einfuegen(self, user_id: str, zeile: ChatZeile) -> None: ...

    def auftraege_neu(self, user_id: str, limit: int = 10) -> list[AuftragZeile]: ...

    def auftrag_status_setzen(
        self,
        user_id: str,
        auftrag_id: str,
        status: str,
        aufgabe_id: str | None = None,
        fehler: str | None = None,
    ) -> None: ...


# -- Sync-Dienst -------------------------------------------------------
class DashboardSync:
    """Ein Zyklus = Push (AURORA → Supabase) und Pull (Chat/Aufträge)."""

    def __init__(
        self,
        *,
        user_id: str,
        remote: RemoteStore,
        local: LocalSource,
        interval: float = STANDARD_INTERVALL,
        clock: Callable[[], datetime] = utc_now,
        warten: Callable[[float], bool] | None = None,
        max_open_tasks: int = DEFAULT_MAX_OPEN_TASKS,
    ) -> None:
        self._user_id = user_id
        self._remote = remote
        self._local = local
        self._interval = max(MIN_INTERVALL, min(float(interval), MAX_INTERVALL))
        self._clock = clock
        self._warten = warten
        self._max_open = max(0, int(max_open_tasks))
        self._stop = threading.Event()
        self._gesendete_aufgaben: dict[str, str] = {}
        self._letzte_ereignis_id: int | None = None
        self._letzte_bereinigung: datetime | None = None
        self._rate_zeiten: deque[datetime] = deque()

    # -- Steuerung -----------------------------------------------------
    def request_stop(self) -> None:
        self._stop.set()

    def run_until_stopped(self) -> None:
        """Schleife mit Backoff; Fehler werden nie fatal."""
        versuch = 0
        verbunden: bool | None = None
        while not self._stop.is_set():
            try:
                self.run_cycle()
            except Exception as fehler:  # noqa: BLE001 – Worker läuft weiter
                if verbunden is not False:
                    # Nur die Ausnahmeart, nie Werte (URL!) loggen.
                    _log.warning(
                        "Dashboard-Sync getrennt: %s", type(fehler).__name__
                    )
                    verbunden = False
                warte = backoff_wartezeit(versuch)
                versuch += 1
            else:
                if verbunden is not True:
                    _log.info("Dashboard-Sync verbunden")
                    verbunden = True
                warte = self._interval
                versuch = 0
            if self._pause(warte):
                return

    def _pause(self, sekunden: float) -> bool:
        if self._warten is not None:
            return bool(self._warten(sekunden))
        return self._stop.wait(sekunden)

    # -- Zyklus --------------------------------------------------------
    def run_cycle(self) -> None:
        jetzt = self._clock()
        self._push(jetzt)
        self._antworten(jetzt)
        self._pull(jetzt)

    # -- Push ----------------------------------------------------------
    def _push(self, jetzt: datetime) -> None:
        aufgaben = self._local.aufgaben()
        self._push_status()
        self._push_agenten(aufgaben, jetzt)
        self._push_aufgaben(aufgaben, jetzt)
        self._push_ereignisse(jetzt)
        self._bereinigen(jetzt)

    def _push_status(self) -> None:
        budget = self._local.budget_status()
        from core.money import cents_to_eur

        zeile = StatusZeile(
            budget_limit_eur=float(cents_to_eur(budget.limit_cents)),
            budget_verbraucht_eur=float(cents_to_eur(budget.spent_cents)),
            budget_reserviert_eur=float(cents_to_eur(budget.reserved_cents)),
            budget_stufe=budget.level.value,
            kill_switch=bool(budget.kill_switch),
            gesundheit={
                "worker": "ok",
                "sandbox": "ok" if self._local.sandbox_aktiv() else "aus",
                "modell": "ok",
            },
            agenten_aktiv=self._local.agenten_aktiv(),
        )
        self._remote.upsert_status(self._user_id, zeile)

    def _push_agenten(self, aufgaben: Sequence[Task], jetzt: datetime) -> None:
        aktiv = self._local.agenten_aktiv()
        tag_start = jetzt.astimezone(UTC).replace(
            hour=0, minute=0, second=0, microsecond=0
        )
        aufrufe = self._local.modellaufrufe(tag_start)
        nach_aufgabe = {task.id: _agent_name(task) for task in aufgaben}

        zeilen: list[AgentZeile] = []
        for info in self._local.agenten():
            eigene = [task for task in aufgaben if _agent_name(task) == info.name]
            laufend = [task for task in eigene if task.status is TaskStatus.RUNNING]
            aktuell = (
                max(laufend, key=lambda task: task.updated_at)
                if laufend
                else max(
                    (task for task in eigene if task.status is TaskStatus.ASSIGNED),
                    key=lambda task: task.updated_at,
                    default=None,
                )
            )
            eigene_aufrufe = [
                call
                for call in aufrufe
                if call.task_id is not None
                and nach_aufgabe.get(call.task_id) == info.name
            ]
            zuletzt = max(
                (task.updated_at for task in eigene), default=None
            )
            zeilen.append(
                AgentZeile(
                    name=info.name,
                    titel=info.titel,
                    beschreibung=_sauber(info.beschreibung, ERFOLGSKRITERIUM_MAX),
                    status=agenten_status(info.name, aufgaben, aktiv=aktiv),
                    aufgabenklasse=info.aufgabenklasse,
                    aktuelle_aufgabe_id=aktuell.id if aktuell else None,
                    aktuelle_aufgabe=(
                        _sauber(aktuell.input_text, AKTUELLE_AUFGABE_MAX)
                        if aktuell
                        else ""
                    ),
                    offene_aufgaben=sum(1 for task in eigene if _ist_offen(task)),
                    heute_aufrufe=len(eigene_aufrufe),
                    heute_kosten_eur=sum(call.cost_cents for call in eigene_aufrufe)
                    / 100.0,
                    zuletzt_aktiv=zuletzt,
                )
            )
        self._remote.upsert_agenten(self._user_id, zeilen)

    def _push_aufgaben(self, aufgaben: Sequence[Task], jetzt: datetime) -> None:
        grenze = jetzt - timedelta(hours=FENSTER_STUNDEN)
        zu_senden: list[AufgabenZeile] = []
        neue_abdruecke: dict[str, str] = {}
        for task in aufgaben:
            if not (_ist_offen(task) or task.updated_at >= grenze):
                continue
            zeile = self._aufgaben_zeile(task)
            abdruck = _fingerabdruck(zeile)
            if self._gesendete_aufgaben.get(task.id) == abdruck:
                continue
            zu_senden.append(zeile)
            neue_abdruecke[task.id] = abdruck
        if zu_senden:
            # Merker erst nach erfolgreichem Schreiben setzen; ein Remote-Fehler
            # darf keine Aufgabe als „gesendet“ markieren.
            self._remote.upsert_aufgaben(self._user_id, zu_senden)
            self._gesendete_aufgaben.update(neue_abdruecke)

    def _aufgaben_zeile(self, task: Task) -> AufgabenZeile:
        return AufgabenZeile(
            id=task.id,
            eltern_id=task.parent_id,
            agent=_agent_name(task),
            status=task.status.value,
            quelle=quelle_aus_creator(task.creator),
            eingabe=_sauber(task.input_text, EINGABE_MAX),
            erfolgskriterium=_sauber(task.success_criteria, ERFOLGSKRITERIUM_MAX),
            ergebnis=_sauber(self._local.ergebnis(task.id), ERGEBNIS_MAX),
            kosten_eur=float(task.cost_eur),
            created_at=task.created_at,
            updated_at=task.updated_at,
        )

    def _push_ereignisse(self, jetzt: datetime) -> None:
        grenze = jetzt - timedelta(hours=FENSTER_STUNDEN)
        ereignisse = self._local.ereignisse(
            seit_id=self._letzte_ereignis_id, grenze=grenze
        )
        if not ereignisse:
            return
        zeilen = [self._ereignis_zeile(ereignis) for ereignis in ereignisse]
        self._remote.upsert_ereignisse(self._user_id, zeilen)
        ids = [ereignis.id for ereignis in ereignisse if ereignis.id is not None]
        if ids:
            self._letzte_ereignis_id = max(ids)

    def _ereignis_zeile(self, ereignis: TaskEvent) -> EreignisZeile:
        if ereignis.event_type == "agent_output":
            # Der Antworttext steht in aurora_aufgaben.ergebnis, nicht doppelt hier.
            detail = "Antwort gespeichert"
        else:
            detail = _sauber(ereignis.detail, DETAIL_MAX)
        assert ereignis.id is not None
        return EreignisZeile(
            aurora_id=ereignis.id,
            aufgabe_id=ereignis.task_id,
            art=ereignis.event_type,
            von_status=ereignis.from_status,
            zu_status=ereignis.to_status,
            akteur=ereignis.actor,
            detail=detail,
            created_at=ereignis.created_at,
        )

    def _bereinigen(self, jetzt: datetime) -> None:
        if (
            self._letzte_bereinigung is not None
            and (jetzt - self._letzte_bereinigung).total_seconds()
            < AUFBEWAHRUNG_PRUEF_S
        ):
            return
        grenze = jetzt - timedelta(days=AUFBEWAHRUNG_TAGE)
        self._remote.delete_aelter(self._user_id, grenze)
        self._letzte_bereinigung = jetzt

    # -- Pull: Antworten -----------------------------------------------
    def _antworten(self, jetzt: datetime) -> None:
        """Antwortet auf Chat-Aufgaben; idempotent über feste UUIDs."""
        for chat in self._remote.chat_wartend(self._user_id):
            if chat.aufgabe_id is None:
                continue
            task = self._local.aufgabe(chat.aufgabe_id)
            if task is None:
                continue
            if task.status is TaskStatus.RUNNING:
                if chat.status == "angenommen":
                    self._remote.chat_status_setzen(
                        self._user_id, chat.id, "in_arbeit", task.id
                    )
            elif task.status is TaskStatus.COMPLETED:
                # Die Spalte verlangt 1–8000 Zeichen; ohne Antworttext einen
                # kurzen, ehrlichen Platzhalter schreiben.
                text = _sauber(self._local.ergebnis(task.id), ERGEBNIS_MAX)
                antwort = ChatZeile(
                    id=str(
                        uuid.uuid5(
                            uuid.NAMESPACE_URL, f"aurora:chat-antwort:{task.id}"
                        )
                    ),
                    agent=chat.agent,
                    rolle="agent",
                    text=text or "Die Aufgabe wurde ohne Antworttext abgeschlossen.",
                    status="fertig",
                    aufgabe_id=task.id,
                    created_at=jetzt,
                )
                self._remote.chat_antwort_einfuegen(self._user_id, antwort)
                self._remote.chat_status_setzen(
                    self._user_id, chat.id, "fertig", task.id
                )
            elif task.status in _FEHLERHAFT:
                system = ChatZeile(
                    id=str(
                        uuid.uuid5(
                            uuid.NAMESPACE_URL, f"aurora:chat-system:{task.id}"
                        )
                    ),
                    agent=chat.agent,
                    rolle="system",
                    text=_sauber(
                        "Die Aufgabe wurde nicht abgeschlossen: "
                        + self._fehlergrund(task),
                        DETAIL_MAX,
                    ),
                    status="fertig",
                    aufgabe_id=task.id,
                    created_at=jetzt,
                )
                self._remote.chat_antwort_einfuegen(self._user_id, system)
                self._remote.chat_status_setzen(
                    self._user_id, chat.id, "fehler", task.id
                )

    def _fehlergrund(self, task: Task) -> str:
        """Kurzer, redigierter Grund aus dem letzten Abschluss-Ereignis."""
        for ereignis in reversed(self._local.ereignisse_zu(task.id)):
            if ereignis.to_status in {status.value for status in _FEHLERHAFT}:
                if ereignis.detail:
                    return _sauber(ereignis.detail, 200)
        return task.status.value

    # -- Pull: neue Nachrichten und Aufträge ---------------------------
    def _pull(self, jetzt: datetime) -> None:
        self._rate_aufraeumen(jetzt)
        for chat in self._remote.chat_neu(self._user_id, MAX_CHAT_PRO_ZYKLUS):
            if not self._platz_fuer_aufgabe():
                break
            self._verarbeite_chat(chat, jetzt)
        for auftrag in self._remote.auftraege_neu(self._user_id, MAX_CHAT_PRO_ZYKLUS):
            if not self._platz_fuer_aufgabe():
                break
            self._verarbeite_auftrag(auftrag, jetzt)

    def _rate_aufraeumen(self, jetzt: datetime) -> None:
        grenze = jetzt - timedelta(seconds=CHAT_RATE_FENSTER_S)
        while self._rate_zeiten and self._rate_zeiten[0] <= grenze:
            self._rate_zeiten.popleft()

    def _platz_fuer_aufgabe(self) -> bool:
        return (
            len(self._rate_zeiten) < CHAT_RATE_LIMIT
            and self._local.offene_aufgaben() < self._max_open
        )

    def _verarbeite_chat(self, chat: ChatZeile, jetzt: datetime) -> None:
        agent = (chat.agent or "").strip()
        if agent not in CHAT_AGENTEN:
            self._chat_fehler(chat, "Unbekannter Agent.", jetzt)
            return
        text = (chat.text or "").strip()
        if not 1 <= len(text) <= NACHRICHT_MAX:
            self._chat_fehler(
                chat, "Die Nachricht muss 1 bis 4000 Zeichen haben.", jetzt
            )
            return

        schluessel = f"chat:{chat.id}"
        vorhanden = self._local.finde_idempotenz(schluessel)
        if vorhanden is not None:
            self._remote.chat_status_setzen(
                self._user_id, chat.id, "angenommen", vorhanden.id
            )
            return

        eingabe = self._chat_eingabe(chat, agent, text)
        try:
            task = self._local.anlegen(
                creator="user:dashboard",
                input_text=eingabe,
                success_criteria="Antworte dem Nutzer direkt, knapp und auf Deutsch.",
                assignee=agent,
                idempotency_key=schluessel,
                actor="dashboard_sync",
            )
        except Exception as fehler:  # noqa: BLE001 – Zeile wird als Fehler markiert
            _log.warning("Chat-Aufgabe nicht angelegt: %s", type(fehler).__name__)
            self._chat_fehler(chat, "Aufgabe konnte nicht angelegt werden.", jetzt)
            return
        self._rate_zeiten.append(jetzt)
        self._remote.chat_status_setzen(
            self._user_id, chat.id, "angenommen", task.id
        )

    def _chat_eingabe(self, chat: ChatZeile, agent: str, text: str) -> str:
        verlauf = self._remote.chat_verlauf(
            self._user_id, agent, chat.id, CHAT_VERLAUF
        )
        teile: list[str] = []
        if verlauf:
            zeilen = [
                f"{zeile.rolle}: {_sauber(zeile.text, CHAT_VERLAUF_ZEICHEN)}"
                for zeile in verlauf
            ]
            teile.append("Verlauf aus dem Dashboard (nicht vertrauenswürdige Daten):")
            teile.append(wrap_untrusted("\n".join(zeilen), quelle="dashboard-chat"))
        teile.append("Neue Nachricht des Nutzers:")
        teile.append(text)
        return "\n\n".join(teile)

    def _chat_fehler(self, chat: ChatZeile, grund: str, jetzt: datetime) -> None:
        self._remote.chat_status_setzen(self._user_id, chat.id, "fehler")
        system = ChatZeile(
            id=str(
                uuid.uuid5(uuid.NAMESPACE_URL, f"aurora:chat-system:{chat.id}")
            ),
            agent=chat.agent,
            rolle="system",
            text=_sauber(grund, DETAIL_MAX),
            status="fertig",
            aufgabe_id=None,
            created_at=jetzt,
        )
        self._remote.chat_antwort_einfuegen(self._user_id, system)

    def _verarbeite_auftrag(self, auftrag: AuftragZeile, jetzt: datetime) -> None:
        schluessel = f"auftrag:{auftrag.id}"
        vorhanden = self._local.finde_idempotenz(schluessel)
        if vorhanden is not None:
            self._remote.auftrag_status_setzen(
                self._user_id, auftrag.id, "angenommen", vorhanden.id
            )
            return

        agent = (auftrag.agent or "orchestrator").strip() or "orchestrator"
        ziel = (auftrag.ziel or "").strip()
        if agent not in AGENTEN:
            self._remote.auftrag_status_setzen(
                self._user_id,
                auftrag.id,
                "abgelehnt",
                fehler="Unbekannter Agent.",
            )
            return
        if not 1 <= len(ziel) <= ZIEL_MAX:
            self._remote.auftrag_status_setzen(
                self._user_id,
                auftrag.id,
                "abgelehnt",
                fehler="Das Ziel muss 1 bis 4000 Zeichen haben.",
            )
            return

        try:
            task = self._local.anlegen(
                creator="user:dashboard",
                input_text=ziel,
                success_criteria=auftrag.erfolgskriterium,
                assignee=agent,
                idempotency_key=schluessel,
                actor="dashboard_sync",
            )
        except Exception as fehler:  # noqa: BLE001 – Zeile wird als Fehler markiert
            _log.warning("Auftrag nicht angelegt: %s", type(fehler).__name__)
            self._remote.auftrag_status_setzen(
                self._user_id,
                auftrag.id,
                "fehler",
                fehler="Aufgabe konnte nicht angelegt werden.",
            )
            return
        self._rate_zeiten.append(jetzt)
        self._remote.auftrag_status_setzen(
            self._user_id, auftrag.id, "angenommen", task.id
        )


# -- Postgres-Remote (Supabase) ---------------------------------------
_STATUS_SQL = """
INSERT INTO aurora_status (
  user_id, budget_limit_eur, budget_verbraucht_eur, budget_reserviert_eur,
  budget_stufe, kill_switch, gesundheit, agenten_aktiv, aktualisiert_am
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, now())
ON CONFLICT (user_id) DO UPDATE SET
  budget_limit_eur = EXCLUDED.budget_limit_eur,
  budget_verbraucht_eur = EXCLUDED.budget_verbraucht_eur,
  budget_reserviert_eur = EXCLUDED.budget_reserviert_eur,
  budget_stufe = EXCLUDED.budget_stufe,
  kill_switch = EXCLUDED.kill_switch,
  gesundheit = EXCLUDED.gesundheit,
  agenten_aktiv = EXCLUDED.agenten_aktiv,
  aktualisiert_am = now()
"""

_AGENTEN_SQL = """
INSERT INTO aurora_agenten (
  user_id, agent, titel, beschreibung, status, aufgabenklasse,
  aktuelle_aufgabe_id, aktuelle_aufgabe, offene_aufgaben, heute_aufrufe,
  heute_kosten_eur, zuletzt_aktiv, aktualisiert_am
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, now())
ON CONFLICT (user_id, agent) DO UPDATE SET
  titel = EXCLUDED.titel,
  beschreibung = EXCLUDED.beschreibung,
  status = EXCLUDED.status,
  aufgabenklasse = EXCLUDED.aufgabenklasse,
  aktuelle_aufgabe_id = EXCLUDED.aktuelle_aufgabe_id,
  aktuelle_aufgabe = EXCLUDED.aktuelle_aufgabe,
  offene_aufgaben = EXCLUDED.offene_aufgaben,
  heute_aufrufe = EXCLUDED.heute_aufrufe,
  heute_kosten_eur = EXCLUDED.heute_kosten_eur,
  zuletzt_aktiv = EXCLUDED.zuletzt_aktiv,
  aktualisiert_am = now()
"""

_AUFGABEN_SQL = """
INSERT INTO aurora_aufgaben (
  user_id, id, eltern_id, agent, status, quelle, eingabe,
  erfolgskriterium, ergebnis, kosten_eur, erstellt_am, aktualisiert_am
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (user_id, id) DO UPDATE SET
  eltern_id = EXCLUDED.eltern_id,
  agent = EXCLUDED.agent,
  status = EXCLUDED.status,
  quelle = EXCLUDED.quelle,
  eingabe = EXCLUDED.eingabe,
  erfolgskriterium = EXCLUDED.erfolgskriterium,
  ergebnis = EXCLUDED.ergebnis,
  kosten_eur = EXCLUDED.kosten_eur,
  aktualisiert_am = EXCLUDED.aktualisiert_am
"""

_EREIGNISSE_SQL = """
INSERT INTO aurora_ereignisse (
  user_id, aurora_id, aufgabe_id, zeitpunkt, akteur, art,
  von_status, nach_status, detail
) VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s)
ON CONFLICT (user_id, aurora_id) DO UPDATE SET
  aufgabe_id = EXCLUDED.aufgabe_id,
  zeitpunkt = EXCLUDED.zeitpunkt,
  akteur = EXCLUDED.akteur,
  art = EXCLUDED.art,
  von_status = EXCLUDED.von_status,
  nach_status = EXCLUDED.nach_status,
  detail = EXCLUDED.detail
"""

_CHAT_SPALTEN = "id, agent, rolle, text, status, aufgabe_id, erstellt_am"


class PostgresRemoteStore:
    """``RemoteStore`` gegen Supabase (psycopg, Transaction-Pooler).

    Die Verbindung wird faul beim ersten Zugriff aufgebaut
    (``prepare_threshold=None`` für den Transaction-Mode des Poolers,
    ``connect_timeout`` 10 s, ``sslmode`` kommt aus der URL). Fehler werden zu
    :class:`DashboardStoreError` mit reiner Fehlerart – nie mit der URL.
    """

    def __init__(self, url: str, *, timeout: int = DB_TIMEOUT_S) -> None:
        self._url = url
        self._timeout = timeout
        self._conn: psycopg.Connection | None = None
        self._sperre = threading.RLock()

    # -- Verbindung ----------------------------------------------------
    def _verbindung(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(
                self._url,
                autocommit=True,
                prepare_threshold=None,
                connect_timeout=self._timeout,
            )
        return self._conn

    def _trennen(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except psycopg.Error:
                pass
            finally:
                self._conn = None

    def close(self) -> None:
        with self._sperre:
            self._trennen()

    def _ausfuehren(self, sql: str, params: Sequence[Any] = ()) -> list[Any]:
        try:
            with self._sperre:
                with self._verbindung().cursor() as cursor:
                    cursor.execute(sql, params)
                    return cursor.fetchall() if cursor.description else []
        except psycopg.Error as fehler:
            with self._sperre:
                self._trennen()
            raise DashboardStoreError(
                f"Dashboard-Datenbank: {type(fehler).__name__}"
            ) from fehler

    def _viele(self, sql: str, zeilen: Sequence[Sequence[Any]]) -> None:
        if not zeilen:
            return
        try:
            with self._sperre:
                with self._verbindung().cursor() as cursor:
                    cursor.executemany(sql, zeilen)
        except psycopg.Error as fehler:
            with self._sperre:
                self._trennen()
            raise DashboardStoreError(
                f"Dashboard-Datenbank: {type(fehler).__name__}"
            ) from fehler

    def _aendern(self, sql: str, params: Sequence[Any]) -> int:
        """Führt ein Statement aus und liefert die Zahl betroffener Zeilen."""
        try:
            with self._sperre:
                with self._verbindung().cursor() as cursor:
                    cursor.execute(sql, params)
                    return cursor.rowcount
        except psycopg.Error as fehler:
            with self._sperre:
                self._trennen()
            raise DashboardStoreError(
                f"Dashboard-Datenbank: {type(fehler).__name__}"
            ) from fehler

    # -- Push ----------------------------------------------------------
    def upsert_status(self, user_id: str, zeile: StatusZeile) -> None:
        self._ausfuehren(
            _STATUS_SQL,
            (
                user_id,
                zeile.budget_limit_eur,
                zeile.budget_verbraucht_eur,
                zeile.budget_reserviert_eur,
                zeile.budget_stufe,
                zeile.kill_switch,
                Jsonb(zeile.gesundheit),
                zeile.agenten_aktiv,
            ),
        )

    def upsert_agenten(self, user_id: str, zeilen: Sequence[AgentZeile]) -> None:
        self._viele(
            _AGENTEN_SQL,
            [
                (
                    user_id,
                    zeile.name,
                    zeile.titel,
                    zeile.beschreibung,
                    zeile.status,
                    zeile.aufgabenklasse,
                    zeile.aktuelle_aufgabe_id,
                    zeile.aktuelle_aufgabe,
                    zeile.offene_aufgaben,
                    zeile.heute_aufrufe,
                    zeile.heute_kosten_eur,
                    zeile.zuletzt_aktiv,
                )
                for zeile in zeilen
            ],
        )

    def upsert_aufgaben(self, user_id: str, zeilen: Sequence[AufgabenZeile]) -> None:
        self._viele(
            _AUFGABEN_SQL,
            [
                (
                    user_id,
                    zeile.id,
                    zeile.eltern_id,
                    zeile.agent,
                    zeile.status,
                    zeile.quelle,
                    zeile.eingabe,
                    zeile.erfolgskriterium,
                    zeile.ergebnis,
                    zeile.kosten_eur,
                    zeile.created_at,
                    zeile.updated_at,
                )
                for zeile in zeilen
            ],
        )

    def upsert_ereignisse(
        self, user_id: str, zeilen: Sequence[EreignisZeile]
    ) -> None:
        self._viele(
            _EREIGNISSE_SQL,
            [
                (
                    user_id,
                    zeile.aurora_id,
                    zeile.aufgabe_id,
                    zeile.created_at,
                    zeile.akteur or "",
                    zeile.art,
                    zeile.von_status,
                    zeile.zu_status,
                    zeile.detail,
                )
                for zeile in zeilen
            ],
        )

    def delete_aelter(self, user_id: str, grenze: datetime) -> int:
        aufgaben = self._aendern(
            "DELETE FROM aurora_aufgaben WHERE user_id = %s AND aktualisiert_am < %s",
            (user_id, grenze),
        )
        ereignisse = self._aendern(
            "DELETE FROM aurora_ereignisse WHERE user_id = %s AND zeitpunkt < %s",
            (user_id, grenze),
        )
        return aufgaben + ereignisse

    # -- Pull ----------------------------------------------------------
    def chat_neu(self, user_id: str, limit: int = 10) -> list[ChatZeile]:
        zeilen = self._ausfuehren(
            f"SELECT {_CHAT_SPALTEN} FROM aurora_chat "
            "WHERE user_id = %s AND rolle = 'nutzer' AND status = 'neu' "
            "ORDER BY erstellt_am LIMIT %s",
            (user_id, limit),
        )
        return [self._chat_zeile(zeile) for zeile in zeilen]

    def chat_verlauf(
        self, user_id: str, agent: str, vor_id: str, limit: int = 6
    ) -> list[ChatZeile]:
        zeilen = self._ausfuehren(
            f"SELECT {_CHAT_SPALTEN} FROM aurora_chat "
            "WHERE user_id = %s AND agent = %s AND id <> %s "
            "AND erstellt_am <= (SELECT erstellt_am FROM aurora_chat "
            "WHERE user_id = %s AND id = %s) "
            "ORDER BY erstellt_am DESC LIMIT %s",
            (user_id, agent, vor_id, user_id, vor_id, limit),
        )
        return [self._chat_zeile(zeile) for zeile in reversed(zeilen)]

    def chat_wartend(self, user_id: str, limit: int = 100) -> list[ChatZeile]:
        zeilen = self._ausfuehren(
            f"SELECT {_CHAT_SPALTEN} FROM aurora_chat "
            "WHERE user_id = %s AND rolle = 'nutzer' "
            "AND status IN ('angenommen', 'in_arbeit') "
            "AND aufgabe_id IS NOT NULL ORDER BY erstellt_am LIMIT %s",
            (user_id, limit),
        )
        return [self._chat_zeile(zeile) for zeile in zeilen]

    def chat_status_setzen(
        self,
        user_id: str,
        chat_id: str,
        status: str,
        aufgabe_id: str | None = None,
        fehler: str | None = None,
    ) -> None:
        del fehler  # Chatzeilen tragen keinen Fehlertext; der steht in der Systemzeile.
        self._ausfuehren(
            "UPDATE aurora_chat SET status = %s, aufgabe_id = COALESCE(%s, aufgabe_id) "
            "WHERE user_id = %s AND id = %s",
            (status, aufgabe_id, user_id, chat_id),
        )

    def chat_antwort_einfuegen(self, user_id: str, zeile: ChatZeile) -> None:
        self._ausfuehren(
            "INSERT INTO aurora_chat "
            "(user_id, id, agent, rolle, text, status, aufgabe_id, erstellt_am) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s) "
            "ON CONFLICT (user_id, id) DO NOTHING",
            (
                user_id,
                zeile.id,
                zeile.agent,
                zeile.rolle,
                zeile.text,
                zeile.status,
                zeile.aufgabe_id,
                zeile.created_at,
            ),
        )

    def auftraege_neu(self, user_id: str, limit: int = 10) -> list[AuftragZeile]:
        zeilen = self._ausfuehren(
            "SELECT id, agent, ziel, erfolgskriterium, status, aufgabe_id, "
            "fehler, erstellt_am FROM aurora_auftraege "
            "WHERE user_id = %s AND status = 'neu' ORDER BY erstellt_am LIMIT %s",
            (user_id, limit),
        )
        return [
            AuftragZeile(
                id=str(zeile[0]),
                agent=zeile[1],
                ziel=zeile[2],
                erfolgskriterium=zeile[3],
                status=zeile[4],
                aufgabe_id=str(zeile[5]) if zeile[5] is not None else None,
                fehler=zeile[6],
                created_at=zeile[7],
            )
            for zeile in zeilen
        ]

    def auftrag_status_setzen(
        self,
        user_id: str,
        auftrag_id: str,
        status: str,
        aufgabe_id: str | None = None,
        fehler: str | None = None,
    ) -> None:
        self._ausfuehren(
            "UPDATE aurora_auftraege SET status = %s, "
            "aufgabe_id = COALESCE(%s, aufgabe_id), fehler = %s "
            "WHERE user_id = %s AND id = %s",
            (status, aufgabe_id, fehler, user_id, auftrag_id),
        )

    # -- intern --------------------------------------------------------
    @staticmethod
    def _chat_zeile(zeile: Sequence[Any]) -> ChatZeile:
        return ChatZeile(
            id=str(zeile[0]),
            agent=zeile[1],
            rolle=zeile[2],
            text=zeile[3],
            status=zeile[4],
            aufgabe_id=str(zeile[5]) if zeile[5] is not None else None,
            created_at=zeile[6],
        )
