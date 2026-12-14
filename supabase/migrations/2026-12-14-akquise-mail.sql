-- Akquise: E-Mail an die Firma direkt aus dem Gesprächsmodus (2026-12-14)
--
-- Mark tippt die Adresse am Telefon ein, wählt eine Vorlage und drückt einmal "Senden". Das Dashboard legt nur einen
-- Auftrag in mail_auftraege ab; ein lokaler Dienst auf Marks PC (automatisierung/mail-senden.mjs) holt ihn ab, erzeugt bei
-- Terminvorlagen den Google-Meet-Link (Calendar) und sendet über Gmail. Schlüssel liegen nur in automatisierung/.env.
-- Vorlagentexte stehen privat in akquise_texte (Schlüssel mail_*), nicht im Repo.
-- Ohne drop/revoke, mehrfach ausführbar.

alter table akquise_firmen add column if not exists email text;

create table if not exists mail_auftraege (
  id            uuid primary key default gen_random_uuid(),
  user_id       uuid not null default auth.uid(),
  firma_id      uuid references akquise_firmen(id) on delete set null,
  erstellt_am   timestamptz not null default now(),
  empfaenger    text not null,
  vorlage       text not null,
  betreff       text not null,
  text          text not null,                 -- enthält ggf. den Platzhalter {meet}, den der Dienst beim Senden ersetzt
  termin_start  timestamptz,                   -- nur bei Terminvorlagen
  termin_dauer_min int not null default 15,
  status        text not null default 'bereit' check (status in ('bereit', 'wird_gesendet', 'gesendet', 'fehler')),
  fehler        text,
  meet_link     text,
  gesendet_am   timestamptz
);

create index if not exists mail_auftraege_status on mail_auftraege (user_id, status, erstellt_am desc);
create index if not exists mail_auftraege_firma on mail_auftraege (firma_id, erstellt_am desc);

alter table mail_auftraege enable row level security;

do $$
begin
  if not exists (select 1 from pg_policies where tablename = 'mail_auftraege' and policyname = 'mail_auftraege_eigene') then
    create policy mail_auftraege_eigene on mail_auftraege
      for all to authenticated
      using (user_id = auth.uid()) with check (user_id = auth.uid());
  end if;
end $$;

do $$
begin
  if not exists (select 1 from pg_policies where tablename = 'mail_auftraege' and policyname = 'kein_ranglisten_konto') then
    execute 'create policy kein_ranglisten_konto on mail_auftraege as restrictive for all to authenticated using ((select rl_rolle()) is null) with check ((select rl_rolle()) is null)';
  end if;
end $$;
