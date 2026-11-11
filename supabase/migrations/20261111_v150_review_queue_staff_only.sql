-- Internal review_queue is a staff publish-review queue.
-- It must not be readable or writable by anon or any signed-in user.
-- Staff and server jobs use the service_role key, which bypasses RLS.

drop policy if exists "review_queue readable authenticated" on public.review_queue;

revoke all on table public.review_queue from anon;
revoke all on table public.review_queue from authenticated;
revoke all on table public.review_queue from public;

revoke all on sequence public.review_queue_id_seq from anon;
revoke all on sequence public.review_queue_id_seq from authenticated;
revoke all on sequence public.review_queue_id_seq from public;

grant select, insert, update, delete on table public.review_queue to service_role;
grant usage, select on sequence public.review_queue_id_seq to service_role;

comment on table public.review_queue is
  'Internal publish-review queue. No anon or authenticated access. service_role only (BYPASSRLS).';
