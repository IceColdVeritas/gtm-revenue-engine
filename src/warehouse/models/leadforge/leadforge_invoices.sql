-- Empty: leadforge has no invoices.
select
    null::varchar as invoice_id,
    null::varchar as subscription_id,
    null::bigint as amount,
    null::timestamp as issued_at,
    null::timestamp as paid_at
where false
