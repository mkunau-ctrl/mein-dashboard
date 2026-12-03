"""Windows-Starter des Brücken-Dienstes (B2, T5).

Aufruf aus dem Projektordner::

    .venv\\Scripts\\python -m scripts.bruecke_dienst

Die Logik liegt in :mod:`bruecke.start` und wird per ``runpy`` gestartet.
Dieser Starter importiert das Windows-Paket ``bruecke`` bewusst nicht
statisch: Es gehört nicht in das Docker-Image des Workers, das nur
``core``, ``agents``, ``gateway``, ``dashboard`` und ``scripts`` kopiert.
"""

from __future__ import annotations

import runpy

if __name__ == "__main__":
    runpy.run_module("bruecke.start", run_name="__main__", alter_sys=True)
