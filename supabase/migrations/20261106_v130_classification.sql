-- Voxarc Feed 1.3.0 classification + impact score. Free tier. Nullable only.
alter table public.signals add column if not exists importance_tier text check (importance_tier is null or importance_tier in ('High','Medium','Low'));
alter table public.signals add column if not exists time_horizon text check (time_horizon is null or time_horizon in ('Near term','Medium term','Long term'));
alter table public.signals add column if not exists geo_impact jsonb;
alter table public.signals add column if not exists industry_impact jsonb;
alter table public.signals add column if not exists impact_score_10 numeric;
alter table public.signals add column if not exists impact_rubric jsonb;
alter table public.signals add column if not exists impact_score_confidence text check (impact_score_confidence is null or impact_score_confidence in ('High','Medium','Low'));
