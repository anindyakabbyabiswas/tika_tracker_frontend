-- Review fixes after step 2.
set search_path = tika, extensions, public;

-- A dose given as part of a course (rabies PEP, travel) points to that course, so a second course
-- does not reuse the first course's dose numbers. Unique per person, vaccine, dose number and course;
-- NULLS NOT DISTINCT keeps non-course doses unique as before.
alter table tika.dose add column course_id uuid references tika.course(id) on delete set null;
drop index if exists tika.dose_person_id_vaccine_code_dose_no_idx;
create unique index dose_unique_per_course on tika.dose (person_id, vaccine_code, dose_no, course_id) nulls not distinct;

-- The leading column of a unique index already serves these lookups.
drop index if exists tika.dose_person_id_idx;
drop index if exists tika.relationship_from_id_idx;

-- Append-only audit log: block TRUNCATE as well as UPDATE and DELETE.
create trigger audit_log_no_truncate before truncate on tika.audit_log
  for each statement execute function tika.audit_log_immutable();

-- New tables in later migrations must enable RLS themselves (the loop in the first migration ran once).
alter table tika.dose enable row level security;
