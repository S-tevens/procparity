CREATE FUNCTION payment_bands(account integer, threshold numeric)
RETURNS TABLE(payment_id integer, band text) LANGUAGE plpgsql AS $$
DECLARE item record;
BEGIN
    FOR item IN SELECT p.id, p.amount FROM payments p WHERE p.account_id = account ORDER BY p.id LOOP
        payment_id := item.id;
        IF item.amount >= threshold THEN
            /* pp:high */
            band := 'high';
        ELSE
            /* pp:standard */
            band := 'standard';
        END IF;
        RETURN NEXT;
    END LOOP;
END;
$$;
