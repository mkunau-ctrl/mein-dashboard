"""Lokale Zweitkopie der Brücken-Nachrichten."""

from __future__ import annotations

import json
from pathlib import Path

from bruecke.archiv import ArchivStore
from bruecke.store import FakeBrueckeStore, Nachricht, Sitzung

USER = "u1"


def _roh(nid: str, text: str = "hallo") -> Nachricht:
    return Nachricht(user_id=USER, id=nid, sitzung_id="s1", rolle="roh", text=text)


def test_einfuegen_wird_archiviert(tmp_path: Path) -> None:
    innen = FakeBrueckeStore()
    store = ArchivStore(innen, tmp_path / "archiv")
    store.einfuegen(_roh("n1", "Umlaute äöü"))
    zeilen = (tmp_path / "archiv" / "s1.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(zeilen) == 1
    daten = json.loads(zeilen[0])
    assert daten["id"] == "n1"
    assert daten["text"] == "Umlaute äöü"
    assert len(innen.zeilen(USER)) == 1


def test_offene_nutzerzeilen_werden_archiviert_und_nicht_doppelt(tmp_path: Path) -> None:
    innen = FakeBrueckeStore()
    innen.sitzung_anlegen(Sitzung(user_id=USER, id="s1"))
    innen.einfuegen(_roh("n1"))
    store = ArchivStore(innen, tmp_path)
    for _ in range(3):
        store.offene_nutzerzeilen(USER)
    zeilen = (tmp_path / "s1.jsonl").read_text(encoding="utf-8").splitlines()
    assert len(zeilen) == 1


def test_archivfehler_stoppt_den_dienst_nicht(tmp_path: Path) -> None:
    datei = tmp_path / "blockiert"
    datei.write_text("x", encoding="utf-8")  # Ordner kann nicht angelegt werden
    innen = FakeBrueckeStore()
    store = ArchivStore(innen, datei / "archiv")
    store.einfuegen(_roh("n1"))
    assert len(innen.zeilen(USER)) == 1


def test_sitzungsname_wird_dateisicher(tmp_path: Path) -> None:
    innen = FakeBrueckeStore()
    store = ArchivStore(innen, tmp_path)
    store.einfuegen(
        Nachricht(user_id=USER, id="n1", sitzung_id="../../x", rolle="roh", text="t")
    )
    assert [p.name for p in tmp_path.iterdir()] == ["______x.jsonl"]
