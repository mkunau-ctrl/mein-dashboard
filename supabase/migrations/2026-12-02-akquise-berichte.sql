-- Akquise: Kurzbericht nach jedem aufgenommenen Anruf (2026-12-02)
--
-- Der Live-Assistent (automatisierung/gespraechs-assistent) fasst jeden Anruf nach dem Stopp kurz zusammen.
-- Das Dashboard holt den Bericht vom lokalen Dienst und legt ihn hier ab; die Startseite zeigt den neuesten.
-- Es wird NUR die Zusammenfassung gespeichert, nie die Abschrift. Neue Kartenvorschläge aus dem Gespräch
-- landen als status 'vorschlag' (quelle 'gelernt') in akquise_situationen und warten auf Marks Freigabe.
-- Ohne drop/revoke, mehrfach ausführbar.

create table if not exists akquise_berichte (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null default auth.uid(),
  firma_id           uuid references akquise_firmen(id) on delete set null,
  erstellt_am        timestamptz not null default now(),
  dauer_s            int check (dauer_s >= 0),
  zusammenfassung    text not null default '',
  ergebnis           text,
  naechster_schritt  text,
  gut                text,
  besser             text,
  einwaende          jsonb not null default '[]'::jsonb,   -- [{erkannt, lief_gut}]
  karten_genutzt     text[] not null default '{}',          -- IDs der Karten, aus denen die KI vorgeschlagen hat
  neue_karten        text[] not null default '{}'           -- IDs der neu gelernten Kartenvorschläge
);

create index if not exists akquise_berichte_zeit on akquise_berichte (user_id, erstellt_am desc);

alter table akquise_berichte enable row level security;

do $$
begin
  if not exists (select 1 from pg_policies where tablename = 'akquise_berichte' and policyname = 'akquise_berichte_eigene') then
    create policy akquise_berichte_eigene on akquise_berichte
      for all to authenticated
      using (user_id = auth.uid()) with check (user_id = auth.uid());
  end if;
end $$;

-- Rangliste-Konten (rl_rolle) dürfen nichts davon sehen, wie bei allen Akquise-Tabellen.
do $$
begin
  if not exists (select 1 from pg_policies where tablename = 'akquise_berichte' and policyname = 'kein_ranglisten_konto') then
    execute 'create policy kein_ranglisten_konto on akquise_berichte as restrictive for all to authenticated using ((select rl_rolle()) is null) with check ((select rl_rolle()) is null)';
  end if;
end $$;
