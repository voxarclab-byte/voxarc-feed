-- Voxarc Feed 1.3.1 Prompt Stack v3 audit layer. Free tier only. Nullable. No invented values.
-- Distinguishes impact_tier 1-4 (instrument rubric) from importance_tier High/Medium/Low and impact_score_10.

alter table public.signals add column if not exists provenance_status text
  check (provenance_status is null or provenance_status in (
    'OFFICIAL_GAZETTE_VERIFIED','OFFICIAL_NON_GAZETTE','SECONDARY_REPORTING_PRIMARY_PENDING'));
alter table public.signals add column if not exists document_identifier text;
alter table public.signals add column if not exists impact_tier integer
  check (impact_tier is null or (impact_tier >= 1 and impact_tier <= 4));
alter table public.signals add column if not exists tier_rationale text;
alter table public.signals add column if not exists confidence_rating text
  check (confidence_rating is null or confidence_rating in ('HIGH','MEDIUM','LOW'));
alter table public.signals add column if not exists confidence_rationale text;
alter table public.signals add column if not exists operational_directive text;
alter table public.signals add column if not exists market_share_stated jsonb;
alter table public.signals add column if not exists source_hash text;
alter table public.signals add column if not exists prompt_version text;
alter table public.signals add column if not exists model_version text;
alter table public.signals add column if not exists ingested_at timestamptz;
alter table public.signals add column if not exists review_status text
  check (review_status is null or review_status in ('auto_ok','needs_human_review','approved','rejected'));
alter table public.signals add column if not exists source_url text;

create table if not exists public.signal_log (
  id bigint generated always as identity primary key,
  signal_id text not null,
  published_at timestamptz not null default now(),
  call_text text,
  confidence_rating text,
  impact_tier integer,
  expected_outcome text,
  prompt_version text,
  model_version text,
  source_hash text
);
alter table public.signal_log enable row level security;
drop policy if exists "signal_log readable" on public.signal_log;
create policy "signal_log readable" on public.signal_log for select using (true);

create table if not exists public.signal_outcomes (
  id bigint generated always as identity primary key,
  signal_log_id bigint not null references public.signal_log(id) on delete cascade,
  scored_at timestamptz not null default now(),
  hit boolean,
  notes text
);
alter table public.signal_outcomes enable row level security;
drop policy if exists "signal_outcomes readable" on public.signal_outcomes;
create policy "signal_outcomes readable" on public.signal_outcomes for select using (true);

create table if not exists public.signal_corrections (
  id bigint generated always as identity primary key,
  signal_id text not null,
  corrected_at timestamptz not null default now(),
  field_name text,
  old_value text,
  new_value text,
  reason text,
  public_note text
);
alter table public.signal_corrections enable row level security;
drop policy if exists "signal_corrections readable" on public.signal_corrections;
create policy "signal_corrections readable" on public.signal_corrections for select using (true);

create table if not exists public.review_queue (
  id bigint generated always as identity primary key,
  signal_id text not null,
  queued_at timestamptz not null default now(),
  reason text not null,
  status text not null default 'pending'
    check (status in ('pending','approved','rejected','needs_edit')),
  reviewer_note text,
  resolved_at timestamptz
);
alter table public.review_queue enable row level security;
drop policy if exists "review_queue readable authenticated" on public.review_queue;
create policy "review_queue readable authenticated" on public.review_queue for select to authenticated using (true);

create table if not exists public.private_notes (
  id bigint generated always as identity primary key,
  user_id uuid not null references public.profiles on delete cascade,
  story_id text not null,
  body text not null check (char_length(body) <= 2000),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  unique (user_id, story_id)
);
alter table public.private_notes enable row level security;
drop policy if exists "own private notes" on public.private_notes;
create policy "own private notes" on public.private_notes for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

create table if not exists public.copilot_answer_log (
  id bigint generated always as identity primary key,
  user_id uuid references public.profiles on delete set null,
  asked_at timestamptz not null default now(),
  query text,
  source_tags jsonb,
  signal_ids jsonb,
  prompt_version text default 'v3'
);
alter table public.copilot_answer_log enable row level security;
drop policy if exists "own copilot logs" on public.copilot_answer_log;
create policy "own copilot logs" on public.copilot_answer_log for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
