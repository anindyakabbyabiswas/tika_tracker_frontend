-- Organisations (SRS 3.11, FR-ADM-02/03): clinics, employers and Hajj/travel agencies must be approved by an admin
-- before their staff can see anyone (and then only people who consented). Existing clinic/agency rows stay the
-- facility directory; an organisation links to one when it is approved.
create table tika.organization (
  id uuid primary key default gen_random_uuid(),
  type text not null check (type in ('clinic', 'employer', 'agency')),
  name text not null,
  address text,
  contact_name text not null,
  contact_phone_enc text,              -- Fernet-encrypted, like person.phone
  licence_no text,
  status text not null default 'pending'
    check (status in ('pending', 'info_requested', 'approved', 'rejected', 'suspended')),
  clinic_id text unique references tika.clinic(id),
  agency_id text unique references tika.agency(id),
  created_at timestamptz not null default now(),
  check (type = 'clinic' or clinic_id is null),
  check (type = 'agency' or agency_id is null)
);
create index on tika.organization (status);

create table tika.org_document (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references tika.organization(id) on delete cascade,
  kind text not null check (kind in ('facility_licence', 'trade_licence', 'hajj_licence', 'other')),
  file_path text not null,
  uploaded_at timestamptz not null default now()
);

create table tika.verification_decision (
  id bigint generated always as identity primary key,
  org_id uuid not null references tika.organization(id) on delete cascade,
  officer_id uuid references tika.account(id),
  decision text not null check (decision in ('approve', 'reject', 'request_info', 'suspend', 'reactivate')),
  reason text,
  at timestamptz not null default now()
);

alter table tika.organization enable row level security;
alter table tika.org_document enable row level security;
alter table tika.verification_decision enable row level security;
