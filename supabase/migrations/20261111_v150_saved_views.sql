-- Named filter views, one account's rows only.
create table if not exists public.saved_views (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles on delete cascade,
  name text not null check (char_length(name) between 1 and 40),
  filters jsonb not null default '{}'::jsonb,
  created_at timestamptz default now()
);
alter table public.saved_views enable row level security;
drop policy if exists "own saved views" on public.saved_views;
create policy "own saved views" on public.saved_views for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
