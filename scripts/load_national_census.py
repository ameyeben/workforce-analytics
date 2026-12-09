import argparse
from pathlib import Path
from tempfile import TemporaryDirectory
from zipfile import ZipFile

import pandas as pd

from classifications import load_reference
from etl_config import STATE_DATA, make_job, resolve_state
from explore_census import REQUIRED_COLUMNS
from export_census import run_job
from load_database import load_directory


US_STATES = {code for code in STATE_DATA if code != "11" and int(code) < 60}
US_PERSON_PARTS = ("psam_pusa.csv", "psam_pusb.csv")


def check_compatibility(reference_path, year, baseline_path):
    reference = load_reference(reference_path, year)
    baseline = load_reference(baseline_path, 2023)

    def occupations(ref):
        return dict(zip(ref.occupations.occupation_code,
                        ref.occupations.occupation_name, strict=True))

    def sectors(ref):
        return set(zip(ref.industries.naics_code,
                       ref.industries.sector_code, strict=True))

    if reference.metadata.soc != baseline.metadata.soc or occupations(reference) != occupations(baseline):
        raise ValueError("Occupation codes or labels differ from the 2023 reference.")
    if sectors(reference) != sectors(baseline):
        raise ValueError("Sector assignments differ from the 2023 reference.")


def split_person_archive(archive_path, directory, selected_states):
    with ZipFile(archive_path) as archive:
        for part in US_PERSON_PARTS:
            with archive.open(part) as source:
                columns = pd.read_csv(source, nrows=0).columns
            state_column = "STATE" if "STATE" in columns else "ST"
            required = [state_column if column == "STATE" else column
                        for column in REQUIRED_COLUMNS]
            with archive.open(part) as source:
                for frame in pd.read_csv(source, usecols=required, dtype=str,
                                         chunksize=100_000):
                    frame = frame.rename(columns={state_column: "STATE"})
                    state_codes = frame["STATE"].str.zfill(2)
                    if not state_codes.isin(US_STATES | {"11"}).all():
                        raise ValueError(f"{part} contains missing or unexpected state codes.")
                    frame["STATE"] = state_codes
                    for code, rows in frame[frame["STATE"].isin(selected_states)].groupby("STATE"):
                        path = directory / f"{code}.csv"
                        rows.to_csv(path, mode="a", header=not path.exists(), index=False)


def load_year(archive, reference, year, baseline, selected_states):
    check_compatibility(reference, year, baseline)
    with TemporaryDirectory(prefix=f"workforce-{year}-") as temporary:
        root = Path(temporary)
        split_person_archive(archive, root, selected_states)
        outputs = []
        for code in sorted(selected_states):
            source = root / f"{code}.csv"
            if not source.exists():
                raise ValueError(f"No source rows for state {code} in {year}.")
            output = root / f"{year}-{code}"
            summary = run_job(make_job(source, code, year, reference, output))
            outputs.append((code, output, summary))
        for code, output, summary in outputs:
            load_directory(output)
            print(f"Loaded {year} {STATE_DATA[code][0]}: "
                  f"{summary.weighted_employment:,} estimated workers.", flush=True)


def main():
    parser = argparse.ArgumentParser(
        description="Load a 2021 or 2022 nationwide ACS PUMS person archive."
    )
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument("--reference", type=Path, required=True)
    parser.add_argument("--baseline-reference", type=Path, required=True)
    parser.add_argument("--year", type=int, choices=(2021, 2022), required=True)
    parser.add_argument("--state", action="append", help="Load only this state. Repeat to select more.")
    args = parser.parse_args()
    states = {resolve_state(state).code for state in args.state} if args.state else US_STATES
    if not states <= US_STATES:
        parser.error("Select one or more of the 50 states.")
    load_year(args.archive, args.reference, args.year, args.baseline_reference, states)


if __name__ == "__main__":
    main()
