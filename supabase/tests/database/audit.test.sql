begin;
\ir ../helpers.psql
select plan(9);

-- A staff write as services/db.py staff_transaction(actor_id) does it:
-- service role key, app.actor_id set for this transaction only.
select tests.act_as_backend();
select set_config('app.actor_id', '00000000-0000-4000-a000-000000000003', true);

insert into public.offices (id, name_en, name_ar) values ('00000000-0000-4000-b000-000000000001', 'Office', 'مكتب');
update public.offices set email = 'office@aubh.edu.bh' where id = '00000000-0000-4000-b000-000000000001';
insert into public.terms (code, name_en, name_ar, starts_on, ends_on) values ('T1', 'Term 1', 'الفصل ١', '2027-01-01', '2027-05-01');
insert into public.user_roles (user_id, role) values ('00000000-0000-4000-a000-000000000002', 'staff_editor');
delete from public.user_roles where user_id = '00000000-0000-4000-a000-000000000002';

select tests.act_as_owner();

select results_eq(
  $$select action from public.audit_log where table_name = 'offices' and record_id = '00000000-0000-4000-b000-000000000001' order by id$$,
  array['insert', 'update'],
  'inserts and updates of offices are logged'
);
select is(
  (select actor_id from public.audit_log where table_name = 'offices' and action = 'update' and record_id = '00000000-0000-4000-b000-000000000001'),
  '00000000-0000-4000-a000-000000000003'::uuid,
  'the actor comes from app.actor_id'
);
select is(
  (select old_row ->> 'email' is null and new_row ->> 'email' = 'office@aubh.edu.bh'
   from public.audit_log where table_name = 'offices' and action = 'update' and record_id = '00000000-0000-4000-b000-000000000001'),
  true,
  'old and new rows are kept'
);
select is(
  (select updated_by from public.offices where id = '00000000-0000-4000-b000-000000000001'),
  '00000000-0000-4000-a000-000000000003'::uuid,
  'set_updated_at fills updated_by from app.actor_id'
);
select is(
  (select record_id from public.audit_log where table_name = 'terms' and record_id = 'T1'),
  'T1',
  'terms are logged by code'
);
select results_eq(
  $$select action || ' ' || record_id from public.audit_log where table_name = 'user_roles' order by id$$,
  array['insert 00000000-0000-4000-a000-000000000002', 'delete 00000000-0000-4000-a000-000000000002'],
  'role changes are logged by user_id, deletes included'
);

-- No actor outside a staff transaction (migrations, seed, ingestion from a terminal).
select set_config('app.actor_id', '', true);
insert into public.settings (key, value) values ('test_setting', '5');
select is(
  (select actor_id from public.audit_log where table_name = 'settings' and record_id = 'test_setting'),
  null,
  'the actor is null without app.actor_id'
);

-- Nobody can change the audit log, not even the backend.
select tests.act_as_backend();
select throws_ok('delete from public.audit_log', '42501', null, 'the service role cannot delete audit rows');
select throws_ok($$update public.audit_log set actor_id = null$$, '42501', null, 'the service role cannot change audit rows');

select tests.act_as_owner();
select * from finish();
rollback;
