-- Freigaben: Agenten legen Aktionen ab, die Mark bestaetigen muss (Telegram-Knoepfe oder Dashboard).
create table if not exists public.freigaben (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null default auth.uid(),
  agent text not null,
  aktion text not null,
  text text not null,
  status text not null default 'offen' check (status in ('offen','ja','nein')),
  erstellt_am timestamptz not null default now(),
  entschieden_am timestamptz,
  telegram_msg_id bigint
);
create index if not exists freigaben_offen_idx on public.freigaben (user_id, status);
alter table public.freigaben enable row level security;
create policy freigaben_eigene on public.freigaben for all to authenticated
  using (user_id = auth.uid()) with check (user_id = auth.uid());
