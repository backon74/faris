-- Local seed, run by `supabase db reset`. Not run on the hosted project:
-- there, load the same rows once with psql or the dashboard SQL editor.
--
-- Starting values only. Thresholds are tuned on the practice question set,
-- never on the locked set (design contract, Section 6).

insert into public.settings (key, value) values
  ('small_model',        '"claude-haiku-5-5"'),
  ('large_model',        '"claude-sonnet-5-5"'),
  ('embedding_model',    '"BAAI/bge-m3"'),
  ('reranker_model',     '"bge-reranker-v2-m3"'),  -- not called in Semester 1
  ('fact_threshold',     '0.75'),
  ('fact_margin',        '0.05'),
  ('evidence_threshold', '0.50'),
  ('passages_k',         '12'),
  ('rrf_k',              '60');

-- Offices from web/mocks/answers.ts, checked on aubh.edu.bh on 19 December
-- 2026. Unknown details stay null until they are checked. Terms, facts and
-- documents are loaded from data/ by the Ingestion Script.
insert into public.offices (name_en, name_ar, email, phone, location_en, location_ar, helpdesk_url) values
  ('Admissions Office', 'مكتب القبول', 'admissions@aubh.edu.bh', '+973 7799 9997',
   'Building 1350, Road 4225, Block 942, Riffa', 'مبنى ١٣٥٠، طريق ٤٢٢٥، مجمع ٩٤٢، الرفاع',
   'https://support.aubh.edu.bh/support/form/admissions'),
  ('Registrar’s Office', 'مكتب التسجيل', 'registrar@aubh.edu.bh', null,
   'Student Commons, first floor', 'مبنى Student Commons، الطابق الأول', null),
  ('AUBH main contact', 'التواصل العام مع الجامعة', 'admissions@aubh.edu.bh', '+973 7799 9997',
   'Building 1350, Road 4225, Block 942, Riffa', 'مبنى ١٣٥٠، طريق ٤٢٢٥، مجمع ٩٤٢، الرفاع',
   'https://aubh.edu.bh/student-gateway/');
