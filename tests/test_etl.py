import json
import os
import sys
import tempfile
import unittest
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
SCRIPTS_PATH = PROJECT_ROOT / "scripts"
sys.path.insert(0, str(SCRIPTS_PATH))

from etl_config import make_job, resolve_state
from classifications import load_reference
from explore_census import validate_source
from export_census import read_jobs, run_job


TEST_DATA_ROOT = Path(
    os.environ.get("WORKFORCE_TEST_DATA_ROOT", PROJECT_ROOT / "data")
)
SOURCE_PATH = TEST_DATA_ROOT / "raw/census_mi_2023/psam_p26.csv"
REFERENCE_PATH = TEST_DATA_ROOT / "reference/ACSPUMS2023CodeLists.xls"


class StateResolutionTests(unittest.TestCase):
    def test_state_name_code_and_abbreviation_resolve_to_same_state(self):
        expected = resolve_state("Michigan")

        self.assertEqual(expected, resolve_state("michigan"))
        self.assertEqual(expected, resolve_state("MI"))
        self.assertEqual(expected, resolve_state("26"))
        self.assertEqual("26", expected.code)
        self.assertEqual("Michigan", expected.name)

    def test_unknown_state_fails(self):
        with self.assertRaisesRegex(ValueError, "Unknown state"):
            resolve_state("Not a state")


class SourceValidationTests(unittest.TestCase):
    def make_frame(self, states=("26",), serials=("2023GQ0001",)):
        count = max(len(states), len(serials))
        return pd.DataFrame({
            "STATE": list(states) * count if len(states) == 1 else list(states),
            "SERIALNO": list(serials) * count if len(serials) == 1 else list(serials),
            "ADJINC": [1_019_518] * count,
        })

    def test_matching_state_and_year_pass(self):
        validate_source(self.make_frame(), resolve_state("Michigan"), 2023)

    def test_mixed_states_fail(self):
        with self.assertRaisesRegex(ValueError, "state codes"):
            validate_source(
                self.make_frame(states=("26", "39"), serials=("2023A", "2023B")),
                resolve_state("Michigan"),
                2023,
            )

    def test_wrong_year_fails(self):
        with self.assertRaisesRegex(ValueError, "survey years"):
            validate_source(
                self.make_frame(serials=("2022GQ0001",)),
                resolve_state("Michigan"),
                2023,
            )


class JobTests(unittest.TestCase):
    def test_make_job_normalizes_values(self):
        job = make_job("source.csv", "26", 2023, "reference.xls", "output")

        self.assertEqual("Michigan", job.state.name)
        self.assertEqual(2023, job.year)
        self.assertEqual(Path("source.csv"), job.source_path)

    def test_batch_paths_are_unique_and_normalized(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            batch = root / "jobs.json"
            batch.write_text(json.dumps([
                {
                    "source": "mi.csv",
                    "state": "Michigan",
                    "year": 2023,
                    "reference": "codes.xls",
                },
                {
                    "source": "oh.csv",
                    "state": "39",
                    "year": 2022,
                    "reference": "codes-2022.xls",
                },
            ]), encoding="utf-8")

            jobs = read_jobs(batch, root / "output")

            self.assertEqual(root / "output/2023-26", jobs[0].output_dir)
            self.assertEqual(root / "output/2022-39", jobs[1].output_dir)
            self.assertEqual(root / "mi.csv", jobs[0].source_path)


@unittest.skipUnless(
    SOURCE_PATH.exists() and REFERENCE_PATH.exists(),
    "The local Michigan 2023 source and reference files are not available.",
)
class MichiganRegressionTests(unittest.TestCase):
    def test_reference_metadata_uses_workbook_content(self):
        reference = load_reference(REFERENCE_PATH, 2023)

        self.assertEqual(2023, reference.metadata.acs_year)
        self.assertEqual("2018", reference.metadata.occupation)
        self.assertEqual("2018", reference.metadata.soc)
        self.assertEqual("2022", reference.metadata.industry)
        self.assertEqual("2022", reference.metadata.naics)

    def test_reference_year_mismatch_fails(self):
        with self.assertRaisesRegex(ValueError, "does not match"):
            load_reference(REFERENCE_PATH, 2022)

    def test_full_export_preserves_michigan_results(self):
        with tempfile.TemporaryDirectory() as directory:
            output = Path(directory) / "2023-26"
            job = make_job(
                SOURCE_PATH, "Michigan", 2023, REFERENCE_PATH, output
            )

            summary = run_job(job)
            repeated_summary = run_job(job)

            self.assertEqual(102_581, summary.input_rows)
            self.assertEqual(43_555, summary.workforce_rows)
            self.assertEqual(10_514, summary.filtered_rows)
            self.assertEqual(1_079_729, summary.weighted_employment)
            self.assertEqual(1_231, summary.output_rows)
            self.assertEqual(summary, repeated_summary)
            manifest = json.loads(
                (output / "manifest.json").read_text(encoding="utf-8")
            )
            self.assertEqual(2023, manifest["wage_dollar_year"])
            self.assertEqual("26", manifest["state"]["code"])
            self.assertEqual(2023, manifest["classification_versions"]["acs_year"])


if __name__ == "__main__":
    unittest.main()
