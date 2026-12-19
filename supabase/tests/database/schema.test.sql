begin;
\ir ../helpers.psql
select plan(12);

select is(
  (select count(*)::int from pg_tables
   where schemaname = 'public'
     and tablename = any (array['terms', 'offices', 'facts', 'fact_question_forms', 'documents',
                                'passages', 'profiles', 'user_roles', 'conversations', 'messages',
                                'query_logs', 'settings', 'audit_log'])),
  13,
  'all 13 tables of Section 4 exist'
);

select is(
  (select array_agg(c.relname::text order by c.relname)
   from pg_class c join pg_namespace n on n.oid = c.relnamespace
   where n.nspname = 'public' and c.relkind = 'r' and not c.relrowsecurity),
  null,
  'row level security is on for every table'
);

-- NFR5
select hasnt_column('public', 'query_logs', 'user_id', 'query_logs has no user id');
select hasnt_column('public', 'query_logs', 'created_at', 'query_logs keeps the date only');
select col_type_is('public', 'query_logs', 'log_date', 'date', 'log_date is a date');
select is(
  (select array_agg(confrelid::regclass::text order by 1)
   from pg_constraint
   where conrelid = 'public.query_logs'::regclass and contype = 'f'),
  array['facts', 'offices'],
  'query_logs links only to facts and offices, never to messages, conversations or users'
);
select is(
  (select count(*)::int from pg_constraint
   where contype = 'f'
     and confrelid = 'public.query_logs'::regclass),
  0,
  'no table links to query_logs'
);
select hasnt_column('public', 'messages', 'query_log_id', 'messages has no link to query_logs');

-- Arabic normalization
select is(public.normalize_ar('إِدَارَة'), 'اداره', 'normalize_ar strips diacritics and unifies alef and ta marbuta');
select is(public.normalize_ar('مستشفى'), 'مستشفي', 'normalize_ar unifies alef maqsura and ya');

-- Unique published fact per key and term
insert into public.offices (id, name_en, name_ar) values ('00000000-0000-4000-b000-000000000001', 'Office', 'مكتب');
insert into public.terms (code, name_en, name_ar, starts_on, ends_on) values ('T1', 'Term 1', 'الفصل ١', '2027-01-01', '2027-05-01');
insert into public.facts (fact_key, category, term_code, answer_en, answer_ar, office_id, source_url, last_verified, status)
values ('add_drop_end', 'deadlines', 'T1', 'a', 'ب', '00000000-0000-4000-b000-000000000001', 'https://aubh.edu.bh/', '2026-12-19', 'published');
select throws_ok(
  $$insert into public.facts (fact_key, category, term_code, answer_en, answer_ar, office_id, source_url, last_verified, status)
    values ('add_drop_end', 'deadlines', 'T1', 'a', 'ب', '00000000-0000-4000-b000-000000000001', 'https://aubh.edu.bh/', '2026-12-19', 'published')$$,
  '23505',
  null,
  'only one published fact per fact_key and term'
);
select lives_ok(
  $$insert into public.facts (fact_key, category, term_code, answer_en, answer_ar, office_id, source_url, last_verified, status)
    values ('add_drop_end', 'deadlines', 'T1', 'a', 'ب', '00000000-0000-4000-b000-000000000001', 'https://aubh.edu.bh/', '2026-12-19', 'draft')$$,
  'a draft of the same fact is allowed'
);

select * from finish();
rollback;
