begin;
\ir ../helpers.psql
select plan(19);

-- Terms around today (Asia/Bahrain).
with today as (select (now() at time zone 'Asia/Bahrain')::date as d)
insert into public.terms (code, name_en, name_ar, starts_on, ends_on)
select code, code, code, d + starts, d + ends
from today, (values ('PAST', -150, -30), ('CUR', -29, 30), ('NEXT', 40, 120), ('LATER', 200, 300)) as t (code, starts, ends);

select results_eq(
  'select t from public.eligible_terms() t order by 1',
  array['CUR', 'NEXT'],
  'the eligible terms are the current and the next term'
);
select results_eq(
  $$select t from public.eligible_terms('LATER') t$$,
  array['LATER'],
  'a term named in the question is the only eligible term'
);

-- ---------------------------------------------------------- Facts

insert into public.offices (id, name_en, name_ar) values ('00000000-0000-4000-b000-000000000001', 'Office', 'مكتب');

create function tests.add_fact(id int, key text, term text, status public.content_status, applies jsonb, form_vector int, form_text text)
returns void
language sql
as $$
  insert into public.facts (id, fact_key, category, term_code, answer_en, answer_ar, applies_to, office_id, source_url, last_verified, status)
  values (('00000000-0000-4000-d000-00000000000' || id)::uuid, key, 'deadlines', term, 'answer', 'إجابة', applies,
          '00000000-0000-4000-b000-000000000001', 'https://aubh.edu.bh/', '2026-12-19', status);
  insert into public.fact_question_forms (fact_id, language, text, embedding)
  values (('00000000-0000-4000-d000-00000000000' || id)::uuid, 'en', form_text, tests.unit_vector(form_vector));
$$;

select tests.add_fact(1, 'add_drop_end', 'CUR', 'published', '{}', 1, 'When does add/drop end?');
select tests.add_fact(2, 'add_drop_end', 'NEXT', 'published', '{}', 1, 'When does add/drop end?');
select tests.add_fact(3, 'add_drop_end', 'PAST', 'published', '{}', 1, 'When does add/drop end?');
select tests.add_fact(4, 'library_hours', null, 'published', '{}', 2, 'When is the library open?');
select tests.add_fact(5, 'draft_fact', null, 'draft', '{}', 1, 'When does add/drop end?');
select tests.add_fact(6, 'saudi_fees', null, 'published', '{"nationality": ["saudi"]}', 3, 'What are the fees for Saudi students?');
select tests.add_fact(7, 'bus_times', null, 'published', '{"is_commuter": true}', 4, 'When does the bus leave?');

select results_eq(
  $$select right(fact_id::text, 1) from public.match_facts(tests.unit_vector(1), '{}', null, 10)
    where similarity > 0.99 order by 1$$,
  array['1', '2'],
  'the same fact in the current and next term are both returned; past terms and drafts are not'
);
select is_empty(
  $$select 1 from public.match_facts(tests.unit_vector(1), '{}', null, 10) where right(fact_id::text, 1) in ('3', '5')$$,
  'facts of past terms and drafts are never returned'
);
select results_eq(
  $$select right(fact_id::text, 1) from public.match_facts(tests.unit_vector(1), '{}', 'LATER', 10) order by 1$$,
  array['4', '6', '7'],
  'when the question names a term, only facts with no term or that term are returned'
);
select is(
  (select missing_fields from public.match_facts(tests.unit_vector(3), '{}', null, 1)),
  array['nationality'],
  'a fact for a field the student has not given is returned with that field missing'
);
select is(
  (select missing_fields from public.match_facts(tests.unit_vector(3), '{"nationality": "saudi"}', null, 1)),
  '{}'::text[],
  'a fact that fits the profile has no missing fields'
);
select is_empty(
  $$select 1 from public.match_facts(tests.unit_vector(3), '{"nationality": "bahraini"}', null, 10)
    where right(fact_id::text, 1) = '6'$$,
  'a fact for another nationality is never returned'
);
select is_empty(
  $$select 1 from public.match_facts(tests.unit_vector(4), '{"is_commuter": false}', null, 10)
    where right(fact_id::text, 1) = '7'$$,
  'a boolean applies_to field must match'
);
select is(
  (select right(fact_id::text, 1) from public.match_facts_trgm('when does add drop end', '{}', null, 1)),
  '1',
  'the trigram fallback finds the fact without embeddings'
);
select is_empty(
  $$select 1 from public.match_facts_trgm('when does add drop end', '{}', null, 10) where right(fact_id::text, 1) in ('3', '5')$$,
  'the trigram fallback applies the same filters'
);

-- ------------------------------------------------------- Passages

insert into public.documents (id, title_en, title_ar, doc_type, source_url, last_verified, status) values
  ('00000000-0000-4000-e000-000000000001', 'Payment', 'الدفع', 'page', 'https://aubh.edu.bh/methods-of-payment/', '2026-12-19', 'published'),
  ('00000000-0000-4000-e000-000000000002', 'Draft', 'مسودة', 'page', 'https://aubh.edu.bh/', '2026-12-19', 'draft');

insert into public.passages (id, document_id, position, text_en, applies_to, embedding_en) values
  ('00000000-0000-4000-f000-000000000001', '00000000-0000-4000-e000-000000000001', 1,
   'Pay your tuition online in the Student Portal.', '{}', tests.unit_vector(10)),
  ('00000000-0000-4000-f000-000000000002', '00000000-0000-4000-e000-000000000001', 2,
   'The library opens at eight.', '{}', tests.unit_vector(11)),
  ('00000000-0000-4000-f000-000000000003', '00000000-0000-4000-e000-000000000002', 1,
   'Pay your tuition in this draft.', '{}', tests.unit_vector(10)),
  ('00000000-0000-4000-f000-000000000005', '00000000-0000-4000-e000-000000000001', 4,
   'Saudi students pay tuition by bank transfer.', '{"nationality": ["saudi"]}', tests.unit_vector(13));

select is(
  (select right(passage_id::text, 1) from public.hybrid_search(tests.unit_vector(10), 'How can I pay my tuition?', '{}', 5, 60) limit 1),
  '1',
  'the passage that matches in both searches comes first'
);
select is(
  (select dense_similarity from public.hybrid_search(tests.unit_vector(10), 'How can I pay my tuition?', '{}', 5, 60) limit 1),
  1::real,
  'the dense cosine similarity is returned for the Evidence Gate'
);
select is_empty(
  $$select 1 from public.hybrid_search(tests.unit_vector(10), 'How can I pay my tuition?', '{}', 20, 60)
    where right(passage_id::text, 1) = '3'$$,
  'passages of unpublished documents are never returned'
);
select is_empty(
  $$select 1 from public.hybrid_search(tests.unit_vector(13), 'How can I pay my tuition?', '{"nationality": "bahraini"}', 20, 60)
    where right(passage_id::text, 1) = '5'$$,
  'passages for another nationality are never returned'
);
select is(
  (select right(passage_id::text, 1)
   from public.hybrid_search(tests.near_vector(10, 20, 0.9), 'zzz', '{}', 5, 60)
   order by dense_rank nulls last limit 1),
  '1',
  'dense search finds a passage when the English text does not match (an Arabic question embedded as is)'
);
select is(
  (select text_rank
   from public.hybrid_search(tests.unit_vector(30), 'How can I pay my tuition online?', '{}', 20, 60)
   where right(passage_id::text, 1) = '1'),
  1,
  'full-text search uses the English question'
);
select is(
  (select count(*)::int from public.hybrid_search(tests.unit_vector(30), 'zzz', '{}', 20, 60) where text_rank is not null),
  0,
  'words that are not in any passage match nothing in full-text search'
);

-- Arabic spelling variants in the trigram fallback
insert into public.fact_question_forms (fact_id, language, text)
values ('00000000-0000-4000-d000-000000000004', 'ar', 'متى تفتح المكتبة؟');
select is(
  (select right(fact_id::text, 1) from public.match_facts_trgm('متي تفتح المكتبه', '{}', null, 1)),
  '4',
  'the trigram fallback matches Arabic spelling variants'
);

select * from finish();
rollback;
