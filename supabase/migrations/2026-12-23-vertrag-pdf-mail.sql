-- Vertragsmail mit PDF (2026-12-23): Der Mail-Auftrag merkt sich den Vertrag, damit der Versand-Dienst das PDF bauen kann.
-- Ohne drop/revoke, mehrfach ausführbar.

alter table mail_auftraege add column if not exists vertrag_id uuid references vertraege(id) on delete set null;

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

  -- Immer ein Mail-Auftrag: der Versand-Dienst setzt Marks eigene Adresse aus .env ein und hängt das PDF an.
  insert into mail_auftraege (user_id, firma_id, vertrag_id, empfaenger, vorlage, betreff, text)
    values (v.user_id, v.firma_id, v.id,
            case when v.benachrichtigung_an ~ '^[^[:space:]@<>(),;:"]+@[^[:space:]@<>(),;:"]+\.[^[:space:]@<>(),;:"]{2,}$' then v.benachrichtigung_an else 'eigene-adresse-fehlt' end,
            'vertrag_unterschrieben', 'Vertrag unterschrieben: ' || firma,
            'Der Vertrag mit ' || firma || E' wurde soeben unterschrieben.\n\nUnterschrieben von: ' || btrim(p_name)
            || E'\nZeitpunkt: ' || to_char(now() at time zone 'Europe/Berlin', 'DD.MM.YYYY HH24:MI') || E' Uhr'
            || E'\n\nDen vollständigen Vertrag mit Unterschrift findest du als PDF im Anhang.');
  return jsonb_build_object('ok', true, 'pruefsumme', summe);
end $$;

