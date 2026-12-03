"""Tests für den Minimaltest der Katalogmodelle (Etappe E5, T4).

Der Worker führt nur den Trockenlauf und Fake-Läufe aus: kein Netzwerk, keine
echten Schlüssel. Ausgaben enthalten nie Schlüsselwerte.
"""

from __future__ import annotations

import io
from dataclasses import replace
from types import SimpleNamespace

import httpx
from pydantic import SecretStr

from gateway.model_catalog import InMemoryModelCatalogRepository, load_model_config
from gateway.providers import ChatRequest, ChatResponse, ProviderAuthError
from scripts.modell_probe import main, plan_probes, probe_all


def _einstellungen(*, mit_schluessel: bool = True) -> SimpleNamespace:
    wert = "sk-test-nur-erfunden-1234" if mit_schluessel else ""
    return SimpleNamespace(
        openrouter_api_key=SecretStr(wert),
        deepseek_api_key=SecretStr(wert),
    )


class FakeProvider:
    def __init__(self, *, fehler: Exception | None = None) -> None:
        self.name = "platzhalter-anbieter"
        self.calls: list[ChatRequest] = []
        self.fehler = fehler

    def complete(self, request: ChatRequest) -> ChatResponse:
        self.calls.append(request)
        if self.fehler is not None:
            raise self.fehler
        return ChatResponse(
            provider=self.name,
            model_id=request.model_id,
            content="OK",
            tokens_in=3,
            tokens_out=1,
        )


def test_trockenlauf_plant_alle_modelle_ohne_aufruf() -> None:
    config = load_model_config()
    plan = plan_probes(config)
    assert [eintrag.model_id for eintrag in plan] == sorted(config.models)


def test_trockenlauf_baut_keinen_provider() -> None:
    aufgerufen: list[object] = []

    def fabrik(*args, **kwargs):
        aufgerufen.append(args)
        raise AssertionError("Im Trockenlauf darf kein Provider gebaut werden")

    ausgabe = io.StringIO()
    code = main(
        ["--trockenlauf"],
        config=load_model_config(),
        settings=_einstellungen(),
        provider_factory=fabrik,
        output=ausgabe,
    )
    assert code == 0
    assert aufgerufen == []
    text = ausgabe.getvalue()
    assert "platzhalter-free-schnell" in text
    assert "sk-test" not in text


def test_live_lauf_mit_fake_transport_aktualisiert_katalog() -> None:
    config = load_model_config()
    store = InMemoryModelCatalogRepository()
    provider = FakeProvider()

    def fabrik(konfiguration, settings, transport):
        assert isinstance(transport, httpx.MockTransport)
        return provider

    ausgabe = io.StringIO()
    code = main(
        ["--live"],
        config=config,
        settings=_einstellungen(),
        provider_factory=fabrik,
        transport=httpx.MockTransport(lambda request: httpx.Response(200)),
        store=store,
        output=ausgabe,
    )

    assert code == 0
    assert len(provider.calls) == len(config.models)
    gespeichert = store.get_model("platzhalter-free-schnell")
    assert gespeichert is not None
    assert gespeichert.minimaltest_ok is True
    assert gespeichert.platzhalter is False
    assert gespeichert.geprueft_am is not None
    text = ausgabe.getvalue()
    assert "OK" in text
    assert "sk-test" not in text


def test_fehlschlag_wird_redigiert_und_nicht_als_geprueft_gespeichert() -> None:
    config = load_model_config()
    store = InMemoryModelCatalogRepository()
    provider = FakeProvider(
        fehler=ProviderAuthError("401 invalid api_key=sk-test-leak-999")
    )

    def fabrik(konfiguration, settings, transport):
        return provider

    ausgabe = io.StringIO()
    probe_all(
        config,
        {"openrouter": provider, "deepseek": provider},
        store=store,
        max_output_tokens=8,
        output=ausgabe,
    )
    gespeichert = store.get_model("platzhalter-free-schnell")
    assert gespeichert is not None
    assert gespeichert.minimaltest_ok is False
    text = ausgabe.getvalue()
    assert "sk-test-leak-999" not in text
    assert "ProviderAuthError" in text
    assert "[REDACTED]" in text


def test_ohne_schluessel_kein_live_aufruf() -> None:
    aufgerufen: list[object] = []

    def fabrik(*args, **kwargs):
        aufgerufen.append(args)
        raise AssertionError("Ohne Schlüssel darf kein Provider gebaut werden")

    ausgabe = io.StringIO()
    code = main(
        ["--live"],
        config=load_model_config(),
        settings=_einstellungen(mit_schluessel=False),
        provider_factory=fabrik,
        output=ausgabe,
    )
    assert code == 2
    assert aufgerufen == []
    assert "Fehlende Felder" in ausgabe.getvalue()
    assert "sk-" not in ausgabe.getvalue()


def test_geprueftes_modell_bleibt_nach_erneutem_trockenlauf_unveraendert() -> None:
    config = load_model_config()
    modell = replace(
        config.models["platzhalter-free-schnell"],
        platzhalter=False,
        minimaltest_ok=True,
        geprueft_am="2026-11-20",
    )
    plan = plan_probes(replace(config, models={**config.models, modell.id: modell}))
    assert any(eintrag.model_id == modell.id and eintrag.verifiziert for eintrag in plan)
