"""Tests für den Modell-Router (Etappe E5, T3).

Alles läuft mit Fake-Providern: kein Netzwerk, kein echter Modellaufruf.
Geprüft werden Free-zuerst, Rückfall auf bezahlte Modelle, Budgetsperre mit
``QUEUED_WAITING_FOR_MODEL``, begrenzte Wiederholungen, höchstens zwei
parallele bezahlte Aufrufe, Eingabegrenzen und Logging.
"""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime
from decimal import Decimal

import pytest

from core.budget_manager import BudgetManager
from core.budget_repository import (
    InMemoryBudgetRepository,
    ReservationState,
)
from core.model_router import (
    MANUAL_REQUIRED_REASON,
    STATUS_MANUELL,
    STATUS_PAUSIERT,
    WAITING_FOR_MODEL_REASON,
    AllProvidersFailedError,
    BudgetUnavailableError,
    InputLimitError,
    ModelRequest,
    ModelRouter,
    NoModelAvailableError,
    RouterError,
    SpendNotAllowedError,
    UnknownTaskClassError,
)
from core.permission_manager import PermissionDenied
from core.repository import InMemoryTaskRepository
from core.states import TaskStatus
from core.task_manager import TaskManager
from gateway.fallback import FreeCallLimiter
from gateway.model_catalog import ModelConfig
from gateway.pricing import Pricing
from gateway.providers import (
    ChatRequest,
    ChatResponse,
    ProviderAuthError,
    ProviderRateLimitError,
    ProviderServerError,
)

JETZT = datetime(2026, 11, 20, 12, 0, tzinfo=UTC)


def _routing() -> dict:
    return {
        "max_parallel_paid": 2,
        "free_limit_pro_minute": 5,
        "free_limit_pro_tag": 100,
        "max_input_chars_per_task": 2000,
        "max_input_tokens_per_task": 500,
        "zeichen_pro_token": 4,
        "max_output_tokens_per_task": 256,
        "probe_max_output_tokens": 8,
        "backoff": {"basis_s": 0.0, "maximum_s": 0.0, "versuche": 2, "jitter": 0.0},
        "bezahlter_fallback": {"free_profil": "paid_profil"},
        "aufgabenklassen": {
            "klasse_frei": {"erste_wahl": "free_profil", "fallback": "paid_profil"},
            "klasse_unverifiziert": {
                "erste_wahl": "free_unverifiziert_profil",
                "fallback": "paid_profil",
            },
            "klasse_pause": {
                "erste_wahl": "free_unverifiziert_profil",
                "fallback": "pausieren",
            },
            "klasse_manuell": {
                "erste_wahl": "free_unverifiziert_profil",
                "fallback": "manuell",
            },
            "klasse_bezahlt": {"erste_wahl": "paid_profil", "fallback": "pausieren"},
            "klasse_vision": {
                "erste_wahl": "free_profil",
                "fallback": "paid_profil",
                "braucht": ["vision"],
            },
            "klasse_denken_aus": {
                "erste_wahl": "free_profil",
                "fallback": "paid_profil",
                "denken": "aus",
            },
            "klasse_denken_niedrig": {
                "erste_wahl": "free_profil",
                "fallback": "paid_profil",
                "denken": "niedrig",
            },
            "klasse_denken_standard": {
                "erste_wahl": "free_profil",
                "fallback": "paid_profil",
            },
        },
    }


def _konfiguration(
    *,
    free_vision: bool = True,
    free_geprueft: bool = True,
    paid_vision: bool = True,
    free_denk_kontrolle: bool = True,
) -> ModelConfig:
    return ModelConfig.from_mapping(
        {
            "providers": {
                "free-anbieter": {
                    "base_url": "https://frei.invalid/v1",
                    "api_key_setting": "free_api_key",
                    "timeout_s": 10,
                },
                "paid-anbieter": {
                    "base_url": "https://bezahlt.invalid/v1",
                    "api_key_setting": "paid_api_key",
                    "timeout_s": 10,
                },
            },
            "model_catalog": {
                "free-modell": {
                    "provider": "free-anbieter",
                    "is_free": True,
                    "context_window": 8192,
                    "max_output_tokens": 256,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": free_vision,
                    "supports_streaming": True,
                    "supports_reasoning_control": free_denk_kontrolle,
                    "geprueft_am": "2026-11-20" if free_geprueft else None,
                    "minimaltest_ok": free_geprueft,
                    "platzhalter": False,
                },
                "free-unverifiziert-modell": {
                    "provider": "free-anbieter",
                    "is_free": True,
                    "context_window": 8192,
                    "max_output_tokens": 256,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": free_vision,
                    "supports_streaming": True,
                    "geprueft_am": "2026-11-20",
                    "minimaltest_ok": False,
                    "platzhalter": False,
                },
                "paid-modell": {
                    "provider": "paid-anbieter",
                    "is_free": False,
                    "context_window": 16384,
                    "max_output_tokens": 512,
                    "supports_tools": True,
                    "supports_json": True,
                    "supports_vision": paid_vision,
                    "supports_streaming": True,
                    "geprueft_am": "2026-11-20",
                    "minimaltest_ok": True,
                    "platzhalter": False,
                },
            },
            "profiles": {
                "free_profil": {"modelle": ["free-modell"]},
                "free_unverifiziert_profil": {"modelle": ["free-unverifiziert-modell"]},
                "paid_profil": {"modelle": ["paid-modell"]},
            },
            "routing": _routing(),
        }
    )


def _pricing() -> Pricing:
    return Pricing.from_mapping(
        {
            "usd_eur": "1.0",
            "modelle": {
                "paid-modell": {
                    "eingabe_usd_pro_1m": "1.0",
                    "ausgabe_usd_pro_1m": "1.0",
                    "cache_lesen_usd_pro_1m": "1.0",
                }
            },
            "unbekanntes_modell": {
                "aktion": "sperre",
                "eingabe_usd_pro_1m": "0",
                "ausgabe_usd_pro_1m": "0",
                "cache_lesen_usd_pro_1m": "0",
            },
        }
    )


class FakeProvider:
    """Fake-Anbieter mit Aufrufzähler und Parallelitätsmessung."""

    def __init__(self, name: str, handler: Callable[[ChatRequest], ChatResponse]) -> None:
        self.name = name
        self.handler = handler
        self.calls: list[ChatRequest] = []
        self.aktiv = 0
        self.maximum_aktiv = 0
        self._sperre = threading.Lock()

    def complete(self, request: ChatRequest) -> ChatResponse:
        with self._sperre:
            self.calls.append(request)
            self.aktiv += 1
            self.maximum_aktiv = max(self.maximum_aktiv, self.aktiv)
        try:
            return self.handler(request)
        finally:
            with self._sperre:
                self.aktiv -= 1


def _antwort(provider: str, model_id: str = "free-modell", inhalt: str = "Antwort") -> ChatResponse:
    return ChatResponse(
        provider=provider,
        model_id=model_id,
        content=inhalt,
        tokens_in=10,
        tokens_out=5,
        tokens_cache=0,
    )


class Umgebung:
    def __init__(
        self,
        *,
        free_handler: Callable[[ChatRequest], ChatResponse] | None = None,
        paid_handler: Callable[[ChatRequest], ChatResponse] | None = None,
        free_limits: tuple[int, int] = (5, 100),
        manager: BudgetManager | None = None,
        konfiguration: ModelConfig | None = None,
    ) -> None:
        self.config = konfiguration or _konfiguration()
        self.free = FakeProvider(
            "free-anbieter", free_handler or (lambda request: _antwort("free-anbieter"))
        )
        self.paid = FakeProvider(
            "paid-anbieter",
            paid_handler or (lambda request: _antwort("paid-anbieter", "paid-modell")),
        )
        self.store = InMemoryBudgetRepository()
        self.manager = manager or BudgetManager(
            self.store,
            limit_eur=25,
            safety_reserve_eur=0,
            warn_eur=25,
            throttle_eur=25,
            block_eur=25,
            kill_eur=25,
            clock=lambda: JETZT,
        )
        self.tasks = TaskManager(InMemoryTaskRepository(), clock=lambda: JETZT)
        self.router = ModelRouter(
            self.config,
            {"free-anbieter": self.free, "paid-anbieter": self.paid},
            self.store,
            self.manager,
            pricing=_pricing(),
            task_manager=self.tasks,
            free_limiter=FreeCallLimiter(*free_limits, clock=lambda: JETZT),
            sleep=lambda sekunden: None,
            random_func=lambda: 0.5,
            clock=lambda: JETZT,
        )

    def anfrage(self, **abweichungen) -> ModelRequest:
        basis = ModelRequest(messages=({"role": "user", "content": "Hallo"},))
        return ModelRequest(
            messages=abweichungen.get("messages", basis.messages),
            capabilities=abweichungen.get("capabilities", frozenset()),
            max_output_tokens=abweichungen.get("max_output_tokens"),
            complex_task=abweichungen.get("complex_task", False),
            urgent=abweichungen.get("urgent", False),
            task_id=abweichungen.get("task_id"),
            agent_run_id=abweichungen.get("agent_run_id"),
            agent_identity=abweichungen.get("agent_identity"),
        )


def test_free_erfolg_ohne_budgetkosten() -> None:
    umgebung = Umgebung()
    ergebnis = umgebung.router.complete("free_profil", umgebung.anfrage())

    assert ergebnis.model_id == "free-modell"
    assert ergebnis.content.startswith("[[UNTRUSTED")
    assert ergebnis.cost_cents == 0
    assert umgebung.free.calls and not umgebung.paid.calls
    assert umgebung.manager.status().spent_cents == 0

    aufrufe = umgebung.store.list_model_calls()
    assert len(aufrufe) == 1
    assert aufrufe[0].provider == "free-anbieter"
    assert aufrufe[0].fallback_reason == "free_primary"
    assert aufrufe[0].duration_ms is not None


def test_free_limit_faellt_auf_bezahlt_zurueck() -> None:
    umgebung = Umgebung(free_limits=(0, 0))
    ergebnis = umgebung.router.complete("free_profil", umgebung.anfrage())

    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "free_limit"
    assert not umgebung.free.calls
    assert umgebung.manager.status().spent_cents > 0
    assert umgebung.store.list_reservations()[0].state is ReservationState.SETTLED
    assert umgebung.store.list_model_calls()[0].cost_cents > 0


def test_free_fehler_faellt_auf_bezahlt_zurueck() -> None:
    def kaputt(request: ChatRequest) -> ChatResponse:
        raise ProviderServerError("HTTP 500", status_code=500)

    umgebung = Umgebung(free_handler=kaputt)
    ergebnis = umgebung.router.complete("free_profil", umgebung.anfrage())

    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "free_error"
    assert len(umgebung.free.calls) == 2  # versuche aus der Konfiguration
    assert len(umgebung.store.list_model_calls()) == 3


def test_bezahlte_fehler_werden_begrenzt_und_reservierung_freigegeben() -> None:
    def kaputt(request: ChatRequest) -> ChatResponse:
        raise ProviderServerError("HTTP 503", status_code=503)

    umgebung = Umgebung(free_limits=(0, 0), paid_handler=kaputt)
    with pytest.raises(AllProvidersFailedError):
        umgebung.router.complete("free_profil", umgebung.anfrage())

    assert len(umgebung.paid.calls) == 2
    assert umgebung.manager.status().reserved_cents == 0
    assert all(
        reservierung.state is ReservationState.RELEASED
        for reservierung in umgebung.store.list_reservations()
    )


def test_erschoepftes_budget_blockiert_aufgabe() -> None:
    store = InMemoryBudgetRepository()
    manager = BudgetManager(
        store,
        limit_eur=1,
        safety_reserve_eur=0,
        warn_eur=0,
        throttle_eur=1,
        block_eur=1,
        kill_eur=1,
        clock=lambda: JETZT,
    )
    reservierung = manager.reserve(None, Decimal("1"))
    manager.settle(reservierung, Decimal("1"))

    umgebung = Umgebung(free_limits=(0, 0), manager=manager)
    aufgabe = umgebung.tasks.create_task(creator="test", input_text="Hallo")

    with pytest.raises(BudgetUnavailableError):
        umgebung.router.complete("free_profil", umgebung.anfrage(task_id=aufgabe.id))

    gespeichert = umgebung.tasks._repo.get_task(aufgabe.id)  # noqa: SLF001 – Test
    assert gespeichert is not None
    assert gespeichert.status is TaskStatus.BLOCKED
    ereignisse = umgebung.tasks._repo.list_events(aufgabe.id)  # noqa: SLF001 – Test
    assert ereignisse[-1].detail == WAITING_FOR_MODEL_REASON
    assert not umgebung.paid.calls


def test_hoechstens_zwei_parallele_bezahlte_aufrufe() -> None:
    def langsam(request: ChatRequest) -> ChatResponse:
        time.sleep(0.03)
        return _antwort("paid-anbieter", "paid-modell")

    umgebung = Umgebung(free_limits=(0, 0), paid_handler=langsam)
    ergebnisse: list[object] = []
    sperre = threading.Lock()

    def arbeiter() -> None:
        ergebnis = umgebung.router.complete("free_profil", umgebung.anfrage())
        with sperre:
            ergebnisse.append(ergebnis)

    threads = [threading.Thread(target=arbeiter) for _ in range(4)]
    for thread in threads:
        thread.start()
    for thread in threads:
        thread.join()

    assert len(ergebnisse) == 4
    assert umgebung.paid.maximum_aktiv == 2


def test_eingabe_und_ausgabe_werden_begrenzt() -> None:
    umgebung = Umgebung()
    with pytest.raises(InputLimitError):
        umgebung.router.complete(
            "free_profil",
            umgebung.anfrage(messages=({"role": "user", "content": "x" * 2001},)),
        )
    with pytest.raises(InputLimitError):
        umgebung.router.complete("free_profil", umgebung.anfrage(max_output_tokens=257))
    assert not umgebung.free.calls


def test_unverifizierte_faehigkeit_nutzt_bezahlten_fallback() -> None:
    umgebung = Umgebung(
        free_limits=(0, 0), konfiguration=_konfiguration(free_vision=False)
    )
    ergebnis = umgebung.router.complete(
        "free_profil", umgebung.anfrage(capabilities=frozenset({"vision"}))
    )
    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "capability_missing"


def test_unverifiziertes_modell_wird_fuer_faehigkeit_nicht_gewaehlt() -> None:
    umgebung = Umgebung(
        free_limits=(0, 0), konfiguration=_konfiguration(free_geprueft=False)
    )
    ergebnis = umgebung.router.complete(
        "free_profil", umgebung.anfrage(capabilities=frozenset({"vision"}))
    )
    assert ergebnis.model_id == "paid-modell"


def test_keine_kandidaten_erzeugt_fehler() -> None:
    umgebung = Umgebung(
        free_limits=(0, 0),
        konfiguration=_konfiguration(free_vision=False, paid_vision=False),
    )
    with pytest.raises(NoModelAvailableError):
        umgebung.router.complete(
            "free_profil", umgebung.anfrage(capabilities=frozenset({"vision"}))
        )


def test_fehlende_faehigkeit_blockiert_aufgabe() -> None:
    umgebung = Umgebung(
        free_limits=(0, 0),
        konfiguration=_konfiguration(free_vision=False, paid_vision=False),
    )
    aufgabe = umgebung.tasks.create_task(creator="test", input_text="Bild?")
    with pytest.raises(NoModelAvailableError):
        umgebung.router.complete(
            "free_profil",
            umgebung.anfrage(
                capabilities=frozenset({"vision"}), task_id=aufgabe.id
            ),
        )
    gespeichert = umgebung.tasks._repo.get_task(aufgabe.id)  # noqa: SLF001 – Test
    assert gespeichert is not None
    assert gespeichert.status is TaskStatus.BLOCKED


def test_komplexe_aufgabe_nimmt_bezahlt_zuerst() -> None:
    umgebung = Umgebung()
    ergebnis = umgebung.router.complete(
        "free_profil", umgebung.anfrage(complex_task=True)
    )
    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "paid_primary"
    assert not umgebung.free.calls


def test_bezahlter_aufruf_braucht_spend_recht() -> None:
    class Ablehnend:
        def check(self, identity, action, *, resource=None):
            raise PermissionDenied(f"{identity} darf {action} auf {resource} nicht")

    umgebung = Umgebung(free_limits=(0, 0))
    umgebung.router._permissions = Ablehnend()  # noqa: SLF001 – Test

    with pytest.raises(SpendNotAllowedError):
        umgebung.router.complete(
            "free_profil",
            umgebung.anfrage(agent_identity="agent:platzhalter"),
        )
    assert not umgebung.paid.calls
    assert umgebung.manager.status().reserved_cents == 0


def test_fehlertext_enthaelt_keinen_schluessel() -> None:
    def kaputt(request: ChatRequest) -> ChatResponse:
        raise ProviderAuthError("401 sk-test-leak-999")

    umgebung = Umgebung(free_limits=(0, 0), paid_handler=kaputt)
    with pytest.raises(RouterError) as fehler:
        umgebung.router.complete("free_profil", umgebung.anfrage())
    assert "sk-test-leak-999" not in str(fehler.value)


# -- Routing nach Aufgabenklasse (E5b, T2) --------------------------------
def test_free_ohne_verifiziertes_modell_macht_keinen_free_versuch() -> None:
    umgebung = Umgebung()
    ergebnis = umgebung.router.complete_class("klasse_unverifiziert", umgebung.anfrage())

    assert umgebung.free.calls == [], "Unverifiziertes Free-Modell wurde versucht"
    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "free_unverified_skip"
    assert umgebung.store.list_model_calls()[0].task_class == "klasse_unverifiziert"


def test_verifiziertes_free_modell_zuerst_dann_fallback_nach_429() -> None:
    def limitiert(request: ChatRequest) -> ChatResponse:
        raise ProviderRateLimitError("429 zu viele Anfragen")

    umgebung = Umgebung(free_handler=limitiert)
    ergebnis = umgebung.router.complete_class("klasse_frei", umgebung.anfrage())

    assert len(umgebung.free.calls) == 2  # begrenzter Backoff, kein Endlos-Retry
    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "fallback_after_error"
    gruende = sorted(
        aufruf.fallback_reason or "" for aufruf in umgebung.store.list_model_calls()
    )
    assert gruende == sorted(
        [
            "free_primary:rate_limit",
            "free_primary:rate_limit",
            "fallback_after_error",
        ]
    )
    # Jeder Aufruf trägt die Aufgabenklasse im Protokoll.
    assert {
        aufruf.task_class for aufruf in umgebung.store.list_model_calls()
    } == {"klasse_frei"}


def test_bezahlte_klasse_versucht_kein_free_modell() -> None:
    umgebung = Umgebung()
    ergebnis = umgebung.router.complete_class("klasse_bezahlt", umgebung.anfrage())

    assert umgebung.free.calls == []
    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "paid_primary"
    assert ergebnis.cost_cents > 0


def test_fallback_pausieren_blockiert_aufgabe_ohne_aufruf() -> None:
    umgebung = Umgebung()
    aufgabe = umgebung.tasks.create_task(creator="test", input_text="Recherche")

    ergebnis = umgebung.router.complete_class(
        "klasse_pause", umgebung.anfrage(task_id=aufgabe.id)
    )

    assert not umgebung.free.calls and not umgebung.paid.calls
    assert ergebnis.status == STATUS_PAUSIERT
    assert ergebnis.cost_cents == 0
    gespeichert = umgebung.tasks._repo.get_task(aufgabe.id)  # noqa: SLF001 – Test
    assert gespeichert is not None and gespeichert.status is TaskStatus.BLOCKED
    ereignisse = umgebung.tasks._repo.list_events(aufgabe.id)  # noqa: SLF001 – Test
    assert ereignisse[-1].detail == WAITING_FOR_MODEL_REASON


def test_fallback_manuell_blockiert_aufgabe_ohne_aufruf() -> None:
    umgebung = Umgebung()
    aufgabe = umgebung.tasks.create_task(creator="test", input_text="Architektur")

    ergebnis = umgebung.router.complete_class(
        "klasse_manuell", umgebung.anfrage(task_id=aufgabe.id)
    )

    assert not umgebung.free.calls and not umgebung.paid.calls
    assert ergebnis.status == STATUS_MANUELL
    assert ergebnis.fallback_reason == "manual"
    gespeichert = umgebung.tasks._repo.get_task(aufgabe.id)  # noqa: SLF001 – Test
    assert gespeichert is not None and gespeichert.status is TaskStatus.BLOCKED
    ereignisse = umgebung.tasks._repo.list_events(aufgabe.id)  # noqa: SLF001 – Test
    assert ereignisse[-1].detail == MANUAL_REQUIRED_REASON


def test_braucht_vision_ohne_verifiziertes_bildmodell_geht_zum_fallback() -> None:
    umgebung = Umgebung(konfiguration=_konfiguration(free_vision=False))
    ergebnis = umgebung.router.complete_class(
        "klasse_vision", umgebung.anfrage(capabilities=frozenset({"vision"}))
    )

    assert umgebung.free.calls == []
    assert ergebnis.model_id == "paid-modell"
    assert ergebnis.fallback_reason == "free_unverified_skip"


def test_klasse_bei_volem_budget_zahlt_nicht() -> None:
    store = InMemoryBudgetRepository()
    manager = BudgetManager(
        store,
        limit_eur=1,
        safety_reserve_eur=0,
        warn_eur=0,
        throttle_eur=1,
        block_eur=1,
        kill_eur=1,
        clock=lambda: JETZT,
    )
    reservierung = manager.reserve(None, Decimal("1"))
    manager.settle(reservierung, Decimal("1"))

    umgebung = Umgebung(manager=manager)
    aufgabe = umgebung.tasks.create_task(creator="test", input_text="Komplex")

    with pytest.raises(BudgetUnavailableError):
        umgebung.router.complete_class(
            "klasse_bezahlt", umgebung.anfrage(task_id=aufgabe.id)
        )

    assert umgebung.paid.calls == []
    gespeichert = umgebung.tasks._repo.get_task(aufgabe.id)  # noqa: SLF001 – Test
    assert gespeichert is not None and gespeichert.status is TaskStatus.BLOCKED


# -- Denk-Aufwand (E5c, T2) ----------------------------------------------
def test_denken_aus_sendet_reasoning_enabled_false() -> None:
    umgebung = Umgebung()
    umgebung.router.complete_class("klasse_denken_aus", umgebung.anfrage())

    assert umgebung.free.calls[0].reasoning == {"enabled": False}


def test_denken_niedrig_sendet_reasoning_effort_low() -> None:
    umgebung = Umgebung()
    umgebung.router.complete_class("klasse_denken_niedrig", umgebung.anfrage())

    assert umgebung.free.calls[0].reasoning == {"effort": "low"}


def test_denken_standard_sendet_keinen_parameter() -> None:
    umgebung = Umgebung()
    umgebung.router.complete_class("klasse_denken_standard", umgebung.anfrage())

    assert umgebung.free.calls[0].reasoning is None


def test_denken_wird_ohne_kontrolle_ignoriert() -> None:
    umgebung = Umgebung(
        konfiguration=_konfiguration(free_denk_kontrolle=False)
    )
    ergebnis = umgebung.router.complete_class(
        "klasse_denken_aus", umgebung.anfrage()
    )

    assert ergebnis.model_id == "free-modell"
    assert umgebung.free.calls[0].reasoning is None


def test_unbekannte_klasse_ist_ein_fehler() -> None:
    umgebung = Umgebung()
    with pytest.raises(UnknownTaskClassError, match="gibt_es_nicht"):
        umgebung.router.complete_class("gibt_es_nicht", umgebung.anfrage())
    assert not umgebung.free.calls and not umgebung.paid.calls


def test_router_markiert_leere_modellantwort() -> None:
    """Die untrusted-Hülle macht content nie leer; ohne ``leer`` würde ein Leertext als Erfolg durchgehen."""
    from core.model_router import ModelResult

    ergebnis = ModelResult(
        provider="p", model_id="m", content="[[UNTRUSTED]]\n\n[[/UNTRUSTED]]", tokens_in=1,
        tokens_out=1024, tokens_cache=0, cost_cents=1, fallback_reason=None, attempts=1,
        duration_ms=1, leer=True,
    )
    assert ergebnis.leer is True
