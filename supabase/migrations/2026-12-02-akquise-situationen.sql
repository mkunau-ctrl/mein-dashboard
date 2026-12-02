-- Akquise: Situationskatalog, Behauptungsregister und Formular v2 (2026-12-02)
--
-- akquise_situationen:   der Katalog der Gesprächs-Karten (ID wie 'EW-06'). Quelle der Wahrheit für Weiche,
--                        Schnellwahl und Karten im Gesprächsmodus. Die Texte liegen bewusst NUR hier, nie im
--                        öffentlichen Repo; eingespielt wird aus dem privaten Ordner kaltakquise\_technik.
--                        status: vorschlag (Entwurf) -> aktiv (von Mark freigegeben) -> archiv.
-- akquise_behauptungen:  Register "Was darf ich am Telefon sagen" mit Stand (gedeckt / ungeprueft / nicht_gedeckt).
-- akquise_anrufe:        neue Spalten für Formular v2 (Karten, Phase, Variante, Dauer, Interesse, Rückruf mit Uhrzeit, Mail).
-- akquise_firmen:        neue Spalten für Anlass, Kontakt und den Rückruf mit Uhrzeit.
-- Die drei neuen Ergebnisse (unterlagen, spaeter, ungueltig) brauchen eine geänderte Prüfung:
-- siehe 2026-12-02-akquise-ergebnisse.sql. Diese Datei ist idempotent und ohne drop/revoke.

create table if not exists akquise_situationen (
  user_id            uuid not null default auth.uid(),
  id                 text not null,       -- Karten-ID, bleibt für immer gleich, z. B. 'EW-06'
  gruppe             text not null,       -- VB LT WE VZ ST EW FR ER TE RE NA RZ (weitere möglich)
  nr                 int not null default 0,
  phase              text check (phase in ('wer', 'start', 'problem', 'erzaehlen', 'termin', 'ende')),  -- null = jederzeit
  partner            text,                -- Gegenüber: chef, empfang, leitung, wer, ich
  titel              text not null,       -- Auslöser oder Situation, wie sie im Gespräch klingt
  kurz               text,                -- kurzer Name für Tasten und Listen
  taste              text,                -- Schnellwahl: 1 bis 9, 0, F1, F2
  trigger_woerter    text[] not null default '{}',
  trigger_beispiele  text[] not null default '{}',
  bedeutung          text,                -- "Dahinter": was das Gegenüber meistens meint
  antwort            text not null default '',   -- "Du sagst oder machst"
  folgefrage         text,                -- "Danach"
  eintrag            text,                -- Hinweis fürs Ergebnis-Formular, wie im Katalog geschrieben
  ergebnis_code      text,                -- vorgeschlagenes Ergebnis (eines der elf)
  mit_wem_code       text,                -- vorgeschlagenes "mit wem": chef, vorzimmer, mitarbeiter, niemand
  warum              text,                -- bei Vorab-Check, Nachbereitung und Rettungszügen: Warum / Wenn nicht
  nicht_sagen        text,
  behauptungen       text[] not null default '{}',   -- Nummern aus akquise_behauptungen
  quelle             text,                -- Gespräch, Gespräch*, Skript, neu, KI
  status             text not null default 'vorschlag' check (status in ('aktiv', 'vorschlag', 'archiv')),
  version            int not null default 1,
  erstellt_am        timestamptz not null default now(),
  aktualisiert_am    timestamptz not null default now(),
  primary key (user_id, id)
);

create unique index if not exists akquise_situationen_taste on akquise_situationen (user_id, taste) where taste is not null;
create index if not exists akquise_situationen_gruppe on akquise_situationen (user_id, gruppe, nr);

create table if not exists akquise_behauptungen (
  user_id            uuid not null default auth.uid(),
  nr                 int not null,
  satz               text not null,
  wo                 text,
  stand              text not null default 'ungeprueft' check (stand in ('gedeckt', 'ungeprueft', 'nicht_gedeckt')),
  stand_text         text,
  empfehlung         text,
  aktualisiert_am    timestamptz not null default now(),
  primary key (user_id, nr)
);

alter table akquise_situationen enable row level security;
alter table akquise_behauptungen enable row level security;

do $$
declare t text;
begin
  foreach t in array array['akquise_situationen', 'akquise_behauptungen'] loop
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

-- Formular v2: was im Gespräch passiert ist.
alter table akquise_anrufe
  add column if not exists einwaende     text[] not null default '{}',   -- Karten-IDs, die im Gespräch genutzt wurden
  add column if not exists phase_ende    text check (phase_ende in ('wer', 'start', 'problem', 'erzaehlen', 'termin', 'ende')),
  add column if not exists variante      text check (variante in ('A', 'B')),
  add column if not exists dauer_s       int check (dauer_s >= 0),
  add column if not exists interesse     smallint check (interesse between 0 and 3),
  add column if not exists rueckruf_um   timestamptz,                    -- Rückruf mit Uhrzeit
  add column if not exists kontakt_mail  text;

-- Firmen: Anlass für den Anruf, Kontakt, Rückruf mit Uhrzeit, Verweis auf den Termin im Kalender.
alter table akquise_firmen
  add column if not exists anlass          text,    -- ein belegbarer Satz aus dem Befund: Grund für den Anruf
  add column if not exists branche_key     text,
  add column if not exists einstieg_frage  text,    -- der Einstieg als Frage statt als Behauptung
  add column if not exists kontakt_mail    text,
  add column if not exists durchwahl       text,
  add column if not exists rueckruf_um     timestamptz,
  add column if not exists termin_id       uuid references termine (id) on delete set null;
