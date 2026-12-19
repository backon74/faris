-- Search functions of the answering pipeline (design contract, Sections 4 and 6).
-- Called by the backend with the service role key only.

-- ------------------------------------------------- Profile filtering
--
-- applies_to format: {"nationality": ["saudi"], "residency": ["non_resident"],
-- "is_commuter": true}. An empty object applies to everyone. An array lists
-- the values that match; any other value must be equal. A field the student
-- has not given never excludes an entry: the pipeline asks a follow-up
-- question instead (Section 6, step 5).

-- True when the profile has a value for a field of applies_to that does not match.
create function public.profile_excludes(applies_to jsonb, profile jsonb)
returns boolean
language sql
immutable
parallel safe
set search_path = ''
as $$
  select exists (
    select 1
    from jsonb_each(coalesce(applies_to, '{}')) as rule (field, allowed)
    where coalesce(profile -> rule.field, 'null') <> 'null'
      and case jsonb_typeof(rule.allowed)
            when 'array' then not rule.allowed @> jsonb_build_array(profile -> rule.field)
            else rule.allowed <> profile -> rule.field
          end
  );
$$;

-- The fields of applies_to that the profile does not give.
create function public.profile_missing(applies_to jsonb, profile jsonb)
returns text[]
language sql
immutable
parallel safe
set search_path = ''
as $$
  select coalesce(array_agg(rule.field order by rule.field), '{}')
  from jsonb_object_keys(coalesce(applies_to, '{}')) as rule (field)
  where coalesce(profile -> rule.field, 'null') = 'null';
$$;

-- ---------------------------------------------------------- Terms
--
-- Eligible terms (Section 6, step 2): the current term (its dates include
-- today in Asia/Bahrain) and the next term (earliest starts_on after today).
-- When the question names a term, only that term. Facts with no term are
-- always eligible; that is handled in match_facts.
create function public.eligible_terms(named_term text default null)
returns setof text
language sql
stable
set search_path = ''
as $$
  with today as (
    select (now() at time zone 'Asia/Bahrain')::date as day
  )
  select named_term where named_term is not null
  union all
  (
    select t.code from public.terms t, today
    where named_term is null and today.day between t.starts_on and t.ends_on
  )
  union all
  (
    select t.code from public.terms t, today
    where named_term is null and t.starts_on > today.day
    order by t.starts_on
    limit 1
  );
$$;

-- --------------------------------------------------------- Facts
--
-- Published facts in the eligible terms whose applies_to fits the profile,
-- best question form first. The backend keeps one fact per fact_key and
-- applies fact_threshold and fact_margin (Section 6, step 2).
create function public.match_facts(
  query_embedding extensions.vector(1024),
  profile jsonb default '{}',
  term_code text default null,
  match_count int default 5
)
returns table (
  fact_id uuid,
  fact_key text,
  term_code text,
  event_date date,
  similarity real,
  missing_fields text[]
)
language sql
stable
set search_path = public, extensions
as $$
  select f.id, f.fact_key, f.term_code, f.event_date, best.similarity,
         public.profile_missing(f.applies_to, profile)
  from public.facts f
  cross join lateral (
    select max(1 - (q.embedding <=> query_embedding))::real as similarity
    from public.fact_question_forms q
    where q.fact_id = f.id and q.embedding is not null
  ) best
  where f.status = 'published'
    and (f.term_code is null or f.term_code in (select public.eligible_terms(match_facts.term_code)))
    and not public.profile_excludes(f.applies_to, profile)
    and best.similarity is not null
  order by best.similarity desc
  limit match_count;
$$;

-- The same filters with pg_trgm similarity, for when the embedding API is
-- down (NFR8).
create function public.match_facts_trgm(
  query_text text,
  profile jsonb default '{}',
  term_code text default null,
  match_count int default 5
)
returns table (
  fact_id uuid,
  fact_key text,
  term_code text,
  event_date date,
  similarity real,
  missing_fields text[]
)
language sql
stable
set search_path = public, extensions
as $$
  select f.id, f.fact_key, f.term_code, f.event_date, best.similarity,
         public.profile_missing(f.applies_to, profile)
  from public.facts f
  cross join lateral (
    select max(extensions.similarity(q.text, query_text)) as similarity
    from public.fact_question_forms q
    where q.fact_id = f.id
  ) best
  where f.status = 'published'
    and (f.term_code is null or f.term_code in (select public.eligible_terms(match_facts_trgm.term_code)))
    and not public.profile_excludes(f.applies_to, profile)
    and best.similarity > 0
  order by best.similarity desc
  limit match_count;
$$;

-- ------------------------------------------------------ Passages
--
-- Hybrid Retriever (Section 6, step 3). Most passages are English only, so
-- every question is searched against the English columns: dense search on
-- embedding_en (BGE-M3 places Arabic and English in one vector space) and
-- full-text search on tsv_en with english_text, the English rewrite of an
-- Arabic or mixed question (the question itself when it is English). Arabic
-- and mixed questions also search embedding_ar and tsv_ar, which are filled
-- only for sources that have an Arabic version. The lists are merged with
-- reciprocal rank fusion. Only passages
-- of published documents whose applies_to fits the profile. dense_similarity
-- is the cosine similarity used by the Evidence Gate while there is no
-- reranker (Section 6, step 5).
create function public.hybrid_search(
  query_embedding extensions.vector(1024),
  query_text text,
  lang public.lang,
  profile jsonb default '{}',
  match_count int default 20,
  rrf_k int default 60,
  english_text text default null
)
returns table (
  passage_id uuid,
  rrf_score double precision,
  dense_rank int,
  text_rank int,
  dense_similarity real
)
language sql
stable
set search_path = public, extensions
as $$
  with queries as (
    select replace(plainto_tsquery('english', coalesce(english_text, query_text))::text, '&', '|')::tsquery as en,
           replace(plainto_tsquery('simple', public.normalize_ar(query_text))::text, '&', '|')::tsquery as ar
  ),
  eligible as not materialized (
    select p.*
    from public.passages p
    join public.documents d on d.id = p.document_id
    where d.status = 'published'
      and not public.profile_excludes(p.applies_to, profile)
  ),
  -- Each ordered by distance with a limit, so the HNSW indexes can be used.
  dense_en as (
    select id, embedding_en <=> query_embedding as distance
    from eligible
    where embedding_en is not null
    order by embedding_en <=> query_embedding
    limit match_count * 2
  ),
  dense_ar as (
    select id, embedding_ar <=> query_embedding as distance
    from eligible
    where hybrid_search.lang in ('ar', 'mixed') and embedding_ar is not null
    order by embedding_ar <=> query_embedding
    limit match_count * 2
  ),
  dense as (
    select id, (row_number() over (order by min(distance)))::int as rank
    from (select * from dense_en union all select * from dense_ar) both_languages
    group by id
  ),
  -- Any word of the question may match (| instead of &); ranked by ts_rank_cd.
  text_hits as (
    select e.id,
           greatest(
             case when e.tsv_en @@ queries.en then ts_rank_cd(e.tsv_en, queries.en) end,
             case when hybrid_search.lang in ('ar', 'mixed') and e.tsv_ar @@ queries.ar
                  then ts_rank_cd(e.tsv_ar, queries.ar) end
           ) as score
    from eligible e, queries
    where e.tsv_en @@ queries.en
       or (hybrid_search.lang in ('ar', 'mixed') and e.tsv_ar @@ queries.ar)
    order by score desc
    limit match_count * 2
  ),
  full_text as (
    select id, (row_number() over (order by score desc))::int as rank
    from text_hits
  ),
  fused as (
    select coalesce(dense.id, full_text.id) as id,
           coalesce(1.0 / (rrf_k + dense.rank), 0) + coalesce(1.0 / (rrf_k + full_text.rank), 0) as score,
           dense.rank as dense_rank,
           full_text.rank as text_rank
    from dense
    full outer join full_text on full_text.id = dense.id
  )
  select fused.id,
         fused.score::double precision,
         fused.dense_rank,
         fused.text_rank,
         greatest(
           1 - (p.embedding_en <=> query_embedding),
           case when hybrid_search.lang in ('ar', 'mixed') then 1 - (p.embedding_ar <=> query_embedding) end
         )::real
  from fused
  join public.passages p on p.id = fused.id
  order by fused.score desc, fused.id
  limit match_count;
$$;

revoke execute on function
  public.profile_excludes(jsonb, jsonb),
  public.profile_missing(jsonb, jsonb),
  public.eligible_terms(text),
  public.match_facts(extensions.vector, jsonb, text, int),
  public.match_facts_trgm(text, jsonb, text, int),
  public.hybrid_search(extensions.vector, text, public.lang, jsonb, int, int, text)
from public, anon, authenticated;
