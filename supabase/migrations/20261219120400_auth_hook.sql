-- Custom Access Token hook: copies the staff role from user_roles into the
-- JWT as the claim user_role (null for students). FastAPI and the RLS
-- policies read it from there.
--
-- Local: enabled in supabase/config.toml. Hosted project: enable it once in
-- the dashboard under Authentication > Hooks > Customize Access Token
-- (JWT) Claims, function public.custom_access_token_hook.

create function public.custom_access_token_hook(event jsonb)
returns jsonb
language plpgsql
stable
set search_path = ''
as $$
declare
  claims jsonb := event -> 'claims';
  staff_role public.app_role;
begin
  select role into staff_role
  from public.user_roles
  where user_id = (event ->> 'user_id')::uuid;

  claims := jsonb_set(claims, '{user_role}', coalesce(to_jsonb(staff_role), 'null'::jsonb));
  return jsonb_set(event, '{claims}', claims);
end;
$$;

grant usage on schema public to supabase_auth_admin;
grant execute on function public.custom_access_token_hook(jsonb) to supabase_auth_admin;
revoke execute on function public.custom_access_token_hook(jsonb) from public, anon, authenticated;

grant select on table public.user_roles to supabase_auth_admin;
create policy "Auth reads roles for the access token" on public.user_roles
  as permissive for select to supabase_auth_admin
  using (true);
