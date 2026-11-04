-- Voxarc Feed 1.2.0 shared database (Supabase Postgres). Run once in the Supabase SQL editor.
create table public.profiles (
  id uuid primary key references auth.users on delete cascade,
  name text check (char_length(name) <= 60),
  handle text unique check (handle ~ '^[a-z0-9_]{3,20}$'),
  avatar_url text,
  created_at timestamptz default now()
);
create table public.follows (
  follower uuid references public.profiles on delete cascade,
  followee uuid references public.profiles on delete cascade,
  created_at timestamptz default now(),
  primary key (follower, followee), check (follower <> followee)
);
create table public.comments (
  id bigint generated always as identity primary key,
  story_id text not null,
  user_id uuid not null references public.profiles on delete cascade,
  body text not null check (char_length(body) between 1 and 500),
  hidden boolean not null default false,
  created_at timestamptz default now()
);
create index on public.comments (story_id, created_at);
create table public.reactions (user_id uuid references public.profiles on delete cascade, story_id text, kind text check (kind in ('like','dislike','amused')), primary key (user_id, story_id));
create table public.saves (user_id uuid references public.profiles on delete cascade, story_id text, created_at timestamptz default now(), primary key (user_id, story_id));
create table public.reposts (user_id uuid references public.profiles on delete cascade, story_id text, comment text check (char_length(comment) <= 280), created_at timestamptz default now(), primary key (user_id, story_id));
create table public.blocks (blocker uuid references public.profiles on delete cascade, blocked uuid references public.profiles on delete cascade, created_at timestamptz default now(), primary key (blocker, blocked));
create table public.reports (
  id bigint generated always as identity primary key,
  reporter uuid references public.profiles on delete set null,
  target_type text check (target_type in ('comment','user')), target_id text not null,
  reason text, status text default 'open', created_at timestamptz default now()
);

-- New users get a profile row (name and avatar from Google when present).
create function public.handle_new_user() returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, name, avatar_url)
  values (new.id, coalesce(new.raw_user_meta_data->>'name', new.raw_user_meta_data->>'full_name', split_part(new.email,'@',1)), new.raw_user_meta_data->>'avatar_url');
  return new;
end $$;
create trigger on_auth_user_created after insert on auth.users for each row execute function public.handle_new_user();

-- Moderation: a comment with 3 or more distinct reports is hidden for everyone until Voxarc Lab reviews it.
create function public.auto_hide() returns trigger language plpgsql security definer set search_path = public as $$
begin
  if new.target_type = 'comment' and (select count(distinct reporter) from reports where target_type='comment' and target_id=new.target_id) >= 3 then
    update comments set hidden = true where id = new.target_id::bigint;
  end if;
  return new;
end $$;
create trigger on_report after insert on public.reports for each row execute function public.auto_hide();

-- Blocking removes follows both ways.
create function public.on_block() returns trigger language plpgsql security definer set search_path = public as $$
begin
  delete from follows where (follower=new.blocker and followee=new.blocked) or (follower=new.blocked and followee=new.blocker);
  return new;
end $$;
create trigger after_block after insert on public.blocks for each row execute function public.on_block();

-- In-app account deletion: removes the auth user, which cascades to every row above.
create function public.delete_my_account() returns void language plpgsql security definer set search_path = public as $$
begin
  delete from auth.users where id = auth.uid();
end $$;
revoke all on function public.delete_my_account() from public, anon;
grant execute on function public.delete_my_account() to authenticated;

-- Row level security
alter table public.profiles enable row level security;
alter table public.follows enable row level security;
alter table public.comments enable row level security;
alter table public.reactions enable row level security;
alter table public.saves enable row level security;
alter table public.reposts enable row level security;
alter table public.blocks enable row level security;
alter table public.reports enable row level security;
create policy "profiles readable" on public.profiles for select using (true);
create policy "own profile" on public.profiles for all using (auth.uid() = id) with check (auth.uid() = id);
create policy "follows readable" on public.follows for select using (true);
create policy "follow as self" on public.follows for insert with check (auth.uid() = follower and not exists (select 1 from blocks b where b.blocker = followee and b.blocked = follower));
create policy "unfollow as self" on public.follows for delete using (auth.uid() = follower);
create policy "visible comments" on public.comments for select using (not hidden and not exists (select 1 from blocks b where b.blocker = auth.uid() and b.blocked = user_id));
create policy "comment as self" on public.comments for insert with check (auth.uid() = user_id);
create policy "delete own comment" on public.comments for delete using (auth.uid() = user_id);
create policy "own reactions" on public.reactions for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own saves" on public.saves for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "own reposts" on public.reposts for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
create policy "reposts readable" on public.reposts for select using (true);
create policy "own blocks" on public.blocks for all using (auth.uid() = blocker) with check (auth.uid() = blocker);
create policy "report as self" on public.reports for insert with check (auth.uid() = reporter);
