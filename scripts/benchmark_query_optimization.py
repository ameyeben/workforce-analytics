#!/usr/bin/env python3
"""Measure the demo occupation query with and without two covering indexes."""

import argparse
import json
import shlex
import statistics
import subprocess


QUERY = """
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
LIMIT 5
"""

DROP_INDEXES = """
DROP INDEX IF EXISTS idx_oe_industry_geo_period;
DROP INDEX IF EXISTS idx_wr_industry_geo_period;
"""

CREATE_INDEXES = """
CREATE INDEX idx_oe_industry_geo_period
ON occupation_employment (industry_id, geography_id, period_id, occupation_id)
INCLUDE (count);
CREATE INDEX idx_wr_industry_geo_period
ON wage_record (industry_id, geography_id, period_id, occupation_id)
INCLUDE (wage_value);
ANALYZE occupation_employment;
ANALYZE wage_record;
"""


def psql(container: str, database: str, sql: str) -> str:
    command = [
        "docker",
        "exec",
        "-i",
        container,
        "sh",
        "-c",
        "psql -X -qAt -v ON_ERROR_STOP=1 -U \"$POSTGRES_USER\" -d "
        + shlex.quote(database),
    ]
    result = subprocess.run(
        command,
        input=sql,
        text=True,
        capture_output=True,
        check=True,
    )
    return result.stdout.strip()


def set_indexes(container: str, database: str, enabled: bool) -> None:
    psql(container, database, DROP_INDEXES)
    if enabled:
        psql(container, database, CREATE_INDEXES)


def measure(container: str, database: str) -> dict:
    output = psql(
        container,
        database,
        f"EXPLAIN (ANALYZE, BUFFERS, FORMAT JSON) {QUERY};",
    )
    explain = json.loads(output)[0]
    plan = explain["Plan"]
    return {
        "execution_ms": explain["Execution Time"],
        "planning_ms": explain["Planning Time"],
        "shared_hit_blocks": plan.get("Shared Hit Blocks", 0),
        "shared_read_blocks": plan.get("Shared Read Blocks", 0),
    }


def result_signature(container: str, database: str) -> str:
    signature_query = f"""
WITH result AS ({QUERY})
SELECT COUNT(*) || ':' || md5(string_agg(
    occupation || '|' || estimated_workers || '|' || average_annual_wage_2023_usd,
    E'\\n' ORDER BY estimated_workers DESC, occupation
))
FROM result;
"""
    return psql(container, database, signature_query)


def summarize(samples: list[dict]) -> dict:
    times = [sample["execution_ms"] for sample in samples]
    planning = [sample["planning_ms"] for sample in samples]
    hits = [sample["shared_hit_blocks"] for sample in samples]
    reads = [sample["shared_read_blocks"] for sample in samples]
    return {
        "runs": len(samples),
        "execution_ms_median": statistics.median(times),
        "execution_ms_min": min(times),
        "execution_ms_max": max(times),
        "planning_ms_median": statistics.median(planning),
        "shared_hit_blocks_median": statistics.median(hits),
        "shared_read_blocks_median": statistics.median(reads),
        "samples": samples,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--container", default="codex-workforce-bench")
    parser.add_argument("--database", default="workforce_bench")
    parser.add_argument("--runs", type=int, default=5)
    args = parser.parse_args()

    samples = {"baseline": [], "optimized": []}
    signatures = {}

    set_indexes(args.container, args.database, False)
    measure(args.container, args.database)
    signatures["baseline"] = result_signature(args.container, args.database)

    set_indexes(args.container, args.database, True)
    measure(args.container, args.database)
    signatures["optimized"] = result_signature(args.container, args.database)

    for _ in range(args.runs):
        set_indexes(args.container, args.database, False)
        samples["baseline"].append(measure(args.container, args.database))
        set_indexes(args.container, args.database, True)
        samples["optimized"].append(measure(args.container, args.database))

    baseline = summarize(samples["baseline"])
    optimized = summarize(samples["optimized"])
    reduction = 100 * (
        baseline["execution_ms_median"] - optimized["execution_ms_median"]
    ) / baseline["execution_ms_median"]

    report = {
        "query": "Top five occupations in Michigan health care, 2023",
        "order": "baseline, optimized, repeated",
        "baseline": baseline,
        "optimized": optimized,
        "median_execution_time_reduction_pct": reduction,
        "result_signatures": signatures,
        "results_match": signatures["baseline"] == signatures["optimized"],
    }
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
