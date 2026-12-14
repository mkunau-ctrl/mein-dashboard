-- Akquise: Recap statt Live-Ansicht (2026-12-14)
--
-- Der Bericht nach einem Anruf wird zum Recap: dazu kommen die Skript-Treue (Note 1 bis 5 mit kurzen Listen)
-- und ein vereinbarter Termin samt Hinweis, ob er automatisch in `termine` eingetragen wurde.
-- Es wird weiterhin nie die Abschrift gespeichert. Ohne drop/revoke, mehrfach ausführbar.

alter table akquise_berichte add column if not exists skript jsonb;  -- {note, gehalten[], abgewichen[], fehlte[]}
alter table akquise_berichte add column if not exists termin jsonb;  -- {datum, zeit, ort, eingetragen}
