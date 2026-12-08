"""Speicher-Port der Brücke mit In-Memory-Fake (B2, T1).

Alle Abfragen sind pro Nutzer und parametrisiert. Der Fake bildet dieselben
Regeln ab wie der Postgres-Speicher (T4): offene Nutzerzeilen sind
``roh``/``steuer`` mit Status ``neu``, älteste zuerst; Einfügen mit gleicher
ID ist idempotent.
"""

from __future__ import annotations

import threading
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any, Protocol, runtime_checkable

import psycopg

from bruecke.config import MAX_OFFEN, VERLAUF_MAX

ROLLEN = frozenset(
    {"roh", "prompt", "claude", "zusammenfassung", "steuer", "system"}
)
STATUS = frozenset(
    {"neu", "entwurf", "bereit", "gesendet", "laeuft", "fertig", "fehler"}
)
NUTZER_ROLLEN = frozenset({"roh", "steuer"})
STEUER_BEFEHLE = frozenset({"senden", "abbrechen"})


@dataclass(frozen=True, slots=True)
class Nachricht:
    """Eine Zeile aus ``bruecke_nachrichten``."""

    user_id: str
    id: str
    sitzung_id: str
    rolle: str
    text: str
    status: str = "neu"
    ref_id: str | None = None
    erstellt_am: datetime = field(default_factory=lambda: datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class Sitzung:
    """Eine Zeile aus ``bruecke_sitzungen``."""

    user_id: str
    id: str
    titel: str = ""
    projekt: str = ""
    claude_sitzung: str | None = None
    auto_senden: bool = False


@runtime_checkable
class BrueckeStore(Protocol):
    """Speicher-Port; der Dienst kennt nur diese Methoden."""

    def offene_nutzerzeilen(
        self, user_id: str, limit: int = MAX_OFFEN
    ) -> list[Nachricht]: ...

    def nachricht(self, user_id: str, nachricht_id: str) -> Nachricht | None: ...

    def einfuegen(self, nachricht: Nachricht) -> None: ...

    def status_setzen(
        self,
        user_id: str,
        nachricht_id: str,
        status: str,
        *,
        text: str | None = None,
    ) -> None: ...

    def verlauf(
        self, user_id: str, sitzung_id: str, limit: int = VERLAUF_MAX
    ) -> list[Nachricht]: ...

    def sitzung(self, user_id: str, sitzung_id: str) -> Sitzung | None: ...

    def claude_sitzung_speichern(
        self, user_id: str, sitzung_id: str, claude_sitzung: str
    ) -> None: ...

    def laufende(self, user_id: str) -> list[Nachricht]: ...


class FakeBrueckeStore:
    """In-Memory-Speicher für Tests – nie im echten Dienst aktiv."""

    def __init__(self) -> None:
        self._sperre = threading.RLock()
        self._zeilen: dict[str, Nachricht] = {}
        self._sitzungen: dict[tuple[str, str], Sitzung] = {}
        self._reihenfolge: dict[str, int] = {}
        self._zaehler = 0

    # -- Testhilfen ----------------------------------------------------
    def sitzung_anlegen(self, sitzung: Sitzung) -> None:
        with self._sperre:
            self._sitzungen[(sitzung.user_id, sitzung.id)] = sitzung

    def zeilen(self, user_id: str | None = None) -> list[Nachricht]:
        with self._sperre:
            werte = [
                zeile
                for zeile in self._zeilen.values()
                if user_id is None or zeile.user_id == user_id
            ]
        return sorted(werte, key=lambda zeile: self._reihenfolge[zeile.id])

    # -- Port ----------------------------------------------------------
    def offene_nutzerzeilen(
        self, user_id: str, limit: int = MAX_OFFEN
    ) -> list[Nachricht]:
        with self._sperre:
            offen = [
                zeile
                for zeile in self._zeilen.values()
                if zeile.user_id == user_id
                and zeile.rolle in NUTZER_ROLLEN
                and zeile.status == "neu"
            ]
        offen.sort(key=lambda zeile: (zeile.erstellt_am, self._reihenfolge[zeile.id]))
        return offen[: max(0, int(limit))]

    def nachricht(self, user_id: str, nachricht_id: str) -> Nachricht | None:
        with self._sperre:
            zeile = self._zeilen.get(nachricht_id)
        if zeile is None or zeile.user_id != user_id:
            return None
        return zeile

    def einfuegen(self, nachricht: Nachricht) -> None:
        if nachricht.rolle not in ROLLEN:
            raise ValueError("Rolle unbekannt")
        if nachricht.status not in STATUS:
            raise ValueError("Status unbekannt")
        with self._sperre:
            if nachricht.id in self._zeilen:
                return
            self._zaehler += 1
            self._zeilen[nachricht.id] = nachricht
            self._reihenfolge[nachricht.id] = self._zaehler

    def status_setzen(
        self,
        user_id: str,
        nachricht_id: str,
        status: str,
        *,
        text: str | None = None,
    ) -> None:
        if status not in STATUS:
            raise ValueError("Status unbekannt")
        with self._sperre:
            zeile = self._zeilen.get(nachricht_id)
            if zeile is None or zeile.user_id != user_id:
                return
            self._zeilen[nachricht_id] = Nachricht(
                user_id=zeile.user_id,
                id=zeile.id,
                sitzung_id=zeile.sitzung_id,
                rolle=zeile.rolle,
                text=zeile.text if text is None else text,
                status=status,
                ref_id=zeile.ref_id,
                erstellt_am=zeile.erstellt_am,
            )

    def verlauf(
        self, user_id: str, sitzung_id: str, limit: int = VERLAUF_MAX
    ) -> list[Nachricht]:
        with self._sperre:
            passend = [
                zeile
                for zeile in self._zeilen.values()
                if zeile.user_id == user_id and zeile.sitzung_id == sitzung_id
            ]
        passend.sort(key=lambda zeile: self._reihenfolge[zeile.id])
        if limit <= 0:
            return []
        return passend[-int(limit) :]

    def sitzung(self, user_id: str, sitzung_id: str) -> Sitzung | None:
        with self._sperre:
            return self._sitzungen.get((user_id, sitzung_id))

    def claude_sitzung_speichern(
        self, user_id: str, sitzung_id: str, claude_sitzung: str
    ) -> None:
        with self._sperre:
            alt = self._sitzungen.get((user_id, sitzung_id))
            if alt is None:
                return
            self._sitzungen[(user_id, sitzung_id)] = Sitzung(
                user_id=alt.user_id,
                id=alt.id,
                titel=alt.titel,
                projekt=alt.projekt,
                claude_sitzung=claude_sitzung,
                auto_senden=alt.auto_senden,
            )

    def laufende(self, user_id: str) -> list[Nachricht]:
        with self._sperre:
            laufend = [
                zeile
                for zeile in self._zeilen.values()
                if zeile.user_id == user_id and zeile.status == "laeuft"
            ]
        return sorted(laufend, key=lambda zeile: self._reihenfolge[zeile.id])


# -- Postgres ----------------------------------------------------------
DB_TIMEOUT_S = 10
_SPALTEN = "user_id, id, sitzung_id, rolle, text, status, ref_id, erstellt_am"


class BrueckeStoreFehler(RuntimeError):
    """Datenbankfehler ohne URL oder Zugangsdaten im Text."""


def _nachricht_aus(zeile: Sequence[Any]) -> Nachricht:
    return Nachricht(
        user_id=str(zeile[0]),
        id=str(zeile[1]),
        sitzung_id=str(zeile[2]),
        rolle=str(zeile[3]),
        text=str(zeile[4]),
        status=str(zeile[5]),
        ref_id=str(zeile[6]) if zeile[6] is not None else None,
        erstellt_am=zeile[7],
    )


class PostgresBrueckeStore:
    """``BrueckeStore`` gegen Supabase (psycopg, Transaction-Pooler).

    Faule Verbindung mit ``prepare_threshold=None`` für den Transaction-Mode,
    Timeout 10 s, ``sslmode`` aus der URL. Fehler werden zu
    :class:`BrueckeStoreFehler` mit reiner Fehlerart.
    """

    def __init__(self, url: str, *, timeout: int = DB_TIMEOUT_S) -> None:
        self._url = url
        self._timeout = timeout
        self._conn: psycopg.Connection | None = None
        self._sperre = threading.RLock()

    def _verbindung(self) -> psycopg.Connection:
        if self._conn is None or self._conn.closed:
            self._conn = psycopg.connect(
                self._url,
                autocommit=True,
                prepare_threshold=None,
                connect_timeout=self._timeout,
            )
        return self._conn

    def _trennen(self) -> None:
        if self._conn is not None:
            try:
                self._conn.close()
            except psycopg.Error:
                pass
            finally:
                self._conn = None

    def close(self) -> None:
        with self._sperre:
            self._trennen()

    def _ausfuehren(self, sql: str, params: Sequence[Any] = ()) -> list[Any]:
        try:
            with self._sperre:
                with self._verbindung().cursor() as cursor:
                    cursor.execute(sql, params)
                    return cursor.fetchall()
        except psycopg.Error as fehler:
            with self._sperre:
                self._trennen()
            raise BrueckeStoreFehler(
                f"Bruecken-Datenbank: {type(fehler).__name__}"
            ) from fehler

    def _aendern(self, sql: str, params: Sequence[Any]) -> int:
        try:
            with self._sperre:
                with self._verbindung().cursor() as cursor:
                    cursor.execute(sql, params)
                    return cursor.rowcount
        except psycopg.Error as fehler:
            with self._sperre:
                self._trennen()
            raise BrueckeStoreFehler(
                f"Bruecken-Datenbank: {type(fehler).__name__}"
            ) from fehler

    def offene_nutzerzeilen(
        self, user_id: str, limit: int = MAX_OFFEN
    ) -> list[Nachricht]:
        zeilen = self._ausfuehren(
            f"select {_SPALTEN} from bruecke_nachrichten "
            "where user_id = %s and rolle in ('roh', 'steuer') and status = 'neu' "
            "order by erstellt_am, id limit %s",
            (user_id, max(0, int(limit))),
        )
        return [_nachricht_aus(zeile) for zeile in zeilen]

    def nachricht(self, user_id: str, nachricht_id: str) -> Nachricht | None:
        zeilen = self._ausfuehren(
            f"select {_SPALTEN} from bruecke_nachrichten "
            "where user_id = %s and id = %s",
            (user_id, nachricht_id),
        )
        return _nachricht_aus(zeilen[0]) if zeilen else None

    def einfuegen(self, nachricht: Nachricht) -> None:
        if nachricht.rolle not in ROLLEN:
            raise ValueError("Rolle unbekannt")
        if nachricht.status not in STATUS:
            raise ValueError("Status unbekannt")
        self._aendern(
            "insert into bruecke_nachrichten "
            f"({_SPALTEN}) values (%s, %s, %s, %s, %s, %s, %s, %s) "
            "on conflict (user_id, id) do nothing",
            (
                nachricht.user_id,
                nachricht.id,
                nachricht.sitzung_id,
                nachricht.rolle,
                nachricht.text,
                nachricht.status,
                nachricht.ref_id,
                nachricht.erstellt_am,
            ),
        )

    def status_setzen(
        self,
        user_id: str,
        nachricht_id: str,
        status: str,
        *,
        text: str | None = None,
    ) -> None:
        if status not in STATUS:
            raise ValueError("Status unbekannt")
        self._aendern(
            "update bruecke_nachrichten set status = %s, text = coalesce(%s, text) "
            "where user_id = %s and id = %s",
            (status, text, user_id, nachricht_id),
        )

    def verlauf(
        self, user_id: str, sitzung_id: str, limit: int = VERLAUF_MAX
    ) -> list[Nachricht]:
        if limit <= 0:
            return []
        zeilen = self._ausfuehren(
            f"select {_SPALTEN} from bruecke_nachrichten "
            "where user_id = %s and sitzung_id = %s "
            "order by erstellt_am desc, id desc limit %s",
            (user_id, sitzung_id, int(limit)),
        )
        return [_nachricht_aus(zeile) for zeile in reversed(zeilen)]

    def sitzung(self, user_id: str, sitzung_id: str) -> Sitzung | None:
        zeilen = self._ausfuehren(
            "select user_id, id, titel, projekt, claude_sitzung, auto_senden "
            "from bruecke_sitzungen where user_id = %s and id = %s",
            (user_id, sitzung_id),
        )
        if not zeilen:
            return None
        zeile = zeilen[0]
        return Sitzung(
            user_id=str(zeile[0]),
            id=str(zeile[1]),
            titel=str(zeile[2] or ""),
            projekt=str(zeile[3] or ""),
            claude_sitzung=str(zeile[4]) if zeile[4] is not None else None,
            auto_senden=bool(zeile[5]),
        )

    def claude_sitzung_speichern(
        self, user_id: str, sitzung_id: str, claude_sitzung: str
    ) -> None:
        self._aendern(
            "update bruecke_sitzungen set claude_sitzung = %s, aktualisiert_am = now() "
            "where user_id = %s and id = %s",
            (claude_sitzung, user_id, sitzung_id),
        )

    def laufende(self, user_id: str) -> list[Nachricht]:
        zeilen = self._ausfuehren(
            f"select {_SPALTEN} from bruecke_nachrichten "
            "where user_id = %s and status = 'laeuft' "
            "order by erstellt_am, id",
            (user_id,),
        )
        return [_nachricht_aus(zeile) for zeile in zeilen]
