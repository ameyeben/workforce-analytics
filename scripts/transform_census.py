from classifications import REFERENCE_PATH, load_reference
from explore_census import load_dataset


INDUSTRIES = {
    "61": "Educational Services",
    "62": "Health Care and Social Assistance"
}

EMPLOYMENT_STATUS = [1, 2, 4, 5]


def filter_workforce(data):
    workforce = data.loc[
        (data["AGEP"] >= 16)
        & (data["WAGP"] > 0)
        & (data["ESR"].isin(EMPLOYMENT_STATUS))
    ].copy()

    return workforce


def filter_industries(data):
    data = data.copy()

    data["industry_code"] = data["NAICSP"].str[:2]

    data = data.loc[
        data["industry_code"].isin(INDUSTRIES)
    ].copy()

    data["industry_name"] = (
        data["industry_code"].map(INDUSTRIES)
    )

    return data


def inspect_transformed_data(data):
    print("\n--- FILTERED DATASET ---")
    print("Survey records:", len(data))

    print("\n--- INDUSTRY RECORD COUNTS ---")
    print(data["industry_name"].value_counts())

    print("\n--- WEIGHTED EMPLOYMENT ---")
    print(
        data.groupby("industry_name")["PWGTP"].sum()
    )

    print("\n--- MISSING VALUES ---")
    print(data.isna().sum())

    print("\n--- SOURCE INDUSTRY CODES ---")
    print(
        data.groupby("industry_code")["NAICSP"]
        .unique()
    )

def adjust_wages(data):
    data = data.copy()

    data["adjusted_wage"] = (
        data["WAGP"] * data["ADJINC"] / 1_000_000
    )

    data["weighted_wage"] = (
        data["adjusted_wage"] * data["PWGTP"]
    )

    return data

def aggregate_employment(data, year):
    employment = (
        data.groupby(
            ["industry_code", "STATE"],
            as_index=False
        )
        .agg(employment_count=("PWGTP", "sum"))
    )

    employment["year"] = year

    return employment

def aggregate_occupation_employment(data, year):
    occupation = (
        data.groupby(
            ["industry_code", "SOCP", "STATE"],
            as_index=False
        )
        .agg(count=("PWGTP", "sum"))
    )

    occupation["year"] = year

    return occupation

def aggregate_wages(data, year):
    wages = (
        data.groupby(
            ["industry_code", "SOCP", "STATE"],
            as_index=False
        )
        .agg(
            total_weighted_wage=("weighted_wage", "sum"),
            total_weight=("PWGTP", "sum")
        )
    )

    wages["wage_value"] = (
        wages["total_weighted_wage"]
        / wages["total_weight"]
    ).round(2)

    wages["year"] = year

    return wages.drop(
        columns=["total_weighted_wage", "total_weight"]
    )

def map_occupations(data, reference):
    mapped = data.merge(
        reference,
        left_on="SOCP",
        right_on="occupation_code",
        how="left",
        validate="many_to_one"
    )

    missing = mapped.loc[
        mapped["occupation_name"].isna(),
        "SOCP"
    ].unique()

    if len(missing) > 0:
        raise ValueError(
            f"Unmapped occupation codes: {missing}"
        )

    return mapped

def validate_industries(data, reference):
    source_codes = set(
        data["NAICSP"].dropna().unique()
    )

    if not source_codes:
        raise ValueError(
            "The source has no eligible records in industries 61 or 62."
        )

    reference_codes = set(
        reference["naics_code"]
    )

    missing_codes = source_codes - reference_codes

    if missing_codes:
        raise ValueError(
            f"Unmapped industry codes: {missing_codes}"
        )

    print("\n--- INDUSTRY VALIDATION ---")

    print("Source industry codes:", len(source_codes))

    print("Reference industry codes:", len(reference_codes))

    print("Unmapped industry codes:", len(missing_codes))

    print(
        "Classification coverage:",
        f"{len(source_codes & reference_codes) / len(source_codes):.2%}"
    )

    print("Industry validation: PASS")

def main():
    data = load_dataset()
    reference = load_reference(REFERENCE_PATH, 2023)

    print("Original records:", len(data))

    workforce = filter_workforce(data)

    print("Eligible workforce records:", len(workforce))

    industries = filter_industries(workforce)

    validate_industries(industries, reference.industries)

    mapped = map_occupations(industries, reference.occupations)

    print("\n--- OCCUPATION MAPPING ---")

    print("Records before mapping:", len(industries))
    print("Records after mapping:", len(mapped))

    print(
        "Unique occupations:",
        mapped["occupation_code"].nunique()
    )

    print(
        "Unmapped records:",
        mapped["occupation_name"].isna().sum()
    )

    print(
        "Total weight before mapping:",
        industries["PWGTP"].sum()
    )

    print(
        "Total weight after mapping:",
        mapped["PWGTP"].sum()
    )

    print("\n--- MAPPED OCCUPATIONS ---")

    print(
        mapped[
            ["occupation_code", "occupation_name"]
        ]
        .drop_duplicates()
        .head(10)
        .to_string(index=False)
    )

    adjusted = adjust_wages(mapped)


    employment = aggregate_employment(adjusted, 2023)

    occupation = aggregate_occupation_employment(adjusted, 2023)

    wages = aggregate_wages(adjusted, 2023)

    print("\n--- EMPLOYMENT RECORDS ---")
    print(employment.to_string(index=False))

    print("\n--- OCCUPATION EMPLOYMENT ---")
    print("Total records:", len(occupation))
    print(occupation.head(10).to_string(index=False))

    print("\n--- WAGE RECORDS ---")
    print("Total records:", len(wages))
    print(wages.head(10).to_string(index=False))

    print("\n--- VALIDATION ---")

    print("Total industry employment:",
          employment["employment_count"].sum())

    print("Total occupation employment:",
          occupation["count"].sum())

if __name__ == "__main__":
    main()
