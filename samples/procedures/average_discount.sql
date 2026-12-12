CREATE FUNCTION average_discount(min_balance numeric) RETURNS numeric LANGUAGE plpgsql AS $$
DECLARE average_value numeric;
BEGIN
    IF min_balance IS NULL THEN
        /* pp:no_filter */
        RAISE EXCEPTION USING ERRCODE = '22004', MESSAGE = 'Minimum balance must not be NULL';
    END IF;
    -- avg() skips NULL discounts: they are neither zero nor counted.
    SELECT round(avg(a.discount), 4) INTO average_value FROM accounts a WHERE a.balance >= min_balance;
    IF average_value IS NULL THEN
        /* pp:no_discounts */
        RETURN 0;
    END IF;
    /* pp:averaged */
    RETURN average_value;
END;
$$;
