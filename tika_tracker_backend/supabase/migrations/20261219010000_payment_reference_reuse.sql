-- FR-BIL-03 "accepted once only": a rejected payment was never accepted, so its reference may be submitted again
-- (for example when finance rejected it as "not on the statement yet"). Verified and waiting ones stay unique.
alter table tika.payment drop constraint payment_method_reference_id_key;
create unique index payment_reference_once on tika.payment (method, reference_id) where status <> 'rejected';
