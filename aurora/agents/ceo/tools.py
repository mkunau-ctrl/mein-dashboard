"""Werkzeuge und Regeln des CEO (Etappe E7).

Der CEO bereitet Entscheidungen vor, führt sie aber nicht aus. Diese Regeln
sind technisch und gelten unabhängig vom Systemprompt.
"""

from __future__ import annotations

from core.permission_manager import PermissionDenied, PermissionManager

VERBOTENE_AKTIONEN = frozenset(
    {
        "write_production",
        "deploy",
        "delete_production",
        "change_permissions",
        "increase_budget",
        "grant_rights",
    }
)


def require_no_change(action: str) -> None:
    """Lehnt Produktions- und Rechtsänderungen des CEO ab."""
    normalisiert = action.strip().lower()
    if normalisiert in VERBOTENE_AKTIONEN:
        raise PermissionDenied(
            f"Der CEO darf {action!r} nicht ausführen; das ist dem Nutzer vorbehalten"
        )


def request_right_change(
    permissions: PermissionManager,
    *,
    actor: str,
    kind: str,
    target_agent: str | None = None,
) -> None:
    """Rechts-/Budgetänderung: der Core verlangt eine ``user:``-Identität."""
    permissions.require_change_authority(actor, kind=kind, target_agent=target_agent)
