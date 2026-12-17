-- DEMO ONLY: stands in for the government's phone-to-NID registration record (SIM registration is NID-linked in
-- Bangladesh). Synthetic rows from seed/seed.py, both columns salted hashes, never real data. In production this
-- table is unused: app/services/nid_registry.py calls the official verification service instead.
create table if not exists tika.demo_sim_registry (
  phone_hash text primary key,
  nid_hash   text not null
);
alter table tika.demo_sim_registry enable row level security;
