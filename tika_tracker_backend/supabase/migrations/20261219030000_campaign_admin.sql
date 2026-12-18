-- FR-NEW-02: campaigns created in the admin panel. Who created or cancelled one is kept; the band and dates are checked.
alter table tika.campaign
  add column created_by uuid references tika.account(id),
  add column cancelled_at timestamptz,
  add column cancelled_by uuid references tika.account(id),
  add column cancel_reason text,
  add constraint campaign_age_band check (age_min_days >= 0 and age_min_days <= age_max_days),
  add constraint campaign_dates check (end_date >= start_date);
create index if not exists campaign_flag_unnotified on tika.campaign_flag (campaign_id) where notified_at is null;
