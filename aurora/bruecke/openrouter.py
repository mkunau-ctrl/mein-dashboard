"""DeepSeek-Aufrufe über OpenRouter (B2, T2).

Der Schlüssel steht nur im ``Authorization``-Header und erscheint nie in einer
Fehlermeldung – die nennt nur die Fehlerart. Ein Tageslimit wird lokal in
``nutzung.json`` gezählt (nur Datum und Anzahl).
"""

from __future__ import annotations

import json
import logging
import time
from collections.abc import Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Protocol, runtime_checkable

import httpx

from bruecke.config import TAGESLIMIT_STANDARD

_log = logging.getLogger("aurora.bruecke.openrouter")

OPENROUTER_URL = "https://openrouter.ai/api/v1/chat/completions"
MODELL = "deepseek/deepseek-v4-flash"
ZEITLIMIT_S = 60.0
MAX_TOKENS_PROMPT = 1500
MAX_TOKENS_ZUSAMMENFASSUNG = 1200
WIEDERHOLUNG_S = 1.0


class ModellFehler(RuntimeError):
    """Ein Modellaufruf ist fehlgeschlagen (Text ohne Schlüssel/URL)."""


class TageslimitErreicht(ModellFehler):
    """Das lokale Tageslimit ist erschöpft."""


@runtime_checkable
class Modell(Protocol):
    """Port für Textmodelle; Tests nutzen :class:`FakeModell`."""

    def antwort(self, system: str, nutzer: str, *, max_tokens: int) -> str: ...


class FakeModell:
    """Skriptbares Modell für Tests – ohne Netz."""

    def __init__(
        self,
        antworten: list[str] | None = None,
        fehler: list[Exception] | None = None,
    ) -> None:
        self.aufrufe: list[tuple[str, str, int]] = []
        self._antworten = list(antworten or ["Antwort"])
        self._fehler = list(fehler or [])

    def antwort(self, system: str, nutzer: str, *, max_tokens: int) -> str:
        self.aufrufe.append((system, nutzer, max_tokens))
        if self._fehler:
            raise self._fehler.pop(0)
        if len(self._antworten) > 1:
            return self._antworten.pop(0)
        return self._antworten[0] if self._antworten else ""


class Nutzungszaehler:
    """Zählt Modellaufrufe je Kalendertag in einer kleinen JSON-Datei."""

    def __init__(
        self,
        pfad: str | Path,
        limit: int = TAGESLIMIT_STANDARD,
        *,
        heute: Callable[[], date] | None = None,
    ) -> None:
        self._pfad = Path(pfad)
        self._limit = max(1, int(limit))
        self._heute = heute or (lambda: datetime.now(UTC).date())

    def _lesen(self) -> tuple[str, int]:
        try:
            daten = json.loads(self._pfad.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            return "", 0
        if not isinstance(daten, dict):
            return "", 0
        datum = daten.get("datum")
        anzahl = daten.get("anzahl")
        if not isinstance(datum, str) or not isinstance(anzahl, int) or anzahl < 0:
            return "", 0
        return datum, anzahl

    def _schreiben(self, datum: str, anzahl: int) -> None:
        try:
            self._pfad.write_text(
                json.dumps({"datum": datum, "anzahl": anzahl}), encoding="utf-8"
            )
        except OSError:
            # Zählung ist nur eine Bremse; ein Schreibfehler darf den Dienst nicht stoppen.
            _log.warning("Nutzungszaehler nicht schreibbar")

    def zaehle(self) -> int:
        """Prüft das Limit und zählt den Aufruf; wirft bei Erschöpfung."""
        datum = self._heute().isoformat()
        gespeichert, anzahl = self._lesen()
        if gespeichert == datum:
            if anzahl >= self._limit:
                raise TageslimitErreicht("Tageslimit erreicht")
            neu = anzahl + 1
        else:
            neu = 1
        self._schreiben(datum, neu)
        return neu


class OpenRouterModell:
    """``Modell`` gegen OpenRouter (DeepSeek), mit einem Wiederholungsversuch."""

    def __init__(
        self,
        api_key: str,
        *,
        transport: httpx.BaseTransport | None = None,
        nutzung: Nutzungszaehler | None = None,
        timeout: float = ZEITLIMIT_S,
        schlafen: Callable[[float], None] = time.sleep,
    ) -> None:
        self._client = httpx.Client(
            transport=transport,
            timeout=timeout,
            headers={
                "Authorization": f"Bearer {api_key}",
                "Content-Type": "application/json",
            },
        )
        self._nutzung = nutzung
        self._schlafen = schlafen

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> OpenRouterModell:
        return self

    def __exit__(self, *_: object) -> None:
        self.close()

    def _anfrage(self, system: str, nutzer: str, max_tokens: int) -> dict[str, object]:
        return {
            "model": MODELL,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": nutzer},
            ],
            "temperature": 0.2,
            "max_tokens": max_tokens,
            "reasoning": {"enabled": False},
            "provider": {"zdr": True, "allow_fallbacks": True},
        }

    def antwort(self, system: str, nutzer: str, *, max_tokens: int) -> str:
        if self._nutzung is not None:
            self._nutzung.zaehle()
        daten = self._anfrage(system, nutzer, max_tokens)
        letzter: Exception | None = None
        for versuch in range(2):
            try:
                antwort = self._client.post(OPENROUTER_URL, json=daten)
            except httpx.HTTPError as fehler:
                raise ModellFehler(f"Netzfehler: {type(fehler).__name__}") from fehler
            if antwort.status_code == 429 or antwort.status_code >= 500:
                letzter = ModellFehler(f"HTTP {antwort.status_code}")
                if versuch == 0:
                    self._schlafen(WIEDERHOLUNG_S)
                    continue
                raise letzter
            if antwort.status_code >= 400:
                raise ModellFehler(f"HTTP {antwort.status_code}")
            return self._antwort_lesen(antwort)
        raise letzter or ModellFehler("Modellaufruf fehlgeschlagen")

    @staticmethod
    def _antwort_lesen(antwort: httpx.Response) -> str:
        try:
            daten = antwort.json()
        except ValueError as fehler:
            raise ModellFehler("Antwort ist kein JSON") from fehler
        try:
            inhalt = daten["choices"][0]["message"]["content"]
        except (KeyError, IndexError, TypeError) as fehler:
            raise ModellFehler("Antwort ohne Text") from fehler
        if not isinstance(inhalt, str) or not inhalt.strip():
            raise ModellFehler("Antwort ohne Text")
        return inhalt
