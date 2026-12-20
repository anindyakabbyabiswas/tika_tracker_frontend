-- FR-MYV-05: a certificate or card photo attached to a person's record (optionally to one dose).
-- Stored in the database like licence files (PDF/JPEG/PNG, checked by magic bytes in the API). Private `tika` schema,
-- RLS on, no policies: only the API reaches it. Attaching a document never makes a dose "verified".
create table tika.vaccine_document (
  id uuid primary key default gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  dose_id uuid references tika.dose(id) on delete set null,
  kind text not null check (kind in ('certificate', 'card')),
  file_name text not null,
  mime text not null check (mime in ('application/pdf', 'image/jpeg', 'image/png')),
  size_bytes integer not null check (size_bytes > 0),
  content bytea not null,
  uploaded_by uuid references tika.account(id) on delete set null,
  uploaded_at timestamptz not null default now()
);
create index on tika.vaccine_document (person_id);
create index on tika.vaccine_document (dose_id);
alter table tika.vaccine_document enable row level security;

-- Doses written by a family (scan, self report) are never "verified": only a clinic confirmation is. Older rows
-- written before the application set this column explicitly were given the column default, so correct them.
update tika.dose set verification = case when source = 'clinic' then 'verified' else 'self_reported' end
  where verification = 'verified' and source <> 'clinic';
