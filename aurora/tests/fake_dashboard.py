"""In-Memory-Ersatz für den Dashboard-Remote-Speicher (E16-Tests).

Kein Netz, keine Supabase: Alle Upserts und Abfragen laufen auf Dictionaries.
Der Fake hält die Daten je ``user_id`` getrennt und zählt Schreibzugriffe, damit
Tests „nur geänderte Zeilen“ und „einmaliges Aufräumen“ messen können.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import replace
from datetime import datetime

from core.dashboard_sync import (
    AgentZeile,
    AufgabenZeile,
    AuftragZeile,
    ChatZeile,
    EreignisZeile,
    StatusZeile,
)


class FakeRemoteStore:
    """Erfüllt das ``RemoteStore``-Protocol ohne Datenbank."""

    def __init__(self) -> None:
        self.status: dict[str, StatusZeile] = {}
        self.agenten: dict[str, dict[str, AgentZeile]] = {}
        self.aufgaben: dict[str, dict[str, AufgabenZeile]] = {}
        self.ereignisse: dict[str, dict[int, EreignisZeile]] = {}
        self.chat: dict[str, dict[str, ChatZeile]] = {}
        self.auftraege: dict[str, dict[str, AuftragZeile]] = {}
        self.status_aufrufe = 0
        self.aufgaben_aufrufe: list[Sequence[AufgabenZeile]] = []
        self.ereignis_aufrufe: list[Sequence[EreignisZeile]] = []
        self.loesch_aufrufe = 0
        self.fehler: Exception | None = None

    # -- Hilfen für Tests ---------------------------------------------
    def _pruefen(self) -> None:
        if self.fehler is not None:
            raise self.fehler

    def chat_anlegen(self, user_id: str, zeile: ChatZeile) -> None:
        self.chat.setdefault(user_id, {})[zeile.id] = zeile

    def auftrag_anlegen(self, user_id: str, zeile: AuftragZeile) -> None:
        self.auftraege.setdefault(user_id, {})[zeile.id] = zeile

    def chat_zeilen(self, user_id: str) -> list[ChatZeile]:
        return sorted(self.chat.get(user_id, {}).values(), key=lambda z: z.created_at)

    def auftrag_zeilen(self, user_id: str) -> list[AuftragZeile]:
        return sorted(self.auftraege.get(user_id, {}).values(), key=lambda z: z.created_at)

    # -- RemoteStore ---------------------------------------------------
    def upsert_status(self, user_id: str, zeile: StatusZeile) -> None:
        self._pruefen()
        self.status_aufrufe += 1
        self.status[user_id] = zeile

    def upsert_agenten(self, user_id: str, zeilen: Sequence[AgentZeile]) -> None:
        self._pruefen()
        ziel = self.agenten.setdefault(user_id, {})
        for zeile in zeilen:
            ziel[zeile.name] = zeile

    def upsert_aufgaben(self, user_id: str, zeilen: Sequence[AufgabenZeile]) -> None:
        self._pruefen()
        self.aufgaben_aufrufe.append(list(zeilen))
        ziel = self.aufgaben.setdefault(user_id, {})
        for zeile in zeilen:
            ziel[zeile.id] = zeile

    def upsert_ereignisse(self, user_id: str, zeilen: Sequence[EreignisZeile]) -> None:
        self._pruefen()
        self.ereignis_aufrufe.append(list(zeilen))
        ziel = self.ereignisse.setdefault(user_id, {})
        for zeile in zeilen:
            ziel[zeile.aurora_id] = zeile

    def delete_aelter(self, user_id: str, grenze: datetime) -> int:
        self._pruefen()
        self.loesch_aufrufe += 1
        aufgaben = self.aufgaben.get(user_id, {})
        alt = [key for key, zeile in aufgaben.items() if zeile.updated_at < grenze]
        for key in alt:
            del aufgaben[key]
        ereignisse = self.ereignisse.get(user_id, {})
        alt_e = [key for key, zeile in ereignisse.items() if zeile.created_at < grenze]
        for key in alt_e:
            del ereignisse[key]
        return len(alt) + len(alt_e)

    def chat_neu(self, user_id: str, limit: int = 10) -> list[ChatZeile]:
        self._pruefen()
        neu = [
            zeile
            for zeile in self.chat.get(user_id, {}).values()
            if zeile.rolle == "nutzer" and zeile.status == "neu"
        ]
        neu.sort(key=lambda z: z.created_at)
        return neu[:limit]

    def chat_verlauf(
        self, user_id: str, agent: str, vor_id: str, limit: int = 6
    ) -> list[ChatZeile]:
        self._pruefen()
        alle = [
            zeile
            for zeile in self.chat.get(user_id, {}).values()
            if zeile.agent == agent
        ]
        referenz = next((z.created_at for z in alle if z.id == vor_id), None)
        if referenz is None:
            return []
        davor = [z for z in alle if z.created_at < referenz]
        davor.sort(key=lambda z: z.created_at)
        return davor[-limit:]

    def chat_wartend(self, user_id: str, limit: int = 100) -> list[ChatZeile]:
        self._pruefen()
        wartend = [
            zeile
            for zeile in self.chat.get(user_id, {}).values()
            if zeile.rolle == "nutzer" and zeile.status in {"angenommen", "in_arbeit"}
        ]
        wartend.sort(key=lambda z: z.created_at)
        return wartend[:limit]

    def chat_status_setzen(
        self,
        user_id: str,
        chat_id: str,
        status: str,
        aufgabe_id: str | None = None,
        fehler: str | None = None,
    ) -> None:
        self._pruefen()
        zeile = self.chat.get(user_id, {}).get(chat_id)
        if zeile is None:
            return
        self.chat[user_id][chat_id] = replace(
            zeile,
            status=status,
            aufgabe_id=aufgabe_id or zeile.aufgabe_id,
        )

    def chat_antwort_einfuegen(self, user_id: str, zeile: ChatZeile) -> None:
        self._pruefen()
        self.chat.setdefault(user_id, {}).setdefault(zeile.id, zeile)

    def auftraege_neu(self, user_id: str, limit: int = 10) -> list[AuftragZeile]:
        self._pruefen()
        neu = [
            zeile
            for zeile in self.auftraege.get(user_id, {}).values()
            if zeile.status == "neu"
        ]
        neu.sort(key=lambda z: z.created_at)
        return neu[:limit]

    def auftrag_status_setzen(
        self,
        user_id: str,
        auftrag_id: str,
        status: str,
        aufgabe_id: str | None = None,
        fehler: str | None = None,
    ) -> None:
        self._pruefen()
        zeile = self.auftraege.get(user_id, {}).get(auftrag_id)
        if zeile is None:
            return
        self.auftraege[user_id][auftrag_id] = replace(
            zeile,
            status=status,
            aufgabe_id=aufgabe_id or zeile.aufgabe_id,
            fehler=fehler if fehler is not None else zeile.fehler,
        )
