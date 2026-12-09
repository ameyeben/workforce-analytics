-- Estimated employment by sector in Michigan, 2023.
SELECT i.industry_name AS sector,
       e.employment_count AS estimated_workers
FROM employment_record AS e
JOIN industry AS i USING (industry_id)
JOIN geography AS g USING (geography_id)
JOIN time_period AS t USING (period_id)
WHERE g.geography_code = '26'
  AND g.geography_type = 'State'
  AND t.year = 2023
  AND t.frequency = 'annual'
ORDER BY estimated_workers DESC;

-- Five largest occupation groups in health care and social assistance.
SELECT o.occupation_name AS occupation,
       e.count AS estimated_workers,
       w.wage_value AS average_annual_wage_2023_usd
FROM occupation_employment AS e
JOIN occupation AS o USING (occupation_id)
JOIN wage_record AS w
  USING (industry_id, occupation_id, geography_id, period_id)
JOIN industry AS i USING (industry_id)
JOIN geography AS g USING (geography_id)
JOIN time_period AS t USING (period_id)
WHERE i.industry_code = '62'
  AND g.geography_code = '26'
  AND g.geography_type = 'State'
  AND t.year = 2023
  AND t.frequency = 'annual'
ORDER BY estimated_workers DESC, o.occupation_code
LIMIT 5;

-- Count states with annual employment data for 2023.
SELECT COUNT(DISTINCT g.geography_code) AS states_loaded
FROM employment_record AS e
JOIN geography AS g USING (geography_id)
JOIN time_period AS t USING (period_id)
WHERE g.geography_type = 'State'
  AND t.year = 2023
  AND t.frequency = 'annual';

-- Ten states with the most estimated workers across the two sectors.
SELECT g.geography_name AS state,
       SUM(e.employment_count) AS estimated_workers
FROM employment_record AS e
JOIN geography AS g USING (geography_id)
JOIN time_period AS t USING (period_id)
WHERE g.geography_type = 'State'
  AND t.year = 2023
  AND t.frequency = 'annual'
GROUP BY g.geography_name
ORDER BY estimated_workers DESC, state
LIMIT 10;
