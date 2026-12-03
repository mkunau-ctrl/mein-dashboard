-- AURORA-Kern (Rolle aurora_sync) darf Profile und Wissen lesen, Wissen nur als Vorschlag anlegen
-- und Freigaben anlegen/lesen. Aktivieren/Entscheiden bleibt bei Mark (authenticated).
grant select on public.agent_profile to aurora_sync;
grant select, insert on public.agent_wissen to aurora_sync;
grant select, insert on public.freigaben to aurora_sync;
grant execute on function public.agent_wissen_suche(text, text, integer, uuid) to aurora_sync;

create policy agent_profile_sync_lesen on public.agent_profile for select to aurora_sync using (true);
create policy agent_wissen_sync_lesen on public.agent_wissen for select to aurora_sync using (true);
create policy agent_wissen_sync_vorschlag on public.agent_wissen for insert to aurora_sync
  with check (status = 'vorschlag' and vertrauen in ('eigen', 'extern'));
create policy freigaben_sync_lesen on public.freigaben for select to aurora_sync using (true);
create policy freigaben_sync_anlegen on public.freigaben for insert to aurora_sync
  with check (status = 'offen');
