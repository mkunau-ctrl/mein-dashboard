-- Akquise: Vertrag per QR-Code, live im Call bearbeiten, Kunde unterschreibt am Handy (2026-12-22)
--
-- Mark legt im Dashboard Preis und Parameter fest, zeigt dem Kunden einen QR-Code. Der Kunde hat kein Konto: Er liest und
-- unterschreibt nur über die zwei Funktionen unten, mit einem langen, zufälligen Token. Die Tabelle selbst bleibt für
-- anonyme Nutzer gesperrt (RLS, keine Policy für anon). Unterschriebene Verträge sind gesperrt.
-- Ohne drop/revoke, mehrfach ausführbar.

create table if not exists vertraege (
  id                 uuid primary key default gen_random_uuid(),
  user_id            uuid not null default auth.uid(),
  firma_id           uuid references akquise_firmen(id) on delete set null,
  erstellt_am        timestamptz not null default now(),
  aktualisiert_am    timestamptz not null default now(),
  token              text not null unique check (length(token) >= 32),
  status             text not null default 'entwurf' check (status in ('entwurf', 'freigegeben', 'unterschrieben', 'zurueckgezogen')),
  version            int not null default 1,
  felder             jsonb not null default '{}'::jsonb,
  text_final         text not null default '',
  pruefsumme         text,
  benachrichtigung_an text,
  unterschrift_name  text,
  unterschrift_bild  text,
  unterschrieben_am  timestamptz,
  laeuft_ab_am       timestamptz not null default now() + interval '7 days'
);

create index if not exists vertraege_firma on vertraege (firma_id, erstellt_am desc);

alter table vertraege enable row level security;

do $$
begin
  if not exists (select 1 from pg_policies where tablename = 'vertraege' and policyname = 'vertraege_eigene') then
    create policy vertraege_eigene on vertraege
      for all to authenticated
      using (user_id = auth.uid()) with check (user_id = auth.uid());
  end if;
end $$;

do $$
begin
  if not exists (select 1 from pg_policies where tablename = 'vertraege' and policyname = 'kein_ranglisten_konto') then
    execute 'create policy kein_ranglisten_konto on vertraege as restrictive for all to authenticated using ((select rl_rolle()) is null) with check ((select rl_rolle()) is null)';
  end if;
end $$;

-- Schutz: Unterschriebene Verträge ändern oder löschen geht nie. Ändert sich der Text, steigt die Version, und ein
-- freigegebener Vertrag fällt zurück auf "entwurf" (der Kunde kann dann nicht mehr den alten Stand unterschreiben).
create or replace function vertraege_schutz() returns trigger
language plpgsql as $$
begin
  if tg_op = 'DELETE' then
    if old.status = 'unterschrieben' then raise exception 'Unterschriebene Verträge können nicht gelöscht werden.'; end if;
    return old;
  end if;
  if old.status = 'unterschrieben' then raise exception 'Unterschriebene Verträge sind gesperrt.'; end if;
  new.aktualisiert_am := now();
  if new.text_final is distinct from old.text_final then
    new.version := old.version + 1;
    if old.status = 'freigegeben' and new.status = 'freigegeben' then new.status := 'entwurf'; end if;
  end if;
  return new;
end $$;

create or replace trigger vertraege_schutz_update before update on vertraege
  for each row execute function vertraege_schutz();
create or replace trigger vertraege_schutz_delete before delete on vertraege
  for each row execute function vertraege_schutz();

-- Kunde liest: nur mit Token, nur was er sehen darf.
create or replace function vertrag_lesen(p_token text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare v vertraege;
begin
  if p_token is null or length(p_token) < 32 then return null; end if;
  select * into v from vertraege where token = p_token;
  if not found then return null; end if;
  if v.status <> 'unterschrieben' and v.laeuft_ab_am < now() then return jsonb_build_object('status', 'abgelaufen'); end if;
  return jsonb_build_object(
    'status', v.status, 'version', v.version, 'text', v.text_final,
    'name', v.unterschrift_name, 'unterschrieben_am', v.unterschrieben_am, 'pruefsumme', v.pruefsumme);
end $$;

-- Kunde unterschreibt: nur bei freigegeben, passender Version, genau einmal.
create or replace function vertrag_unterschreiben(p_token text, p_version int, p_name text, p_bild text) returns jsonb
language plpgsql security definer set search_path = public as $$
declare
  v vertraege;
  summe text;
  firma text;
begin
  if p_token is null or length(p_token) < 32 then raise exception 'Ungültiger Link.'; end if;
  select * into v from vertraege where token = p_token for update;
  if not found then raise exception 'Ungültiger Link.'; end if;
  if v.status = 'unterschrieben' then raise exception 'Dieser Vertrag ist schon unterschrieben.'; end if;
  if v.status <> 'freigegeben' then raise exception 'Der Vertrag ist noch nicht freigegeben.'; end if;
  if v.laeuft_ab_am < now() then raise exception 'Der Link ist abgelaufen.'; end if;
  if v.version <> p_version then raise exception 'Der Vertrag wurde geändert. Bitte neu lesen.'; end if;
  if p_name is null or length(btrim(p_name)) < 2 or length(p_name) > 120 then raise exception 'Bitte den vollen Namen eintragen.'; end if;
  if p_bild is null or p_bild not like 'data:image/png;base64,%' or length(p_bild) > 400000 then raise exception 'Die Unterschrift fehlt oder ist zu groß.'; end if;

  summe := encode(sha256(convert_to(v.text_final, 'utf8')), 'hex');
  update vertraege set status = 'unterschrieben', unterschrift_name = btrim(p_name), unterschrift_bild = p_bild,
    unterschrieben_am = now(), pruefsumme = summe where id = v.id;

  firma := coalesce(nullif(v.felder ->> 'firma', ''), 'Kunde');
  insert into meldungen (user_id, schluessel, art, titel, text, url)
    values (v.user_id, 'vertrag:' || v.id, 'vertrag', 'Vertrag unterschrieben: ' || firma,
            btrim(p_name) || ' hat den Vertrag unterschrieben.', '#/akquise')
    on conflict (user_id, schluessel) do nothing;

  if v.benachrichtigung_an is not null and v.benachrichtigung_an ~ '^[^[:space:]@<>(),;:"]+@[^[:space:]@<>(),;:"]+\.[^[:space:]@<>(),;:"]{2,}$' then
    insert into mail_auftraege (user_id, firma_id, empfaenger, vorlage, betreff, text)
      values (v.user_id, v.firma_id, v.benachrichtigung_an, 'vertrag_unterschrieben',
              'Vertrag unterschrieben: ' || firma,
              'Der Vertrag mit ' || firma || E' wurde soeben unterschrieben.\n\nUnterschrieben von: ' || btrim(p_name)
              || E'\nZeitpunkt: ' || to_char(now() at time zone 'Europe/Berlin', 'DD.MM.YYYY HH24:MI') || E' Uhr'
              || E'\nPrüfsumme des Vertragstexts (SHA-256, Anfang): ' || left(summe, 16)
              || E'\n\nDen vollständigen Vertrag mit Unterschrift findest du im Dashboard bei der Firma.');
  end if;
  return jsonb_build_object('ok', true, 'pruefsumme', summe);
end $$;

grant execute on function vertrag_lesen(text) to anon, authenticated;
grant execute on function vertrag_unterschreiben(text, int, text, text) to anon, authenticated;
