"""OpenAI-kompatibler Chat-Provider (Etappe E5, T1).

Der Code kennt keine Provider- oder Modellnamen: Basis-URL, Anbieterkennung
und der **Name** des Umgebungsfeldes mit dem Schlüssel kommen aus
``config/models.yaml``. Der Transport ist austauschbar; Tests benutzen
``httpx.MockTransport`` – dieses Modul führt nie ungefragt Netzwerkaufrufe aus.

Provider-Antworten sind nicht vertrauenswürdig: ``ChatResponse.wrapped_content``
hüllt den Text über ``core.untrusted.wrap_untrusted`` ein. Fehlertexte werden
vor dem Weiterreichen über ``core.logging.redact`` gefiltert, damit weder der
Schlüssel noch versehentlich zurückgegebene Geheimnisse im Klartext landen.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, runtime_checkable

import httpx
from pydantic import SecretStr

from core.logging import redact
from core.untrusted import wrap_untrusted

MAX_FEHLERTEXT = 500


class ProviderError(Exception):
    """Oberklasse aller Provider-Fehler (Text ist bereits redigiert)."""


class ProviderNotConfiguredError(ProviderError):
    """Für den Anbieter fehlt ein Schlüssel in den Einstellungen."""


class ProviderAuthError(ProviderError):
    """HTTP 401/403 – Anmeldung abgelehnt."""


class ProviderRateLimitError(ProviderError):
    """HTTP 429 – Limit erreicht; ``retry_after_s`` kann gesetzt sein."""

    def __init__(self, message: str, *, retry_after_s: float | None = None) -> None:
        super().__init__(message)
        self.retry_after_s = retry_after_s


class ProviderServerError(ProviderError):
    """HTTP 5xx beim Anbieter."""

    def __init__(self, message: str, *, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


class ProviderClientError(ProviderError):
    """Sonstiger HTTP-4xx-Fehler."""

    def __init__(self, message: str, *, status_code: int) -> None:
        super().__init__(message)
        self.status_code = status_code


class ProviderTimeoutError(ProviderError):
    """Zeitüberschreitung beim Anbieter."""


class ProviderProtocolError(ProviderError):
    """Antwort ist kein gültiges JSON oder entspricht nicht dem Chat-Format."""


@dataclass(frozen=True, slots=True)
class ChatRequest:
    """Eine Chat-Anfrage im OpenAI-kompatiblen Format."""

    model_id: str
    messages: Sequence[Mapping[str, str]]
    max_output_tokens: int
    temperature: float | None = None
    json_mode: bool = False
    #: Denk-Steuerung des Anbieters (``None`` = Parameter nicht senden).
    reasoning: Mapping[str, Any] | None = None


@dataclass(frozen=True, slots=True)
class ChatResponse:
    """Antwort des Anbieters. ``content`` bleibt roh; nach außen gehüllt."""

    provider: str
    model_id: str
    content: str
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_cache: int = 0
    finish_reason: str | None = None

    def wrapped_content(self) -> str:
        """Antworttext als klar markierte, nicht vertrauenswürdige Daten."""
        return wrap_untrusted(self.content, f"provider:{self.provider}/{self.model_id}")


@runtime_checkable
class ChatProvider(Protocol):
    """Schnittstelle für Chat-Anbieter (Transport und Anbieter austauschbar)."""

    name: str

    def complete(self, request: ChatRequest) -> ChatResponse: ...


def _fehlertext(text: str) -> str:
    """Kürzt und redigiert einen Antworttext für Fehlermeldungen."""
    return redact(text[:MAX_FEHLERTEXT])


def _retry_after(response: httpx.Response) -> float | None:
    wert = response.headers.get("Retry-After")
    if wert is None:
        return None
    try:
        sekunden = float(wert)
    except ValueError:
        return None
    return sekunden if sekunden >= 0 else None


def _int_wert(wert: Any) -> int:
    """Liest einen Tokenzähler defensiv als nichtnegative Ganzzahl."""
    if isinstance(wert, bool) or not isinstance(wert, int) or wert < 0:
        return 0
    return wert


def _tokenzahlen(usage: Any) -> tuple[int, int, int]:
    if not isinstance(usage, Mapping):
        return 0, 0, 0
    details = usage.get("prompt_tokens_details")
    cache = 0
    if isinstance(details, Mapping):
        cache = _int_wert(details.get("cached_tokens"))
    elif "cached_tokens" in usage:
        cache = _int_wert(usage.get("cached_tokens"))
    return (
        _int_wert(usage.get("prompt_tokens")),
        _int_wert(usage.get("completion_tokens")),
        cache,
    )


class OpenAICompatibleProvider:
    """Dünner Client für ``POST {base_url}/chat/completions``.

    ``name`` ist die Anbieterkennung aus der Konfiguration. Der Schlüssel wird
    als ``SecretStr`` oder Text übergeben und niemals geloggt oder in Fehlern
    genannt.
    """

    def __init__(
        self,
        *,
        name: str,
        base_url: str,
        api_key: str | SecretStr,
        transport: httpx.BaseTransport | None = None,
        timeout_s: float = 30.0,
    ) -> None:
        if not name or not base_url:
            raise ValueError("name und base_url müssen gesetzt sein")
        if timeout_s <= 0:
            raise ValueError("timeout_s muss größer als null sein")
        self.name = name
        self._base_url = base_url.rstrip("/")
        self._api_key = (
            api_key.get_secret_value() if isinstance(api_key, SecretStr) else str(api_key)
        )
        self._transport = transport
        self._timeout_s = timeout_s

    def _payload(self, request: ChatRequest) -> dict[str, Any]:
        if not request.model_id:
            raise ValueError("model_id muss gesetzt sein")
        if request.max_output_tokens <= 0:
            raise ValueError("max_output_tokens muss größer als null sein")
        nachrichten: list[dict[str, str]] = []
        for nachricht in request.messages:
            role = nachricht.get("role")
            content = nachricht.get("content")
            if not isinstance(role, str) or not isinstance(content, str):
                raise ValueError("Jede Nachricht braucht role und content als Text")
            nachrichten.append({"role": role, "content": content})
        if not nachrichten:
            raise ValueError("Mindestens eine Nachricht ist nötig")

        payload: dict[str, Any] = {
            "model": request.model_id,
            "messages": nachrichten,
            "max_tokens": request.max_output_tokens,
        }
        if request.temperature is not None:
            payload["temperature"] = request.temperature
        if request.json_mode:
            payload["response_format"] = {"type": "json_object"}
        if request.reasoning is not None:
            payload["reasoning"] = dict(request.reasoning)
        return payload

    def complete(self, request: ChatRequest) -> ChatResponse:
        payload = self._payload(request)
        headers = {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self._base_url}/chat/completions"
        try:
            with httpx.Client(transport=self._transport, timeout=self._timeout_s) as client:
                response = client.post(url, json=payload, headers=headers)
        except httpx.TimeoutException as fehler:
            raise ProviderTimeoutError("Zeitüberschreitung beim Anbieter") from fehler
        except httpx.HTTPError as fehler:
            raise ProviderError(
                f"Verbindungsfehler zum Anbieter: {type(fehler).__name__}"
            ) from fehler

        if response.status_code in (401, 403):
            raise ProviderAuthError(
                f"HTTP {response.status_code}: Anmeldung abgelehnt: "
                f"{_fehlertext(response.text)}"
            )
        if response.status_code == 429:
            raise ProviderRateLimitError(
                f"HTTP 429: Limit erreicht: {_fehlertext(response.text)}",
                retry_after_s=_retry_after(response),
            )
        if response.status_code >= 500:
            raise ProviderServerError(
                f"HTTP {response.status_code}: Anbieterfehler: "
                f"{_fehlertext(response.text)}",
                status_code=response.status_code,
            )
        if response.status_code >= 400:
            raise ProviderClientError(
                f"HTTP {response.status_code}: Anfrage abgelehnt: "
                f"{_fehlertext(response.text)}",
                status_code=response.status_code,
            )

        try:
            daten = response.json()
        except ValueError as fehler:
            raise ProviderProtocolError("Antwort ist kein gültiges JSON") from fehler
        if not isinstance(daten, Mapping):
            raise ProviderProtocolError("Antwort ist kein JSON-Objekt")

        choices = daten.get("choices")
        if not isinstance(choices, list) or not choices:
            raise ProviderProtocolError("Antwort enthält keine choices")
        erste = choices[0]
        if not isinstance(erste, Mapping):
            raise ProviderProtocolError("choices[0] ist kein Objekt")
        message = erste.get("message")
        if not isinstance(message, Mapping):
            raise ProviderProtocolError("choices[0].message fehlt")
        content = message.get("content")
        if content is None:
            content = ""
        if not isinstance(content, str):
            raise ProviderProtocolError("choices[0].message.content ist kein Text")

        tokens_in, tokens_out, tokens_cache = _tokenzahlen(daten.get("usage"))
        finish_reason = erste.get("finish_reason")
        return ChatResponse(
            provider=self.name,
            model_id=request.model_id,
            content=content,
            tokens_in=tokens_in,
            tokens_out=tokens_out,
            tokens_cache=tokens_cache,
            finish_reason=finish_reason if isinstance(finish_reason, str) else None,
        )


def build_provider(
    konfiguration: Any,
    settings: Any,
    transport: httpx.BaseTransport | None = None,
) -> OpenAICompatibleProvider:
    """Baut einen Provider aus Konfiguration und ``Settings``.

    ``konfiguration`` braucht ``name``, ``base_url``, ``api_key_setting`` und
    ``timeout_s``. Der Schlüssel wird nur über den Feldnamen aufgelöst; fehlt
    er, nennt die Meldung ausschließlich den Feldnamen.
    """
    feld = getattr(konfiguration, "api_key_setting", None)
    if not isinstance(feld, str) or not feld:
        raise ProviderNotConfiguredError("api_key_setting fehlt in der Konfiguration")
    wert = getattr(settings, feld, None)
    if isinstance(wert, SecretStr):
        schluessel = wert.get_secret_value()
    elif isinstance(wert, str):
        schluessel = wert
    else:
        schluessel = ""
    if not schluessel:
        raise ProviderNotConfiguredError(
            f"Für Anbieter {konfiguration.name!r} ist {feld} nicht gesetzt"
        )
    return OpenAICompatibleProvider(
        name=konfiguration.name,
        base_url=konfiguration.base_url,
        api_key=schluessel,
        transport=transport,
        timeout_s=float(getattr(konfiguration, "timeout_s", 30.0)),
    )


__all__ = [
    "ChatProvider",
    "ChatRequest",
    "ChatResponse",
    "OpenAICompatibleProvider",
    "ProviderAuthError",
    "ProviderClientError",
    "ProviderError",
    "ProviderNotConfiguredError",
    "ProviderProtocolError",
    "ProviderRateLimitError",
    "ProviderServerError",
    "ProviderTimeoutError",
    "build_provider",
]
