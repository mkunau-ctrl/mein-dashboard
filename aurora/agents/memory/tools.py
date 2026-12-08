"""Werkzeuge für Markdown-Wissen und Pfadschutz (Etappe E8)."""

from __future__ import annotations

import os
import re
import tempfile
import unicodedata
from pathlib import Path, PurePosixPath

from agents.base import AgentRuleViolation
from agents.memory.store import DecisionRecord, KnowledgeEntry

WISSENSBEREICHE = frozenset({"projects", "global", "procedures", "research"})
ENTSCHEIDUNGSBEREICH = "decisions"

# Diese Pfade sind System-/Sicherheitskonfiguration und bleiben unantastbar.
_GESCHUETZTE_WURZELN = frozenset({"config", "core", "infrastructure"})
_GESCHUETZTE_NAMEN = frozenset({"permissions.yaml", ".env", ".env.local"})
_UNSICHER = re.compile(r"[^a-z0-9-]+")


class MemoryWriteDenied(AgentRuleViolation):
    """Der Agent darf diesen Pfad nicht beschreiben."""


def slugify(title: str) -> str:
    """Erzeugt einen sicheren Dateinamen aus einem Titel (ohne Pfadanteile)."""
    text = unicodedata.normalize("NFKD", title)
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = _UNSICHER.sub("-", text).strip("-")
    if not text:
        raise MemoryWriteDenied("Titel ergibt keinen gültigen Dateinamen")
    return text[:80]


def pruefe_geschuetzten_pfad(pfad: str) -> PurePosixPath:
    """Lehnt Ausbrüche und Sicherheits-/Systemkonfiguration ab.

    Die Prüfung liegt **vor** der Rechteprüfung des Cores: selbst ein zu
    weites Regelwerk kann diese Pfade nicht freigeben.
    """
    if not isinstance(pfad, str) or not pfad.strip():
        raise MemoryWriteDenied("Pfad darf nicht leer sein")
    text = pfad.strip().replace("\\", "/")
    if text.startswith("/") or re.match(r"^[A-Za-z]:", text):
        raise MemoryWriteDenied(f"Absolute Pfade sind nicht erlaubt: {pfad!r}")
    relativ = PurePosixPath(text)
    if any(teil == ".." for teil in relativ.parts):
        raise MemoryWriteDenied(f"Pfadausbruch erkannt: {pfad!r}")
    if relativ.parts and relativ.parts[0] in _GESCHUETZTE_WURZELN:
        raise MemoryWriteDenied(f"Geschützter Systempfad: {pfad!r}")
    if any(teil in _GESCHUETZTE_NAMEN for teil in relativ.parts):
        raise MemoryWriteDenied(f"Geschützte Konfigurationsdatei: {pfad!r}")
    if any("permission" in teil.lower() for teil in relativ.parts):
        raise MemoryWriteDenied(f"Berechtigungsdatei ist geschützt: {pfad!r}")
    return relativ


def schreibe_atomar(ziel: Path, text: str) -> None:
    """Schreibt die Datei über eine temporäre Datei und ``os.replace``."""
    ziel.parent.mkdir(parents=True, exist_ok=True)
    handle, temporaer = tempfile.mkstemp(dir=str(ziel.parent), suffix=".tmp")
    try:
        with os.fdopen(handle, "w", encoding="utf-8", newline="\n") as datei:
            datei.write(text)
        os.replace(temporaer, ziel)
    except BaseException:
        Path(temporaer).unlink(missing_ok=True)
        raise


def knowledge_markdown(entry: KnowledgeEntry) -> str:
    """Markdown-Darstellung eines Wissenseintrags."""
    zeilen = [
        f"# {entry.title}",
        "",
        f"- Bereich: {entry.area}",
        f"- Quelle: {entry.source or 'unbekannt'}",
        f"- Schlagwörter: {', '.join(entry.tags) or '-'}",
        "",
        entry.content.strip(),
        "",
    ]
    return "\n".join(zeilen)


def decision_markdown(decision: DecisionRecord) -> str:
    """Markdown-Darstellung einer Entscheidung."""
    return "\n".join(
        [
            f"# {decision.title}",
            "",
            f"- Entschieden von: {decision.decided_by}",
            f"- Aufgabe: {decision.task_id or '-'}",
            f"- Projekt: {decision.project_id or '-'}",
            "",
            decision.rationale.strip(),
            "",
        ]
    )
