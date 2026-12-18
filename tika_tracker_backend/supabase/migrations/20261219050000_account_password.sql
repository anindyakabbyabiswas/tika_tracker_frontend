-- SRS 3.13 (FR-ACC-01..07, NFR-SEC-06): phone + password accounts, five panels, organisation staff link.
-- Passwords only as salted scrypt hashes. OTP stays only to verify a phone before a record takeover.

alter table tika.account
  add column password_hash text,
  add column password_changed_at timestamptz,
  add column failed_logins integer not null default 0 check (failed_logins >= 0),
  add column locked_until timestamptz,
  add column phone_verified_at timestamptz,
  add column org_id uuid references tika.organization(id),
  add column is_demo boolean not null default false,
  add column phone_enc text;   -- encrypted like person.phone_enc: the OTP goes to the account's own phone

alter table tika.account drop constraint if exists account_role_check;
alter table tika.account add constraint account_role_check
  check (role in ('family', 'clinic', 'employer', 'agency', 'admin'));

-- An organisation account belongs to an organisation of its own type (checked in the API); family and admin never do.
alter table tika.account add constraint account_org_only_for_staff
  check (org_id is null or role in ('clinic', 'employer', 'agency'));

create index if not exists account_org_idx on tika.account (org_id);
