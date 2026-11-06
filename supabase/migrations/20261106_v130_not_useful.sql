-- Voxarc Feed 1.3.0: add 'not_useful' reaction for detail-page feedback (Useful / Not useful).
-- Free tier only. RLS unchanged (own reactions policy already covers inserts).
alter table public.reactions drop constraint if exists reactions_kind_check;
alter table public.reactions add constraint reactions_kind_check check (kind in ('like','dislike','useful','not_useful'));
