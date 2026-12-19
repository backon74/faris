begin;
\ir ../helpers.psql
select plan(14);

-- Data written by the backend (owner role, as the service role would).
insert into public.offices (id, name_en, name_ar) values ('00000000-0000-4000-b000-000000000001', 'Office', 'مكتب');
insert into public.profiles (user_id, major, consent_at) values
  ('00000000-0000-4000-a000-000000000001', 'computer_science', now()),
  ('00000000-0000-4000-a000-000000000002', 'finance', now());
insert into public.conversations (id, user_id) values
  ('00000000-0000-4000-c000-000000000001', '00000000-0000-4000-a000-000000000001'),
  ('00000000-0000-4000-c000-000000000002', '00000000-0000-4000-a000-000000000002');
insert into public.messages (conversation_id, sender, content) values
  ('00000000-0000-4000-c000-000000000001', 'student', 'Question of A'),
  ('00000000-0000-4000-c000-000000000002', 'student', 'Question of B');
insert into public.query_logs (question_text, path) values ('Question of A', 'rag');
insert into public.settings (key, value) values ('test_setting', '5');

-- ------------------------------------------------------ Student A

select tests.act_as('00000000-0000-4000-a000-000000000001');

select results_eq(
  'select major from public.profiles',
  array['computer_science'],
  'a student reads only their own profile'
);
select results_eq(
  'select id from public.conversations',
  array['00000000-0000-4000-c000-000000000001'::uuid],
  'a student reads only their own conversations'
);
select results_eq(
  'select content from public.messages',
  array['Question of A'],
  'a student reads only the messages of their own conversations'
);
select throws_ok(
  $$insert into public.messages (conversation_id, sender, content)
    values ('00000000-0000-4000-c000-000000000002', 'student', 'Into B''s chat')$$,
  '42501',
  null,
  'a student cannot write into another student''s conversation'
);
select is_empty(
  $$update public.profiles set major = 'hacked' where user_id = '00000000-0000-4000-a000-000000000002' returning 1$$,
  'a student cannot change another student''s profile'
);
select throws_ok('select * from public.query_logs', '42501', null, 'a student cannot read query_logs');
select is_empty('select * from public.offices', 'a student cannot read content tables directly');
select is_empty('select * from public.settings', 'a student cannot read settings');
select throws_ok(
  $$insert into public.user_roles (user_id, role) values ('00000000-0000-4000-a000-000000000001', 'admin')$$,
  '42501',
  null,
  'a student cannot make themselves admin'
);

-- -------------------------------------------------- Staff editor

select tests.act_as('00000000-0000-4000-a000-000000000003', 'staff_editor');

select lives_ok(
  $$update public.offices set email = 'office@aubh.edu.bh' where id = '00000000-0000-4000-b000-000000000001'$$,
  'a staff editor can edit content'
);
select is_empty(
  $$update public.settings set value = '10' where key = 'test_setting' returning 1$$,
  'a staff editor cannot change settings'
);
select is_empty('select * from public.audit_log', 'a staff editor cannot read the audit log');

-- --------------------------------------------------------- Admin

select tests.act_as('00000000-0000-4000-a000-000000000003', 'admin');

select isnt_empty(
  $$update public.settings set value = '10' where key = 'test_setting' returning 1$$,
  'an admin can change settings'
);
select isnt_empty('select * from public.audit_log', 'an admin can read the audit log');

select tests.act_as_owner();
select * from finish();
rollback;
