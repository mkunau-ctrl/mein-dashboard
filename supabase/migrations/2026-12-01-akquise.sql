-- Akquise-Bereich (2026-12-01)
--
-- Telefon-Akquise für KI-Automationen bei Betrieben in Lemgo, Detmold und Lage.
-- akquise_firmen: die Anrufliste (eine Zeile pro Firma) mit Steckbrief und aktuellem Stand.
-- akquise_anrufe: jedes Telefonat als eigene Zeile (Verlauf, Auswertung "1 von 100").
-- akquise_texte:  Gesprächsskript und Angebotstext als Markdown. Sie liegen bewusst NUR in der
--                 Datenbank, weil das Repo öffentlich ist (keine Firmendaten, kein Verkaufsskript im Code).
-- Claude trägt Firmen und Texte ein (user_id explizit setzen), Mark trägt im Dashboard Ergebnisse ein.
-- Idempotent, ohne drop/revoke.

create table if not exists akquise_firmen (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null default auth.uid(),
  erstellt_am        timestamptz not null default now(),
  aktualisiert_am    timestamptz not null default now(),
  rang               int not null default 999,
  prio               text not null default 'B' check (prio in ('A', 'B', 'C')),
  firma              text not null,
  ort                text,
  branche            text,
  chef               text,
  chef_rolle         text,
  anrede             text,          -- so fragst du nach ihm/ihr, z. B. "Frau Muster" (Nominativ)
  telefon            text,
  telefon_hinweis    text,
  website            text,
  groesse            text,
  befund             text,          -- was öffentlich zu sehen ist (Beleg)
  problem            text,          -- wahrscheinliches Problem in seinen Worten
  loesung            text,          -- passende KI-Automation
  nutzen             text,
  einstieg           text,          -- "Viele ... erzählen mir, dass ..."
  fragen             text,          -- eine Frage pro Zeile
  vorsicht           text,
  quelle             text,
  status             text not null default 'offen'
                     check (status in ('offen', 'nicht_erreicht', 'rueckruf', 'gespraech', 'termin',
                                       'kein_interesse', 'gesperrt', 'kunde')),
  versuche           int not null default 0,
  letzter_kontakt    timestamptz,
  wiedervorlage      date,
  naechster_schritt  text,
  empfang_name       text,          -- Name der Person am Empfang (nächster Einstieg)
  notiz              text not null default ''
);

create index if not exists akquise_firmen_user_rang on akquise_firmen (user_id, rang);

create table if not exists akquise_anrufe (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null default auth.uid(),
  firma_id           uuid not null references akquise_firmen (id) on delete cascade,
  erstellt_am        timestamptz not null default now(),
  ergebnis           text not null
                     check (ergebnis in ('nicht_erreicht', 'mailbox', 'vorzimmer', 'rueckruf', 'gespraech',
                                         'termin', 'kein_interesse', 'gesperrt')),
  mit_wem            text,
  notiz              text not null default '',
  naechster_schritt  text,
  wiedervorlage      date
);

create index if not exists akquise_anrufe_user_zeit on akquise_anrufe (user_id, erstellt_am desc);
create index if not exists akquise_anrufe_firma on akquise_anrufe (firma_id, erstellt_am desc);

create table if not exists akquise_texte (
  user_id            uuid not null default auth.uid(),
  schluessel         text not null,
  titel              text not null,
  inhalt             text not null,
  aktualisiert_am    timestamptz not null default now(),
  primary key (user_id, schluessel)
);

alter table akquise_firmen enable row level security;
alter table akquise_anrufe enable row level security;
alter table akquise_texte enable row level security;

do $$
declare t text;
begin
  foreach t in array array['akquise_firmen', 'akquise_anrufe', 'akquise_texte'] loop
    if not exists (select 1 from pg_policies where tablename = t and policyname = t || '_eigene') then
      execute format('create policy %I on %I for all to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid())',
                     t || '_eigene', t);
    end if;
    -- Ranglisten-Konten (chef/liste@rangliste.local) dürfen hier nichts sehen, wie auf allen anderen Tabellen.
    if not exists (select 1 from pg_policies where tablename = t and policyname = 'kein_ranglisten_konto') then
      execute format('create policy kein_ranglisten_konto on %I as restrictive for all to authenticated using ((select rl_rolle()) is null) with check ((select rl_rolle()) is null)', t);
    end if;
  end loop;
end $$;
