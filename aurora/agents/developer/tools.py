"""Git- und Pfadregeln des Developers (Etappe E7)."""

from __future__ import annotations

import re

from agents.base import AgentRuleViolation

GESCHUETZTE_BRANCHES = frozenset({"main", "master", "prototyp"})
_BRANCH_ZEILE = re.compile(r"(?im)^\s*branch:\s*(\S+)\s*$")


class BranchRequired(AgentRuleViolation, ValueError):
    """Ohne Branch darf der Developer nicht arbeiten."""


class BranchNotAllowed(AgentRuleViolation, ValueError):
    """Der Branch ist geschützt oder kein gültiger Branchname."""


def require_branch(name: str | None) -> str:
    """Erzwingt einen eigenen, nicht geschützten Branch."""
    if name is None or not str(name).strip():
        raise BranchRequired("Developer braucht einen Git-Branch")
    text = str(name).strip()
    if text.lower() in GESCHUETZTE_BRANCHES:
        raise BranchNotAllowed(f"Branch {text!r} ist gesperrt")
    if (
        text.startswith("-")
        or text.startswith("/")
        or text.endswith("/")
        or ".." in text
        or "\\" in text
        or " " in text
        or "~" in text
        or "^" in text
        or ":" in text
    ):
        raise BranchNotAllowed(f"Ungültiger Branchname: {text!r}")
    return text


def branch_from_text(text: str) -> str | None:
    """Liest ``branch: <name>`` aus dem Aufgabentext (erste Zeile gewinnt)."""
    treffer = _BRANCH_ZEILE.search(text)
    return treffer.group(1) if treffer else None


def branch_for_task(
    task_id: str, project_id: str | None = None, input_text: str = ""
) -> str:
    """Expliziter Branch aus dem Text, sonst ein sicherer Aufgabenbranch."""
    explizit = branch_from_text(input_text)
    if explizit is not None:
        return require_branch(explizit)
    basis = project_id or task_id[:8]
    return require_branch(f"aurora/{basis}")
