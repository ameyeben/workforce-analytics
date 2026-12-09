import csv
import json
import sys
import tempfile
import unittest
from unittest.mock import patch
from pathlib import Path


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_PATH = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_PATH))

import load_database
from load_database import load_directory, read_load_input


class LoaderPreflightTests(unittest.TestCase):
    def test_wage_year_must_match_period_year(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.write_minimal_export(path, wage_year=2022)

            with self.assertRaisesRegex(ValueError, "wage dollar year"):
                read_load_input(path)

    def write_minimal_export(self, path, wage_year):
        tables = {
            "industry.csv": (
                ["industry_code", "industry_name"],
                [["61", "Educational Services"]],
            ),
            "occupation.csv": (
                ["occupation_code", "occupation_name"],
                [["111021", "General and operations managers"]],
            ),
            "geography.csv": (
                ["geography_code", "geography_name", "geography_type"],
                [["26", "Michigan", "State"]],
            ),
            "time_period.csv": (
                ["year", "month", "frequency"],
                [["2023", "", "annual"]],
            ),
            "employment_record.csv": (
                ["industry_code", "geography_code", "employment_count", "year"],
                [["61", "26", "1", "2023"]],
            ),
            "occupation_employment.csv": (
                ["industry_code", "occupation_code", "geography_code", "count", "year"],
                [["61", "111021", "26", "1", "2023"]],
            ),
            "wage_record.csv": (
                ["industry_code", "occupation_code", "geography_code", "wage_value", "year"],
                [["61", "111021", "26", "1.00", "2023"]],
            ),
        }
        for filename, (header, rows) in tables.items():
            with (path / filename).open("w", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                writer.writerow(header)
                writer.writerows(rows)

        manifest = {
            "state": {"code": "26", "name": "Michigan"},
            "year": 2023,
            "wage_dollar_year": wage_year,
            "classification_versions": {
                "acs_year": 2023,
                "occupation": "2018",
                "soc": "2018",
                "industry": "2022",
                "naics": "2022",
            },
        }
        (path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")

    def test_valid_export_passes_preflight(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.write_minimal_export(path, wage_year=2023)

            result = read_load_input(path)

            self.assertEqual(frozenset({"26"}), result.geography_codes)
            self.assertEqual(frozenset({2023}), result.years)


class FakeCursor:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        return False


class FakeConnection:
    def __init__(self):
        self.exit_exception = None

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_value, traceback):
        self.exit_exception = exc_type
        return False

    def cursor(self):
        return FakeCursor()


class LoaderTransactionTests(LoaderPreflightTests):
    def test_load_uses_one_connection_context(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.write_minimal_export(path, wage_year=2023)
            connection = FakeConnection()
            ids = {
                "industry": {"61": 1},
                "occupation": {"111021": 1},
                "geography": {"26": 1},
                "period": {2023: 1},
            }
            with (
                patch.object(load_database, "validate_existing_dimension_names"),
                patch.object(load_database, "load_dimensions"),
                patch.object(load_database, "load_dimension_ids", return_value=ids),
                patch.object(load_database, "validate_dimension_ids"),
                patch.object(load_database, "load_facts"),
            ):
                summary = load_directory(path, lambda: connection)

            self.assertIsNone(connection.exit_exception)
            self.assertEqual(4, summary.dimensions)
            self.assertEqual(3, summary.facts)

    def test_load_error_reaches_connection_context_for_rollback(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)
            self.write_minimal_export(path, wage_year=2023)
            connection = FakeConnection()
            ids = {
                "industry": {"61": 1},
                "occupation": {"111021": 1},
                "geography": {"26": 1},
                "period": {2023: 1},
            }
            with (
                patch.object(load_database, "validate_existing_dimension_names"),
                patch.object(load_database, "load_dimensions"),
                patch.object(load_database, "load_dimension_ids", return_value=ids),
                patch.object(load_database, "validate_dimension_ids"),
                patch.object(
                    load_database, "load_facts", side_effect=RuntimeError("stop")
                ),
            ):
                with self.assertRaisesRegex(RuntimeError, "stop"):
                    load_directory(path, lambda: connection)

            self.assertIs(RuntimeError, connection.exit_exception)


if __name__ == "__main__":
    unittest.main()
