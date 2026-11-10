-- Voxarc Feed 1.4.0: real Public mode (opt-in), UGC safety, private tracking lists.
create schema if not exists private;
revoke all on schema private from public, anon, authenticated;

-- 1. Profiles: analyst headline, server-maintained Tracked by count, suspension flag
alter table public.profiles add column if not exists headline text check (char_length(coalesce(headline,'')) <= 120);
alter table public.profiles add column if not exists tracked_by_count integer not null default 0;
alter table public.profiles add column if not exists public_since timestamptz;
alter table public.profiles add column if not exists suspended boolean not null default false;

-- 2. Comments carry a kind: public comment or public citation (quoted passage + annotation)
alter table public.comments add column if not exists kind text not null default 'comment';
alter table public.comments drop constraint if exists comments_kind_check;
alter table public.comments add constraint comments_kind_check check (kind in ('comment','cite'));
alter table public.comments add column if not exists quote text check (char_length(coalesce(quote,'')) <= 400);
alter table public.comments add column if not exists updated_at timestamptz;
create index if not exists comments_story_idx on public.comments (story_id, created_at);
create index if not exists comments_user_idx on public.comments (user_id);
create index if not exists follows_followee_idx on public.follows (followee);
create index if not exists reports_reporter_idx on public.reports (reporter, created_at);

-- 3. Profanity / abuse filter (server side, cannot be bypassed by a modified client)
create or replace function private.vx_abusive(t text) returns boolean
language sql immutable set search_path = '' as $$
  select coalesce(t, '') ~* (
    '(\m(f+[\W_]*[u\*@#]+[\W_]*c+[\W_]*k+\w*|motherf\w*|sh[i1\*]t(s|ty|head|heads|hole|holes|ting|ter)?|bullsh[i1]t|c+u+n+t+s?|b[i1\*]tch\w*|assholes?|a\$\$hole|bastards?|dickheads?|wh[o0]re\w*|sluts?|fag(s|got|gots)?|n[i1\*]gg\w*|retard(s|ed)?|kikes?|spics?|chinks?|trann(y|ies)|paedo\w*)\M)'
    || '|(\mkill\s+(yourself|urself|your\s*self)\M)|(\mk\s*y\s*s\M)'
    || '|(\mgo\s+die\M)|(\mi\s+will\s+(kill|hurt|find)\s+you\M)'
  )
  or (select count(*) from regexp_matches(coalesce(t,''), 'https?://', 'g')) > 2;
$$;

-- 4. Comment guard: filter, immutable ownership, users cannot un-hide moderated rows
create or replace function private.vx_comment_guard() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
  if private.vx_abusive(new.body) or private.vx_abusive(new.quote) then
    raise exception 'content_filter: This text breaks the Community Guidelines. Please rephrase it.' using errcode = 'check_violation';
  end if;
  if new.kind = 'cite' and coalesce(btrim(new.quote), '') = '' then
    raise exception 'cite_needs_quote: Add the passage you are citing.' using errcode = 'check_violation';
  end if;
  if tg_op = 'UPDATE' then
    new.user_id := old.user_id; new.story_id := old.story_id; new.created_at := old.created_at;
    new.updated_at := now();
    if current_user in ('anon','authenticated') then new.hidden := old.hidden; end if;  -- only moderators / server functions change hidden
  else
    if current_user in ('anon','authenticated') then new.hidden := false; end if;
  end if;
  return new;
end $$;
drop trigger if exists trg_comment_guard on public.comments;
create trigger trg_comment_guard before insert or update on public.comments for each row execute function private.vx_comment_guard();

-- 5. Profile guard: filter names, protect server columns, Public needs guidelines + handle
create or replace function private.vx_profile_guard() returns trigger
language plpgsql security invoker set search_path = '' as $$
begin
  if private.vx_abusive(new.name) or private.vx_abusive(new.handle) or private.vx_abusive(new.headline) then
    raise exception 'content_filter: That name, handle or headline breaks the Community Guidelines.' using errcode = 'check_violation';
  end if;
  if current_user in ('anon','authenticated') then  -- direct client writes; server functions run as owner
    if tg_op = 'UPDATE' then
      new.tracked_by_count := old.tracked_by_count; new.suspended := old.suspended; new.created_at := old.created_at;
      new.guidelines_accepted_at := old.guidelines_accepted_at; new.guidelines_version := old.guidelines_version;
    else
      new.tracked_by_count := 0; new.suspended := false;
    end if;
  end if;
  if new.visibility_mode = 'PUBLIC' then
    if new.guidelines_accepted_at is null then
      raise exception 'public_needs_guidelines: Accept the Community Guidelines to turn on Public mode.' using errcode = 'check_violation';
    end if;
    if new.handle is null then
      raise exception 'public_needs_handle: Choose a public handle to turn on Public mode.' using errcode = 'check_violation';
    end if;
    if tg_op = 'INSERT' or old.visibility_mode is distinct from 'PUBLIC' then new.public_since := now(); end if;
  end if;
  return new;
end $$;
drop trigger if exists trg_profile_guard on public.profiles;
create trigger trg_profile_guard before insert or update on public.profiles for each row execute function private.vx_profile_guard();

-- 6. Tracked by count maintained by the server; who tracks whom stays private
create or replace function private.vx_track_count() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if tg_op = 'INSERT' then
    update public.profiles set tracked_by_count = tracked_by_count + 1 where id = new.followee;
  elsif tg_op = 'DELETE' then
    update public.profiles set tracked_by_count = greatest(tracked_by_count - 1, 0) where id = old.followee;
  end if;
  return null;
end $$;
drop trigger if exists trg_track_count on public.follows;
create trigger trg_track_count after insert or delete on public.follows for each row execute function private.vx_track_count();
update public.profiles p set tracked_by_count = (select count(*) from public.follows f where f.followee = p.id);

-- 7. Report rate limit (20/hour) so reports cannot be used to mass-hide comments
create or replace function private.vx_report_rate() returns trigger
language plpgsql security definer set search_path = '' as $$
begin
  if auth.uid() is not null and (select count(*) from public.reports r where r.reporter = auth.uid() and r.created_at > now() - interval '1 hour') >= 20 then
    raise exception 'rate_limit: reports' using errcode = 'check_violation';
  end if;
  return new;
end $$;
drop trigger if exists trg_report_rate on public.reports;
create trigger trg_report_rate before insert on public.reports for each row execute function private.vx_report_rate();

-- 8. Policies
drop policy if exists "comment as self" on public.comments;
create policy "comment as self" on public.comments for insert to authenticated with check (
  auth.uid() = user_id and exists (select 1 from public.profiles p where p.id = auth.uid()
    and p.guidelines_accepted_at is not null and p.visibility_mode = 'PUBLIC' and not p.suspended));
drop policy if exists "update own comment" on public.comments;
create policy "update own comment" on public.comments for update to authenticated using (auth.uid() = user_id) with check (
  auth.uid() = user_id and exists (select 1 from public.profiles p where p.id = auth.uid()
    and p.guidelines_accepted_at is not null and p.visibility_mode = 'PUBLIC' and not p.suspended));
drop policy if exists "delete own comment" on public.comments;
create policy "delete own comment" on public.comments for delete to authenticated using (auth.uid() = user_id);
drop policy if exists "visible comments" on public.comments;
create policy "visible comments" on public.comments for select using (
  user_id = auth.uid() or (
    not hidden
    and exists (select 1 from public.profiles p where p.id = comments.user_id and p.visibility_mode = 'PUBLIC' and not p.suspended)
    and not exists (select 1 from public.blocks b where b.blocker = auth.uid() and b.blocked = comments.user_id)
    and not exists (select 1 from public.blocks b where b.blocker = comments.user_id and b.blocked = auth.uid())));

drop policy if exists "profiles readable" on public.profiles;
create policy "profiles readable" on public.profiles for select using (id = auth.uid() or (visibility_mode = 'PUBLIC' and not suspended));

drop policy if exists "follows readable" on public.follows;
create policy "follows readable" on public.follows for select to authenticated using (follower = auth.uid());
drop policy if exists "follow as self" on public.follows;
create policy "follow as self" on public.follows for insert to authenticated with check (
  auth.uid() = follower and follower <> followee
  and exists (select 1 from public.profiles p where p.id = followee and p.visibility_mode = 'PUBLIC' and not p.suspended)
  and not exists (select 1 from public.blocks b where (b.blocker = followee and b.blocked = follower) or (b.blocker = follower and b.blocked = followee)));

drop policy if exists "reposts readable public authors" on public.reposts;  -- reposts are never public

-- 9. Moderation (owner only: Supabase dashboard SQL editor; not exposed to the app)
create or replace view private.moderation_queue as
  select r.id report_id, r.created_at, r.status, r.target_type, r.target_id, r.reason,
         c.body comment_body, c.quote comment_quote, c.kind comment_kind, c.hidden comment_hidden, c.story_id,
         coalesce(cp.handle, up.handle) author_handle, coalesce(c.user_id, up.id) author_id, rp.handle reporter_handle
  from public.reports r
  left join public.comments c on r.target_type = 'comment' and c.id::text = r.target_id
  left join public.profiles cp on cp.id = c.user_id
  left join public.profiles up on r.target_type = 'user' and up.id::text = r.target_id
  left join public.profiles rp on rp.id = r.reporter
  where r.status in ('open','pending_review') and r.target_type in ('comment','user')
  order by r.created_at desc;

create or replace function private.moderate(p_report bigint, p_action text) returns text
language plpgsql security definer set search_path = '' as $$
declare r public.reports;
begin
  select * into r from public.reports where id = p_report;
  if not found then return 'no such report'; end if;
  if p_action = 'restore' and r.target_type = 'comment' then update public.comments set hidden = false where id = r.target_id::bigint;
  elsif p_action = 'remove' and r.target_type = 'comment' then delete from public.comments where id = r.target_id::bigint;
  elsif p_action = 'suspend' then
    update public.profiles set suspended = true where id = coalesce((select user_id from public.comments where r.target_type = 'comment' and id = r.target_id::bigint), case when r.target_type = 'user' then r.target_id::uuid end);
  elsif p_action <> 'dismiss' then return 'unknown action';
  end if;
  update public.reports set status = 'resolved_' || p_action where id = p_report;
  return 'ok';
end $$;
revoke all on all functions in schema private from public, anon, authenticated;
-- guards run as the caller so they can tell client writes from server functions; they only need the filter
grant usage on schema private to anon, authenticated;
grant execute on function private.vx_abusive(text) to anon, authenticated;
grant execute on function private.vx_comment_guard() to anon, authenticated;
grant execute on function private.vx_profile_guard() to anon, authenticated;
revoke all on all tables in schema private from anon, authenticated;

-- 10. Signup rate limit used only by the account-signup edge function (service role)
create table if not exists private.signup_attempts (ip text not null, at timestamptz not null default now());
create index if not exists signup_attempts_idx on private.signup_attempts (ip, at);
create or replace function public.vx_signup_gate(p_ip text, p_name text) returns text
language plpgsql security definer set search_path = '' as $$
begin
  if private.vx_abusive(p_name) then return 'content_filter'; end if;
  if (select count(*) from private.signup_attempts where ip = p_ip and at > now() - interval '1 hour') >= 20 then return 'rate_limit'; end if;
  insert into private.signup_attempts (ip) values (p_ip);
  return 'ok';
end $$;
revoke all on function public.vx_signup_gate(text, text) from public, anon, authenticated;
grant execute on function public.vx_signup_gate(text, text) to service_role;
revoke all on all tables in schema private from anon, authenticated;
