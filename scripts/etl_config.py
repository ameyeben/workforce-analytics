from dataclasses import dataclass
from pathlib import Path


STATE_DATA = {
    "01": ("Alabama", "AL"), "02": ("Alaska", "AK"),
    "04": ("Arizona", "AZ"), "05": ("Arkansas", "AR"),
    "06": ("California", "CA"), "08": ("Colorado", "CO"),
    "09": ("Connecticut", "CT"), "10": ("Delaware", "DE"),
    "11": ("District of Columbia", "DC"), "12": ("Florida", "FL"),
    "13": ("Georgia", "GA"), "15": ("Hawaii", "HI"),
    "16": ("Idaho", "ID"), "17": ("Illinois", "IL"),
    "18": ("Indiana", "IN"), "19": ("Iowa", "IA"),
    "20": ("Kansas", "KS"), "21": ("Kentucky", "KY"),
    "22": ("Louisiana", "LA"), "23": ("Maine", "ME"),
    "24": ("Maryland", "MD"), "25": ("Massachusetts", "MA"),
    "26": ("Michigan", "MI"), "27": ("Minnesota", "MN"),
    "28": ("Mississippi", "MS"), "29": ("Missouri", "MO"),
    "30": ("Montana", "MT"), "31": ("Nebraska", "NE"),
    "32": ("Nevada", "NV"), "33": ("New Hampshire", "NH"),
    "34": ("New Jersey", "NJ"), "35": ("New Mexico", "NM"),
    "36": ("New York", "NY"), "37": ("North Carolina", "NC"),
    "38": ("North Dakota", "ND"), "39": ("Ohio", "OH"),
    "40": ("Oklahoma", "OK"), "41": ("Oregon", "OR"),
    "42": ("Pennsylvania", "PA"), "44": ("Rhode Island", "RI"),
    "45": ("South Carolina", "SC"), "46": ("South Dakota", "SD"),
    "47": ("Tennessee", "TN"), "48": ("Texas", "TX"),
    "49": ("Utah", "UT"), "50": ("Vermont", "VT"),
    "51": ("Virginia", "VA"), "53": ("Washington", "WA"),
    "54": ("West Virginia", "WV"), "55": ("Wisconsin", "WI"),
    "56": ("Wyoming", "WY"), "60": ("American Samoa", "AS"),
    "66": ("Guam", "GU"), "69": ("Northern Mariana Islands", "MP"),
    "72": ("Puerto Rico", "PR"), "78": ("U.S. Virgin Islands", "VI"),
}


@dataclass(frozen=True)
class State:
    code: str
    name: str


@dataclass(frozen=True)
class ETLJob:
    source_path: Path
    state: State
    year: int
    reference_path: Path
    output_dir: Path


def resolve_state(value: str | int) -> State:
    text = str(value).strip()
    if text.isdigit():
        code = text.zfill(2)
        if code in STATE_DATA:
            return State(code, STATE_DATA[code][0])

    normalized = text.casefold()
    for code, (name, abbreviation) in STATE_DATA.items():
        if normalized in {name.casefold(), abbreviation.casefold()}:
            return State(code, name)

    raise ValueError(f"Unknown state name or code: {value!r}")


def make_job(source, state, year, reference, output) -> ETLJob:
    try:
        normalized_year = int(year)
    except (TypeError, ValueError) as error:
        raise ValueError(f"Invalid year: {year!r}") from error
    if not 1900 <= normalized_year <= 9999:
        raise ValueError(f"Invalid year: {normalized_year}")
    return ETLJob(
        source_path=Path(source),
        state=resolve_state(state),
        year=normalized_year,
        reference_path=Path(reference),
        output_dir=Path(output),
    )
