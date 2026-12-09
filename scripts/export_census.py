import argparse
import json
import os
import shutil
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path

import pandas as pd

from classifications import load_reference
from etl_config import ETLJob, make_job
from explore_census import load_dataset, validate_source
from transform_census import (
    adjust_wages,
    aggregate_employment,
    aggregate_occupation_employment,
    aggregate_wages,
    filter_industries,
    filter_workforce,
    map_occupations,
    validate_industries,
)


TABLE_NAMES = (
    "industry",
    "occupation",
    "geography",
    "time_period",
    "employment_record",
    "occupation_employment",
    "wage_record",
)
EXPORT_FILENAMES = {f"{name}.csv" for name in TABLE_NAMES} | {"manifest.json"}


@dataclass(frozen=True)
class ExportSummary:
    input_rows: int
    workforce_rows: int
    filtered_rows: int
    weighted_employment: int
    output_rows: int
    output_dir: Path


def build_dimensions(data, job: ETLJob):
    industry = (
        data[["industry_code", "industry_name"]]
        .drop_duplicates()
        .sort_values("industry_code")
    )
    occupation = (
        data[["occupation_code", "occupation_name"]]
        .drop_duplicates()
        .sort_values("occupation_code")
    )
    geography = pd.DataFrame([{
        "geography_code": job.state.code,
        "geography_name": job.state.name,
        "geography_type": "State",
    }])
    time_period = pd.DataFrame([{
        "year": job.year,
        "month": None,
        "frequency": "annual",
    }])
    return {
        "industry": industry,
        "occupation": occupation,
        "geography": geography,
        "time_period": time_period,
    }


def build_facts(data, year):
    column_mapping = {
        "STATE": "geography_code",
        "SOCP": "occupation_code",
    }
    return {
        "employment_record": aggregate_employment(data, year).rename(
            columns=column_mapping
        ),
        "occupation_employment": aggregate_occupation_employment(
            data, year
        ).rename(columns=column_mapping),
        "wage_record": aggregate_wages(data, year).rename(
            columns=column_mapping
        ),
    }


def _write_export(staging_dir, datasets, manifest):
    for name in TABLE_NAMES:
        datasets[name].to_csv(staging_dir / f"{name}.csv", index=False)
    (staging_dir / "manifest.json").write_text(
        json.dumps(manifest, indent=2, sort_keys=True) + "\n",
        encoding="utf-8",
    )


def _publish_export(staging_dir, output_dir):
    output_dir = Path(output_dir)
    output_dir.parent.mkdir(parents=True, exist_ok=True)
    backup_dir = None

    if output_dir.exists():
        if not output_dir.is_dir():
            raise ValueError(f"Output path is not a directory: {output_dir}")
        unexpected = {path.name for path in output_dir.iterdir()} - EXPORT_FILENAMES
        if unexpected:
            names = ", ".join(sorted(unexpected))
            raise ValueError(
                f"Output directory has files not owned by the ETL: {names}"
            )
        backup_dir = output_dir.with_name(
            f".{output_dir.name}.backup-{os.getpid()}"
        )
        if backup_dir.exists():
            raise ValueError(f"Backup path already exists: {backup_dir}")
        os.replace(output_dir, backup_dir)

    try:
        os.replace(staging_dir, output_dir)
    except Exception:
        if backup_dir is not None and backup_dir.exists():
            os.replace(backup_dir, output_dir)
        raise
    else:
        if backup_dir is not None:
            shutil.rmtree(backup_dir)


def run_job(job: ETLJob) -> ExportSummary:
    data = load_dataset(job.source_path)
    validate_source(data, job.state, job.year)
    reference = load_reference(job.reference_path, job.year)

    workforce = filter_workforce(data)
    industries = filter_industries(workforce)
    validate_industries(industries, reference.industries)
    mapped = map_occupations(industries, reference.occupations)
    adjusted = adjust_wages(mapped)

    datasets = {
        **build_dimensions(adjusted, job),
        **build_facts(adjusted, job.year),
    }
    output_rows = sum(len(table) for table in datasets.values())
    weighted_employment = int(adjusted["PWGTP"].sum())
    summary = ExportSummary(
        input_rows=len(data),
        workforce_rows=len(workforce),
        filtered_rows=len(adjusted),
        weighted_employment=weighted_employment,
        output_rows=output_rows,
        output_dir=job.output_dir,
    )
    manifest = {
        "state": asdict(job.state),
        "year": job.year,
        "wage_dollar_year": job.year,
        "classification_versions": reference.metadata.to_dict(),
        "source": str(job.source_path),
        "reference": str(job.reference_path),
        "row_counts": {
            name: len(table) for name, table in datasets.items()
        },
        "summary": {
            "input_rows": summary.input_rows,
            "workforce_rows": summary.workforce_rows,
            "filtered_rows": summary.filtered_rows,
            "weighted_employment": summary.weighted_employment,
            "output_rows": summary.output_rows,
        },
    }

    job.output_dir.parent.mkdir(parents=True, exist_ok=True)
    staging_dir = Path(tempfile.mkdtemp(
        prefix=f".{job.output_dir.name}.staging-",
        dir=job.output_dir.parent,
    ))
    try:
        _write_export(staging_dir, datasets, manifest)
        _publish_export(staging_dir, job.output_dir)
    except Exception:
        if staging_dir.exists():
            shutil.rmtree(staging_dir)
        raise
    return summary


def read_jobs(batch_path, output_root):
    batch_path = Path(batch_path)
    try:
        items = json.loads(batch_path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as error:
        raise ValueError(f"Batch file is not valid JSON: {batch_path}") from error
    if not isinstance(items, list) or not items:
        raise ValueError("Batch file must contain a non-empty JSON list.")

    jobs = []
    base_dir = batch_path.parent
    for index, item in enumerate(items, start=1):
        if not isinstance(item, dict):
            raise ValueError(f"Batch item {index} must be a JSON object.")
        missing = {"source", "state", "year", "reference"} - set(item)
        if missing:
            raise ValueError(
                f"Batch item {index} is missing: {', '.join(sorted(missing))}."
            )
        source = Path(item["source"])
        reference = Path(item["reference"])
        if not source.is_absolute():
            source = base_dir / source
        if not reference.is_absolute():
            reference = base_dir / reference
        provisional = make_job(source, item["state"], item["year"], reference, ".")
        output = Path(output_root) / f"{provisional.year}-{provisional.state.code}"
        jobs.append(make_job(
            source,
            provisional.state.code,
            provisional.year,
            reference,
            output,
        ))

    output_dirs = [job.output_dir.resolve() for job in jobs]
    if len(output_dirs) != len(set(output_dirs)):
        raise ValueError("Batch file contains duplicate state-year jobs.")
    return jobs


def run_batch(jobs):
    output_dirs = [job.output_dir.resolve() for job in jobs]
    if len(output_dirs) != len(set(output_dirs)):
        raise ValueError("Batch jobs must use different output directories.")
    return [run_job(job) for job in jobs]


def build_parser():
    parser = argparse.ArgumentParser(
        description="Export ACS PUMS workforce data for one or more state-year jobs."
    )
    parser.add_argument("--source", type=Path)
    parser.add_argument("--state")
    parser.add_argument("--year", type=int)
    parser.add_argument("--reference", type=Path)
    parser.add_argument("--output-dir", type=Path, required=True)
    parser.add_argument("--batch", type=Path)
    return parser


def main(argv=None):
    parser = build_parser()
    args = parser.parse_args(argv)
    if args.batch:
        if any((args.source, args.state, args.year, args.reference)):
            parser.error("Do not combine --batch with single-job arguments.")
        summaries = run_batch(read_jobs(args.batch, args.output_dir))
    else:
        missing = [
            name for name in ("source", "state", "year", "reference")
            if getattr(args, name) is None
        ]
        if missing:
            parser.error(
                "Single-job mode requires: "
                + ", ".join(f"--{name}" for name in missing)
            )
        summaries = [run_job(make_job(
            args.source,
            args.state,
            args.year,
            args.reference,
            args.output_dir,
        ))]

    for summary in summaries:
        print(
            f"{summary.output_dir}: {summary.output_rows} rows, "
            f"{summary.weighted_employment} weighted workers"
        )


if __name__ == "__main__":
    main()
