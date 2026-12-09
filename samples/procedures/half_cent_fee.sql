CREATE FUNCTION half_cent_fee(amount numeric) RETURNS numeric LANGUAGE plpgsql AS $$
BEGIN
    IF amount IS NULL THEN
        /* pp:null_amount */
        RETURN NULL;
    END IF;
    IF amount < 0 THEN
        /* pp:negative */
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Amount must be nonnegative';
    END IF;
    /* pp:calculate */
    RETURN round(amount * 0.05, 2);
END;
$$;
