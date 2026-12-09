# Query optimization evidence

## Verdict

The supplied `workforce_analytics.dump` is too small to benefit from the tested indexes. PostgreSQL kept the same sequential-scan plan. The median execution time changed from 0.412 ms to 0.420 ms. This difference is within the run variation.

The full database copy shows a scale effect. The same query scanned 53,957 occupation rows before the change. Two covering indexes reduced the median execution time from 6.006 ms to 0.691 ms. The execution phase was 88.5 percent faster. The query results did not change.

Do not state that the folder dump became faster. State that PostgreSQL selected the correct plan for each data size.

## Files and database access

The added folder contains one file:

- `workforce_analytics.dump` is a 28 KB PostgreSQL 17.12 custom-format backup.

The related source project is in `/Users/benameye/Documents/LTU/Fall2026/intro-to-db/workforce-analytics`. It contains the schema, the analytical queries, the ETL scripts, the tests, and the Docker instructions.

The active database runs in the `workforce-db` Docker container. The container uses PostgreSQL 17.12. It maps PostgreSQL to `127.0.0.1:5432` through the port in the local `.env` file.

Run the demo from the source project folder:

```sh
docker compose exec -T postgres sh -c 'psql -X -v ON_ERROR_STOP=1 -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < sql/demo.sql
```

Restore the supplied backup only into an empty database:

```sh
docker compose exec -T postgres sh -c 'pg_restore --single-transaction --no-owner --no-privileges -U "$POSTGRES_USER" -d "$POSTGRES_DB"' < workforce_analytics.dump
```

The source project has the complete instructions in `README.md`.

## Actual schema

The database has seven tables:

| Table | Primary key | Purpose |
|---|---|---|
| `industry` | `industry_id` | Industry codes and names |
| `occupation` | `occupation_id` | Occupation codes and names |
| `geography` | `geography_id` | State codes and names |
| `time_period` | `period_id` | Annual or monthly periods |
| `employment_record` | `industry_id, geography_id, period_id` | Employment by industry |
| `occupation_employment` | `occupation_id, industry_id, geography_id, period_id` | Employment by occupation and industry |
| `wage_record` | `industry_id, occupation_id, geography_id, period_id` | Average annual wages |

The folder dump contains 1,231 rows. The full active database has 108,777 rows.

| Table | Folder dump | Full database |
|---|---:|---:|
| `employment_record` | 2 | 300 |
| `geography` | 1 | 50 |
| `industry` | 2 | 2 |
| `occupation` | 305 | 508 |
| `occupation_employment` | 460 | 53,957 |
| `time_period` | 1 | 3 |
| `wage_record` | 460 | 53,957 |

## Existing indexes

PostgreSQL created 11 indexes for the primary-key and unique constraints:

- `employment_record_pkey`
- `geography_geography_code_geography_type_key`
- `geography_pkey`
- `industry_industry_code_key`
- `industry_pkey`
- `occipation_occupation_code_key`
- `occipation_pkey`
- `occupation_employment_pkey`
- `time_period_pkey`
- `time_period_year_month_frequency_key`
- `wage_record_pkey`

The schema has no separate indexes for foreign keys. PostgreSQL does not create foreign-key indexes automatically.

## Actual analytical queries

`sql/demo.sql` contains four queries:

1. Employment by sector in Michigan for 2023.
2. The five largest occupation groups in Michigan health care for 2023.
3. The number of states with annual employment data for 2023.
4. The ten states with the most workers in the two sectors.

`sql/research_demo.sql` contains three more analyses:

1. The largest occupation shares in 2023.
2. Registered nurse employment and wages in Michigan and Ohio.
3. Annual employment change by sector from 2021 through 2023.

The benchmark used query 2 from `sql/demo.sql` without a rewrite.

## Tested indexes

The original `occupation_employment` primary key starts with `occupation_id`. The tested query filters by the industry, the geography, and the period. The original key cannot use those filters as its leading search columns.

The test added these covering indexes in an isolated database copy:

```sql
CREATE INDEX idx_oe_industry_geo_period
ON occupation_employment
    (industry_id, geography_id, period_id, occupation_id)
INCLUDE (count);

CREATE INDEX idx_wr_industry_geo_period
ON wage_record
    (industry_id, geography_id, period_id, occupation_id)
INCLUDE (wage_value);
```

The first index used 2,160 KB. The second index used 2,600 KB. These indexes also add work to each insert, update, and delete.

## Measurement method

The tests used a temporary PostgreSQL container. The tests did not change the active database.

Each test used this sequence:

1. Restore the database copy.
2. Run one warmup query for each state.
3. Alternate the baseline and optimized states five times.
4. Use `EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON)`.
5. Compare the row count and an MD5 signature of the five result rows.

The host had eight logical cores. The load averages after the test were 3.09, 2.89, and 3.04. The host-load check did not occur before the test. This omission limits the timing claim.

## Measured results

| Dataset | Plan before | Plan after | Median before | Median after | Result |
|---|---|---|---:|---:|---|
| Folder dump, 460 rows per fact table | Sequential scans | Sequential scans | 0.412 ms | 0.420 ms | No measurable improvement |
| Full copy, 53,957 rows per fact table | Sequential scan of `occupation_employment` | Index-only scans of both fact tables | 6.006 ms | 0.691 ms | Execution time fell 88.5 percent |

The five-run ranges were:

- Folder dump before: 0.400 to 0.431 ms.
- Folder dump after: 0.409 to 0.862 ms.
- Full copy before: 5.724 to 6.068 ms.
- Full copy after: 0.558 to 2.365 ms.

The full-copy plan changed in these ways:

- `occupation_employment` changed from a sequential scan of 53,957 rows to an index-only scan that returned 243 rows.
- `wage_record` changed to an index-only scan.
- Median shared buffer hits fell from 1,330 to 740.
- The optimized runs also read 10 index blocks because the test recreated the indexes before each run.

Both sides returned the same five rows. Both sides produced this signature:

```text
5:175d7e27797da56df8b1ae99e621624e
```

## Planning-time limit

The full-copy median planning time increased from 5.801 ms to 10.257 ms. The test created and dropped indexes between the measured sides. This method invalidated cached planner data and made the optimized planning time less stable.

The 88.5 percent result applies only to the execution phase reported by PostgreSQL. Do not use it as an end-to-end response-time claim. A prepared query can reuse a plan, but the current project runs ad hoc SQL through `psql`.

## PowerPoint-ready slides

### Slide 1: Method

Title: Query optimization method

- Used the existing top-five occupations query.
- Measured with PostgreSQL `EXPLAIN (ANALYZE, BUFFERS)`.
- Tested a small folder backup and a full 50-state database copy.
- Ran five alternating measurements per side.
- Verified that both plans returned the same five rows.

### Slide 2: Plan evidence

Title: Execution plan change at scale

Before:

- Sequential scan of 53,957 `occupation_employment` rows.
- Median execution time: 6.006 ms.
- Median shared buffer hits: 1,330.

After:

- Index-only scan that returned 243 matching rows.
- Median execution time: 0.691 ms.
- Median shared buffer hits: 740.
- Heap fetches in the captured plan: 0.

Add one screenshot of the `Seq Scan on occupation_employment` line. Add one screenshot of the `Index Only Scan using idx_oe_industry_geo_period` line.

### Slide 3: Comparative results

Title: Index value depends on data size

| Dataset | Before | After | Change |
|---|---:|---:|---:|
| Michigan folder dump | 0.412 ms | 0.420 ms | No measurable improvement |
| Full database copy | 6.006 ms | 0.691 ms | 88.5 percent lower execution time |

Use a grouped bar chart. Set the vertical axis to execution time in milliseconds. Add a note that lower values are better.

### Slide 4: Conclusion and limits

Title: PostgreSQL selected the plan for the data size

- The small database stayed with sequential scans because each fact table had only 460 rows.
- The full database used the covering indexes and reduced the execution work.
- The result rows did not change.
- The two indexes used about 4.66 MB and add write cost.
- The execution result does not include the higher planning time.

## Files for verification

- `benchmark_query_optimization.py` reruns the test against an isolated PostgreSQL container.
- `benchmark_results.json` contains the measured medians, ranges, buffer counts, result signatures, and limits.
- `plan_excerpts.txt` contains the main lines from one captured plan for each state.
