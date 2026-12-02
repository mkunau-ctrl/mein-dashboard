-- Akquise: drei neue Anruf-Ergebnisse (2026-12-02)
--
--   unterlagen   Mail an den Entscheider vereinbart
--   spaeter      in Wochen oder Monaten wieder melden
--   ungueltig    Nummer oder Firma stimmt nicht
--
-- Achtung: Diese Datei enthält "drop constraint" (Prüfungen lassen sich nur so ändern). Sie wird deshalb NICHT
-- über den Supabase-Connector angewendet (der hängt bei so etwas an einer Rückfrage), sondern über die
-- Management-API, z. B. mit sql_ausfuehren() aus kaltakquise\_technik\dashboard\nach_supabase.py.
-- Mehrfaches Ausführen ist unschädlich.

begin;

alter table akquise_anrufe drop constraint if exists akquise_anrufe_ergebnis_check;

alter table akquise_anrufe add constraint akquise_anrufe_ergebnis_check
  check (ergebnis in ('nicht_erreicht', 'mailbox', 'vorzimmer', 'rueckruf', 'gespraech', 'termin',
                      'kein_interesse', 'gesperrt', 'unterlagen', 'spaeter', 'ungueltig'));

commit;
