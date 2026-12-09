CREATE FUNCTION audit_count(account integer, event_filter text) RETURNS bigint LANGUAGE plpgsql AS $$
DECLARE total bigint;
BEGIN
    IF event_filter IS NULL OR event_filter NOT IN ('payment', 'refund') THEN
        /* pp:invalid_event */
        RAISE EXCEPTION USING ERRCODE = '22023', MESSAGE = 'Unsupported event';
    END IF;
    /* pp:parameterized_query */
    EXECUTE 'SELECT count(*) FROM audit_log WHERE account_id = $1 AND event = $2'
      INTO total USING account, event_filter;
    RETURN total;
END;
$$;
