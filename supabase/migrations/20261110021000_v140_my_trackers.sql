-- 1.4.0 Tracked by: the analyst sees who tracks them, but only trackers who are themselves in Public mode.
-- Trackers in Stealth are counted, never named. Nobody else can list anyone's trackers or whom anyone tracks.
create or replace function public.my_trackers()
returns table (id uuid, name text, handle text, avatar_url text, headline text, tracked_at timestamptz)
language sql stable security definer set search_path = '' as $$
  select p.id, p.name, p.handle, p.avatar_url, p.headline, f.created_at
  from public.follows f join public.profiles p on p.id = f.follower
  where f.followee = auth.uid() and p.visibility_mode = 'PUBLIC' and not p.suspended
    and not exists (select 1 from public.blocks b where b.blocker = auth.uid() and b.blocked = p.id)
  order by f.created_at desc limit 200;
$$;
revoke all on function public.my_trackers() from public, anon;
grant execute on function public.my_trackers() to authenticated;
