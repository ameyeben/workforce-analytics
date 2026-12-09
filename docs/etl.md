# Run the workforce ETL

The ETL processes one ACS PUMS state and year as one job. Each job writes seven CSV files and one `manifest.json` file.

## Export one state and year

Run this command from the repository root:

```bash
python scripts/export_census.py \
  --source data/raw/census_mi_2023/psam_p26.csv \
  --state Michigan \
  --year 2023 \
  --reference data/reference/ACSPUMS2023CodeLists.xls \
  --output-dir data/processed/2023-26
```

You can give `--state` a state name, a two-letter abbreviation, or a two-digit FIPS code. For example, `Michigan`, `MI`, and `26` select the same state.

The command checks these conditions before it writes the export:

- All source rows have the requested state code.
- All `SERIALNO` values start with the requested year.
- All `ADJINC` values are positive numbers.
- Both workbook sheets declare the requested ACS year.
- The workbook has the expected occupation, SOC, industry, and NAICS version headings.
- All selected occupation and industry codes exist in the workbook.

The output manifest records the source state, the survey year, the wage dollar year, and the classification versions. The wage dollar year equals the validated survey year.

## Export a batch

Create a JSON file with one object for each state-year job:

```json
[
  {
    "source": "../data/raw/census_mi_2023/psam_p26.csv",
    "state": "Michigan",
    "year": 2023,
    "reference": "../data/reference/ACSPUMS2023CodeLists.xls"
  }
]
```

Source and reference paths in the JSON file are relative to the JSON file. Run the batch command:

```bash
python scripts/export_census.py \
  --batch config/etl_jobs.json \
  --output-dir data/processed
```

The command validates all job definitions before it writes the first export. It writes each job to `<output-dir>/<year>-<state-code>`. Separate directories prevent one job from replacing another job.

## Load one export

Set the PostgreSQL variables in `.env`. Then run this command:

```bash
python scripts/load_database.py --input-dir data/processed/2023-26
```

The loader reads and validates all files before it connects to PostgreSQL. It checks the manifest against the dimension and fact keys. It also rejects a dimension code if the database has a different name for that code.

One database transaction contains all dimension and fact upserts. PostgreSQL commits the transaction after all rows load. PostgreSQL rolls back the transaction if a validation or SQL error occurs. A repeated load updates the same natural keys and does not create duplicate fact rows.

The loader does not delete old fact rows that are absent from a later export. The loader keeps the existing upsert-only rule.

## Run the tests

Run the unit tests:

```bash
python -m unittest discover -s tests -p 'test_*.py' -v
```

The Michigan regression test runs when the repository contains the local source and workbook. If the data is in another directory, set `WORKFORCE_TEST_DATA_ROOT` to the directory that contains `raw` and `reference`:

```bash
WORKFORCE_TEST_DATA_ROOT=/path/to/data \
  python -m unittest discover -s tests -p 'test_*.py' -v
```

The regression test checks these results:

- 102,581 source rows
- 43,555 eligible workforce rows
- 10,514 selected industry rows
- 1,079,729 weighted workers
- 1,231 output rows in the seven CSV files

## Use a different year

Supply the source file and code-list workbook for the same ACS year. The ETL rejects a workbook that declares a different ACS year. The ETL also records the classification versions from the workbook headings.

The current parser supports the workbook layout in the supplied 2023 file. If Census changes the sheet names or headings, the ETL stops with a compatibility error. Add and test a new known layout before you process that workbook.

## Load 2021 and 2022 for all 50 states

Download `csv_pus.zip` from the Census 1-year PUMS directories for [2021](https://www2.census.gov/programs-surveys/acs/data/pums/2021/1-Year/) and [2022](https://www2.census.gov/programs-surveys/acs/data/pums/2022/1-Year/). Keep each archive in the `data/raw/census_YEAR/` folder for its year. Put the matching [2021 workbook](https://www.census.gov/programs-surveys/acs/microdata/documentation.2021.html) or [2022 workbook](https://www.census.gov/programs-surveys/acs/microdata/documentation.2022.html) in the same folder.

Start PostgreSQL and activate the Python environment. Run the loader from the project folder.

```sh
for year in 2021 2022; do
  python scripts/load_national_census.py \
    --year "$year" \
    --archive "data/raw/census_${year}/csv_pus.zip" \
    --reference "data/raw/census_${year}/ACSPUMS${year}CodeLists.xls" \
    --baseline-reference data/reference/ACSPUMS2023CodeLists.xls || break
done
```

The script reads both person CSVs in each archive and creates temporary files for the 50 states. Add `--state Michigan` to test one state. Each state gets its own database transaction. A repeat load updates the same keys.

The historical files use 2017 NAICS codes. The 2023 file uses 2022 NAICS codes. The loader checks that the workbooks assign the same published codes to sectors 61 and 62 and that their SOC codes and occupation names match. Compare only the two broad sectors across this revision. Some detailed industry definitions changed. [Census comparison guidance](https://www.census.gov/programs-surveys/acs/guidance/comparing-acs-data/2023.html)

The ETL applies the same worker filters in each year. It applies each year's Census income adjustment factor to wages. Wage values are in dollars for their survey year. Convert wages to a common dollar year before comparing them over time.
