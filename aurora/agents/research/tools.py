"""Werkzeuge für den Umgang mit Fremdtexten (Etappe E7)."""

from __future__ import annotations

from dataclasses import dataclass

from core.untrusted import scan_injection, wrap_untrusted


@dataclass(frozen=True, slots=True)
class ExternalSource:
    """Ein fremder Text mit Quelle; immer als nicht vertrauenswürdig gehüllt."""

    text: str
    quelle: str

    def wrapped(self) -> str:
        return wrap_untrusted(self.text, self.quelle)

    def patterns(self) -> tuple[str, ...]:
        return tuple(scan_injection(self.text))


def wrap_source(text: str, quelle: str) -> str:
    """Hüllt Fremdtext ein; die Hülle markiert Injection-Muster."""
    return wrap_untrusted(text, quelle)
