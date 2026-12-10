CREATE FUNCTION eligible_accounts(min_discount numeric)
RETURNS TABLE(account_id integer, discount numeric) LANGUAGE plpgsql AS $$
BEGIN
    IF min_discount IS NULL THEN
        /* pp:unknown_threshold */
        RETURN;
    END IF;
    /* pp:filter_accounts */
    RETURN QUERY SELECT a.id, a.discount FROM accounts a
    WHERE a.active AND a.discount <> 0 AND a.discount >= min_discount ORDER BY a.id;
END;
$$;
