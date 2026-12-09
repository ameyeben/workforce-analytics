import re
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd


PROJECT_ROOT = Path(__file__).resolve().parent.parent
REFERENCE_PATH = PROJECT_ROOT / "data/reference/ACSPUMS2023CodeLists.xls"


@dataclass(frozen=True)
class ReferenceMetadata:
    acs_year: int
    occupation: str
    soc: str
    industry: str
    naics: str

    def to_dict(self):
        return asdict(self)


@dataclass(frozen=True)
class ReferenceData:
    metadata: ReferenceMetadata
    occupations: pd.DataFrame
    industries: pd.DataFrame


def _sheet_preview(reference_path, sheet_name):
    return pd.read_excel(
        reference_path,
        sheet_name=sheet_name,
        engine="calamine",
        header=None,
        nrows=30,
        dtype=str,
    )


def _find_text(preview, pattern, description):
    regex = re.compile(pattern, re.IGNORECASE)
    for value in preview.fillna("").astype(str).to_numpy().ravel():
        match = regex.search(value.strip())
        if match:
            return match
    raise ValueError(f"Reference workbook has no {description}.")


def _parse_reference_metadata(reference_path):
    try:
        occupation = _sheet_preview(reference_path, "Occupation")
        industry = _sheet_preview(reference_path, "Industry")
    except (ValueError, KeyError) as error:
        raise ValueError(
            "Reference workbook must contain Occupation and Industry sheets."
        ) from error

    occupation_year = int(_find_text(
        occupation,
        r"\b(\d{4})\s+American Community Survey PUMS Occupation Code List\b",
        "ACS occupation title",
    ).group(1))
    industry_year = int(_find_text(
        industry,
        r"\b(\d{4})\s+American Community Survey PUMS Industry Code List\b",
        "ACS industry title",
    ).group(1))
    if occupation_year != industry_year:
        raise ValueError(
            "Reference workbook sheets declare different ACS years: "
            f"{occupation_year} and {industry_year}."
        )

    return ReferenceMetadata(
        acs_year=occupation_year,
        occupation=_find_text(
            occupation,
            r"\b(\d{4})\s+Census PUMS Occupation Code\b",
            "Census occupation version",
        ).group(1),
        soc=_find_text(
            occupation, r"\b(\d{4})\s+SOC Code\b", "SOC version"
        ).group(1),
        industry=_find_text(
            industry,
            r"\bIndustry\s+(\d{4})\s+Description\b",
            "industry version",
        ).group(1),
        naics=_find_text(
            industry, r"\b(\d{4})\s+NAICS Code\b", "NAICS version"
        ).group(1),
    )


def load_occupation_codes(reference_path=REFERENCE_PATH):
    data = pd.read_excel(
        reference_path,
        sheet_name="Occupation",
        engine="calamine",
        header=None,
        skiprows=10,
        usecols=[0, 1, 2],
        dtype=str,
    )
    data.columns = ["census_code", "occupation_code", "occupation_name"]
    for column in data.columns:
        data[column] = data[column].str.strip()
    data = data.loc[
        data["census_code"].str.fullmatch(r"\d{4}", na=False)
    ].copy()
    data["occupation_code"] = (
        data["occupation_code"].str.replace("-", "", regex=False).str.upper()
    )
    data = data.dropna(subset=["occupation_code", "occupation_name"])
    result = data[["occupation_code", "occupation_name"]].drop_duplicates()
    if result["occupation_code"].duplicated().any():
        raise ValueError("Reference workbook has duplicate occupation codes.")
    return result


def load_industry_codes(reference_path=REFERENCE_PATH):
    data = pd.read_excel(
        reference_path,
        sheet_name="Industry",
        engine="calamine",
        header=None,
        skiprows=19,
        usecols=[1, 2, 4],
        dtype=str,
    )
    data.columns = ["industry_name", "census_code", "naics_code"]
    for column in data.columns:
        data[column] = data[column].str.strip()
    data = data.loc[
        data["census_code"].str.fullmatch(r"\d{4}", na=False)
    ].copy()
    data = data.dropna(subset=["naics_code", "industry_name"])
    data["sector_code"] = data["naics_code"].str[:2]
    return data.loc[data["sector_code"].isin(["61", "62"])].drop_duplicates()


def load_reference(reference_path, expected_year):
    path = Path(reference_path)
    metadata = _parse_reference_metadata(path)
    if metadata.acs_year != int(expected_year):
        raise ValueError(
            f"Reference workbook ACS year {metadata.acs_year} does not match "
            f"requested year {expected_year}."
        )
    return ReferenceData(
        metadata=metadata,
        occupations=load_occupation_codes(path),
        industries=load_industry_codes(path),
    )


def main():
    reference = load_reference(REFERENCE_PATH, 2023)
    print("Reference metadata:", reference.metadata)
    print("Occupation records:", len(reference.occupations))
    print("Industry records:", len(reference.industries))


if __name__ == "__main__":
    main()
