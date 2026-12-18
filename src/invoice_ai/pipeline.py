"""Run the steps for one file and log the run (never the invoice contents)."""

import json
import subprocess
import time
from datetime import UTC, datetime
from pathlib import Path

from invoice_ai.extractors.base import Extractor
from invoice_ai.input_check import MAX_FILE_SIZE_MB, MAX_PAGES, check_input
from invoice_ai.preprocess import prepare
from invoice_ai.schema import Meta, Result

# Validation arrives in P5. Until then every check is reported as skipped,
# so an empty flag list is not mistaken for "checked and fine".
CHECKS = [
    "required_fields",
    "total",
    "line_items",
    "tax_per_rate",
    "tax_total",
    "due_date_order",
    "registration_number_format",
]
USD_JPY = 155.0


def git_commit() -> str | None:
    try:
        output = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"],
            cwd=Path(__file__).parent,
            capture_output=True,
            text=True,
            check=True,
        )
    except (OSError, subprocess.CalledProcessError):
        return None
    return output.stdout.strip()


def log_run(log_file: Path, entry: dict) -> None:
    log_file.parent.mkdir(parents=True, exist_ok=True)
    entry = {"time": datetime.now(UTC).isoformat(timespec="seconds"), **entry}
    with log_file.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(entry) + "\n")


def run(
    path: Path,
    extractor: Extractor,
    *,
    max_mb: float = MAX_FILE_SIZE_MB,
    max_pages: int = MAX_PAGES,
    usd_jpy: float = USD_JPY,
    log_file: Path = Path("logs/runs.jsonl"),
) -> Result:
    start = time.monotonic()
    commit = git_commit()
    try:
        document = prepare(path, check_input(path, max_mb, max_pages))
        raw = extractor.extract(document)
    except Exception as error:
        # Only the error type: messages could carry parts of the file.
        log_run(log_file, {"git_commit": commit, "error": type(error).__name__})
        raise

    meta = Meta(
        extractor=extractor.name,
        model=raw.model,
        prompt_version=raw.prompt_version,
        git_commit=commit,
        duration_ms=round((time.monotonic() - start) * 1000),
        input_tokens=raw.input_tokens,
        output_tokens=raw.output_tokens,
        cost_jpy=round(raw.cost_usd * usd_jpy, 4),
    )
    log_run(log_file, meta.model_dump())
    return Result(source_file=path.name, fields=raw.fields, skipped_checks=CHECKS, meta=meta)
