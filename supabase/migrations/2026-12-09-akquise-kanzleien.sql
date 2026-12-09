-- Akquise: Steuerkanzleien OWL (2026-12-09)
--
-- akquise_kanzleien:         eine Zeile pro Kanzlei (Telefon, Ansprechpartner, Status, Interesse, nächster Schritt).
-- akquise_kanzlei_kontakte:  jeder Anruf als eigene Zeile (Verlauf), wie im Leitfaden Abschnitt 8.
-- Nur Schema. Die Stammdaten (Namen, Telefonnummern) gehören NICHT ins Repo, sie werden direkt in der Datenbank eingetragen.
-- Idempotent, ohne drop/revoke.

create table if not exists akquise_kanzleien (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null default auth.uid(),
  erstellt_am        timestamptz not null default now(),
  aktualisiert_am    timestamptz not null default now(),
  nr                 int not null default 999,
  kanzlei            text not null,
  ort                text,
  telefon            text,
  telefon_pruefung   text not null default 'ungeprueft'
                     check (telefon_pruefung in ('offiziell', 'verzeichnis', 'widerspruechlich', 'ungeprueft')),
  ansprechpartner    text,
  namen_pruefung     text not null default 'ungeprueft'
                     check (namen_pruefung in ('offiziell', 'verzeichnis', 'ungeprueft')),
  status             text not null default 'neu'
                     check (status in ('neu', 'nicht_angerufen', 'empfang_erreicht', 'entscheider_erreicht',
                                       'rueckruf', 'qualifiziert', 'termin', 'demo', 'angebot', 'pilot',
                                       'kein_interesse', 'nicht_kontaktieren')),
  interesse          text check (interesse in ('hoch', 'mittel', 'niedrig')),
  problem            text,
  software           text,
  ki_erfahrung       text,
  zeitaufwand        text,
  email              text,
  naechster_schritt  text check (naechster_schritt in ('anruf', 'demo', 'rueckruf', 'absage', 'klaeren')),
  wiedervorlage      date,
  termin_am          timestamptz,
  letzter_kontakt    timestamptz,
  hinweis            text not null default '',
  notiz              text not null default ''
);

create index if not exists akquise_kanzleien_user_nr on akquise_kanzleien (user_id, nr);

create table if not exists akquise_kanzlei_kontakte (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null default auth.uid(),
  kanzlei_id         uuid not null references akquise_kanzleien (id) on delete cascade,
  erstellt_am        timestamptz not null default now(),
  ergebnis           text not null
                     check (ergebnis in ('nicht_erreicht', 'empfang', 'entscheider', 'rueckruf', 'termin',
                                         'kein_interesse', 'nicht_kontaktieren')),
  mit_wem            text,
  notiz              text not null default ''
);

create index if not exists akquise_kanzlei_kontakte_kanzlei on akquise_kanzlei_kontakte (kanzlei_id, erstellt_am desc);

alter table akquise_kanzleien enable row level security;
alter table akquise_kanzlei_kontakte enable row level security;

do $$
declare t text;
begin
  foreach t in array array['akquise_kanzleien', 'akquise_kanzlei_kontakte'] loop
    if not exists (select 1 from pg_policies where tablename = t and policyname = t || '_eigene') then
      execute format('create policy %I on %I for all to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid())',
                     t || '_eigene', t);
    end if;
    -- Ranglisten-Konten dürfen hier nichts sehen, wie auf allen anderen Tabellen.
    if not exists (select 1 from pg_policies where tablename = t and policyname = 'kein_ranglisten_konto') then
      execute format('create policy kein_ranglisten_konto on %I as restrictive for all to authenticated using ((select rl_rolle()) is null) with check ((select rl_rolle()) is null)', t);
    end if;
  end loop;
end $$;
