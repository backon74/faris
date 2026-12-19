-- Faris database schema v1 (design contract, Section 4).
-- Extensions, enums, tables and indexes. Functions, triggers and row level
-- security are in the later migrations.

create schema if not exists extensions;
create extension if not exists vector with schema extensions;
create extension if not exists pg_trgm with schema extensions;

-- ---------------------------------------------------------------- Enums

create type public.app_role as enum ('staff_editor', 'admin');
create type public.content_status as enum ('draft', 'published', 'archived');
create type public.answer_path as enum ('fact', 'rag', 'followup', 'referral', 'error');
create type public.fact_category as enum (
  'office_hours', 'facility_hours', 'fees', 'deadlines', 'admissions',
  'registration', 'advising', 'visa_residency', 'travel', 'general'
);
create type public.lang as enum ('en', 'ar', 'mixed');

-- ------------------------------------------------- Arabic normalization

-- Strips diacritics and tatweel, and unifies the forms of alef, ya and ta
-- marbuta, so that full-text search matches spelling variants. Used in the
-- tsv_ar generated column and on the query (hybrid_search).
create function public.normalize_ar(input text)
returns text
language sql
immutable
parallel safe
set search_path = ''
as $$
  select translate(
    regexp_replace(input, '[ً-ٰٟـ]', '', 'g'),
    'أإآٱىة',
    'اااايه'
  );
$$;

-- ------------------------------------------------------------- Tables

create table public.terms (
  code text primary key,
  name_en text not null,
  name_ar text not null,
  starts_on date not null,
  ends_on date not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null,
  check (ends_on > starts_on)
);

create table public.offices (
  id uuid primary key default gen_random_uuid(),
  name_en text not null,
  name_ar text not null,
  email text,
  phone text,
  location_en text,
  location_ar text,
  hours_en text,
  hours_ar text,
  helpdesk_url text,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null
);

create table public.facts (
  id uuid primary key default gen_random_uuid(),
  fact_key text not null,
  category public.fact_category not null,
  term_code text references public.terms on update cascade,
  headline_en text,
  headline_ar text,
  answer_en text not null,
  answer_ar text not null,
  event_date date,
  applies_to jsonb not null default '{}',
  office_id uuid not null references public.offices,
  source_url text not null,
  last_verified date not null,
  status public.content_status not null default 'draft',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null,
  check (jsonb_typeof(applies_to) = 'object')
);

create table public.fact_question_forms (
  id uuid primary key default gen_random_uuid(),
  fact_id uuid not null references public.facts on delete cascade,
  language public.lang not null,
  text text not null,
  embedding extensions.vector(1024),
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null
);

create table public.documents (
  id uuid primary key default gen_random_uuid(),
  title_en text not null,
  title_ar text not null,
  doc_type text not null,
  source_url text not null,
  office_id uuid references public.offices,
  term_code text references public.terms on update cascade,
  last_verified date not null,
  status public.content_status not null default 'draft',
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null
);

create table public.passages (
  id uuid primary key default gen_random_uuid(),
  document_id uuid not null references public.documents on delete cascade,
  position int not null,
  heading text,
  text_en text,
  text_ar text,
  applies_to jsonb not null default '{}',
  embedding_en extensions.vector(1024),
  embedding_ar extensions.vector(1024),
  tsv_en tsvector generated always as (
    to_tsvector('english'::regconfig, coalesce(heading, '') || ' ' || coalesce(text_en, ''))
  ) stored,
  tsv_ar tsvector generated always as (
    to_tsvector('simple'::regconfig, public.normalize_ar(coalesce(text_ar, '')))
  ) stored,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null,
  unique (document_id, position),
  check (text_en is not null or text_ar is not null),
  check (jsonb_typeof(applies_to) = 'object')
);

create table public.profiles (
  user_id uuid primary key references auth.users on delete cascade,
  nationality text,
  residency text check (residency in ('resident', 'non_resident')),
  major text,
  year smallint check (year between 1 and 6),
  is_commuter boolean,
  preferred_language public.lang check (preferred_language <> 'mixed'),
  consent_at timestamptz not null,
  created_at timestamptz not null default now()
);

create table public.user_roles (
  user_id uuid primary key references auth.users on delete cascade,
  role public.app_role not null,
  created_at timestamptz not null default now()
);

create table public.conversations (
  id uuid primary key default gen_random_uuid(),
  user_id uuid not null references auth.users on delete cascade,
  created_at timestamptz not null default now()
);

create table public.messages (
  id uuid primary key default gen_random_uuid(),
  conversation_id uuid not null references public.conversations on delete cascade,
  sender text not null check (sender in ('student', 'faris')),
  content text not null,
  path public.answer_path,
  headline text,
  sources jsonb,
  followup jsonb,
  referral_office_id uuid references public.offices on delete set null,
  created_at timestamptz not null default now()
);

-- NFR5: no user id, no time of day, and no foreign key to messages,
-- conversations or auth.users. Ids are random (gen_random_uuid), never
-- time-ordered.
create table public.query_logs (
  id uuid primary key default gen_random_uuid(),
  log_date date not null default (now() at time zone 'Asia/Bahrain')::date,
  question_text text not null,
  rewritten_question text,
  language public.lang,
  answer_text text,
  path public.answer_path not null,
  fact_id uuid references public.facts on delete set null,
  top_score real,
  citations jsonb,
  citation_failed boolean not null default false,
  referred_office_id uuid references public.offices on delete set null,
  first_token_ms int,
  total_ms int,
  model text,
  rating smallint check (rating in (-1, 1)),
  review_status text not null default 'open'
    check (review_status in ('open', 'resolved', 'dismissed'))
);

create table public.settings (
  key text primary key,
  value jsonb not null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  updated_by uuid references auth.users on delete set null
);

-- Filled only by the write_audit_log trigger. Nobody may update or delete
-- rows (privileges in the row level security migration).
create table public.audit_log (
  id bigint generated always as identity primary key,
  actor_id uuid references auth.users on delete set null,
  table_name text not null,
  record_id text not null,
  action text not null check (action in ('insert', 'update', 'delete')),
  old_row jsonb,
  new_row jsonb,
  created_at timestamptz not null default now()
);

-- ------------------------------------------------------------ Indexes

-- One published fact per fact_key and term (null term = valid until edited).
create unique index facts_published_key
  on public.facts (fact_key, coalesce(term_code, ''))
  where status = 'published';

create index fact_question_forms_embedding
  on public.fact_question_forms using hnsw (embedding extensions.vector_cosine_ops);
create index passages_embedding_en
  on public.passages using hnsw (embedding_en extensions.vector_cosine_ops);
create index passages_embedding_ar
  on public.passages using hnsw (embedding_ar extensions.vector_cosine_ops);

create index passages_tsv_en on public.passages using gin (tsv_en);
create index passages_tsv_ar on public.passages using gin (tsv_ar);

-- NFR8 fallback when the embedding API is down (match_facts_trgm).
create index fact_question_forms_text_trgm
  on public.fact_question_forms using gin (text extensions.gin_trgm_ops);

create index facts_category_term_status on public.facts (category, term_code, status);
create index query_logs_log_date on public.query_logs (log_date);
create index query_logs_path on public.query_logs (path);

-- Review queue (FR9).
create index query_logs_review_queue
  on public.query_logs (log_date)
  where review_status = 'open'
    and (path in ('referral', 'followup', 'error') or rating = -1 or citation_failed);

-- Foreign keys used in joins and cascades.
create index fact_question_forms_fact_id on public.fact_question_forms (fact_id);
create index passages_document_id on public.passages (document_id);
create index conversations_user_id on public.conversations (user_id, created_at desc);
create index messages_conversation_id on public.messages (conversation_id, created_at);
