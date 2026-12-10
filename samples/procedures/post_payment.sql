CREATE PROCEDURE post_payment(IN account integer, IN amount numeric, OUT remaining numeric)
LANGUAGE plpgsql AS $$
BEGIN
    IF amount IS NULL OR amount <= 0 THEN
        /* pp:invalid_amount */
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Invalid payment amount';
    END IF;
    UPDATE accounts a SET balance = a.balance - amount
    WHERE a.id = account AND a.active AND a.balance >= amount RETURNING a.balance INTO remaining;
    IF NOT FOUND THEN
        /* pp:declined */
        RAISE EXCEPTION USING ERRCODE = 'P0002', MESSAGE = 'Payment declined';
    END IF;
    /* pp:posted */
    INSERT INTO audit_log VALUES (account, amount, 'payment');
END;
$$;
