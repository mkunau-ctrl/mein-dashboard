"""Persistierter Ereignis-Bus (Etappe E6, T1).

Agenten reden nicht direkt miteinander, sondern veröffentlichen Ereignisse.
Jedes Ereignis wird in ``task_events`` gespeichert (Tabelle aus E2, keine neue
Migration); Abonnenten werden anschließend im selben Prozess benachrichtigt.

Wichtig für den Betrieb: ``publish`` schreibt in den Speicher, ``notify``
meldet ein bereits gespeichertes Ereignis (z. B. einen Statuswechsel, den der
``TaskManager`` selbst geschrieben hat). Dadurch entstehen keine Duplikate.

``wait`` blockiert auf einer ``Condition`` statt zu pollen. Der Bus ist
prozesslokal; mehrere Prozesse würden ``LISTEN/NOTIFY`` brauchen (späterer
Ausbau, siehe Gesamtplan Entscheidung 3).
"""

from __future__ import annotations

import logging
import threading
from collections.abc import Callable

from core.repository import TaskEvent, TaskRepository

Handler = Callable[[TaskEvent], None]
_log = logging.getLogger(__name__)


class EventBus:
    """Speichert Ereignisse persistent und verteilt sie an Abonnenten."""

    def __init__(self, repository: TaskRepository) -> None:
        self._repo = repository
        self._typed: dict[str, list[Handler]] = {}
        self._wildcard: list[Handler] = []
        self._condition = threading.Condition()
        self._pending = 0
        self._closed = False
        #: Fehler von Abonnenten; ein defekter Abonnent stoppt die anderen nie.
        self.errors: list[BaseException] = []

    # -- Abonnenten ----------------------------------------------------
    @property
    def subscriber_count(self) -> int:
        """Anzahl registrierter Abonnenten (alle Typen zusammen)."""
        with self._condition:
            return len(self._wildcard) + sum(
                len(handler) for handler in self._typed.values()
            )

    def subscribe(
        self, event_type: str | None, handler: Handler
    ) -> Callable[[], None]:
        """Registriert ``handler`` für ``event_type`` (``None`` = alle Typen).

        Rückgabe ist die Abmeldefunktion.
        """
        with self._condition:
            if event_type is None:
                self._wildcard.append(handler)
            else:
                self._typed.setdefault(event_type, []).append(handler)

        def abmelden() -> None:
            with self._condition:
                if event_type is None:
                    if handler in self._wildcard:
                        self._wildcard.remove(handler)
                else:
                    liste = self._typed.get(event_type, [])
                    if handler in liste:
                        liste.remove(handler)
                    if not liste:
                        self._typed.pop(event_type, None)

        return abmelden

    # -- Ereignisse ----------------------------------------------------
    def publish(self, event: TaskEvent) -> TaskEvent:
        """Speichert das Ereignis in ``task_events`` und meldet es."""
        with self._condition:
            if self._closed:
                raise RuntimeError("Ereignis-Bus ist geschlossen")
        gespeichert = self._repo.add_event(event)
        self.notify(gespeichert)
        return gespeichert

    def notify(self, event: TaskEvent) -> None:
        """Meldet ein bereits gespeichertes Ereignis, ohne erneut zu schreiben."""
        with self._condition:
            if self._closed:
                return
            handler = [*self._wildcard, *self._typed.get(event.event_type, [])]
            self._pending += 1
            self._condition.notify_all()

        for eintrag in handler:
            try:
                eintrag(event)
            except Exception as exc:  # noqa: BLE001 – ein Abonnent darf nie den Bus kippen
                self.errors.append(exc)
                _log.warning("Abonnent für %s gescheitert: %s", event.event_type, type(exc).__name__)

    # -- Warten --------------------------------------------------------
    def wait(self, timeout: float | None = None) -> bool:
        """Wartet auf ein Ereignis oder ``wake``.

        Rückgabe ``True``, wenn seit dem letzten Aufruf etwas gemeldet wurde.
        ``timeout=None`` wartet unbegrenzt; ``timeout=0`` prüft nur.
        """
        with self._condition:
            if self._closed:
                return False
            if self._pending:
                self._pending = 0
                return True
            self._condition.wait(timeout)
            if self._closed:
                return False
            if self._pending:
                self._pending = 0
                return True
            return False

    def wake(self) -> None:
        """Weckt Wartende ohne Ereignis (z. B. für sauberes Herunterfahren)."""
        with self._condition:
            if self._closed:
                return
            self._pending += 1
            self._condition.notify_all()

    def close(self) -> None:
        """Schließt den Bus; danach werden keine Ereignisse mehr angenommen."""
        with self._condition:
            self._closed = True
            self._condition.notify_all()
