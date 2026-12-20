-- Clinic offers, stock and appointments (SRS 3.15, FR-CVM, FR-INV, FR-APT).
-- A clinic never creates a catalogue vaccine; it links to one.

set local search_path = tika, public;

-- Vaccines a clinic offers. (clinic, vaccine) is unique: the same code for every clinic.
create table tika.clinic_vaccine (
  id uuid primary key default extensions.gen_random_uuid(),
  clinic_id text not null references tika.clinic(id) on delete cascade,
  vaccine_code text not null references tika.vaccine(code) on delete restrict,
  availability text not null check (availability in ('available','out_of_stock','paused')) default 'available',
  price_paisa int,                               -- information only; never charged in the app
  admin_fee_paisa int,
  epi_free boolean not null default false,
  low_stock_threshold int not null default 10,
  active boolean not null default true,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create unique index on tika.clinic_vaccine (clinic_id, vaccine_code);

-- The products a clinic stocks for an offered vaccine.
create table tika.clinic_vaccine_product (
  clinic_vaccine_id uuid references tika.clinic_vaccine(id) on delete cascade,
  product_id uuid references tika.vaccine_product(id) on delete cascade,
  primary key (clinic_vaccine_id, product_id)
);

-- One lot per delivery: (clinic, product, lot_no) is unique.
create table tika.stock_lot (
  id uuid primary key default extensions.gen_random_uuid(),
  clinic_id text not null references tika.clinic(id) on delete cascade,
  product_id uuid not null references tika.vaccine_product(id) on delete restrict,
  lot_no text not null,
  manufactured_on date,
  expires_on date not null,
  supplier text,
  storage_note text,
  status text not null check (status in ('usable','quarantined','recalled')) default 'usable',
  created_at timestamptz not null default now(),
  created_by uuid references tika.account(id)
);
create unique index on tika.stock_lot (clinic_id, product_id, lot_no);
create index on tika.stock_lot (clinic_id, expires_on);

-- Append-only transactions (FR-INV-01). Quantities are sums over this table; a lot's available quantity never goes
-- below zero (enforced in code within one DB transaction).
create table tika.stock_txn (
  id uuid primary key default extensions.gen_random_uuid(),
  lot_id uuid not null references tika.stock_lot(id) on delete cascade,
  kind text not null check (kind in ('received','reserved','released','administered','wasted','adjusted','recalled')),
  quantity int not null,                         -- positive int; the kind decides whether it adds to or removes
                                                 -- from the available balance (see services/stock.py)
  dose_id uuid references tika.dose(id) on delete set null,
  reason text,
  actor uuid references tika.account(id),
  at timestamptz not null default now()
);
create index on tika.stock_txn (lot_id, at);

-- Now the dose's lot_id FK can be set (the stock_lot table exists).
alter table tika.dose add constraint dose_lot_fk foreign key (lot_id) references tika.stock_lot(id) on delete set null;

-- Clinic vaccination sessions (FR-CVM-04): either a one-off date or a recurring weekday.
create table tika.clinic_session (
  id uuid primary key default extensions.gen_random_uuid(),
  clinic_id text not null references tika.clinic(id) on delete cascade,
  vaccine_code text references tika.vaccine(code) on delete set null,   -- null = for any vaccine
  date date,                                     -- one-off session
  weekday int check (weekday between 0 and 6),   -- or recurring weekday (0 = Monday)
  opens time not null,
  closes time not null,
  slot_minutes int not null check (slot_minutes > 0),
  capacity int not null check (capacity > 0),    -- people per slot
  active boolean not null default true,
  created_at timestamptz not null default now(),
  check ((date is null) <> (weekday is null))
);
create index on tika.clinic_session (clinic_id);

-- Bookings (FR-APT-01). A booked slot holds one place; a clinic sees today's bookings on the dashboard.
create table tika.appointment (
  id uuid primary key default extensions.gen_random_uuid(),
  person_id uuid not null references tika.person(id) on delete cascade,
  clinic_id text not null references tika.clinic(id) on delete cascade,
  vaccine_code text not null references tika.vaccine(code) on delete restrict,
  slot_start timestamptz not null,
  slot_end timestamptz not null,
  status text not null check (status in ('booked','cancelled','attended','no_show')) default 'booked',
  booked_by uuid references tika.account(id),
  cancelled_by uuid references tika.account(id),
  reason text,
  dose_id uuid references tika.dose(id) on delete set null,
  created_at timestamptz not null default now(),
  updated_at timestamptz not null default now()
);
create index on tika.appointment (clinic_id, slot_start);
create index on tika.appointment (person_id, slot_start desc);

-- Missing-vaccine requests from a clinic (FR-CVM-03): the content reviewer answers.
create table tika.vaccine_request (
  id uuid primary key default extensions.gen_random_uuid(),
  clinic_id text not null references tika.clinic(id) on delete cascade,
  name text not null,
  reason text,
  source_url text,
  status text not null check (status in ('pending','added','declined')) default 'pending',
  created_by uuid references tika.account(id),
  decided_by uuid references tika.account(id),
  decided_at timestamptz,
  created_at timestamptz not null default now()
);

alter table tika.clinic_vaccine enable row level security;
alter table tika.clinic_vaccine_product enable row level security;
alter table tika.stock_lot enable row level security;
alter table tika.stock_txn enable row level security;
alter table tika.clinic_session enable row level security;
alter table tika.appointment enable row level security;
alter table tika.vaccine_request enable row level security;
