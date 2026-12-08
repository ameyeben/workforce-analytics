BEGIN;

-- Insert temporary dimension records.

INSERT INTO industry (industry_code, industry_name)
VALUES ('TEST-61', 'Test Educational Services');

INSERT INTO occupation (occupation_code, occupation_name)
VALUES ('TEST-001', 'Test Teacher');

INSERT INTO geography (
    geography_code,
    geography_name,
    geography_type
)
VALUES ('TEST-MI', 'Test Michigan', 'State');

INSERT INTO time_period (year, month, frequency)
VALUES (2099, NULL, 'annual');


-- Insert a valid employment record.

INSERT INTO employment_record (
    industry_id,
    geography_id,
    period_id,
    employment_count
)
SELECT
    i.industry_id,
    g.geography_id,
    t.period_id,
    1000
FROM industry i
CROSS JOIN geography g
CROSS JOIN time_period t
WHERE i.industry_code = 'TEST-61'
    AND g.geography_code = 'TEST-MI'
    AND t.year = 2099
    AND t.frequency = 'annual';


-- Verify the inserted record.

SELECT
    i.industry_name,
    g.geography_name,
    t.year,
    e.employment_count
FROM employment_record e
JOIN industry i
    ON e.industry_id = i.industry_id
JOIN geography g
    ON e.geography_id = g.geography_id
JOIN time_period t
    ON e.period_id = t.period_id
WHERE i.industry_code = 'TEST-61';


-- Remove the temporary test records.
-- Insert a valid occupation employment record.

INSERT INTO occupation_employment (
    occupation_id,
    industry_id,
    geography_id,
    period_id,
    count
)
SELECT
    o.occupation_id,
    i.industry_id,
    g.geography_id,
    t.period_id,
    250
FROM occupation o
CROSS JOIN industry i
CROSS JOIN geography g
CROSS JOIN time_period t
WHERE o.occupation_code = 'TEST-001'
    AND i.industry_code = 'TEST-61'
    AND g.geography_code = 'TEST-MI'
    AND t.year = 2099
    AND t.frequency = 'annual';

-- Insert a valid annual wage record.

INSERT INTO wage_record (
    industry_id,
    occupation_id,
    geography_id,
    period_id,
    wage_value
)
SELECT
    i.industry_id,
    o.occupation_id,
    g.geography_id,
    t.period_id,
    65000.00
FROM industry i
CROSS JOIN occupation o
CROSS JOIN geography g
CROSS JOIN time_period t
WHERE i.industry_code = 'TEST-61'
    AND o.occupation_code = 'TEST-001'
    AND g.geography_code = 'TEST-MI'
    AND t.year = 2099
    AND t.frequency = 'annual';

-- Verify occupation employment and wage records.

SELECT
    o.occupation_name,
    i.industry_name,
    g.geography_name,
    t.year,
    oe.count,
    w.wage_value
FROM occupation_employment oe
JOIN occupation o
    ON oe.occupation_id = o.occupation_id
JOIN industry i
    ON oe.industry_id = i.industry_id
JOIN geography g
    ON oe.geography_id = g.geography_id
JOIN time_period t
    ON oe.period_id = t.period_id
JOIN wage_record w
    ON oe.occupation_id = w.occupation_id
    AND oe.industry_id = w.industry_id
    AND oe.geography_id = w.geography_id
    AND oe.period_id = w.period_id
WHERE i.industry_code = 'TEST-61';

-- Verify that duplicate employment records are rejected.

DO $$
BEGIN
    INSERT INTO employment_record
    SELECT *
    FROM employment_record
    WHERE industry_id = (
        SELECT industry_id
        FROM industry
        WHERE industry_code = 'TEST-61'
    );

    RAISE EXCEPTION 'FAIL: Duplicate record accepted';

EXCEPTION
    WHEN unique_violation THEN
        RAISE NOTICE 'PASS: Duplicate record rejected';
END;
$$;

-- Verify that invalid foreign keys are rejected.

DO $$
BEGIN
    INSERT INTO employment_record (
        industry_id,
        geography_id,
        period_id,
        employment_count
    )
    SELECT
        -1,
        geography_id,
        period_id,
        100
    FROM employment_record
    WHERE industry_id = (
        SELECT industry_id
        FROM industry
        WHERE industry_code = 'TEST-61'
    );

    RAISE EXCEPTION 'FAIL: Invalid foreign key accepted';

EXCEPTION
    WHEN foreign_key_violation THEN
        RAISE NOTICE 'PASS: Invalid foreign key rejected';
END;
$$;

-- Verify that negative employment counts are rejected.

DO $$
BEGIN
    UPDATE employment_record
    SET employment_count = -100
    WHERE industry_id = (
        SELECT industry_id
        FROM industry
        WHERE industry_code = 'TEST-61'
    );

    RAISE EXCEPTION 'FAIL: Negative employment accepted';

EXCEPTION
    WHEN check_violation THEN
        RAISE NOTICE 'PASS: Negative employment rejected';
END;
$$;

-- Verify that negative wages are rejected.

DO $$
BEGIN
    UPDATE wage_record
    SET wage_value = -500
    WHERE industry_id = (
        SELECT industry_id
        FROM industry
        WHERE industry_code = 'TEST-61'
    );

    RAISE EXCEPTION 'FAIL: Negative wage accepted';

EXCEPTION
    WHEN check_violation THEN
        RAISE NOTICE 'PASS: Negative wage rejected';
END;
$$;

-- Verify that invalid months are rejected.

DO $$
BEGIN
    INSERT INTO time_period (year, month, frequency)
    VALUES (2099, 13, 'monthly');

    RAISE EXCEPTION 'FAIL: Invalid month accepted';

EXCEPTION
    WHEN check_violation THEN
        RAISE NOTICE 'PASS: Invalid month rejected';
END;
$$;

-- Verify that duplicate annual periods are rejected.

DO $$
BEGIN
    INSERT INTO time_period (year, month, frequency)
    VALUES (2099, NULL, 'annual');

    RAISE EXCEPTION 'FAIL: Duplicate period accepted';

EXCEPTION
    WHEN unique_violation THEN
        RAISE NOTICE 'PASS: Duplicate period rejected';
END;
$$;

-- Verify that required attributes cannot be NULL.

DO $$
BEGIN
    INSERT INTO industry (industry_code, industry_name)
    VALUES ('TEST-NULL', NULL);

    RAISE EXCEPTION 'FAIL: NULL attribute accepted';

EXCEPTION
    WHEN not_null_violation THEN
        RAISE NOTICE 'PASS: NULL attribute rejected';
END;
$$;

ROLLBACK;
