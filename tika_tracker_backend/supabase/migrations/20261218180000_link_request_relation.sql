-- A pending link request remembers the relation the requester claimed; edges are written only when it is accepted.
alter table tika.permission add column if not exists requested_relation text
  check (requested_relation in ('child', 'spouse', 'parent', 'sibling', 'cared_for'));
-- One active consent per (person, scope, grantee): withdrawing it then really ends the sharing.
create unique index if not exists consent_one_active
  on tika.consent (person_id, scope, granted_to) where withdrawn_at is null;
