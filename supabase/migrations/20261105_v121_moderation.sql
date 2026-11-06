-- Voxarc Feed 1.2.1: guidelines acceptance, 1-report hide, signal accuracy reports, instant report alerts, 'useful' reaction.
-- 1) Community Guidelines acceptance (stored per user, required before commenting)
alter table public.profiles add column if not exists guidelines_accepted_at timestamptz;
alter table public.profiles add column if not exists guidelines_version text;
create or replace function public.accept_guidelines(v text default '2026-11-05') returns void language sql security definer set search_path = public as $$
  update profiles set guidelines_accepted_at = now(), guidelines_version = v where id = auth.uid();
$$;
revoke all on function public.accept_guidelines(text) from public, anon;
grant execute on function public.accept_guidelines(text) to authenticated;
drop policy if exists "comment as self" on public.comments;
create policy "comment as self" on public.comments for insert with check (
  auth.uid() = user_id and exists (select 1 from profiles p where p.id = auth.uid() and p.guidelines_accepted_at is not null));

-- 2) Moderation: one report hides a comment for everyone pending review
create or replace function public.auto_hide() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.target_type = 'comment' then
    update comments set hidden = true where id = new.target_id::bigint;
    new.status := 'pending_review';
  end if;
  return new;
end $$;
drop trigger if exists on_report on public.reports;
create trigger on_report before insert on public.reports for each row execute function public.auto_hide();
alter table public.reports drop constraint if exists reports_target_type_check;
alter table public.reports add constraint reports_target_type_check check (target_type in ('comment','user','signal'));
alter table public.reports add column if not exists alerted_at timestamptz;
drop policy if exists "report as self" on public.reports;
create policy "report as self" on public.reports for insert to authenticated with check (auth.uid() = reporter);
-- Signal accuracy reports may come from signed-out readers too (no personal data stored).
create policy "report signal anon" on public.reports for insert to anon with check (reporter is null and target_type = 'signal' and char_length(coalesce(reason,'')) <= 500);
alter table public.reports add constraint reports_reason_len check (char_length(coalesce(reason,'')) <= 500) not valid;

-- 3) Reactions: 'useful' replaces 'amused' (old rows migrated)
alter table public.reactions drop constraint if exists reactions_kind_check;
update public.reactions set kind = 'useful' where kind = 'amused';
alter table public.reactions add constraint reactions_kind_check check (kind in ('like','dislike','useful'));

-- 4) Instant alert: each report calls the report-alert edge function (pg_net, free tier)
create extension if not exists pg_net with schema extensions;
create or replace function public.report_alert() returns trigger language plpgsql security definer set search_path = public, extensions as $$
declare k text;
begin
  select decrypted_secret into k from vault.decrypted_secrets where name = 'report_alert_key';
  if k is not null then
    perform net.http_post(
      url := 'https://kfxtsscskrocuttjsrtw.supabase.co/functions/v1/report-alert',
      headers := jsonb_build_object('Content-Type','application/json','x-alert-key',k),
      body := jsonb_build_object('id',new.id,'target_type',new.target_type,'target_id',new.target_id,'reason',new.reason,'created_at',new.created_at));
  end if;
  return new;
end $$;
drop trigger if exists on_report_alert on public.reports;
create trigger on_report_alert after insert on public.reports for each row execute function public.report_alert();

-- service-role-only reader for the alert function's SMTP settings (kept in Vault, never in code)
create or replace function public.alert_secret(n text) returns text language sql security definer set search_path = public as $$
  select decrypted_secret from vault.decrypted_secrets where name = n and n in ('report_alert_key','smtp_user','smtp_pass','smtp_host');
$$;
revoke all on function public.alert_secret(text) from public, anon, authenticated;
grant execute on function public.alert_secret(text) to service_role;
create or replace function public.mark_alerted(rid bigint) returns void language sql security definer set search_path = public as $$
  update reports set alerted_at = now() where id = rid;
$$;
revoke all on function public.mark_alerted(bigint) from public, anon, authenticated;
grant execute on function public.mark_alerted(bigint) to service_role;
