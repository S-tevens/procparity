CREATE FUNCTION apply_interest(rate numeric) RETURNS integer LANGUAGE plpgsql AS $$
DECLARE account_row record; interest numeric; touched integer := 0;
BEGIN
    IF rate IS NULL OR rate < 0 OR rate > 1 THEN
        /* pp:bad_rate */
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Rate must be between 0 and 1';
    END IF;
    FOR account_row IN SELECT a.id, a.balance FROM accounts a WHERE a.active ORDER BY a.id LOOP
        -- One month of interest, rounded half away from zero to the cent.
        interest := round(account_row.balance * rate / 12, 2);
        IF interest = 0 THEN
            /* pp:no_interest */
            CONTINUE;
        END IF;
        /* pp:credited */
        UPDATE accounts SET balance = balance + interest WHERE id = account_row.id;
        INSERT INTO audit_log VALUES (account_row.id, interest, 'interest');
        touched := touched + 1;
    END LOOP;
    RETURN touched;
END;
$$;
