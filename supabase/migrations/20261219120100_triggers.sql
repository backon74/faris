-- updated_at / updated_by and the audit trail (design contract, Section 4).
--
-- FastAPI writes with the service role key, so auth.uid() is null there.
-- Every staff write goes through services/db.py staff_transaction(actor_id),
-- which runs select set_config('app.actor_id', <JWT user id>, true) in the
-- same transaction. The setting is local to the transaction, so it works with
-- the Supabase connection pooler.

-- The staff member making the change: app.actor_id, else the signed-in user.
-- Null for migrations, seed.sql and ingestion run from a terminal.
create function public.acting_user()
returns uuid
language sql
stable
set search_path = ''
as $$
  select coalesce(nullif(current_setting('app.actor_id', true), '')::uuid, auth.uid());
$$;

create function public.set_updated_at()
returns trigger
language plpgsql
set search_path = ''
as $$
begin
  new.updated_at := now();
  new.updated_by := coalesce(public.acting_user(), new.updated_by);
  return new;
end;
$$;

do $$
declare
  content_table text;
begin
  foreach content_table in array array[
    'terms', 'offices', 'facts', 'fact_question_forms', 'documents', 'passages', 'settings'
  ] loop
    execute format(
      'create trigger set_updated_at before insert or update on public.%I
         for each row execute function public.set_updated_at()',
      content_table
    );
  end loop;
end;
$$;

-- Trigger argument: the primary key column, stored as text in record_id.
-- security definer, so that no role needs insert rights on audit_log.
create function public.write_audit_log()
returns trigger
language plpgsql
security definer
set search_path = ''
as $$
declare
  old_row jsonb := case when tg_op in ('UPDATE', 'DELETE') then to_jsonb(old) end;
  new_row jsonb := case when tg_op in ('INSERT', 'UPDATE') then to_jsonb(new) end;
begin
  insert into public.audit_log (actor_id, table_name, record_id, action, old_row, new_row)
  values (
    public.acting_user(),
    tg_table_name,
    coalesce(new_row, old_row) ->> tg_argv[0],
    lower(tg_op),
    old_row,
    new_row
  );
  return null;
end;
$$;

create trigger write_audit_log after insert or update or delete on public.facts
  for each row execute function public.write_audit_log('id');
create trigger write_audit_log after insert or update or delete on public.documents
  for each row execute function public.write_audit_log('id');
create trigger write_audit_log after insert or update or delete on public.offices
  for each row execute function public.write_audit_log('id');
create trigger write_audit_log after insert or update or delete on public.terms
  for each row execute function public.write_audit_log('code');
create trigger write_audit_log after insert or update or delete on public.settings
  for each row execute function public.write_audit_log('key');
create trigger write_audit_log after insert or update or delete on public.user_roles
  for each row execute function public.write_audit_log('user_id');
