-- Row level security and privileges (design contract, Section 4).
--
-- RLS is on for every table. The backend uses the service role key, which
-- bypasses RLS, only inside FastAPI. The policies below are the second line
-- of defense for clients that hold a user's JWT:
--   - students read and write only their own profiles, conversations, messages;
--   - content tables: no student access; staff_editor or admin may read and
--     write; user_roles and settings writes need admin;
--   - query_logs: no client access at all (NFR5);
--   - audit_log: admin may read; nobody may update or delete rows.

-- The role that the Custom Access Token hook put in the JWT, or null.
create function public.jwt_role()
returns public.app_role
language sql
stable
set search_path = ''
as $$
  select nullif(auth.jwt() ->> 'user_role', '')::public.app_role;
$$;

create function public.is_staff()
returns boolean
language sql
stable
set search_path = ''
as $$
  select coalesce(public.jwt_role() in ('staff_editor', 'admin'), false);
$$;

create function public.is_admin()
returns boolean
language sql
stable
set search_path = ''
as $$
  select coalesce(public.jwt_role() = 'admin', false);
$$;

do $$
declare
  t text;
begin
  foreach t in array array[
    'terms', 'offices', 'facts', 'fact_question_forms', 'documents', 'passages',
    'profiles', 'user_roles', 'conversations', 'messages', 'query_logs',
    'settings', 'audit_log'
  ] loop
    execute format('alter table public.%I enable row level security', t);
    execute format('revoke all on table public.%I from anon', t);
  end loop;
end;
$$;

-- ------------------------------------------------------- Students

create policy "Students manage their own profile" on public.profiles
  for all to authenticated
  using (user_id = (select auth.uid()))
  with check (user_id = (select auth.uid()));

create policy "Students read their own conversations" on public.conversations
  for select to authenticated
  using (user_id = (select auth.uid()));
create policy "Students start their own conversations" on public.conversations
  for insert to authenticated
  with check (user_id = (select auth.uid()));
create policy "Students delete their own conversations" on public.conversations
  for delete to authenticated
  using (user_id = (select auth.uid()));

create policy "Students read the messages of their conversations" on public.messages
  for select to authenticated
  using (exists (
    select 1 from public.conversations c
    where c.id = conversation_id and c.user_id = (select auth.uid())
  ));
create policy "Students add messages to their conversations" on public.messages
  for insert to authenticated
  with check (exists (
    select 1 from public.conversations c
    where c.id = conversation_id and c.user_id = (select auth.uid())
  ));

-- ---------------------------------------------------------- Staff

do $$
declare
  t text;
begin
  foreach t in array array[
    'terms', 'offices', 'facts', 'fact_question_forms', 'documents', 'passages'
  ] loop
    execute format(
      'create policy "Staff manage content" on public.%I
         for all to authenticated
         using ((select public.is_staff()))
         with check ((select public.is_staff()))',
      t
    );
  end loop;
end;
$$;

create policy "Staff read settings" on public.settings
  for select to authenticated
  using ((select public.is_staff()));
create policy "Admins change settings" on public.settings
  for all to authenticated
  using ((select public.is_admin()))
  with check ((select public.is_admin()));

create policy "Admins manage roles" on public.user_roles
  for all to authenticated
  using ((select public.is_admin()))
  with check ((select public.is_admin()));

create policy "Admins read the audit log" on public.audit_log
  for select to authenticated
  using ((select public.is_admin()));

-- ------------------------------------------------- Locked tables

-- query_logs holds no user id and is written and read only by the backend.
revoke all on table public.query_logs from authenticated;

-- audit_log rows are written only by the write_audit_log trigger (security
-- definer) and can never be changed, not even with the service role key.
revoke insert, update, delete, truncate on table public.audit_log
  from public, authenticated, service_role;
