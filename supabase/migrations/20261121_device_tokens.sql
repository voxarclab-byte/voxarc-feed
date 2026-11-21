-- Anonymous devices can register a push token. They cannot list other devices.
-- The notify-topics function uses the service role, which bypasses row level security.

create table if not exists public.device_tokens (
  device_id text primary key check (char_length(device_id) between 16 and 80),
  token text not null check (char_length(token) between 8 and 4096),
  platform text not null check (platform in ('ios', 'android')),
  topics text[] not null default '{}',
  user_id uuid null,
  updated_at timestamptz not null default now()
);

create table if not exists public.push_sent (
  device_id text not null references public.device_tokens(device_id) on delete cascade,
  signal_id text not null,
  sent_at timestamptz not null default now(),
  primary key (device_id, signal_id)
);

alter table public.device_tokens enable row level security;
alter table public.push_sent enable row level security;

-- No select or update policies: the anon key cannot read tokens.
-- Registration goes through register_device, which writes only the caller's device id.

create or replace function public.register_device(
  p_device_id text,
  p_token text,
  p_platform text,
  p_topics text[]
) returns void
language plpgsql
security definer
set search_path = public
as $$
begin
  if p_device_id is null or char_length(p_device_id) < 16 or char_length(p_device_id) > 80 then
    raise exception 'device id';
  end if;
  if p_platform is null or p_platform not in ('ios', 'android') then
    raise exception 'platform';
  end if;
  if p_token is null or char_length(p_token) < 8 or char_length(p_token) > 4096 then
    raise exception 'token';
  end if;
  insert into public.device_tokens (device_id, token, platform, topics, user_id, updated_at)
  values (p_device_id, p_token, p_platform, coalesce(p_topics, '{}'), auth.uid(), now())
  on conflict (device_id) do update
    set token = excluded.token,
        platform = excluded.platform,
        topics = excluded.topics,
        user_id = coalesce(auth.uid(), public.device_tokens.user_id),
        updated_at = now();
end;
$$;

revoke all on function public.register_device(text, text, text, text[]) from public;
grant execute on function public.register_device(text, text, text, text[]) to anon, authenticated;
