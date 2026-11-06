-- Publish gate + hash provenance. Free tier. Append-only signal_log.
alter table public.signals add column if not exists publish_status text
  check (publish_status is null or publish_status in ('draft','needs_review','quarantined','published'));
alter table public.signals add column if not exists published_at timestamptz;
alter table public.signals add column if not exists source_hash_status text
  check (source_hash_status is null or source_hash_status in ('verified','unverified_migrated'));
alter table public.signals add column if not exists source_hash_basis text;

-- Prevent UPDATE/DELETE on signal_log for authenticated/anon (append-only)
revoke update, delete on public.signal_log from anon, authenticated;
revoke update, delete on public.signal_outcomes from anon, authenticated;
revoke update, delete on public.signal_corrections from anon, authenticated;

-- Private notes + copilot logs: owner only (reaffirm)
drop policy if exists "own private notes" on public.private_notes;
create policy "own private notes" on public.private_notes for all using (auth.uid() = user_id) with check (auth.uid() = user_id);
drop policy if exists "own copilot logs" on public.copilot_answer_log;
create policy "own copilot logs" on public.copilot_answer_log for all using (auth.uid() = user_id) with check (auth.uid() = user_id);

-- Review queue: authenticated can read; no public writes
revoke insert, update, delete on public.review_queue from anon;
