-- Testkopie des Dashboard-Schemas (E16-T3).
--
-- Quelle: mein-dashboard/supabase/migrations/2026-11-21-aurora.sql.
-- Bewusst NICHT enthalten: Default `auth.uid()`, RLS/Policies, Rollen,
-- Realtime-Publikation. `user_id` hat hier keinen Default; der Sync schreibt
-- sie immer explizit. Spalten, Checks und Primärschlüssel sind identisch.
--
-- Nur für das lokale Test-Postgres (AURORA_TEST_DB_URL), nie für Supabase.

drop table if exists aurora_agenten cascade;
drop table if exists aurora_aufgaben cascade;
drop table if exists aurora_ereignisse cascade;
drop table if exists aurora_status cascade;
drop table if exists aurora_chat cascade;
drop table if exists aurora_auftraege cascade;

create table aurora_agenten (
  user_id              uuid not null,
  agent                text not null,
  titel                text not null default '',
  beschreibung         text not null default '',
  status               text not null default 'bereit' check (status in ('bereit', 'arbeitet', 'wartet', 'fehler', 'aus')),
  aufgabenklasse       text,
  aktuelle_aufgabe_id  uuid,
  aktuelle_aufgabe     text,
  offene_aufgaben      integer not null default 0,
  heute_aufrufe        integer not null default 0,
  heute_kosten_eur     numeric(10, 4) not null default 0,
  zuletzt_aktiv        timestamptz,
  aktualisiert_am      timestamptz not null default now(),
  primary key (user_id, agent)
);

create table aurora_aufgaben (
  user_id          uuid not null,
  id               uuid not null,
  eltern_id        uuid,
  agent            text,
  status           text not null,
  quelle           text not null default 'api',
  eingabe          text not null default '',
  erfolgskriterium text not null default '',
  ergebnis         text,
  kosten_eur       numeric(10, 4) not null default 0,
  erstellt_am      timestamptz not null default now(),
  aktualisiert_am  timestamptz not null default now(),
  primary key (user_id, id)
);
create index aurora_aufgaben_aktuell on aurora_aufgaben (user_id, aktualisiert_am desc);
create index aurora_aufgaben_eltern on aurora_aufgaben (user_id, eltern_id);

create table aurora_ereignisse (
  user_id      uuid not null,
  aurora_id    bigint not null,
  aufgabe_id   uuid,
  zeitpunkt    timestamptz not null,
  akteur       text not null default '',
  art          text not null default '',
  von_status   text,
  nach_status  text,
  detail       text not null default '',
  primary key (user_id, aurora_id)
);
create index aurora_ereignisse_zeit on aurora_ereignisse (user_id, zeitpunkt desc);
create index aurora_ereignisse_aufgabe on aurora_ereignisse (user_id, aufgabe_id);

create table aurora_status (
  user_id               uuid primary key,
  budget_limit_eur      numeric(10, 2) not null default 25,
  budget_verbraucht_eur numeric(10, 4) not null default 0,
  budget_reserviert_eur numeric(10, 4) not null default 0,
  budget_stufe          text not null default 'OK',
  kill_switch           boolean not null default false,
  gesundheit            jsonb not null default '{}'::jsonb,
  agenten_aktiv         boolean not null default false,
  aktualisiert_am       timestamptz not null default now()
);

create table aurora_chat (
  user_id      uuid not null,
  id           uuid not null default gen_random_uuid(),
  agent        text not null,
  rolle        text not null check (rolle in ('nutzer', 'agent', 'system')),
  text         text not null check (char_length(text) between 1 and 8000),
  status       text not null default 'neu' check (status in ('neu', 'angenommen', 'in_arbeit', 'fertig', 'fehler')),
  aufgabe_id   uuid,
  erstellt_am  timestamptz not null default now(),
  primary key (user_id, id)
);
create index aurora_chat_verlauf on aurora_chat (user_id, agent, erstellt_am);
create index aurora_chat_neu on aurora_chat (user_id, status) where status = 'neu';

create table aurora_auftraege (
  user_id           uuid not null,
  id                uuid not null default gen_random_uuid(),
  agent             text not null default 'orchestrator',
  ziel              text not null check (char_length(ziel) between 1 and 8000),
  erfolgskriterium  text not null default '' check (char_length(erfolgskriterium) <= 2000),
  status            text not null default 'neu' check (status in ('neu', 'angenommen', 'abgelehnt', 'fehler')),
  aufgabe_id        uuid,
  fehler            text,
  erstellt_am       timestamptz not null default now(),
  primary key (user_id, id)
);
create index aurora_auftraege_neu on aurora_auftraege (user_id, status) where status = 'neu';
