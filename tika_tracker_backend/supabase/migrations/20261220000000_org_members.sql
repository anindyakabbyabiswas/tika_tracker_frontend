-- SRS 3.14 (FR-ORG-01..09): organisation rosters. An organisation lists people by name + mobile; the person's
-- record is linked (and anything shown) only after the person accepts the sharing request in the Family panel.
create table tika.org_member (
  id uuid primary key default gen_random_uuid(),
  org_id uuid not null references tika.organization(id) on delete cascade,
  kind text not null check (kind in ('employee', 'client', 'patient')),
  display_name text not null check (char_length(display_name) between 2 and 80),
  ref_no text check (char_length(ref_no) <= 40),          -- staff number or booking reference
  department text check (char_length(department) <= 60),
  group_id text references tika.travel_group(id) on delete cascade,
  phone_hash text,
  phone_enc text,
  person_id uuid references tika.person(id) on delete set null,
  status text not null default 'invited' check (status in ('invited', 'linked', 'declined', 'removed')),
  created_by uuid references tika.account(id),
  created_at timestamptz not null default now(),
  linked_at timestamptz,
  removed_at timestamptz,
  check (kind = 'client' or group_id is null),
  check (kind <> 'client' or group_id is not null),
  check (status <> 'invited' or phone_hash is not null),   -- a request needs a number to reach someone
  check (status <> 'linked' or person_id is not null)
);
create index org_member_org_idx on tika.org_member (org_id, kind, status);
create index org_member_phone_idx on tika.org_member (phone_hash) where status = 'invited';
create index org_member_person_idx on tika.org_member (person_id);
-- The same mobile once per list (per travel group for clients) while the entry is live.
create unique index org_member_phone_once on tika.org_member (org_id, kind, coalesce(group_id, ''), phone_hash)
  where status in ('invited', 'linked') and phone_hash is not null;
-- A linked person is on an organisation's list once (per travel group for clients).
create unique index org_member_person_once on tika.org_member (org_id, kind, coalesce(group_id, ''), person_id)
  where status = 'linked';

alter table tika.org_member enable row level security;

-- Backfill: existing travel-group members become the agency's clients. Those with an active agency_status consent
-- are linked; the rest are requests still waiting for an answer (they need a mobile number to be reachable).
insert into tika.org_member (org_id, kind, display_name, group_id, phone_hash, phone_enc, person_id, status, linked_at)
select o.id, 'client', p.name_en, tm.group_id, p.phone_hash, p.phone_enc,
       p.id,   -- kept for a waiting entry too, so removing it also takes the person out of the travel group
       case when c.id is null then 'invited' else 'linked' end,
       case when c.id is null then null else now() end
from tika.travel_member tm
join tika.travel_group g on g.id = tm.group_id
join tika.organization o on o.agency_id = g.agency_id
join tika.person p on p.id = tm.person_id
left join lateral (select id from tika.consent
                   where person_id = p.id and scope = 'agency_status' and granted_to = 'agency:' || g.agency_id
                     and withdrawn_at is null limit 1) c on true
where (c.id is not null or p.phone_hash is not null)
  and not exists (select 1 from tika.org_member m where m.org_id = o.id and m.kind = 'client'
                  and m.group_id = tm.group_id and (m.person_id = p.id or m.phone_hash = p.phone_hash))
on conflict do nothing;
