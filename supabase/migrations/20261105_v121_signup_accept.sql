-- Store Community Guidelines acceptance given on the sign-up form.
create or replace function public.handle_new_user() returns trigger language plpgsql security definer set search_path = public as $$
begin
  insert into public.profiles (id, name, avatar_url, guidelines_accepted_at, guidelines_version)
  values (new.id, coalesce(new.raw_user_meta_data->>'name', new.raw_user_meta_data->>'full_name', split_part(new.email,'@',1)), new.raw_user_meta_data->>'avatar_url',
          case when new.raw_user_meta_data ? 'guidelines_accepted' then now() end,
          case when new.raw_user_meta_data ? 'guidelines_accepted' then '2026-11-05' end);
  return new;
end $$;
