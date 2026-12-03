"""Identitäten von Nutzer und Agenten (Etappe E4).

Bis zur echten Anmeldung (Etappe E9) werden Identitäten als Text mit Präfix
geführt: ``user:<name>`` für den Menschen, ``agent:<name>`` für Agenten.
Nur ``user:`` darf Freigaben entscheiden oder Rechte und Budgets ändern.
"""

from __future__ import annotations

USER_PREFIX = "user:"
AGENT_PREFIX = "agent:"


class IdentityError(ValueError):
    """Identität hat die erwartete Form nicht."""


def is_user(identity: str | None) -> bool:
    """True nur für ausdrücklich als Nutzer gekennzeichnete Identitäten."""
    return isinstance(identity, str) and identity.startswith(USER_PREFIX) and len(identity) > len(
        USER_PREFIX
    )


def is_agent(identity: str | None) -> bool:
    """True nur für ausdrücklich als Agent gekennzeichnete Identitäten."""
    return isinstance(identity, str) and identity.startswith(AGENT_PREFIX) and len(
        identity
    ) > len(AGENT_PREFIX)


def require_user(identity: str | None, *, action: str = "Diese Aktion") -> str:
    """Verlangt eine Nutzeridentität und liefert sie zurück."""
    if not is_user(identity):
        raise IdentityError(f"{action} ist nur für user:-Identitäten erlaubt, nicht {identity!r}")
    return identity  # type: ignore[return-value]
