CREATE PROCEDURE transfer_funds(IN source integer, IN target integer, IN amount numeric)
LANGUAGE plpgsql AS $$
BEGIN
    IF amount IS NULL OR amount <= 0 THEN
        /* pp:invalid_amount */
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Invalid transfer amount';
    END IF;
    -- NULL = NULL is unknown, not true, so two NULL accounts fall through to the decline below.
    IF source = target THEN
        /* pp:same_account */
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Cannot transfer to the same account';
    END IF;
    UPDATE accounts SET balance = balance - amount WHERE id = source AND active AND balance >= amount;
    IF NOT FOUND THEN
        /* pp:declined */
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Transfer declined';
    END IF;
    UPDATE accounts SET balance = balance + amount WHERE id = target AND active;
    IF NOT FOUND THEN
        /* pp:no_target */
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Unknown or inactive target account';
    END IF;
    /* pp:moved */
    INSERT INTO audit_log VALUES (source, -amount, 'transfer'), (target, amount, 'transfer');
END;
$$;
