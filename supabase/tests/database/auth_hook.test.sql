begin;
\ir ../helpers.psql
select plan(3);

insert into public.user_roles (user_id, role) values ('00000000-0000-4000-a000-000000000003', 'staff_editor');

select is(
  public.custom_access_token_hook(
    '{"user_id": "00000000-0000-4000-a000-000000000003", "claims": {"sub": "00000000-0000-4000-a000-000000000003"}}'
  ) -> 'claims' ->> 'user_role',
  'staff_editor',
  'staff get their role in the JWT'
);
select is(
  public.custom_access_token_hook(
    '{"user_id": "00000000-0000-4000-a000-000000000001", "claims": {"sub": "00000000-0000-4000-a000-000000000001"}}'
  ) -> 'claims' -> 'user_role',
  'null'::jsonb,
  'students get a null role'
);
select is(
  has_function_privilege('authenticated', 'public.custom_access_token_hook(jsonb)', 'execute'),
  false,
  'clients cannot call the hook'
);

select * from finish();
rollback;
