CREATE FUNCTION days_overdue(invoice integer, as_of date) RETURNS integer LANGUAGE plpgsql AS $$
DECLARE due date; grace_end date;
BEGIN
    SELECT i.due_on INTO due FROM invoices i WHERE i.id = invoice;
    IF NOT FOUND OR as_of IS NULL THEN
        /* pp:unknown */
        RETURN NULL;
    END IF;
    -- One calendar month of grace. PostgreSQL clamps 31 January + 1 month to 29 February.
    grace_end := (due + interval '1 month')::date;
    IF as_of <= grace_end THEN
        /* pp:in_grace */
        RETURN 0;
    END IF;
    /* pp:overdue */
    RETURN as_of - grace_end;
END;
$$;
