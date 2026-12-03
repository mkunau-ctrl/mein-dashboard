"""Minimaltest je Katalogmodell (Etappe E5, T4).

Der Worker führt **keinen** Live-Lauf aus. Standard ist der Trockenlauf:

    python scripts/modell_probe.py --trockenlauf

Der Chef startet nach Eintragen der Schlüssel in ``.env``:

    python scripts/modell_probe.py --live

Der Live-Lauf baut Provider aus ``config/models.yaml``, schickt je Modell eine
minimale Anfrage und aktualisiert optional den Katalog-Speicher
(``--speichern``). Ausgaben enthalten nie Schlüssel; Fehlertexte werden
redigiert.
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Callable, Mapping
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from io import TextIOBase
from typing import Any

import httpx
from pydantic import SecretStr

from core.logging import redact
from gateway.model_catalog import (
    CatalogModel,
    ModelCatalogRepository,
    ModelConfig,
    load_model_config,
)
from gateway.providers import (
    ChatProvider,
    ChatRequest,
    ProviderNotConfiguredError,
    build_provider,
)

PROBE_NACHRICHT = "Antworte mit dem Wort OK."


@dataclass(frozen=True, slots=True)
class ProbePlan:
    model_id: str
    provider: str
    api_key_setting: str
    verifiziert: bool


@dataclass(frozen=True, slots=True)
class ProbeErgebnis:
    model_id: str
    provider: str
    ok: bool
    detail: str


def plan_probes(config: ModelConfig) -> list[ProbePlan]:
    """Liste aller Katalogmodelle, die live geprüft werden müssten."""
    plan: list[ProbePlan] = []
    for modell_id in sorted(config.models):
        modell = config.models[modell_id]
        provider = config.providers[modell.provider]
        plan.append(
            ProbePlan(
                model_id=modell.id,
                provider=modell.provider,
                api_key_setting=provider.api_key_setting,
                verifiziert=modell.minimaltest_ok,
            )
        )
    return plan


def _schluessel_gesetzt(settings: Any, feld: str) -> bool:
    wert = getattr(settings, feld, None)
    if isinstance(wert, SecretStr):
        return bool(wert.get_secret_value())
    return bool(wert)


def probe_all(
    config: ModelConfig,
    providers: Mapping[str, ChatProvider],
    *,
    store: ModelCatalogRepository | None = None,
    max_output_tokens: int | None = None,
    output: TextIOBase | None = None,
    jetzt: datetime | None = None,
) -> list[ProbeErgebnis]:
    """Prüft alle Modelle mit den übergebenen Providern (Fake oder live)."""
    ziel = output or sys.stdout
    grenze = max_output_tokens or config.routing.probe_max_output_tokens
    heute = (jetzt or datetime.now(UTC)).date().isoformat()
    ergebnisse: list[ProbeErgebnis] = []

    for modell_id in sorted(config.models):
        modell = config.models[modell_id]
        provider = providers.get(modell.provider)
        if provider is None:
            ergebnis = ProbeErgebnis(
                model_id=modell.id,
                provider=modell.provider,
                ok=False,
                detail=f"Anbieter {modell.provider!r} nicht gebaut (Schlüssel fehlt?)",
            )
        else:
            ausgabe_max = min(grenze, modell.max_output_tokens)
            try:
                antwort = provider.complete(
                    ChatRequest(
                        model_id=modell.id,
                        messages=({"role": "user", "content": PROBE_NACHRICHT},),
                        max_output_tokens=ausgabe_max,
                    )
                )
            except Exception as fehler:  # noqa: BLE001 – Probe meldet jeden Fehler
                ergebnis = ProbeErgebnis(
                    model_id=modell.id,
                    provider=modell.provider,
                    ok=False,
                    detail=redact(f"{type(fehler).__name__}: {fehler}"),
                )
            else:
                ergebnis = ProbeErgebnis(
                    model_id=modell.id,
                    provider=modell.provider,
                    ok=True,
                    detail=(
                        f"OK – Antwort {len(antwort.content)} Zeichen, "
                        f"tokens_in={antwort.tokens_in}, tokens_out={antwort.tokens_out}"
                    ),
                )

        ergebnisse.append(ergebnis)
        _speichere_ergebnis(store, modell, ergebnis, heute)
        print(
            f"{ergebnis.model_id} ({ergebnis.provider}): {ergebnis.detail}",
            file=ziel,
        )
    return ergebnisse


def _speichere_ergebnis(
    store: ModelCatalogRepository | None,
    modell: CatalogModel,
    ergebnis: ProbeErgebnis,
    heute: str,
) -> None:
    if store is None:
        return
    if ergebnis.ok:
        aktualisiert = replace(
            modell, minimaltest_ok=True, geprueft_am=heute, platzhalter=False
        )
    else:
        aktualisiert = replace(modell, minimaltest_ok=False)
    store.upsert_model(aktualisiert)


def _live_lauf(
    config: ModelConfig,
    settings: Any,
    *,
    provider_factory: Callable[..., ChatProvider],
    transport: httpx.BaseTransport | None,
    store: ModelCatalogRepository | None,
    output: TextIOBase,
) -> int:
    gesetzte = [
        provider
        for provider in config.providers.values()
        if _schluessel_gesetzt(settings, provider.api_key_setting)
    ]
    if not gesetzte:
        print(
            "Keine Schlüssel gesetzt – Live-Lauf abgebrochen. "
            "Fehlende Felder: "
            + ", ".join(
                sorted(
                    {
                        provider.api_key_setting
                        for provider in config.providers.values()
                    }
                )
            ),
            file=output,
        )
        return 2

    providers: dict[str, ChatProvider] = {}
    for provider_config in config.providers.values():
        if not _schluessel_gesetzt(settings, provider_config.api_key_setting):
            print(
                f"Anbieter {provider_config.name!r}: "
                f"{provider_config.api_key_setting} fehlt",
                file=output,
            )
            continue
        try:
            providers[provider_config.name] = provider_factory(
                provider_config, settings, transport
            )
        except ProviderNotConfiguredError as fehler:
            print(f"Anbieter {provider_config.name!r}: {redact(str(fehler))}", file=output)

    ergebnisse = probe_all(
        config, providers, store=store, output=output
    )
    return 0 if all(ergebnis.ok for ergebnis in ergebnisse) else 1


def main(
    argv: list[str] | None = None,
    *,
    config: ModelConfig | None = None,
    settings: Any = None,
    provider_factory: Callable[..., ChatProvider] = build_provider,
    transport: httpx.BaseTransport | None = None,
    store: ModelCatalogRepository | None = None,
    output: TextIOBase | None = None,
) -> int:
    """Trockenlauf (Standard) oder Live-Minimaltest."""
    parser = argparse.ArgumentParser(description="Minimaltest der Katalogmodelle")
    gruppe = parser.add_mutually_exclusive_group()
    gruppe.add_argument(
        "--trockenlauf",
        action="store_true",
        help="nur Plan ausgeben, nichts aufrufen (Standard)",
    )
    gruppe.add_argument(
        "--live",
        action="store_true",
        help="echte Aufrufe mit Schlüsseln aus der Umgebung/.env",
    )
    parser.add_argument(
        "--speichern",
        action="store_true",
        help="Ergebnisse in die Tabelle model_catalog schreiben",
    )
    args = parser.parse_args(argv)

    konfiguration = config or load_model_config()
    ziel = output or sys.stdout

    if not args.live:
        print("Trockenlauf – kein Modellaufruf:", file=ziel)
        for eintrag in plan_probes(konfiguration):
            zustand = "geprüft" if eintrag.verifiziert else "ungeprüft"
            print(
                f"  {eintrag.model_id} ({eintrag.provider}, "
                f"{eintrag.api_key_setting}, {zustand})",
                file=ziel,
            )
        return 0

    if settings is None:
        from core.config import Settings

        settings = Settings()

    ziel_store = store
    if args.speichern and ziel_store is None:
        print(
            "Speichern angefordert, aber kein Katalog-Speicher übergeben – "
            "Ergebnisse werden nicht geschrieben.",
            file=ziel,
        )
    return _live_lauf(
        konfiguration,
        settings,
        provider_factory=provider_factory,
        transport=transport,
        store=ziel_store,
        output=ziel,
    )


if __name__ == "__main__":  # pragma: no cover – nur für den Chef
    raise SystemExit(main())
