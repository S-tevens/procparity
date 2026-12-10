CREATE FUNCTION split_units(units integer, buckets integer) RETURNS integer LANGUAGE plpgsql AS $$
BEGIN
    IF units IS NULL OR buckets IS NULL THEN
        /* pp:null_input */
        RETURN NULL;
    END IF;
    IF buckets = 0 THEN
        /* pp:zero_buckets */
        RAISE EXCEPTION USING ERRCODE = '22012', MESSAGE = 'No buckets';
    END IF;
    /* pp:divide */
    RETURN units / buckets;
END;
$$;
