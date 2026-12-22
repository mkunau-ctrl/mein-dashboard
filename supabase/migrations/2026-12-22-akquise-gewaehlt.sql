-- Akquise: merken, wann Mark auf eine Telefonnummer getippt hat (2026-12-22). Ohne drop/revoke, mehrfach ausführbar.
alter table akquise_firmen add column if not exists gewaehlt_am timestamptz;
alter table akquise_kanzleien add column if not exists gewaehlt_am timestamptz;
