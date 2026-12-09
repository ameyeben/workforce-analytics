-- 2023 occupation share of employment in the two sectors across 50 states.
SELECT o.occupation_name,
       SUM(e.count) AS estimated_workers,
       ROUND(100.0 * SUM(e.count) / SUM(SUM(e.count)) OVER (), 2)
           AS workforce_share_pct
FROM occupation_employment AS e
JOIN occupation AS o USING (occupation_id)
JOIN geography AS g USING (geography_id)
JOIN time_period AS t USING (period_id)
WHERE g.geography_type = 'State'
  AND t.year = 2023 AND t.frequency = 'annual'
GROUP BY o.occupation_id, o.occupation_name
ORDER BY estimated_workers DESC, o.occupation_name
LIMIT 5;

-- Compare registered nurses in the same sector and dollar year.
SELECT g.geography_name AS state,
       e.count AS estimated_workers,
       w.wage_value AS avg_annual_wage_2023_usd
FROM occupation_employment AS e
JOIN wage_record AS w
    USING (occupation_id, industry_id, geography_id, period_id)
JOIN occupation AS o USING (occupation_id)
JOIN industry AS i USING (industry_id)
JOIN geography AS g USING (geography_id)
JOIN time_period AS t USING (period_id)
WHERE o.occupation_code = '291141'
  AND i.industry_code = '62'
  AND g.geography_code IN ('26', '39')
  AND g.geography_type = 'State'
  AND t.year = 2023 AND t.frequency = 'annual'
ORDER BY state;

-- Measure year-over-year employment change with the same 50 states each year.
WITH sector_totals AS (
    SELECT i.industry_name, t.year, SUM(e.employment_count) AS estimated_workers
    FROM employment_record AS e
    JOIN industry AS i USING (industry_id)
    JOIN geography AS g USING (geography_id)
    JOIN time_period AS t USING (period_id)
    WHERE g.geography_type = 'State'
      AND t.year BETWEEN 2021 AND 2023
      AND t.frequency = 'annual'
    GROUP BY i.industry_code, i.industry_name, t.year
    HAVING COUNT(DISTINCT g.geography_id) = 50
), prior_year AS (
    SELECT *,
           LAG(year) OVER by_sector AS previous_year,
           LAG(estimated_workers) OVER by_sector AS previous_workers
    FROM sector_totals
    WINDOW by_sector AS (PARTITION BY industry_name ORDER BY year)
)
SELECT industry_name, year, estimated_workers,
       estimated_workers - previous_workers AS worker_change,
       ROUND(100.0 * (estimated_workers - previous_workers) /
             NULLIF(previous_workers, 0), 2) AS change_pct
FROM prior_year
WHERE year = previous_year + 1
ORDER BY year, ABS(estimated_workers - previous_workers) DESC;
