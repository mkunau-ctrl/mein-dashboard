"""Gemeinsame Basis aller Agenten (Etappe E7, T1).

Ein Agent führt genau eine Aufgabe aus. Er bekommt seinen Systemprompt,
sein Modellprofil und seine Grenzen aus ``agents/<name>/``, ruft **immer**
über den Router (nie mit einem Modellnamen) und liefert ein strukturiertes
``AgentResult`` zurück. Jeder Lauf schreibt ein Ereignis und – falls
vorhanden – einen Audit-Eintrag.

Rollenregeln (CEO, Research, Developer, QA …) sitzen in den Unterklassen
und werden vor dem Modellaufruf geprüft. Sie sind damit technisch wirksam und
hängen nicht davon ab, ob ein Prompt befolgt wird.
"""

from __future__ import annotations

import logging
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Any, Protocol

import yaml

from core.audit import AuditLogger
from core.event_bus import EventBus
from core.logging import redact
from core.model_router import (
    STATUS_OK,
    STATUS_PAUSIERT,
    ModelRequest,
    ModelResult,
    RouterError,
)
from core.money import cents_to_eur
from core.permission_manager import ActionClass, PermissionManager
from core.repository import Task, TaskEvent, TaskRepository, utc_now
from core.wissen import WissensQuelle, braucht_freigabe, warte_auf_freigabe

logger = logging.getLogger("aurora.agents")

ERLAUBTE_FELDER = frozenset(
    {
        "version",
        "agent",
        "beschreibung",
        "task_class",
        "complex_task_class",
        "model_profile",  # Übergang: wird noch gelesen, aber nicht mehr geschrieben
        "capabilities",
        "complex_task",
        "temperature",
        "limits",
    }
)
ERLAUBTE_LIMITS = frozenset({"max_output_tokens", "max_input_chars", "max_calls_per_run"})
ERLAUBTE_FAEHIGKEITEN = frozenset({"tools", "json", "vision", "streaming"})

#: Antworttexte werden dauerhaft, aber gekürzt und redigiert gespeichert.
MAX_ERGEBNIS_ZEICHEN = 20_000


class EmptyModelAnswer(Exception):
    """Das Modell lieferte keinen sichtbaren Text (z. B. alle Token als Denk-Token verbraucht)."""


class AgentRuleViolation(Exception):
    """Der Agent darf diese Aufgabe nicht ausführen (technische Rollenregel)."""


class ProductionChangeDenied(AgentRuleViolation):
    """Der Agent würde eine Produktionsänderung auslösen."""


class RouterLike(Protocol):
    """Schnittstelle des Modell-Routers (echter Router oder Fake in Tests)."""

    def complete(self, profile_name: str, request: ModelRequest) -> ModelResult: ...

    def complete_class(self, task_class: str, request: ModelRequest) -> ModelResult: ...


@dataclass(frozen=True, slots=True)
class AgentLimits:
    """Grenzen eines Agentenlaufs; zusätzlich gelten die Router-Grenzen."""

    max_output_tokens: int = 512
    max_input_chars: int = 20000
    max_calls_per_run: int = 1

    def __post_init__(self) -> None:
        if self.max_output_tokens <= 0:
            raise ValueError("max_output_tokens muss positiv sein")
        if self.max_input_chars <= 0:
            raise ValueError("max_input_chars muss positiv sein")
        if self.max_calls_per_run != 1:
            # Ein Lauf = ein Routeraufruf. Mehr wäre ein unkontrollierter Retry.
            raise ValueError("max_calls_per_run muss 1 sein")


@dataclass(frozen=True, slots=True)
class AgentConfig:
    """Statische Konfiguration aus ``agents/<name>/config.yaml``."""

    agent: str
    model_profile: str | None = None
    task_class: str | None = None
    complex_task_class: str | None = None
    capabilities: frozenset[str] = frozenset()
    complex_task: bool = False
    temperature: float | None = None
    limits: AgentLimits = field(default_factory=AgentLimits)

    def __post_init__(self) -> None:
        if not self.agent.strip():
            raise ValueError("agent darf nicht leer sein")
        for feld in ("model_profile", "task_class", "complex_task_class"):
            wert = getattr(self, feld)
            if wert is not None and not wert.strip():
                raise ValueError(f"{feld} darf nicht leer sein")
        if self.task_class is None and self.model_profile is None:
            raise ValueError("task_class (oder Übergangsweise model_profile) fehlt")
        unbekannt = set(self.capabilities) - ERLAUBTE_FAEHIGKEITEN
        if unbekannt:
            raise ValueError(f"Unbekannte Fähigkeiten: {sorted(unbekannt)}")
        if self.temperature is not None and not 0 <= self.temperature <= 2:
            raise ValueError("temperature muss zwischen 0 und 2 liegen")

    @property
    def aktive_klasse(self) -> str | None:
        """Klasse dieses Laufs; ``complex_task`` wählt die schwere Variante."""
        if self.complex_task and self.complex_task_class:
            return self.complex_task_class
        return self.task_class

    @property
    def routen_name(self) -> str:
        """Klasse (bevorzugt) oder Übergangs-Profil für Ereignisse/Audit."""
        name = self.aktive_klasse or self.model_profile
        assert name is not None  # __post_init__ erzwingt eins von beiden
        return name


@dataclass(frozen=True, slots=True)
class AgentResult:
    """Strukturiertes Ergebnis eines Agentenlaufs."""

    success: bool
    summary: str = ""
    data: Mapping[str, Any] = field(default_factory=dict)
    result_ref: str | None = None
    tokens: int = 0
    cost_eur: float = 0.0
    untrusted: bool = False
    error: str | None = None
    #: Kontrollierte Sperre (kein Fehlversuch, kein Retry), z. B. Sandbox nicht erreichbar.
    blocked: bool = False

    def to_outcome(self) -> Any:
        """Wandelt das Ergebnis in den ``AgentOutcome`` der Worker-Schleife."""
        from core.main import AgentOutcome

        detail = self.error or self.summary[:200]
        return AgentOutcome(
            success=self.success,
            detail=redact(detail),
            result_ref=self.result_ref,
            tokens=self.tokens,
            cost_eur=self.cost_eur,
            blocked=self.blocked,
        )


def _ist_text(wert: Any, feld: str) -> str:
    if not isinstance(wert, str) or not wert.strip():
        raise ValueError(f"{feld} muss ein nichtleerer Text sein")
    return wert.strip()


def _optionaler_text(wert: Any, feld: str) -> str | None:
    if wert is None:
        return None
    return _ist_text(wert, feld)


def _ganzzahl(wert: Any, feld: str) -> int:
    if isinstance(wert, bool) or not isinstance(wert, int) or wert <= 0:
        raise ValueError(f"{feld} muss eine positive Ganzzahl sein")
    return wert


def load_agent_config(pfad: str | Path) -> AgentConfig:
    """Lädt und validiert ``agents/<name>/config.yaml``."""
    datei = Path(pfad)
    with datei.open(encoding="utf-8") as handle:
        daten: Any = yaml.safe_load(handle)
    if not isinstance(daten, Mapping):
        raise ValueError("config.yaml muss ein Objekt enthalten")
    unbekannt = set(daten) - ERLAUBTE_FELDER
    if unbekannt:
        raise ValueError(f"Unbekannte Felder in config.yaml: {sorted(unbekannt)}")
    if daten.get("version") != 1:
        raise ValueError("config.yaml: version muss 1 sein")

    roh_limits = daten.get("limits") or {}
    if not isinstance(roh_limits, Mapping):
        raise ValueError("limits muss ein Objekt sein")
    if set(roh_limits) - ERLAUBTE_LIMITS:
        raise ValueError(
            f"Unbekannte Limits: {sorted(set(roh_limits) - ERLAUBTE_LIMITS)}"
        )
    limits = AgentLimits(
        max_output_tokens=_ganzzahl(
            roh_limits.get("max_output_tokens", 512), "limits.max_output_tokens"
        ),
        max_input_chars=_ganzzahl(
            roh_limits.get("max_input_chars", 20000), "limits.max_input_chars"
        ),
        max_calls_per_run=_ganzzahl(
            roh_limits.get("max_calls_per_run", 1), "limits.max_calls_per_run"
        ),
    )

    roh_faehigkeiten = daten.get("capabilities") or []
    if not isinstance(roh_faehigkeiten, list) or not all(
        isinstance(wert, str) for wert in roh_faehigkeiten
    ):
        raise ValueError("capabilities muss eine Textliste sein")

    complex_task = daten.get("complex_task", False)
    if not isinstance(complex_task, bool):
        raise ValueError("complex_task muss true oder false sein")
    temperature = daten.get("temperature")
    if temperature is not None and not isinstance(temperature, (int, float)):
        raise ValueError("temperature muss eine Zahl oder null sein")

    return AgentConfig(
        agent=_ist_text(daten.get("agent"), "agent"),
        model_profile=_optionaler_text(daten.get("model_profile"), "model_profile"),
        task_class=_optionaler_text(daten.get("task_class"), "task_class"),
        complex_task_class=_optionaler_text(
            daten.get("complex_task_class"), "complex_task_class"
        ),
        capabilities=frozenset(roh_faehigkeiten),
        complex_task=complex_task,
        temperature=float(temperature) if temperature is not None else None,
        limits=limits,
    )


class BaseAgent:
    """Führt eine Aufgabe über den Router aus und meldet das Ergebnis."""

    def __init__(
        self,
        *,
        name: str,
        system_prompt: str,
        config: AgentConfig,
        router: RouterLike,
        permissions: PermissionManager | None = None,
        repository: TaskRepository | None = None,
        bus: EventBus | None = None,
        audit: AuditLogger | None = None,
        clock: Callable[[], datetime] = utc_now,
        wissen: WissensQuelle | None = None,
        freigabe_warten_s: float = 300.0,
    ) -> None:
        if not name.strip():
            raise ValueError("name darf nicht leer sein")
        if config.agent != name:
            raise ValueError(f"config.agent {config.agent!r} passt nicht zu {name!r}")
        if not system_prompt.strip():
            raise ValueError("system_prompt darf nicht leer sein")
        self._name = name
        self._system_prompt = system_prompt.strip()
        self._config = config
        self._router = router
        self._permissions = permissions
        self._repository = repository
        self._bus = bus
        self._audit = audit
        self._clock = clock
        self._wissen = wissen
        self._freigabe_warten_s = freigabe_warten_s

    # -- Öffentlich ----------------------------------------------------
    @property
    def name(self) -> str:
        return self._name

    @property
    def config(self) -> AgentConfig:
        return self._config

    @property
    def permissions(self) -> PermissionManager | None:
        return self._permissions

    @property
    def identity(self) -> str:
        return f"agent:{self._name}"

    @classmethod
    def from_directory(
        cls,
        verzeichnis: str | Path,
        *,
        router: RouterLike,
        permissions_base_dir: str | Path | None = None,
        **kwargs: Any,
    ) -> BaseAgent:
        """Lädt Prompt, Konfiguration und Rechte aus ``agents/<name>/``."""
        basis = Path(verzeichnis)
        config = load_agent_config(basis / "config.yaml")
        prompt = (basis / "system_prompt.md").read_text(encoding="utf-8")
        permissions = None
        rechte_datei = basis / "permissions.yaml"
        if rechte_datei.is_file():
            wurzel = (
                Path(permissions_base_dir)
                if permissions_base_dir is not None
                else basis.resolve().parents[2]
            )
            permissions = PermissionManager.from_yaml(rechte_datei, base_dir=wurzel)
        return cls(
            name=config.agent,
            system_prompt=prompt,
            config=config,
            router=router,
            permissions=permissions,
            **kwargs,
        )

    def execute(
        self,
        task: Task,
        *,
        extra_messages: Sequence[Mapping[str, str]] = (),
    ) -> AgentResult:
        """Führt eine Aufgabe aus; Rollenverstöße und Routerfehler werden zu
        einem strukturierten Fehlerergebnis, nicht zu einer Ausnahme."""
        try:
            self._pruefe_aufgabe(task)
        except AgentRuleViolation as fehler:
            return self._fehler(task, fehler)

        inhalt = self._benutzerinhalt(task)
        if len(inhalt) > self._config.limits.max_input_chars:
            return self._fehler(
                task,
                AgentRuleViolation(
                    f"Eingabe zu lang: {len(inhalt)} Zeichen, erlaubt "
                    f"{self._config.limits.max_input_chars}"
                ),
            )

        sperre = self._freigabe_pruefen(task, inhalt)
        if sperre is not None:
            return sperre
        nachrichten = [
            {"role": "system", "content": self._system_prompt},
            *self._wissens_nachrichten(task, inhalt),
            *extra_messages,
            *self._zusatz_nachrichten(task),
            {"role": "user", "content": inhalt},
        ]
        # Eine Aufgabe darf für ihren Lauf eine andere Klasse mitgeben.
        klasse = getattr(task, "task_class", None) or self._config.aktive_klasse
        request = ModelRequest(
            messages=nachrichten,
            capabilities=self._config.capabilities,
            max_output_tokens=self._config.limits.max_output_tokens,
            complex_task=self._config.complex_task,
            task_id=task.id,
            agent_identity=self.identity,
            temperature=self._config.temperature,
            task_class=klasse,
        )
        try:
            if klasse is not None:
                antwort = self._router.complete_class(klasse, request)
            else:
                assert self._config.model_profile is not None
                antwort = self._router.complete(self._config.model_profile, request)
        except RouterError as fehler:
            return self._fehler(task, fehler)

        if antwort.status != STATUS_OK:
            # Kein Fehler, aber auch kein Modelltext: ``pausiert``/``manuell``.
            return self._ohne_antwort(task, antwort)

        if getattr(antwort, "leer", False):
            # Gemessen im Echtlauf: Denk-Modelle können das gesamte Ausgabelimit verbrauchen
            # und nichts Sichtbares liefern. Das darf nie als Erfolg gelten.
            return self._fehler(task, EmptyModelAnswer("leere Modellantwort"))

        ergebnis = AgentResult(
            success=True,
            summary=antwort.content,
            tokens=antwort.tokens_in + antwort.tokens_out,
            cost_eur=float(cents_to_eur(antwort.cost_cents)),
            data={"klasse": self._config.routen_name},
        )
        ergebnis = self._ergebnis_anreichern(ergebnis, task)
        self._melde(task, ergebnis)
        self._audit_eintrag(task, ergebnis)
        return ergebnis

    def run(self, task: Task) -> Any:
        """Worker-Schnittstelle (``AgentRunner``): eine Aufgabe, ein Ergebnis."""
        return self.execute(task).to_outcome()

    def check_action(
        self,
        action: ActionClass | str,
        *,
        resource: str | None = None,
        tool: str | None = None,
    ) -> Path | None:
        """Prüft eine Aktion gegen die eigenen Rechte (Core entscheidet)."""
        if self._permissions is None:
            raise AgentRuleViolation("Für diesen Agenten sind keine Rechte geladen")
        return self._permissions.check(
            self.identity, action, resource=resource, tool=tool
        )

    # -- Profil, Wissen, Freigabe (Dashboard) -------------------------
    def _wissens_nachrichten(self, task: Task, inhalt: str) -> list[dict[str, str]]:
        if self._wissen is None:
            return []
        kontext = self._wissen.lade(self._name, inhalt)
        if kontext.titel or kontext.spezialist:
            detail = redact(
                f"spezialist={kontext.spezialist or '-'} wissen={'; '.join(kontext.titel)[:150] or '-'}"
            )[:200]
            self._ereignis(task, "wissen_geladen", detail)
        return kontext.nachrichten

    def _freigabe_pruefen(self, task: Task, inhalt: str) -> AgentResult | None:
        """Hält an, wenn der Auftrag zu ``freigabe_noetig`` passt, bis Mark entscheidet."""
        if self._wissen is None:
            return None
        profil = self._wissen.profile().get(self._name)
        grund = braucht_freigabe(profil, inhalt) if profil is not None else None
        if grund is None:
            return None
        try:
            freigabe_id = self._wissen.fordere_freigabe(self._name, grund, inhalt)
            self._ereignis(task, "freigabe_angefragt", redact(grund)[:200])
            entscheidung = warte_auf_freigabe(
                self._wissen, freigabe_id, timeout_s=self._freigabe_warten_s
            )
        except Exception as fehler:  # noqa: BLE001 – ohne Freigabe-Weg lieber anhalten
            logger.warning("Freigabe nicht möglich: %s", type(fehler).__name__)
            entscheidung = "offen"
        if entscheidung == "ja":
            self._ereignis(task, "freigabe_erteilt", redact(grund)[:200])
            return None
        name = "FreigabeAbgelehnt" if entscheidung == "nein" else "FreigabeAusstehend"
        ergebnis = AgentResult(
            success=False,
            summary="abgelehnt" if entscheidung == "nein" else "wartet auf Freigabe",
            error=name,
            data={"klasse": self._config.routen_name, "freigabe": entscheidung},
        )
        self._melde(task, ergebnis)
        self._audit_eintrag(task, ergebnis)
        return ergebnis

    def _ereignis(self, task: Task, art: str, detail: str) -> None:
        event = TaskEvent(
            task_id=task.id, event_type=art, actor=self.identity, detail=detail, created_at=self._clock()
        )
        try:
            if self._bus is not None:
                self._bus.publish(event)
            elif self._repository is not None:
                self._repository.add_event(event)
        except Exception as exc:  # noqa: BLE001 – Spur darf den Lauf nicht kippen
            logger.warning("Ereignis für %s gescheitert: %s", task.id, type(exc).__name__)

    # -- Haken für Rollen ---------------------------------------------
    def _pruefe_aufgabe(self, task: Task) -> None:
        """Rollenregel vor dem Modellaufruf; Standard: keine Zusatzregel."""

    def _zusatz_nachrichten(self, task: Task) -> Sequence[Mapping[str, str]]:
        return ()

    def _ergebnis_anreichern(self, ergebnis: AgentResult, task: Task) -> AgentResult:
        return ergebnis

    # -- intern --------------------------------------------------------
    def _benutzerinhalt(self, task: Task) -> str:
        text = task.input_text.strip()
        if task.success_criteria.strip():
            text = f"{text}\n\nErfolgskriterium: {task.success_criteria.strip()}"
        return text

    def _fehler(self, task: Task, fehler: BaseException) -> AgentResult:
        name = type(fehler).__name__
        logger.warning("Agent %s: %s", self._name, name)
        ergebnis = AgentResult(
            success=False,
            error=name,
            data={"klasse": self._config.routen_name},
        )
        self._melde(task, ergebnis)
        self._audit_eintrag(task, ergebnis)
        return ergebnis

    def _ohne_antwort(self, task: Task, antwort: ModelResult) -> AgentResult:
        """Router hat ohne Aufruf entschieden (``pausiert``/``manuell``)."""
        pausiert = antwort.status == STATUS_PAUSIERT
        ergebnis = AgentResult(
            success=False,
            summary="pausiert" if pausiert else "manuell erforderlich",
            error="Pausiert" if pausiert else "ManuellErforderlich",
            data={"klasse": self._config.routen_name, "status": antwort.status},
        )
        self._melde(task, ergebnis)
        self._audit_eintrag(task, ergebnis)
        return ergebnis

    def _melde(self, task: Task, ergebnis: AgentResult) -> None:
        jetzt = self._clock()
        detail = redact(f"erfolg={ergebnis.success} fehler={ergebnis.error or '-'}")[:200]
        ereignisse = [
            TaskEvent(
                task_id=task.id,
                event_type="agent_result",
                actor=self.identity,
                detail=detail,
                created_at=jetzt,
            )
        ]
        ausgabe = redact(ergebnis.summary)[:MAX_ERGEBNIS_ZEICHEN]
        if ausgabe.strip():
            ereignisse.append(
                TaskEvent(
                    task_id=task.id,
                    event_type="agent_output",
                    actor=self.identity,
                    detail=ausgabe,
                    created_at=jetzt,
                )
            )
        for event in ereignisse:
            try:
                if self._bus is not None:
                    self._bus.publish(event)
                elif self._repository is not None:
                    self._repository.add_event(event)
            except Exception as exc:  # noqa: BLE001 – Ereignis darf den Lauf nicht kippen
                logger.warning(
                    "Ereignis für %s gescheitert: %s", task.id, type(exc).__name__
                )

    def _audit_eintrag(self, task: Task, ergebnis: AgentResult) -> None:
        if self._audit is None:
            return
        try:
            self._audit.record(
                self.identity,
                "agent_run",
                target=task.id,
                result="erfolg" if ergebnis.success else "fehler",
                detail={
                    "klasse": self._config.routen_name,
                    "tokens": ergebnis.tokens,
                    "fehler": ergebnis.error,
                },
                now=self._clock(),
            )
        except Exception as exc:  # noqa: BLE001 – Audit darf den Lauf nicht kippen
            logger.warning("Audit für %s gescheitert: %s", task.id, type(exc).__name__)


__all__ = [
    "AgentConfig",
    "AgentLimits",
    "AgentResult",
    "AgentRuleViolation",
    "BaseAgent",
    "ProductionChangeDenied",
    "RouterLike",
    "load_agent_config",
]
