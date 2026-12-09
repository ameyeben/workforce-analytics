-- Test 1: Verify industry employment records.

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
ORDER BY i.industry_code;

-- Test 2: Compare industry and occupation employment.

WITH occupation_totals AS (
    SELECT
        industry_id,
        geography_id,
        period_id,
        SUM(count) AS total_employment
    FROM occupation_employment
    GROUP BY
        industry_id,
        geography_id,
        period_id
)
SELECT
    i.industry_name,
    g.geography_name,
    t.year,
    e.employment_count AS industry_total,
    o.total_employment AS occupation_total,
    e.employment_count - o.total_employment AS difference,
    CASE
        WHEN e.employment_count = o.total_employment
            THEN 'PASS'
        ELSE 'FAIL'
    END AS result
FROM employment_record e
JOIN industry i
    ON e.industry_id = i.industry_id
JOIN geography g
    ON e.geography_id = g.geography_id
JOIN time_period t
    ON e.period_id = t.period_id
LEFT JOIN occupation_totals o
    ON e.industry_id = o.industry_id
    AND e.geography_id = o.geography_id
    AND e.period_id = o.period_id;

-- Test 3: Verify that wage and occupation records match.

SELECT
    COUNT(*) FILTER (
        WHERE w.occupation_id IS NULL
    ) AS missing_wage_records,

    COUNT(*) FILTER (
        WHERE oe.occupation_id IS NULL
    ) AS missing_employment_records

FROM occupation_employment oe
FULL OUTER JOIN wage_record w
    ON oe.occupation_id = w.occupation_id
    AND oe.industry_id = w.industry_id
    AND oe.geography_id = w.geography_id
    AND oe.period_id = w.period_id;
