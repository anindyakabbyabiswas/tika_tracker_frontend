-- Admin roles, plans, subscriptions, invoices and manual payments (SRS 3.11, 3.12; FR-ADM-01, FR-BIL-01..04/09..13).
-- Payment never limits safety: no reminder, rabies or emergency code reads these tables.

-- FR-ADM-01: an admin account (account.role = 'admin') has exactly one admin role. Two-factor login is deferred.
create table tika.admin_user (
  account_id uuid primary key references tika.account(id) on delete cascade,
  admin_role text not null check (admin_role in ('super_admin', 'verification_officer', 'finance_officer', 'content_reviewer')),
  two_factor_enabled boolean not null default false,
  created_at timestamptz not null default now()
);

-- Licence documents live in the database (small, shared by every teammate Mac); only admins read them.
alter table tika.org_document alter column file_path drop not null;
alter table tika.org_document add column file_name text, add column mime text, add column size_bytes integer,
  add column content bytea;

-- FR-BIL-01: the catalogue; a price change is a new version, the old one stays for existing subscriptions.
create table tika.plan (
  code text not null check (code in ('family_plus', 'clinic', 'employer', 'pilgrimage')),
  version integer not null,
  name text not null,
  price_paisa integer not null check (price_paisa >= 0),
  unit text not null check (unit in ('month', 'worker_month', 'traveller')),
  owner_type text not null check (owner_type in ('person', 'clinic', 'employer', 'agency')),
  active boolean not null default true,
  created_by uuid references tika.account(id),
  created_at timestamptz not null default now(),
  primary key (code, version)
);
create unique index plan_one_active on tika.plan (code) where active;

-- FR-BIL-02/10/11/13: one live subscription per owner (a person for a family plan, or an organisation).
create table tika.subscription (
  id uuid primary key default gen_random_uuid(),
  owner_person_id uuid references tika.person(id),
  owner_org_id uuid references tika.organization(id),
  plan_code text not null,
  plan_version integer not null,
  state text not null check (state in ('trial', 'pending_payment', 'active', 'past_due', 'suspended', 'cancelled')),
  source text not null check (source in ('payment', 'invoice', 'admin_grant', 'trial')),
  period_start date,
  period_end date,
  granted_by uuid references tika.account(id),
  grant_reason text check (grant_reason in ('pilot', 'demo', 'ngo_sponsor', 'telco_sponsor', 'hardship', 'partner')),
  grant_ends_at date,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now(),
  foreign key (plan_code, plan_version) references tika.plan (code, version),
  check ((owner_person_id is null) <> (owner_org_id is null)),
  check (source <> 'admin_grant' or (granted_by is not null and grant_reason is not null))
);
create unique index subscription_one_live_person on tika.subscription (owner_person_id)
  where owner_person_id is not null and state in ('trial', 'pending_payment', 'active', 'past_due', 'suspended');
create unique index subscription_one_live_org on tika.subscription (owner_org_id)
  where owner_org_id is not null and state in ('trial', 'pending_payment', 'active', 'past_due', 'suspended');

create table tika.invoice (
  id uuid primary key default gen_random_uuid(),
  number text not null unique,
  subscription_id uuid not null references tika.subscription(id),
  quantity integer not null default 1 check (quantity > 0),
  amount_paisa integer not null check (amount_paisa > 0),
  status text not null default 'open' check (status in ('open', 'pending_verification', 'paid', 'void')),
  created_by uuid references tika.account(id),
  created_at timestamptz not null default now(),
  paid_at timestamptz
);
create index on tika.invoice (subscription_id);

-- FR-BIL-03/04/09: only the method, the reference ID, amount, date and status. Never account numbers, card data or PINs.
create table tika.payment (
  id uuid primary key default gen_random_uuid(),
  invoice_id uuid not null references tika.invoice(id),
  method text not null check (method in ('bank_draft', 'bank_transfer', 'cheque', 'mobile_wallet')),
  reference_id text not null check (length(reference_id) between 3 and 40),
  amount_paisa integer not null check (amount_paisa > 0),
  paid_on date not null,
  proof_mime text,
  proof_content bytea,                    -- optional photo of the slip (max 2 MB)
  status text not null default 'submitted' check (status in ('submitted', 'verified', 'rejected')),
  submitted_by uuid references tika.account(id),
  verified_by uuid references tika.account(id),
  reason text,
  verified_at timestamptz,
  created_at timestamptz not null default now(),
  unique (method, reference_id)           -- the same draft number / TrxID is accepted once only
);
create index on tika.payment (status);

alter table tika.admin_user enable row level security;
alter table tika.plan enable row level security;
alter table tika.subscription enable row level security;
alter table tika.invoice enable row level security;
alter table tika.payment enable row level security;
