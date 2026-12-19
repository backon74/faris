-- Table privileges. Newer Supabase projects no longer give anon,
-- authenticated and service_role read or write rights on tables created by
-- postgres, so they are granted here explicitly. Row level security
-- (20261219120300_rls.sql) still decides which rows each role sees.
--
-- anon:          nothing. Guests never reach the database directly; every
--                answer goes through FastAPI (Section 6, guest rule).
-- authenticated: students' own rows and, for staff, content tables, as the
--                RLS policies allow. Never query_logs; audit_log read only.
-- service_role:  every table the backend uses. audit_log read only.

grant usage on schema public to authenticated, service_role;

grant select, insert, update, delete on table
  public.terms, public.offices, public.facts, public.fact_question_forms,
  public.documents, public.passages, public.profiles, public.user_roles,
  public.conversations, public.messages, public.settings
to authenticated, service_role;

grant select, insert, update, delete on table public.query_logs to service_role;
grant select on table public.audit_log to authenticated, service_role;

-- Functions. The backend calls the search functions; the RLS policies and
-- triggers call the helpers as the signed-in user. The Custom Access Token
-- hook stays callable by supabase_auth_admin only (20261219120400_auth_hook.sql).
grant execute on function
  public.normalize_ar(text),
  public.acting_user(),
  public.set_updated_at(),
  public.write_audit_log(),
  public.jwt_role(),
  public.is_staff(),
  public.is_admin()
to authenticated, service_role;

grant execute on function
  public.profile_excludes(jsonb, jsonb),
  public.profile_missing(jsonb, jsonb),
  public.eligible_terms(text),
  public.match_facts(extensions.vector, jsonb, text, int),
  public.match_facts_trgm(text, jsonb, text, int),
  public.hybrid_search(extensions.vector, text, jsonb, int, int)
to service_role;

-- Tables and functions added by later migrations get the same rights only when granted
-- there, so nothing new is exposed by accident.
