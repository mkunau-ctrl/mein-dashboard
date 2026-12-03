"""Auftragsformat des Developers (Etappe E15, T4).

Das Modell liefert ausschließlich ein JSON-Objekt mit Projekt, Dateien und
Befehlen. Der Parser ist tolerant gegen Zäune und Fließtext (das Modell
verpackt gern), aber streng im Inhalt: jeder Verstoß ist ein klarer Fehler,
kein Teilerfolg.
"""

from __future__ import annotations

import json
import re
from collections.abc import Mapping
from dataclasses import dataclass

from agents.base import AgentRuleViolation
from core.workspace import (
    MAX_DATEIEN,
    DateiAuftrag,
    WorkspaceViolation,
    pruefe_datei,
    pruefe_projekt,
)
from sandbox.runner import JobRejected, pruefe_befehl

MAX_BEFEHLE = 3
_ZAUN = re.compile(r"```(?:json)?\s*(.*?)```", re.IGNORECASE | re.DOTALL)
_PROJEKT_ZEILE = re.compile(r"(?m)^\s*projekt:\s*([a-z0-9][a-z0-9_-]{0,39})\s*$")
_ERLAUBTE_FELDER = frozenset({"projekt", "dateien", "befehle"})
_ERLAUBTE_DATEI_FELDER = frozenset({"pfad", "inhalt"})


class DeveloperAntwortFehler(AgentRuleViolation, ValueError):
    """Die Modellantwort ist kein gültiger Developer-Auftrag."""


@dataclass(frozen=True, slots=True)
class DeveloperAuftrag:
    projekt: str
    dateien: tuple[DateiAuftrag, ...]
    befehle: tuple[tuple[str, ...], ...]


_ZERO_WIDTH = "​﻿"


def _json_aus_text(text: str) -> object:
    if not isinstance(text, str):
        raise DeveloperAntwortFehler("Antwort muss Text sein")
    # Die Untrusted-Hülle entschärft ``[[`` mit Zero-Width-Zeichen; für JSON
    # sind sie bedeutungslos und dürfen das Parsen nicht stören.
    rest = text.translate({ord(zeichen): None for zeichen in _ZERO_WIDTH}).strip()
    zaun = _ZAUN.search(rest)
    if zaun is not None:
        rest = zaun.group(1).strip()
    try:
        return json.loads(rest)
    except (json.JSONDecodeError, TypeError):
        pass

    start = rest.find("{")
    ende = rest.rfind("}")
    if start < 0 or ende <= start:
        raise DeveloperAntwortFehler("Die Antwort enthält kein JSON-Objekt")
    try:
        return json.loads(rest[start : ende + 1])
    except json.JSONDecodeError as fehler:
        raise DeveloperAntwortFehler(
            f"Die Antwort enthält kein gültiges JSON ({fehler.msg})"
        ) from fehler


def _dateien(wert: object) -> tuple[DateiAuftrag, ...]:
    if not isinstance(wert, list):
        raise DeveloperAntwortFehler("dateien muss eine Liste sein")
    if len(wert) > MAX_DATEIEN:
        raise DeveloperAntwortFehler(
            f"Zu viele Dateien: {len(wert)}, erlaubt {MAX_DATEIEN}"
        )
    ergebnis: list[DateiAuftrag] = []
    gesehen: set[str] = set()
    for eintrag in wert:
        if not isinstance(eintrag, Mapping):
            raise DeveloperAntwortFehler("Jede Datei muss ein Objekt sein")
        if set(eintrag) - _ERLAUBTE_DATEI_FELDER:
            raise DeveloperAntwortFehler("Unbekannte Felder in einer Datei")
        pfad, inhalt = eintrag.get("pfad"), eintrag.get("inhalt")
        if not isinstance(pfad, str) or not isinstance(inhalt, str):
            raise DeveloperAntwortFehler("pfad und inhalt müssen Text sein")
        try:
            geprueft = pruefe_datei(pfad, inhalt)
        except WorkspaceViolation as fehler:
            raise DeveloperAntwortFehler(str(fehler)) from fehler
        if geprueft in gesehen:
            raise DeveloperAntwortFehler(f"Pfad doppelt angegeben: {geprueft!r}")
        gesehen.add(geprueft)
        ergebnis.append(DateiAuftrag(geprueft, inhalt))
    return tuple(ergebnis)


def _befehle(wert: object) -> tuple[tuple[str, ...], ...]:
    if not isinstance(wert, list):
        raise DeveloperAntwortFehler("befehle muss eine Liste sein")
    if len(wert) > MAX_BEFEHLE:
        raise DeveloperAntwortFehler(
            f"Zu viele Befehle: {len(wert)}, erlaubt {MAX_BEFEHLE}"
        )
    ergebnis: list[tuple[str, ...]] = []
    for eintrag in wert:
        try:
            ergebnis.append(pruefe_befehl(eintrag))
        except JobRejected as fehler:
            raise DeveloperAntwortFehler(str(fehler)) from fehler
    return tuple(ergebnis)


def parse_developer_auftrag(text: str) -> DeveloperAuftrag:
    """Parst die Modellantwort; tolerant gegen Rahmen, streng im Inhalt."""
    daten = _json_aus_text(text)
    if not isinstance(daten, Mapping):
        raise DeveloperAntwortFehler("Die Antwort muss ein Objekt sein")
    if set(daten) - _ERLAUBTE_FELDER:
        raise DeveloperAntwortFehler(
            f"Unbekannte Felder: {sorted(set(daten) - _ERLAUBTE_FELDER)}"
        )
    if "projekt" not in daten:
        raise DeveloperAntwortFehler("projekt fehlt")
    if "dateien" not in daten:
        raise DeveloperAntwortFehler("dateien fehlt")
    try:
        projekt = pruefe_projekt(daten["projekt"])
    except WorkspaceViolation as fehler:
        raise DeveloperAntwortFehler(str(fehler)) from fehler
    return DeveloperAuftrag(
        projekt=projekt,
        dateien=_dateien(daten["dateien"]),
        befehle=_befehle(daten.get("befehle", [])),
    )


def projekt_aus_text(text: str) -> str | None:
    """Liest ``projekt: <name>`` aus dem Aufgabentext (erste Zeile gewinnt)."""
    treffer = _PROJEKT_ZEILE.search(text)
    return treffer.group(1) if treffer else None
