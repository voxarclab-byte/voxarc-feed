-- Voxarc Feed 1.3.0 policy-intelligence fields. Free tier only; nullable columns; no invented values.
create table if not exists public.signals (
  id text primary key,
  mechanism_headline text,
  body text,
  instrument_type text,
  policy_vector text,
  procedural_stage text check (procedural_stage is null or procedural_stage in ('draft','consultation','enacted','enforcement')),
  jurisdiction text,
  hs_code text,
  eccn text,
  effective_date date,
  compliance_window text,
  docket_url text,
  primary_source_type text,
  source_published_at timestamptz,
  quantitative_anchors jsonb,
  history_table jsonb,
  extraction_note text,
  confidence integer check (confidence is null or (confidence >= 0 and confidence <= 100)),
  corrections_log jsonb default '[]'::jsonb,
  updated_at timestamptz default now()
);
alter table public.signals enable row level security;
drop policy if exists "signals readable" on public.signals;
create policy "signals readable" on public.signals for select using (true);

create table if not exists public.watchlists (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles on delete cascade,
  story_id text,
  hs_code text,
  eccn text,
  jurisdiction text,
  note text check (char_length(coalesce(note,'')) <= 500),
  created_at timestamptz default now(),
  unique (user_id, story_id)
);
create index if not exists watchlists_user_idx on public.watchlists (user_id);
create index if not exists watchlists_hs_idx on public.watchlists (hs_code) where hs_code is not null;
create index if not exists watchlists_eccn_idx on public.watchlists (eccn) where eccn is not null;
create index if not exists watchlists_jurisdiction_idx on public.watchlists (jurisdiction) where jurisdiction is not null;
alter table public.watchlists enable row level security;
drop policy if exists "own watchlists" on public.watchlists;
create policy "own watchlists" on public.watchlists for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
