-- Testkopie des Brücken-Schemas (B2-T4).
--
-- Quelle: mein-dashboard-aurora/supabase/migrations/2026-11-22-bruecke.sql.
-- Bewusst NICHT enthalten: Defaults `auth.uid()`, RLS/Policies, Rolle
-- `bruecke_sync`, Realtime-Publikation. `user_id` hat hier keinen Default;
-- der Dienst schreibt sie immer explizit. Spalten, Checks und Indizes sind
-- identisch.
--
-- Nur für das lokale Test-Postgres (AURORA_TEST_DB_URL), nie für Supabase.

drop table if exists bruecke_nachrichten;
drop table if exists bruecke_sitzungen;

create table bruecke_sitzungen (
  user_id         uuid not null,
  id              uuid not null default gen_random_uuid(),
  titel           text not null default '' check (char_length(titel) <= 200),
  projekt         text not null default '' check (projekt ~ '^[A-Za-z0-9_-]{0,60}$'),
  claude_sitzung  text,
  auto_senden     boolean not null default false,
  erstellt_am     timestamptz not null default now(),
  aktualisiert_am timestamptz not null default now(),
  primary key (user_id, id)
);

create table bruecke_nachrichten (
  user_id      uuid not null,
  id           uuid not null default gen_random_uuid(),
  sitzung_id   uuid not null,
  rolle        text not null check (rolle in ('roh', 'prompt', 'claude', 'zusammenfassung', 'steuer', 'system')),
  text         text not null check (char_length(text) between 1 and 60000),
  status       text not null default 'neu' check (status in ('neu', 'entwurf', 'bereit', 'gesendet', 'laeuft', 'fertig', 'fehler')),
  ref_id       uuid,
  erstellt_am  timestamptz not null default now(),
  primary key (user_id, id)
);
create index bruecke_nachrichten_verlauf on bruecke_nachrichten (user_id, sitzung_id, erstellt_am);
create index bruecke_nachrichten_neu on bruecke_nachrichten (user_id, status) where status = 'neu';
