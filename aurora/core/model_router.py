"""Modell-Router mit Free-zuerst, Budget, Fallback und Logging (E5, T3).

Regeln aus Master-Prompt 6.4 setzt dieser Router technisch durch:

* Einfache Aufgaben: Free-Modell zuerst; komplexe: bezahltes Profil zuerst.
* Bei Free-Limit, Providerfehler oder fehlender/unverifizierter Fähigkeit
  wird das konfigurierte bezahlte Profil versucht, sofern das Budget reicht.
* Reicht das Budget nicht, wird die Aufgabe mit
  ``QUEUED_WAITING_FOR_MODEL`` blockiert – das Limit wird nie umgangen.
* Vor jedem bezahlten Aufruf wird atomar reserviert, danach abgerechnet oder
  freigegeben; höchstens die konfigurierte Zahl paralleler bezahlter Aufrufe.
* Wiederholungen sind begrenzt (Backoff mit Jitter), nie endlos.
* Jeder Aufruf landet in ``model_calls`` (Anbieter, Modell, Token, Kosten,
  Dauer, Fallback-Grund). Provider-Antworten werden als untrusted gehüllt.
* Fehlermeldungen werden redigiert; Schlüssel erscheinen nie im Text.
"""

from __future__ import annotations

import logging
import time
from collections.abc import Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, replace
from datetime import datetime
from typing import Any

from core.budget_manager import BudgetError, BudgetManager
from core.budget_repository import BudgetRepository, ModelCall, Reservation, utc_now
from core.logging import redact
from core.money import cents_to_eur
from core.permission_manager import ActionClass, PermissionDenied, PermissionManager
from core.task_manager import TaskManager
from gateway.fallback import (
    BackoffPolicy,
    FreeCallLimiter,
    PaidCallGate,
    fehlerart,
    ist_wiederholbar,
)
from gateway.model_catalog import (
    DENKEN_PARAMETER,
    DENKEN_STANDARD,
    Aufgabenklasse,
    CatalogError,
    CatalogModel,
    ModelConfig,
)
from gateway.pricing import Pricing, PricingError
from gateway.providers import (
    ChatProvider,
    ChatRequest,
    ChatResponse,
    ProviderError,
    ProviderNotConfiguredError,
)

logger = logging.getLogger("aurora.router")

WAITING_FOR_MODEL_REASON = "QUEUED_WAITING_FOR_MODEL"
MANUAL_REQUIRED_REASON = "MANUAL_REQUIRED"

# Ergebnisstatus ohne Modellaufruf (kein Fehler, keine Kosten).
STATUS_OK = "ok"
STATUS_PAUSIERT = "pausiert"
STATUS_MANUELL = "manuell"


class RouterError(Exception):
    """Oberklasse aller Router-Fehler (Texte sind redigiert)."""


class InputLimitError(RouterError):
    """Eingabe oder angeforderte Ausgabe überschreitet die konfigurierte Grenze."""


class NoModelAvailableError(RouterError):
    """Kein Katalogmodell erfüllt Profil, Fähigkeiten und Ausgabegrenze."""


class UnknownTaskClassError(RouterError):
    """Die verlangte Aufgabenklasse steht nicht in ``routing.aufgabenklassen``."""


class BudgetUnavailableError(RouterError):
    """Budget erlaubt keinen bezahlten Aufruf; Aufgabe wurde blockiert."""


class AllProvidersFailedError(RouterError):
    """Alle Kandidaten sind nach begrenzten Wiederholungen gescheitert."""


class SpendNotAllowedError(RouterError):
    """Der Agent darf laut ``permission_manager`` kein Geld ausgeben."""


@dataclass(frozen=True, slots=True)
class ModelRequest:
    """Eine Anfrage an den Router (ohne Modell-ID – die wählt das Profil)."""

    messages: Sequence[Mapping[str, str]]
    capabilities: frozenset[str] = frozenset()
    max_output_tokens: int | None = None
    complex_task: bool = False
    urgent: bool = False
    task_id: str | None = None
    agent_run_id: str | None = None
    agent_identity: str | None = None
    temperature: float | None = None
    json_mode: bool = False
    task_class: str | None = None
    #: Denk-Aufwand (``aus``/``niedrig``/``standard``); ``complete_class``
    #: übernimmt den Wert aus der Aufgabenklasse.
    denken: str = DENKEN_STANDARD


@dataclass(frozen=True, slots=True)
class ModelResult:
    """Ergebnis eines Router-Aufrufs (auch ohne Aufruf bei ``pausiert``/``manuell``)."""

    provider: str
    model_id: str
    content: str  # bereits als untrusted gehüllt
    tokens_in: int
    tokens_out: int
    tokens_cache: int
    cost_cents: int
    fallback_reason: str | None
    attempts: int
    duration_ms: int
    status: str = STATUS_OK
    #: ``True``, wenn das Modell keinen sichtbaren Text lieferte (``content`` ist wegen der
    #: untrusted-Hülle nie leer, deshalb steht die Prüfung auf dem Rohtext hier).
    leer: bool = False


class _ModellFehlgeschlagen(Exception):
    """Interner Marker: dieser Kandidat ist endgültig gescheitert."""

    def __init__(self, fehler: BaseException) -> None:
        super().__init__(type(fehler).__name__)
        self.fehler = fehler


def _forderungen(klasse: Aufgabenklasse, request: ModelRequest) -> tuple[str, ...]:
    """Fähigkeiten der Klasse und der Anfrage, ohne Doppelungen."""
    return tuple(dict.fromkeys((*klasse.braucht, *sorted(request.capabilities))))


def _mit_ausgabelimit(
    kandidaten: Iterable[CatalogModel], explizit: int | None
) -> list[CatalogModel]:
    modelle = list(kandidaten)
    if explizit is None:
        return modelle
    return [modell for modell in modelle if modell.max_output_tokens >= explizit]


class ModelRouter:
    """Wählt Modelle, setzt Budget und Fallback durch und protokolliert Aufrufe."""

    def __init__(
        self,
        config: ModelConfig,
        providers: Mapping[str, ChatProvider],
        budget_store: BudgetRepository,
        budget_manager: BudgetManager,
        *,
        pricing: Pricing | None = None,
        task_manager: TaskManager | None = None,
        permission_manager: PermissionManager | None = None,
        free_limiter: FreeCallLimiter | None = None,
        paid_gate: PaidCallGate | None = None,
        clock: Callable[[], datetime] = utc_now,
        sleep: Callable[[float], None] = time.sleep,
        monotonic: Callable[[], float] = time.monotonic,
        random_func: Callable[[], float] | None = None,
    ) -> None:
        self._config = config
        self._providers = dict(providers)
        self._store = budget_store
        self._budget = budget_manager
        self._pricing = pricing or Pricing.load()
        self._tasks: TaskManager | None = task_manager
        self._permissions = permission_manager
        self._free = free_limiter or FreeCallLimiter(
            config.routing.free_limit_per_minute,
            config.routing.free_limit_per_day,
            clock=clock,
        )
        self._paid_gate = paid_gate or PaidCallGate(config.routing.max_parallel_paid)
        self._clock = clock
        self._sleep = sleep
        self._monotonic = monotonic
        backoff_kwargs: dict[str, Any] = {
            "basis_s": config.routing.backoff_basis_s,
            "maximum_s": config.routing.backoff_max_s,
            "attempts": config.routing.backoff_attempts,
            "jitter": config.routing.backoff_jitter,
        }
        if random_func is not None:
            backoff_kwargs["random_func"] = random_func
        self._backoff = BackoffPolicy(**backoff_kwargs)

    # -- Öffentlich ----------------------------------------------------
    def complete_class(self, task_class: str, request: ModelRequest) -> ModelResult:
        """Führt die Anfrage nach der Aufgabenklasse aus (Master-Prompt 2.1).

        Regeln: Free nur mit bestandenem Minimaltest; sonst Fallback ohne
        einen einzigen Free-Versuch. Bezahlte erste Wahl ohne Free-Versuch.
        ``pausieren``/``manuell`` rufen nie ein Modell auf, sondern blockieren
        die Aufgabe (kein Fehler, keine Kosten).
        """
        try:
            klasse = self._config.aufgabenklasse(task_class)
        except CatalogError as fehler:
            raise UnknownTaskClassError(str(fehler)) from fehler

        request = replace(
            request, task_class=task_class, denken=klasse.denken
        )
        explizit, global_max = self._validate(request)
        requires = _forderungen(klasse, request)

        if self._config.profil_ist_frei(klasse.erste_wahl):
            verifiziert = self._config.verifizierte_freie(
                klasse.erste_wahl, requires=requires
            )
            verifiziert = _mit_ausgabelimit(verifiziert, explizit)
            if not verifiziert:
                # Regel 2: kein einziger Free-Versuch.
                return self._fallback(
                    klasse,
                    request,
                    requires,
                    explizit,
                    global_max,
                    grund="free_unverified_skip",
                )
            ergebnis, letzter_fehler = self._versuche_kette(
                verifiziert, request, explizit, global_max, grund="free_primary"
            )
            if ergebnis is not None:
                return ergebnis
            return self._fallback(
                klasse,
                request,
                requires,
                explizit,
                global_max,
                grund="fallback_after_error",
                letzter_fehler=letzter_fehler,
            )

        # Regel 4: bezahlte erste Wahl, kein Free-Versuch.
        erste = _mit_ausgabelimit(
            self._config.candidates(klasse.erste_wahl, requires=requires), explizit
        )
        if not erste:
            self._blockiere_aufgabe(request.task_id)
            raise NoModelAvailableError(
                f"Kein Modell in Profil {klasse.erste_wahl!r} für "
                f"Aufgabenklasse {klasse.name!r}"
            )
        ergebnis, letzter_fehler = self._versuche_kette(
            erste, request, explizit, global_max, grund="paid_primary"
        )
        if ergebnis is not None:
            return ergebnis
        return self._fallback(
            klasse,
            request,
            requires,
            explizit,
            global_max,
            grund="fallback_after_error",
            letzter_fehler=letzter_fehler,
        )

    def complete(self, profile_name: str, request: ModelRequest) -> ModelResult:
        """Führt die Anfrage über das Profil aus (Free zuerst bzw. bezahlt zuerst)."""
        explizit, global_max = self._validate(request)
        kandidaten = self._kandidaten(profile_name, request, explizit, global_max)
        if not kandidaten:
            self._blockiere_aufgabe(request.task_id)
            raise NoModelAvailableError(
                f"Kein Modell für Profil {profile_name!r} mit Fähigkeiten "
                f"{sorted(request.capabilities)} und Ausgabe {global_max} Token"
            )

        grund = self._startgrund(profile_name, request)
        letzter_fehler: BaseException | None = None
        for modell in kandidaten:
            provider = self._provider_fuer(modell)
            max_output = (
                explizit if explizit is not None else min(global_max, modell.max_output_tokens)
            )
            if modell.is_free:
                if not self._free.try_acquire():
                    grund = "free_limit"
                    continue
                try:
                    return self._free_aufruf(
                        modell, provider, request, max_output, grund
                    )
                except _ModellFehlgeschlagen as fehler:
                    letzter_fehler = fehler.fehler
                    grund = "free_error"
                    continue

            try:
                return self._bezahlter_aufruf(
                    modell, provider, request, max_output, grund
                )
            except _ModellFehlgeschlagen as fehler:
                letzter_fehler = fehler.fehler
                grund = "paid_error"
                continue

        text = "Alle Kandidaten fehlgeschlagen"
        if letzter_fehler is not None:
            text = f"{text}: {type(letzter_fehler).__name__}"
        raise AllProvidersFailedError(redact(text)) from letzter_fehler

    # -- Klassen-Fallback ----------------------------------------------
    def _fallback(
        self,
        klasse: Aufgabenklasse,
        request: ModelRequest,
        requires: Iterable[str],
        explizit: int | None,
        global_max: int,
        *,
        grund: str,
        letzter_fehler: BaseException | None = None,
    ) -> ModelResult:
        """Regel 5: ``pausieren``/``manuell`` rufen nie ein Modell auf."""
        if klasse.pausiert:
            self._blockiere_aufgabe(
                request.task_id, reason=WAITING_FOR_MODEL_REASON
            )
            return self._ohne_aufruf(klasse, request, STATUS_PAUSIERT, "paused")
        if klasse.manuell:
            self._blockiere_aufgabe(request.task_id, reason=MANUAL_REQUIRED_REASON)
            return self._ohne_aufruf(klasse, request, STATUS_MANUELL, "manual")

        ausweich = klasse.fallback_profil
        assert ausweich is not None  # pausieren/manuell sind oben behandelt
        kandidaten = _mit_ausgabelimit(
            self._config.candidates(ausweich, requires=requires), explizit
        )
        # Auch im Fallback gilt: Free nur verifiziert.
        freie = [m for m in kandidaten if m.is_free and m.minimaltest_ok]
        bezahlte = [m for m in kandidaten if not m.is_free]
        kandidaten = freie + bezahlte
        if not kandidaten:
            self._blockiere_aufgabe(request.task_id)
            raise NoModelAvailableError(
                f"Kein Modell im Fallback-Profil {ausweich!r} für "
                f"Aufgabenklasse {klasse.name!r}"
            )

        ergebnis, fehler = self._versuche_kette(
            kandidaten, request, explizit, global_max, grund=grund
        )
        if ergebnis is not None:
            return ergebnis
        text = f"Alle Kandidaten fehlgeschlagen (Klasse {klasse.name})"
        fehler = fehler or letzter_fehler
        if fehler is not None:
            text = f"{text}: {type(fehler).__name__}"
        raise AllProvidersFailedError(redact(text)) from fehler

    def _versuche_kette(
        self,
        kandidaten: Sequence[CatalogModel],
        request: ModelRequest,
        explizit: int | None,
        global_max: int,
        *,
        grund: str,
    ) -> tuple[ModelResult | None, BaseException | None]:
        """Versucht die Kandidaten der Reihe nach; Budgetfehler bleiben Fehler."""
        letzter_fehler: BaseException | None = None
        for modell in kandidaten:
            provider = self._provider_fuer(modell)
            max_output = (
                explizit if explizit is not None else min(global_max, modell.max_output_tokens)
            )
            if modell.is_free:
                if not self._free.try_acquire():
                    continue
                try:
                    return (
                        self._free_aufruf(
                            modell, provider, request, max_output, grund
                        ),
                        None,
                    )
                except _ModellFehlgeschlagen as fehler:
                    letzter_fehler = fehler.fehler
                    continue
            try:
                return (
                    self._bezahlter_aufruf(
                        modell, provider, request, max_output, grund
                    ),
                    None,
                )
            except _ModellFehlgeschlagen as fehler:
                letzter_fehler = fehler.fehler
                continue
        return None, letzter_fehler

    def _ohne_aufruf(
        self,
        klasse: Aufgabenklasse,
        request: ModelRequest,
        status: str,
        grund: str,
    ) -> ModelResult:
        """Ergebnis ohne Modellaufruf und ohne Kosten (``pausiert``/``manuell``)."""
        logger.info(
            "Kein Modellaufruf klasse=%s task=%s grund=%s",
            klasse.name,
            request.task_id,
            grund,
        )
        return ModelResult(
            provider="",
            model_id="",
            content="",
            tokens_in=0,
            tokens_out=0,
            tokens_cache=0,
            cost_cents=0,
            fallback_reason=grund,
            attempts=0,
            duration_ms=0,
            status=status,
        )

    # -- Validierung ---------------------------------------------------
    def _validate(self, request: ModelRequest) -> tuple[int | None, int]:
        if not request.messages:
            raise InputLimitError("Mindestens eine Nachricht ist nötig")
        zeichen = 0
        for nachricht in request.messages:
            role = nachricht.get("role")
            content = nachricht.get("content")
            if not isinstance(role, str) or not isinstance(content, str):
                raise InputLimitError("Jede Nachricht braucht role und content als Text")
            zeichen += len(content)
        routing = self._config.routing
        if zeichen > routing.max_input_chars_per_task:
            raise InputLimitError(
                f"Eingabe zu lang: {zeichen} Zeichen, erlaubt "
                f"{routing.max_input_chars_per_task}"
            )
        token = (zeichen + routing.chars_per_token - 1) // routing.chars_per_token
        if token > routing.max_input_tokens_per_task:
            raise InputLimitError(
                f"Eingabe zu lang: ca. {token} Token, erlaubt "
                f"{routing.max_input_tokens_per_task}"
            )
        global_max = routing.max_output_tokens_per_task
        if request.max_output_tokens is not None:
            if request.max_output_tokens <= 0:
                raise InputLimitError("max_output_tokens muss positiv sein")
            if request.max_output_tokens > global_max:
                raise InputLimitError(
                    f"max_output_tokens {request.max_output_tokens} über Grenze {global_max}"
                )
            return request.max_output_tokens, global_max
        return None, global_max

    def _kandidaten(
        self,
        profile_name: str,
        request: ModelRequest,
        explizit: int | None,
        global_max: int,
    ) -> list[CatalogModel]:
        kette = self._config.candidate_chain(
            profile_name,
            requires=request.capabilities,
            complex_task=request.complex_task,
        )
        if explizit is None:
            return kette
        return [modell for modell in kette if modell.max_output_tokens >= explizit]

    def _startgrund(self, profile_name: str, request: ModelRequest) -> str:
        if request.capabilities:
            eigene = self._config.candidates(
                profile_name, requires=request.capabilities
            )
            if not eigene:
                return "capability_missing"
        if request.complex_task:
            return "paid_primary"
        if self._config.profil_ist_frei(profile_name) and not (
            self._config.verifizierte_freie(
                profile_name, requires=request.capabilities
            )
        ):
            # Regel 2: kein Free-Versuch ohne bestandenen Minimaltest.
            return "free_unverified_skip"
        return "free_primary"

    def _provider_fuer(self, modell: CatalogModel) -> ChatProvider:
        provider = self._providers.get(modell.provider)
        if provider is None:
            raise ProviderNotConfiguredError(
                f"Für Anbieter {modell.provider!r} ist kein Provider gebaut"
            )
        return provider

    # -- Aufrufe -------------------------------------------------------
    def _free_aufruf(
        self,
        modell: CatalogModel,
        provider: ChatProvider,
        request: ModelRequest,
        max_output: int,
        grund: str,
    ) -> ModelResult:
        attempts = 0
        for versuch in range(1, self._backoff.attempts + 1):
            attempts += 1
            start = self._monotonic()
            try:
                antwort = provider.complete(
                    self._chat_request(modell, request, max_output)
                )
            except Exception as fehler:  # noqa: BLE001 – Provider-Fehler bewusst breit
                dauer = self._dauer_ms(start)
                self._logge_aufruf(
                    modell, request, None, 0, dauer, f"{grund}:{fehlerart(fehler)}"
                )
                if ist_wiederholbar(fehler) and versuch < self._backoff.attempts:
                    self._sleep(self._backoff.delay(versuch))
                    continue
                raise _ModellFehlgeschlagen(fehler) from fehler

            dauer = self._dauer_ms(start)
            self._logge_aufruf(modell, request, antwort, 0, dauer, grund)
            return self._ergebnis(antwort, 0, grund, attempts, dauer)

        raise _ModellFehlgeschlagen(ProviderError("Free-Aufruf ohne Ergebnis"))

    def _bezahlter_aufruf(
        self,
        modell: CatalogModel,
        provider: ChatProvider,
        request: ModelRequest,
        max_output: int,
        grund: str,
    ) -> ModelResult:
        self._pruefe_spend(request, modell.id)
        max_cost_cents = self._max_kosten_cents(request, modell.id, max_output)
        with self._paid_gate.slot():
            versuch_reservierung: Reservation | None = None
            try:
                versuch_reservierung = self._budget.reserve(
                    request.task_id,
                    cents_to_eur(max_cost_cents),
                    dringend=request.urgent,
                )
            except BudgetError as fehler:
                self._blockiere_aufgabe(request.task_id)
                raise BudgetUnavailableError(
                    f"Budget erschöpft: {redact(str(fehler))}"
                ) from fehler

            attempts = 0
            letzter_fehler: BaseException | None = None
            for versuch in range(1, self._backoff.attempts + 1):
                attempts += 1
                start = self._monotonic()
                try:
                    antwort = provider.complete(
                        self._chat_request(modell, request, max_output)
                    )
                except Exception as fehler:  # noqa: BLE001 – Provider-Fehler bewusst breit
                    letzter_fehler = fehler
                    dauer = self._dauer_ms(start)
                    self._logge_aufruf(
                        modell, request, None, 0, dauer, f"{grund}:{fehlerart(fehler)}"
                    )
                    if ist_wiederholbar(fehler) and versuch < self._backoff.attempts:
                        self._sleep(self._backoff.delay(versuch))
                        continue
                    break

                dauer = self._dauer_ms(start)
                kosten = self._ist_kosten_cents(antwort, modell.id)
                self._budget.settle(versuch_reservierung, cents_to_eur(kosten))
                self._logge_aufruf(modell, request, antwort, kosten, dauer, grund)
                return self._ergebnis(antwort, kosten, grund, attempts, dauer)

            self._budget.release(versuch_reservierung)
            assert letzter_fehler is not None  # Schleife endet nur mit Fehler
            raise _ModellFehlgeschlagen(letzter_fehler) from letzter_fehler

    # -- Hilfen --------------------------------------------------------
    def _chat_request(
        self, modell: CatalogModel, request: ModelRequest, max_output: int
    ) -> ChatRequest:
        return ChatRequest(
            model_id=modell.id,
            messages=request.messages,
            max_output_tokens=max_output,
            temperature=request.temperature,
            json_mode=request.json_mode,
            reasoning=self._reasoning_fuer(modell, request),
        )

    def _reasoning_fuer(
        self, modell: CatalogModel, request: ModelRequest
    ) -> dict[str, Any] | None:
        """Denk-Parameter nur für Modelle, die ihn vertragen (Regel 3)."""
        if not modell.supports_reasoning_control:
            return None
        try:
            vorlage = DENKEN_PARAMETER[request.denken]
        except KeyError as fehler:
            raise RouterError(
                f"Unbekannter Denk-Aufwand: {request.denken!r}"
            ) from fehler
        return None if vorlage is None else dict(vorlage)

    def _ergebnis(
        self,
        antwort: ChatResponse,
        kosten_cents: int,
        grund: str,
        attempts: int,
        dauer_ms: int,
    ) -> ModelResult:
        return ModelResult(
            provider=antwort.provider,
            model_id=antwort.model_id,
            content=antwort.wrapped_content(),
            leer=not (antwort.content or "").strip(),
            tokens_in=antwort.tokens_in,
            tokens_out=antwort.tokens_out,
            tokens_cache=antwort.tokens_cache,
            cost_cents=kosten_cents,
            fallback_reason=grund,
            attempts=attempts,
            duration_ms=dauer_ms,
        )

    def _max_kosten_cents(
        self, request: ModelRequest, model_id: str, max_output: int
    ) -> int:
        zeichen = sum(len(nachricht.get("content", "")) for nachricht in request.messages)
        token = (zeichen + self._config.routing.chars_per_token - 1) // self._config.routing.chars_per_token
        try:
            return self._pricing.cost_cents(
                model_id, tokens_in=token, tokens_out=max_output
            )
        except PricingError as fehler:
            raise RouterError(redact(str(fehler))) from fehler

    def _ist_kosten_cents(self, antwort: ChatResponse, model_id: str) -> int:
        try:
            return self._pricing.cost_cents(
                model_id,
                tokens_in=antwort.tokens_in,
                tokens_out=antwort.tokens_out,
                tokens_cache=antwort.tokens_cache,
            )
        except PricingError as fehler:
            raise RouterError(redact(str(fehler))) from fehler

    def _dauer_ms(self, start: float) -> int:
        return max(0, int((self._monotonic() - start) * 1000))

    def _logge_aufruf(
        self,
        modell: CatalogModel,
        request: ModelRequest,
        antwort: ChatResponse | None,
        kosten_cents: int,
        dauer_ms: int,
        grund: str,
    ) -> None:
        aufruf = ModelCall(
            provider=modell.provider,
            model_id=modell.id,
            task_id=request.task_id,
            agent_run_id=request.agent_run_id,
            tokens_in=antwort.tokens_in if antwort else 0,
            tokens_out=antwort.tokens_out if antwort else 0,
            tokens_cache=antwort.tokens_cache if antwort else 0,
            cost_cents=kosten_cents,
            duration_ms=dauer_ms,
            fallback_reason=grund,
            task_class=request.task_class,
            created_at=self._clock(),
        )
        self._store.add_model_call(aufruf)
        logger.info(
            "Modellaufruf klasse=%s provider=%s modell=%s task=%s kosten_cent=%s "
            "dauer_ms=%s grund=%s",
            request.task_class,
            modell.provider,
            modell.id,
            request.task_id,
            kosten_cents,
            dauer_ms,
            grund,
        )

    def _pruefe_spend(self, request: ModelRequest, model_id: str) -> None:
        """Bezahlte Aufrufe brauchen die Aktionsklasse ``spend`` (E4)."""
        if self._permissions is None or request.agent_identity is None:
            return
        try:
            self._permissions.check(
                request.agent_identity,
                ActionClass.SPEND,
                resource=model_id,
            )
        except PermissionDenied as fehler:
            raise SpendNotAllowedError(redact(str(fehler))) from fehler

    def _blockiere_aufgabe(
        self, task_id: str | None, *, reason: str = WAITING_FOR_MODEL_REASON
    ) -> None:
        """Blockiert die Aufgabe, wenn ein Task-Manager vorhanden ist.

        Ein fehlender oder bereits beendeter Task ist kein Grund, die
        Budgetsperre zu verschweigen; der Fehler bleibt bestehen.
        """
        if task_id is None or self._tasks is None:
            return
        try:
            self._tasks.block(task_id, reason=reason, actor="router")
        except (KeyError, ValueError):
            logger.warning("Aufgabe %s konnte nicht blockiert werden", task_id)


__all__ = [
    "AllProvidersFailedError",
    "BudgetUnavailableError",
    "InputLimitError",
    "MANUAL_REQUIRED_REASON",
    "ModelRequest",
    "ModelResult",
    "ModelRouter",
    "NoModelAvailableError",
    "RouterError",
    "STATUS_MANUELL",
    "STATUS_OK",
    "STATUS_PAUSIERT",
    "SpendNotAllowedError",
    "UnknownTaskClassError",
    "WAITING_FOR_MODEL_REASON",
]
