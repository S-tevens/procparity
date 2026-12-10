CREATE FUNCTION monthly_payments(account integer, day_in_month date) RETURNS numeric LANGUAGE plpgsql AS $$
DECLARE total numeric;
BEGIN
    IF day_in_month IS NULL OR account IS NULL THEN
        /* pp:null_input */
        RETURN NULL;
    END IF;
    /* pp:calendar_month */
    SELECT coalesce(sum(p.amount), 0) INTO total FROM payments p
    WHERE p.account_id = account
      AND p.paid_on >= date_trunc('month', day_in_month::timestamp)
      AND p.paid_on < date_trunc('month', day_in_month::timestamp) + interval '1 month';
    RETURN total;
END;
$$;
