-- Bestellagent im Dashboard (Demo-Anbindung, 2026-12-07).
-- Der lokale Bestellagent (Ordner motoren-bestellagent) spiegelt seine Anfragen hierher, das Dashboard zeigt nur an.
-- Der Agent bestellt und sendet nie selbst; hier liegt nur der Stand, kein Mailtext ausser dem Betreff.
-- Benachrichtigungen laufen ueber die bestehende Tabelle meldungen (art 'bestellagent').
create table if not exists public.bestellagent_anfragen (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  quell_id integer not null,
  kunde text,
  betreff text,
  status text not null,
  hinweis boolean not null default false,
  eingang timestamptz,
  daten jsonb not null default '{}'::jsonb,
  aktualisiert_am timestamptz not null default now(),
  unique (user_id, quell_id)
);
create index if not exists bestellagent_anfragen_user_idx on public.bestellagent_anfragen (user_id, eingang desc);
alter table public.bestellagent_anfragen enable row level security;
create policy bestellagent_anfragen_lesen on public.bestellagent_anfragen for select to authenticated using (user_id = auth.uid());
create policy bestellagent_anfragen_schreiben on public.bestellagent_anfragen for all to authenticated using (user_id = auth.uid()) with check (user_id = auth.uid());
