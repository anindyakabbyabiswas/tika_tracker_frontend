-- Vaccine pricing (SRS 3.15.6, FR-PRC-01..07). Reference prices are research observations with provenance, kept
-- apart from what a clinic charges (clinic_vaccine). Observations are append-only: a correction is a new row and the
-- old one is withdrawn; ranges are never averaged and observations are never merged.

set local search_path = tika, public;

-- Where price observations come from (pharmacy catalogues, hospitals, diagnostic centres, manufacturers, DGHS).
create table tika.price_source (
  id uuid primary key default extensions.gen_random_uuid(),
  name text not null unique,
  url text,
  kind text not null check (kind in ('pharmacy_catalogue','hospital','diagnostic_centre','clinic','manufacturer',
                                     'government','wholesaler','other')),
  note text,
  created_at timestamptz not null default now()
);

-- One observed price (or range) for one product/brand of a catalogue vaccine.
create table tika.price_observation (
  id uuid primary key default extensions.gen_random_uuid(),
  vaccine_code text not null references tika.vaccine(code) on delete restrict,
  product_id uuid references tika.vaccine_product(id) on delete set null,
  brand_label text not null,                     -- the label as observed, e.g. 'Hepa-B Adult'
  formulation_note text,                         -- adult / paediatric / valency, as observed
  mapping_status text not null check (mapping_status in ('confirmed','to_verify')) default 'to_verify',
  price_type text not null check (price_type in ('govt_funded','govt_procurement','private_retail','hospital',
                                                 'clinic','wholesale','manufacturer_listed','unclassified')),
  currency text not null default 'BDT' check (currency = 'BDT'),
  price_min_paisa int not null check (price_min_paisa >= 0),
  price_max_paisa int not null,
  unit text not null check (unit in ('dose','pack','unknown')) default 'unknown',
  pack_size int check (pack_size is null or pack_size > 0),
  includes_admin_fee text not null check (includes_admin_fee in ('yes','no','unknown')) default 'unknown',
  price_source_id uuid references tika.price_source(id) on delete restrict,
  source_url text,
  source_note text,
  observed_on date not null,
  availability text not null check (availability in ('available','unavailable','unknown')) default 'unknown',
  verification text not null check (verification in ('unverified','verified','disputed','withdrawn'))
    default 'unverified',
  verified_by uuid references tika.account(id),
  verified_at timestamptz,
  verification_note text,
  valid_from date,
  valid_until date,
  created_by uuid references tika.account(id),
  created_at timestamptz not null default now(),
  check (price_max_paisa >= price_min_paisa),
  check (valid_until is null or valid_from is null or valid_until >= valid_from),
  -- Only a single-provider, classified observation can be verified (a pooled range never becomes "verified").
  check (verification <> 'verified' or (price_type <> 'unclassified'
                                        and (price_source_id is not null or source_url is not null)))
);
create index on tika.price_observation (vaccine_code, verification);
create index on tika.price_observation (product_id);

-- Research status for vaccines that have no observation yet (or need an explicit note): every vaccine has a status,
-- derived as verified / observed_unverified when observations exist, otherwise this row, otherwise not_researched.
create table tika.vaccine_price_research (
  vaccine_code text primary key references tika.vaccine(code) on delete cascade,
  status text not null check (status in ('not_researched','not_found_bd','not_marketed_bd','govt_programme_only',
                                         'specialised_channel')),
  note text,
  checked_on date,
  updated_by uuid references tika.account(id),
  updated_at timestamptz not null default now()
);

-- Clinic-side pricing (FR-PRC-05): the clinic's own figures, never written into reference observations.
alter table tika.clinic_vaccine
  add column consultation_fee_paisa int check (consultation_fee_paisa is null or consultation_fee_paisa >= 0),
  add column package_price_paisa int check (package_price_paisa is null or package_price_paisa >= 0),
  add column discount_paisa int check (discount_paisa is null or discount_paisa >= 0);

-- Append-only history of a clinic's prices (FR-PRC-06): one row per change.
create table tika.clinic_price_history (
  id uuid primary key default extensions.gen_random_uuid(),
  clinic_vaccine_id uuid not null references tika.clinic_vaccine(id) on delete cascade,
  price_paisa int,
  admin_fee_paisa int,
  consultation_fee_paisa int,
  package_price_paisa int,
  discount_paisa int,
  epi_free boolean not null,
  changed_by uuid references tika.account(id),
  changed_at timestamptz not null default now()
);
create index on tika.clinic_price_history (clinic_vaccine_id, changed_at desc);

alter table tika.price_source enable row level security;
alter table tika.price_observation enable row level security;
alter table tika.vaccine_price_research enable row level security;
alter table tika.clinic_price_history enable row level security;
