# ETL generalization design

## Problem

The original scripts used one Michigan source file, one 2023 workbook, one output directory, and fixed Michigan 2023 loader checks. The database schema already supports many states and annual periods. The implementation changes the Python boundaries and keeps the schema unchanged.

## Usage

`make_job()` creates one immutable `ETLJob`. `run_job()` validates, transforms, and exports the job. `read_jobs()` creates jobs from a JSON batch file. `run_batch()` runs each job in a separate output directory. `load_directory()` validates and loads one output directory.

## Shape

`scripts/etl_config.py` owns state resolution and the `ETLJob` value. `scripts/explore_census.py` owns source file checks. `scripts/classifications.py` owns workbook parsing and classification metadata. `scripts/transform_census.py` owns the calculations. `scripts/export_census.py` owns job control and file publication. `scripts/load_database.py` owns preflight checks and database writes.

The source state, the source year, the annual period, and the wage dollar year come from one validated job. The exporter does not have a default state or year. The workbook parser reads worksheet content because the supplied file has old document metadata.

Each output directory has one state and year. `manifest.json` records the classification versions. This rule prevents a batch from silently mixing classification versions in one file set. The current schema has no classification-version columns, so the loader rejects an existing dimension code when its name differs from the incoming name.

The loader completes all preflight checks before it opens a database connection. One Psycopg connection context contains all upserts. The existing primary keys and `ON CONFLICT` statements keep repeated loads idempotent.

## Synthesis decision

Three design candidates were compared. The selected design keeps the current module ownership and adds only one shared job module. The selected design uses the manifest checks from candidate 1 and the preflight batch checks and staged publication from candidate 2. The larger orchestration module from candidate 2 was rejected because it added another call layer to this small repository.

## Tradeoffs

- The implementation uses one output directory for each state-year job. It does not create one combined batch export.
- The implementation adds `manifest.json` instead of a database provenance table.
- The loader keeps upsert-only behavior. It does not delete stale facts.
- The workbook parser accepts one known layout. It rejects an unknown layout.

## Risks

Future Census workbooks can use a new layout or new classification headings. The ETL rejects those files until the parser has a tested rule for the new layout. The current database cannot store two different names for the same occupation code. The loader rejects that conflict instead of changing the existing dimension name.
