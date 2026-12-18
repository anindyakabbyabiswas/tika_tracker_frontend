-- Tika Tracker schema (SRS section 5). All tables live in the private "tika" schema,
-- which Supabase's auto-generated REST API does not expose: only the FastAPI backend reads them.
create schema if not exists extensions;
create extension if not exists vector with schema extensions;
create extension if not exists pgcrypto with schema extensions;

create schema if not exists tika;
revoke all on schema tika from public;
do $$ begin
  if exists (select 1 from pg_roles where rolname = 'anon') then
    execute 'revoke all on schema tika from anon, authenticated';
  end if;
end $$;

set search_path = tika, extensions, public;

create table tika.clinic (
  id text primary key,
  name text not null,
  ward text not null,
  lat double precision,
  lng double precision,
  services text[] not null default '{}',
  phone text,
  hours text
);

create table tika.agency (
  id text primary key,
  name text not null,
  licence text
);

create table tika.person (
  id uuid primary key default gen_random_uuid(),
  tika_id text not null unique check (tika_id ~ '^TT-[0-9]{4}-[0-9]{4}$'),
  name_bn text not null,
  name_en text not null,
  dob date not null,
  sex text not null check (sex in ('F', 'M', 'X')),
  nid_hash text unique,
  brn_hash text unique,
  phone_hash text,
  phone_enc text,
  guardian_name text,
  language text not null default 'bn' check (language in ('bn', 'en')),
  pregnant boolean not null default false,
  area text,
  clinic_id text references tika.clinic(id),
  status text not null default 'active',
  created_at timestamptz not null default now()
);
create index on tika.person (phone_hash);
create index on tika.person (clinic_id);

create table tika.account (
  id uuid primary key default gen_random_uuid(),
  phone_hash text not null unique,
  role text not null check (role in ('family', 'clinic', 'agency', 'admin')),
  person_id uuid references tika.person(id),
  clinic_id text references tika.clinic(id),
  agency_id text references tika.agency(id),
  display_name text not null,
  created_at timestamptz not null default now()
);

create table tika.otp (
  phone_hash text primary key,
  code_hash text not null,
  expires_at timestamptz not null,
  attempts int not null default 0
);

create table tika.relationship (
  id uuid primary key default gen_random_uuid(),
  from_id uuid not null references tika.person(id) on delete cascade,
  to_id uuid not null references tika.person(id) on delete cascade,
  type text not null check (type in ('parent', 'child', 'spouse', 'sibling', 'caregiver', 'cared_for')),
  verified boolean not null default false,
  created_by uuid references tika.account(id),
  created_at timestamptz not null default now(),
  unique (from_id, to_id, type)
);

create table tika.permission (
  id uuid primary key default gen_random_uuid(),
  owner_id uuid not null references tika.person(id) on delete cascade,
  viewer_id uuid not null references tika.person(id) on delete cascade,
  level text not null check (level in ('view', 'manage')),
  expires_at timestamptz,
  source text not null check (source in ('auto', 'invite')),
  status text not null default 'active' check (status in ('pending', 'active', 'revoked')),
  alert_role text not null default 'none' check (alert_role in ('none', 'first', 'escalation')),
  created_at timestamptz not null default now(),
  unique (owner_id, viewer_id)
);

create table tika.consent (
  id uuid primary key default gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  scope text not null,
  granted_to text not null,
  granted_at timestamptz not null default now(),
  withdrawn_at timestamptz
);
create index on tika.consent (person_id);

create table tika.course (
  id uuid primary key default gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  type text not null check (type in ('epi', 'td', 'hpv', 'rabies_pep', 'travel', 'influenza')),
  start_date date not null,
  rules_version text not null,
  facility_id text references tika.clinic(id),
  active boolean not null default true,
  created_at timestamptz not null default now()
);

create table tika.dose (
  id uuid primary key default gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  vaccine_code text not null,
  dose_no int not null,
  date date not null,
  place text,
  batch text,
  product text,
  source text not null check (source in ('clinic', 'scan', 'self_report')),
  confirmed_by uuid references tika.account(id),
  created_at timestamptz not null default now()
);
-- One row per person, vaccine and dose number: a clinic-confirmed row is never overwritten (enforced in code).
create unique index on tika.dose (person_id, vaccine_code, dose_no);

create table tika.reminder (
  id uuid primary key default gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  recipient_id uuid not null references tika.person(id) on delete cascade,
  channel text not null default 'sms' check (channel in ('sms', 'voice')),
  kind text not null,
  vaccine_code text,
  dose_no int,
  due_date date,
  send_at timestamptz not null,
  status text not null default 'queued' check (status in ('queued', 'sent', 'failed', 'delivered')),
  attempt int not null default 0,
  body_bn text not null,
  body_en text not null,
  provider_ref text,
  dedupe_key text not null unique,
  created_at timestamptz not null default now()
);
create index on tika.reminder (recipient_id, send_at desc);

create table tika.campaign (
  id uuid primary key default gen_random_uuid(),
  vaccine_code text not null,
  title_bn text not null,
  title_en text not null,
  age_min_days int not null,
  age_max_days int not null,
  sex text check (sex in ('F', 'M')),
  area text not null,
  start_date date not null,
  end_date date not null,
  created_at timestamptz not null default now()
);

create table tika.campaign_flag (
  campaign_id uuid not null references tika.campaign(id) on delete cascade,
  person_id uuid not null references tika.person(id) on delete cascade,
  notified_at timestamptz,
  primary key (campaign_id, person_id)
);

create table tika.travel_group (
  id text primary key,
  agency_id text not null references tika.agency(id),
  label text not null,
  departs date not null,
  size int not null
);

create table tika.travel_member (
  group_id text not null references tika.travel_group(id) on delete cascade,
  person_id uuid not null references tika.person(id) on delete cascade,
  primary key (group_id, person_id)
);

create table tika.kb_document (
  id text primary key,
  title text not null,
  url text,
  publisher text,
  language text not null,
  version_date date,
  reviewer text,
  checksum text not null
);

create table tika.kb_chunk (
  id uuid primary key default gen_random_uuid(),
  document_id text not null references tika.kb_document(id),
  heading text,
  text text not null,
  embedding extensions.vector(1536),
  tsv tsvector generated always as (to_tsvector('simple', coalesce(heading, '') || ' ' || text)) stored,
  active boolean not null default true,
  created_at timestamptz not null default now()
);
create index on tika.kb_chunk using hnsw (embedding extensions.vector_cosine_ops);
create index on tika.kb_chunk using gin (tsv);

create table tika.assistant_log (
  id uuid primary key default gen_random_uuid(),
  question text not null,
  language text not null,
  chunk_ids text[] not null default '{}',
  answer text not null,
  route text not null,
  model text,
  latency_ms int,
  flagged boolean not null default false,
  created_at timestamptz not null default now()
);

create table tika.handoff (
  id uuid primary key default gen_random_uuid(),
  question_id uuid references tika.assistant_log(id),
  person_id uuid references tika.person(id),
  clinic_id text not null references tika.clinic(id),
  question text not null,
  status text not null default 'open' check (status in ('open', 'answered', 'closed')),
  answer text,
  answered_by uuid references tika.account(id),
  created_at timestamptz not null default now()
);

create table tika.audit_log (
  id bigint generated always as identity primary key,
  actor text not null,
  action text not null,
  target text,
  ts timestamptz not null default now(),
  ip text
);
-- Append-only: block updates and deletes on the audit log.
create function tika.audit_log_immutable() returns trigger language plpgsql as $$
begin raise exception 'audit_log is append-only'; end $$;
create trigger audit_log_no_change before update or delete on tika.audit_log
  for each row execute function tika.audit_log_immutable();

create table tika.app_setting (
  key text primary key,
  value text not null
);

-- Indexes on foreign keys used in joins and permission checks.
create index on tika.relationship (from_id);
create index on tika.relationship (to_id);
create index on tika.permission (viewer_id);
create index on tika.course (person_id);
create index on tika.dose (person_id);
create index on tika.reminder (person_id);
create index on tika.reminder (status, send_at);
create index on tika.handoff (clinic_id, status);
create index on tika.travel_member (person_id);
create index on tika.account (person_id);

-- Defence in depth: RLS on with no policies, so the anon and authenticated roles get nothing even if the
-- schema were ever exposed. The API connects as the table owner, which bypasses RLS.
do $$ declare t text; begin
  for t in select tablename from pg_tables where schemaname = 'tika' loop
    execute format('alter table tika.%I enable row level security', t);
  end loop;
end $$;
