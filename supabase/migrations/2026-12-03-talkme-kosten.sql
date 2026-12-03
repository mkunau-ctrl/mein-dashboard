-- TalkMe-Kosten live im Dashboard: TalkMe meldet pro Diktat Kosten (Cent, Art, Menge) ueber eine Funktion mit geheimem Token.
-- Nie Text oder Audio. Lesen darf nur Mark (RLS), schreiben nur die Funktion (Token-Hash steht in talkme_konfig, ohne Policy = nicht lesbar).
create table if not exists public.talkme_kosten (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null,
  zeit timestamptz not null default now(),
  art text not null check (art in ('erkennung', 'glaettung', 'prompt')),
  cent numeric(10,4) not null check (cent >= 0),
  menge numeric(12,2)
);
create index if not exists talkme_kosten_user_zeit_idx on public.talkme_kosten (user_id, zeit desc);
alter table public.talkme_kosten enable row level security;
create policy talkme_kosten_lesen on public.talkme_kosten for select to authenticated using (user_id = auth.uid());

create table if not exists public.talkme_konfig (
  id int primary key default 1 check (id = 1),
  token_hash text not null,
  user_id uuid not null
);
alter table public.talkme_konfig enable row level security;

create or replace function public.talkme_kosten_eintragen(p_token text, p_art text, p_cent numeric, p_menge numeric default null)
returns void
language plpgsql
security definer
set search_path = public, extensions
as $$
declare k public.talkme_konfig;
begin
  select * into k from public.talkme_konfig where id = 1;
  if k.token_hash is null or encode(digest(coalesce(p_token, ''), 'sha256'), 'hex') <> k.token_hash then
    raise exception 'nicht erlaubt' using errcode = '42501';
  end if;
  if p_art not in ('erkennung', 'glaettung', 'prompt') or p_cent is null or p_cent < 0 or p_cent > 500 then
    raise exception 'ungueltig' using errcode = '22023';
  end if;
  insert into public.talkme_kosten (user_id, art, cent, menge) values (k.user_id, p_art, p_cent, p_menge);
end;
$$;
grant execute on function public.talkme_kosten_eintragen(text, text, numeric, numeric) to anon, authenticated;

alter publication supabase_realtime add table public.talkme_kosten;
