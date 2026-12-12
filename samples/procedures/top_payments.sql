CREATE FUNCTION top_payments(account integer, max_rows integer)
RETURNS TABLE(payment_id integer, paid_amount numeric) LANGUAGE plpgsql AS $$
BEGIN
    IF max_rows IS NULL OR max_rows < 0 THEN
        /* pp:bad_limit */
        RAISE EXCEPTION USING ERRCODE = '2201W', MESSAGE = 'Row limit must not be negative';
    END IF;
    /* pp:listed */
    -- Equal amounts are tie-broken by the lower payment id.
    RETURN QUERY SELECT p.id, p.amount FROM payments p
        WHERE p.account_id = account ORDER BY p.amount DESC, p.id LIMIT max_rows;
END;
$$;
