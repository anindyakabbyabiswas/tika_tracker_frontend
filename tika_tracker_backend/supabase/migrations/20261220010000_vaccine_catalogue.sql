-- Vaccine catalogue (SRS 3.15, FR-VAC, FR-CAT): one row per vaccine, shared by every panel.
-- Descriptive medical facts only; schedules stay in the versioned rules files (FR-SCH-05).
-- Nothing in here is shown to users until status = 'approved'.

set local search_path = tika, public;

-- Diseases that vaccines prevent. One row per disease; a vaccine lists them through vaccine_antigen.
create table tika.disease (
  code text primary key,                         -- e.g. 'tuberculosis', 'measles', 'hib'
  name_en text not null,
  name_bn text not null,
  description_en text,
  description_bn text,
  created_at timestamptz not null default now()
);

-- The central vaccine. `code` is the same vaccine_code used on dose rows and in the rules file.
-- Status: draft (editor is writing it), approved (reviewer accepted, shown to users), archived (no longer offered,
-- kept because old doses point at it).
create table tika.vaccine (
  code text primary key,
  name_en text not null,
  name_bn text not null,
  generic_name text,
  abbreviation text,
  category text not null check (category in ('childhood','adolescent','adult','maternal','travel','special_risk','combination')),
  bd_class text not null check (bd_class in ('epi','recommended','optional','risk_based','travel','outbreak','limited','not_available','unknown')),
  route text,
  dose_amount numeric,
  dose_unit text,
  purpose_en text,
  purpose_bn text,
  mechanism_en text,
  mechanism_bn text,
  recommended_age_en text,
  contraindications_en text,
  precautions_en text,
  common_side_effects_en text,
  serious_reactions_en text,
  pregnancy_note_en text,
  breastfeeding_note_en text,
  storage_en text,
  cold_chain_en text,
  eligibility_en text,
  country_notes_en text,
  schedule_series text[] not null default '{}',  -- ids of series in the rules file (e.g. 'bcg','opv')
  status text not null check (status in ('draft','approved','archived')) default 'draft',
  reviewed_by uuid references tika.account(id),
  reviewed_at timestamptz,
  last_checked date,
  active boolean not null default true,
  created_at timestamptz not null default now()
);
create index on tika.vaccine (status, bd_class);
create index on tika.vaccine (category);

-- Many-to-many: one vaccine protects against many diseases; one disease has many vaccines.
-- Also carries the antigen label for combination vaccines (Pentavalent lists each antigen).
create table tika.vaccine_antigen (
  vaccine_code text references tika.vaccine(code) on delete cascade,
  disease_code text references tika.disease(code) on delete restrict,
  antigen_label text,
  primary key (vaccine_code, disease_code)
);

-- Licensed brands and formulations. One catalogue vaccine has several products.
create table tika.vaccine_product (
  id uuid primary key default extensions.gen_random_uuid(),
  vaccine_code text not null references tika.vaccine(code) on delete cascade,
  brand text not null,
  manufacturer text,
  formulation text,
  presentation text,
  dose_volume text,
  licensed_bd text not null check (licensed_bd in ('yes','no','unknown')) default 'unknown',
  status text not null check (status in ('draft','approved','archived')) default 'draft',
  created_at timestamptz not null default now()
);
create index on tika.vaccine_product (vaccine_code);

-- Sources (FR-VAC-05). Every medical statement cites at least one.
create table tika.source (
  id uuid primary key default extensions.gen_random_uuid(),
  organisation text not null,                    -- DGHS, WHO, UNICEF, CDC, product information
  title text not null,
  url text,
  published_on date,
  guideline_version text,
  country text,                                  -- ISO code; null for global
  checked_on date,
  created_at timestamptz not null default now()
);

create table tika.vaccine_source (
  vaccine_code text references tika.vaccine(code) on delete cascade,
  source_id uuid references tika.source(id) on delete cascade,
  field_group text,                              -- e.g. 'schedule', 'contraindications'
  primary key (vaccine_code, source_id, field_group)
);

-- Draft/approve queue for catalogue changes (FR-ADM-08, FR-CAT-01). The content reviewer is a doctor.
create table tika.catalogue_change (
  id uuid primary key default extensions.gen_random_uuid(),
  entity text not null check (entity in ('vaccine','disease','product','source','vaccine_antigen','vaccine_source')),
  entity_id text not null,                       -- vaccine.code or a uuid
  before jsonb,
  after jsonb not null,
  status text not null check (status in ('draft','approved','returned')) default 'draft',
  drafted_by uuid not null references tika.account(id),
  reviewed_by uuid references tika.account(id),
  reason text,
  created_at timestamptz not null default now(),
  decided_at timestamptz
);
create index on tika.catalogue_change (status, created_at);

-- Personal vaccine plan (FR-MYV-02/03). Chosen statuses only; computed statuses (recommended, overdue, ...) are
-- derived from the rules engine, never stored here.
create table tika.vaccine_plan (
  id uuid primary key default extensions.gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  vaccine_code text not null references tika.vaccine(code) on delete restrict,
  status text not null check (status in ('interested','planned','deferred','declined','contraindicated')),
  set_by uuid references tika.account(id),
  note text,
  updated_at timestamptz not null default now()
);
create unique index on tika.vaccine_plan (person_id, vaccine_code);

-- In-app notifications (FR-NTF-01/02). Written in its own transaction before any SMS is tried.
create table tika.notification (
  id uuid primary key default extensions.gen_random_uuid(),
  account_id uuid not null references tika.account(id) on delete cascade,
  person_id uuid references tika.person(id) on delete cascade,
  kind text not null,                            -- 'dose_upcoming','dose_overdue','appt_confirmed',...
  title_en text not null,
  title_bn text not null,
  body_en text not null,
  body_bn text not null,
  link text,                                     -- client-side route hint (e.g. 'rabies')
  dedupe_key text not null unique,
  read_at timestamptz,
  created_at timestamptz not null default now()
);
create index on tika.notification (account_id, created_at desc);
create index on tika.notification (account_id, read_at);

-- Dose additions (FR-CVM-05). Backfilled: existing rows have no clinic_id/product_id/lot_id yet; rules_version
-- defaults to '0' for legacy rows so the column can be not-null.
alter table tika.dose
  add column product_id uuid references tika.vaccine_product(id) on delete set null,
  add column lot_id uuid,                        -- FK added once stock tables exist
  add column clinic_id text references tika.clinic(id) on delete set null,
  add column route text,
  add column site text,
  add column administered_by uuid references tika.account(id) on delete set null,
  add column rules_version text not null default 'legacy',
  add column verification text not null default 'verified' check (verification in ('verified','self_reported','imported')),
  add column notes text;

-- A verified dose is one the clinic confirmed; a scanned or self-reported dose is family-reported. The column
-- derived from the existing `source` for old rows:
update tika.dose set verification = case when source = 'clinic' then 'verified' else 'self_reported' end;

-- RLS on every new table (consistent with the rest of the schema: no policies, API-only access).
alter table tika.vaccine enable row level security;
alter table tika.disease enable row level security;
alter table tika.vaccine_antigen enable row level security;
alter table tika.vaccine_product enable row level security;
alter table tika.source enable row level security;
alter table tika.vaccine_source enable row level security;
alter table tika.catalogue_change enable row level security;
alter table tika.vaccine_plan enable row level security;
alter table tika.notification enable row level security;
