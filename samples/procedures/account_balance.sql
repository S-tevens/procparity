CREATE FUNCTION account_balance(account integer) RETURNS numeric LANGUAGE plpgsql AS $$
DECLARE balance_value numeric;
BEGIN
    SELECT a.balance INTO balance_value FROM accounts a WHERE a.id = account;
    IF NOT FOUND THEN
        /* pp:missing */
        RETURN NULL;
    END IF;
    /* pp:found */
    RETURN balance_value;
END;
$$;
