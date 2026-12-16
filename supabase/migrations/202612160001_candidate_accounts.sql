-- AfricaData Careers: private candidate account data.
begin;
create table if not exists public.candidate_accounts (
  user_id uuid primary key references auth.users(id) on delete cascade,
  favorites text[] not null default '{}',
  companies text[] not null default '{}',
  applied text[] not null default '{}',
  profile jsonb not null default '{}'::jsonb,
  cv_name text,
  updated_at timestamptz not null default now(),
  constraint adc_profile_object check (jsonb_typeof(profile)='object'),
  constraint adc_cv_name_length check (cv_name is null or char_length(cv_name)<=255)
);
alter table public.candidate_accounts enable row level security;
revoke all on public.candidate_accounts from anon;
grant select,insert,update,delete on public.candidate_accounts to authenticated;
drop policy if exists adc_own_account on public.candidate_accounts;
create policy adc_own_account on public.candidate_accounts for all to authenticated
  using ((select auth.uid())=user_id)
  with check ((select auth.uid())=user_id);
insert into storage.buckets(id,name,public,file_size_limit)
values ('candidate-cvs','candidate-cvs',false,10485760)
on conflict (id) do update set public=false,file_size_limit=10485760;
drop policy if exists adc_own_cv on storage.objects;
create policy adc_own_cv on storage.objects for all to authenticated
  using (bucket_id='candidate-cvs' and name=(select auth.uid()::text)||'/cv')
  with check (bucket_id='candidate-cvs' and name=(select auth.uid()::text)||'/cv');
commit;
