# Database

Supabase Postgres with `pgvector` and `pg_trgm`, following Section 4 of the [design contract](../docs/design-contract.md).

| Path | Contents |
|---|---|
| `migrations/` | Schema, triggers, search functions, row level security, auth hook. Applied in file name order |
| `seed.sql` | Starting `settings` and the offices checked so far. Local only |
| `tests/database/` | pgTAP tests, one file per area. `tests/helpers.psql` holds shared helpers |
| `config.toml` | Local Supabase settings, including the Custom Access Token hook |

## Run it locally

Needs Docker and the [Supabase CLI](https://supabase.com/docs/guides/local-development).

```bash
supabase start        # local Postgres, Auth and Studio
supabase db reset     # apply every migration, then seed.sql
supabase test db      # run the pgTAP tests
```

## Hosted project

1. `supabase link --project-ref <ref>`, then `supabase db push` to apply the migrations.
2. Run `seed.sql` once in the SQL editor.
3. Enable the hook in the dashboard: Authentication > Hooks > Customize Access Token (JWT) Claims, function `public.custom_access_token_hook`.

Never run `supabase db reset` against the hosted project: it deletes all data.

## Notes for the backend

- Search functions (`match_facts`, `match_facts_trgm`, `hybrid_search`) are callable with the service role key only.
- `match_facts` returns every matching fact with its `term_code`, `event_date` and `missing_fields`. The backend keeps one fact per `fact_key` and applies `fact_threshold` and `fact_margin` (Section 6, step 2).
- `applies_to` never excludes an entry for a field the student has not given. Those fields are listed in `missing_fields`, so the Evidence Gate can ask a follow-up question.
- Passages are in the language of their source, mostly English. For an Arabic or mixed question, pass the English rewrite from Question Understanding as `english_text` to `hybrid_search`, so English full-text search can match too (contract v4.2).
- Staff writes go through `staff_transaction(actor_id)`, which sets `app.actor_id` for the transaction. The audit and `updated_by` triggers read it.
- `audit_log` cannot be changed, even with the service role key.
