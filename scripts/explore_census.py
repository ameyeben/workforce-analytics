from pathlib import Path

import pandas as pd

from etl_config import State


PROJECT_ROOT = Path(__file__).resolve().parent.parent

DATA_PATH = (
    PROJECT_ROOT
    / "data/raw/census_mi_2023/psam_p26.csv"
)

REQUIRED_COLUMNS = [
    "SERIALNO",
    "SPORDER",
    "STATE",
    "NAICSP",
    "SOCP",
    "PWGTP",
    "WAGP",
    "ADJINC",
    "ESR",
    "AGEP",
    "WKHP"
]


def load_dataset(file_path=DATA_PATH):
    return pd.read_csv(
        file_path,
        usecols=REQUIRED_COLUMNS,
        dtype={
            "SERIALNO": "string",
            "STATE": "string",
            "NAICSP": "string",
            "SOCP": "string"
        }
    )


def validate_source(data, state: State, year: int):
    state_codes = set(
        data["STATE"].dropna().astype("string").str.zfill(2).unique()
    )
    if state_codes != {state.code}:
        raise ValueError(
            f"Source state codes {sorted(state_codes)} do not match "
            f"requested state {state.code}."
        )

    serial_years = data["SERIALNO"].astype("string").str.extract(
        r"^(\d{4})", expand=False
    )
    if serial_years.isna().any():
        raise ValueError("Some source serial numbers do not start with a year.")
    survey_years = set(serial_years.astype(int).unique())
    if survey_years != {int(year)}:
        raise ValueError(
            f"Source survey years {sorted(survey_years)} do not match "
            f"requested year {year}."
        )

    adjustment = pd.to_numeric(data["ADJINC"], errors="coerce")
    if adjustment.isna().any() or (adjustment <= 0).any():
        raise ValueError("Source ADJINC values must be positive numbers.")

def inspect_dataset(data):
    print("\n--- DATASET DIMENSIONS ---")
    print("Records:", len(data))
    print("Columns:", len(data.columns))

    print("\n--- SAMPLE RECORDS ---")
    print(data.head().to_string(index=False))

    print("\n--- DATA TYPES ---")
    print(data.dtypes)

    print("\n--- MISSING VALUES ---")
    print(data.isna().sum())

    print("\n--- STATE CODES ---")
    print(data["STATE"].value_counts())

    print("\n--- EMPLOYMENT STATUS ---")
    print(data["ESR"].value_counts(dropna=False))

    print("\n--- INDUSTRY CODES ---")
    print(data["NAICSP"].value_counts().head(20))

    print("\n--- OCCUPATION CODES ---")
    print(data["SOCP"].value_counts().head(20))


def main():
    data = load_dataset()
    inspect_dataset(data)


if __name__ == "__main__":
    main()
