import argparse
import csv
import json
import os
from dataclasses import dataclass
from decimal import Decimal
from pathlib import Path

import psycopg
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parent.parent
DATA_PATH = PROJECT_ROOT / "data/processed"
load_dotenv(PROJECT_ROOT / ".env")

TABLE_COLUMNS = {
    "industry": {"industry_code", "industry_name"},
    "occupation": {"occupation_code", "occupation_name"},
    "geography": {"geography_code", "geography_name", "geography_type"},
    "time_period": {"year", "month", "frequency"},
    "employment_record": {
        "industry_code", "geography_code", "employment_count", "year"
    },
    "occupation_employment": {
        "industry_code", "occupation_code", "geography_code", "count", "year"
    },
    "wage_record": {
        "industry_code", "occupation_code", "geography_code", "wage_value", "year"
    },
}


@dataclass(frozen=True)
class LoadInput:
    tables: dict[str, list[dict[str, str]]]
    manifest: dict
    industry_codes: frozenset[str]
    occupation_codes: frozenset[str]
    geography_codes: frozenset[str]
    years: frozenset[int]


@dataclass(frozen=True)
class LoadSummary:
    dimensions: int
    facts: int


def connect_database():
    return psycopg.connect(
        host="127.0.0.1",
        port=os.getenv("POSTGRES_PORT", "5432"),
        dbname=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
        connect_timeout=5,
    )


def _read_csv(input_dir, table_name):
    file_path = Path(input_dir) / f"{table_name}.csv"
    try:
        with file_path.open("r", encoding="utf-8", newline="") as file:
            reader = csv.DictReader(file)
            columns = set(reader.fieldnames or [])
            missing = TABLE_COLUMNS[table_name] - columns
            if missing:
                raise ValueError(
                    f"{file_path.name} is missing columns: "
                    f"{', '.join(sorted(missing))}."
                )
            return list(reader)
    except FileNotFoundError as error:
        raise ValueError(f"Missing export file: {file_path.name}") from error


def _values(rows, key):
    return {row[key] for row in rows}


def read_load_input(input_dir):
    input_dir = Path(input_dir)
    manifest_path = input_dir / "manifest.json"
    try:
        manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    except FileNotFoundError as error:
        raise ValueError("Missing export file: manifest.json") from error
    except json.JSONDecodeError as error:
        raise ValueError("manifest.json is not valid JSON.") from error

    try:
        state_code = str(manifest["state"]["code"]).zfill(2)
        state_name = str(manifest["state"]["name"])
        year = int(manifest["year"])
        wage_year = int(manifest["wage_dollar_year"])
        versions = manifest["classification_versions"]
    except (KeyError, TypeError, ValueError) as error:
        raise ValueError("manifest.json is missing required ETL metadata.") from error
    required_versions = {"acs_year", "occupation", "soc", "industry", "naics"}
    if not isinstance(versions, dict) or not required_versions <= set(versions):
        raise ValueError("manifest.json is missing classification versions.")
    if int(versions["acs_year"]) != year:
        raise ValueError("The reference ACS year does not match the export year.")
    if wage_year != year:
        raise ValueError("The wage dollar year does not match the export year.")

    tables = {
        name: _read_csv(input_dir, name) for name in TABLE_COLUMNS
    }
    industries = frozenset(_values(tables["industry"], "industry_code"))
    occupations = frozenset(_values(tables["occupation"], "occupation_code"))
    geographies = frozenset(_values(tables["geography"], "geography_code"))
    years = frozenset(int(value) for value in _values(
        tables["time_period"], "year"
    ))

    if geographies != {state_code}:
        raise ValueError("The geography dimension does not match the manifest state.")
    geography_rows = tables["geography"]
    if len(geography_rows) != 1 or geography_rows[0]["geography_name"] != state_name:
        raise ValueError("The geography name does not match the manifest state.")
    if geography_rows[0]["geography_type"] != "State":
        raise ValueError("The export geography type must be State.")

    period_rows = tables["time_period"]
    if (
        len(period_rows) != 1
        or years != {year}
        or period_rows[0]["month"] not in {"", None}
        or period_rows[0]["frequency"] != "annual"
    ):
        raise ValueError("The export must contain one matching annual period.")

    fact_names = (
        "employment_record", "occupation_employment", "wage_record"
    )
    for name in fact_names:
        rows = tables[name]
        if _values(rows, "geography_code") != {state_code}:
            raise ValueError(f"{name}.csv does not match the manifest state.")
        if {int(value) for value in _values(rows, "year")} != {year}:
            raise ValueError(f"{name}.csv does not match the manifest year.")
        missing_industries = _values(rows, "industry_code") - industries
        if missing_industries:
            raise ValueError(
                f"{name}.csv has unknown industry codes: "
                f"{', '.join(sorted(missing_industries))}."
            )

    for name in ("occupation_employment", "wage_record"):
        missing_occupations = _values(
            tables[name], "occupation_code"
        ) - occupations
        if missing_occupations:
            raise ValueError(
                f"{name}.csv has unknown occupation codes: "
                f"{', '.join(sorted(missing_occupations))}."
            )

    row_counts = manifest.get("row_counts")
    if row_counts is not None:
        for name, rows in tables.items():
            if int(row_counts.get(name, -1)) != len(rows):
                raise ValueError(
                    f"{name}.csv row count does not match manifest.json."
                )

    return LoadInput(
        tables=tables,
        manifest=manifest,
        industry_codes=industries,
        occupation_codes=occupations,
        geography_codes=geographies,
        years=years,
    )


def _existing_names(cursor, table, code_column, name_column, required_codes):
    cursor.execute(
        f"SELECT {code_column}, {name_column} FROM {table} "
        f"WHERE {code_column} = ANY(%s);",
        (list(required_codes),),
    )
    return dict(cursor.fetchall())


def validate_existing_dimension_names(cursor, load_input):
    checks = (
        ("industry", "industry_code", "industry_name", load_input.industry_codes),
        (
            "occupation", "occupation_code", "occupation_name",
            load_input.occupation_codes,
        ),
    )
    for table, code_column, name_column, required_codes in checks:
        existing = _existing_names(
            cursor, table, code_column, name_column, required_codes
        )
        incoming = {
            row[code_column]: row[name_column]
            for row in load_input.tables[table]
        }
        conflicts = sorted(
            code for code, name in existing.items()
            if incoming.get(code) != name
        )
        if conflicts:
            raise ValueError(
                f"Existing {table} names conflict for codes: "
                f"{', '.join(conflicts)}."
            )


def load_dimensions(cursor, load_input):
    cursor.executemany(
        """
        INSERT INTO industry (industry_code, industry_name)
        VALUES (%s, %s)
        ON CONFLICT (industry_code) DO UPDATE SET
            industry_name = EXCLUDED.industry_name;
        """,
        [(row["industry_code"], row["industry_name"])
         for row in load_input.tables["industry"]],
    )
    cursor.executemany(
        """
        INSERT INTO occupation (occupation_code, occupation_name)
        VALUES (%s, %s)
        ON CONFLICT (occupation_code) DO UPDATE SET
            occupation_name = EXCLUDED.occupation_name;
        """,
        [(row["occupation_code"], row["occupation_name"])
         for row in load_input.tables["occupation"]],
    )
    cursor.executemany(
        """
        INSERT INTO geography (geography_code, geography_name, geography_type)
        VALUES (%s, %s, %s)
        ON CONFLICT (geography_code, geography_type) DO UPDATE SET
            geography_name = EXCLUDED.geography_name;
        """,
        [(row["geography_code"], row["geography_name"], row["geography_type"])
         for row in load_input.tables["geography"]],
    )
    cursor.executemany(
        """
        INSERT INTO time_period (year, month, frequency)
        VALUES (%s, %s, %s)
        ON CONFLICT (year, month, frequency) DO NOTHING;
        """,
        [(int(row["year"]), None, row["frequency"])
         for row in load_input.tables["time_period"]],
    )


def load_dimension_ids(cursor):
    result = {}
    queries = {
        "industry": "SELECT industry_code, industry_id FROM industry;",
        "occupation": "SELECT occupation_code, occupation_id FROM occupation;",
        "geography": (
            "SELECT geography_code, geography_id FROM geography "
            "WHERE geography_type = 'State';"
        ),
        "period": (
            "SELECT year, period_id FROM time_period "
            "WHERE frequency = 'annual' AND month IS NULL;"
        ),
    }
    for name, query in queries.items():
        cursor.execute(query)
        result[name] = dict(cursor.fetchall())
    return result


def validate_dimension_ids(ids, load_input):
    expected = {
        "industry": load_input.industry_codes,
        "occupation": load_input.occupation_codes,
        "geography": load_input.geography_codes,
        "period": load_input.years,
    }
    errors = []
    for name, required in expected.items():
        missing = required - set(ids[name])
        if missing:
            errors.append(f"{name}: {', '.join(map(str, sorted(missing)))}")
    if errors:
        raise ValueError("Missing dimension identifiers: " + "; ".join(errors))


def load_facts(cursor, ids, load_input):
    cursor.executemany(
        """
        INSERT INTO employment_record
            (industry_id, geography_id, period_id, employment_count)
        VALUES (%s, %s, %s, %s)
        ON CONFLICT (industry_id, geography_id, period_id) DO UPDATE SET
            employment_count = EXCLUDED.employment_count;
        """,
        [(
            ids["industry"][row["industry_code"]],
            ids["geography"][row["geography_code"]],
            ids["period"][int(row["year"])],
            int(row["employment_count"]),
        ) for row in load_input.tables["employment_record"]],
    )
    cursor.executemany(
        """
        INSERT INTO occupation_employment
            (occupation_id, industry_id, geography_id, period_id, count)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT
            (occupation_id, industry_id, geography_id, period_id)
        DO UPDATE SET count = EXCLUDED.count;
        """,
        [(
            ids["occupation"][row["occupation_code"]],
            ids["industry"][row["industry_code"]],
            ids["geography"][row["geography_code"]],
            ids["period"][int(row["year"])],
            int(row["count"]),
        ) for row in load_input.tables["occupation_employment"]],
    )
    cursor.executemany(
        """
        INSERT INTO wage_record
            (industry_id, occupation_id, geography_id, period_id, wage_value)
        VALUES (%s, %s, %s, %s, %s)
        ON CONFLICT
            (industry_id, occupation_id, geography_id, period_id)
        DO UPDATE SET wage_value = EXCLUDED.wage_value;
        """,
        [(
            ids["industry"][row["industry_code"]],
            ids["occupation"][row["occupation_code"]],
            ids["geography"][row["geography_code"]],
            ids["period"][int(row["year"])],
            Decimal(row["wage_value"]),
        ) for row in load_input.tables["wage_record"]],
    )


def load_directory(input_dir, connection_factory=connect_database):
    load_input = read_load_input(input_dir)
    with connection_factory() as connection:
        with connection.cursor() as cursor:
            validate_existing_dimension_names(cursor, load_input)
            load_dimensions(cursor, load_input)
            ids = load_dimension_ids(cursor)
            validate_dimension_ids(ids, load_input)
            load_facts(cursor, ids, load_input)
    dimensions = sum(len(load_input.tables[name]) for name in (
        "industry", "occupation", "geography", "time_period"
    ))
    facts = sum(len(load_input.tables[name]) for name in (
        "employment_record", "occupation_employment", "wage_record"
    ))
    return LoadSummary(dimensions=dimensions, facts=facts)


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Load one validated workforce ETL export into PostgreSQL."
    )
    parser.add_argument("--input-dir", type=Path, default=DATA_PATH)
    args = parser.parse_args(argv)
    summary = load_directory(args.input_dir)
    print(
        f"Database loading: PASS ({summary.dimensions} dimensions, "
        f"{summary.facts} facts)"
    )


if __name__ == "__main__":
    main()
