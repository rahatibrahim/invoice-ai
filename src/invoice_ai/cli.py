"""Command line: invoice-ai extract <file>."""

import os
from pathlib import Path
from typing import Annotated

import typer
from dotenv import find_dotenv, load_dotenv

from invoice_ai import pipeline
from invoice_ai.extractors.base import ExtractionError
from invoice_ai.extractors.vision_llm import VisionLLMExtractor
from invoice_ai.input_check import MAX_FILE_SIZE_MB, MAX_PAGES, InputError

app = typer.Typer(no_args_is_help=True, pretty_exceptions_show_locals=False)


@app.callback()
def main() -> None:
    """Extract structured data from Japanese invoices."""
    load_dotenv(find_dotenv(usecwd=True))


@app.command()
def extract(
    file: Path,
    out: Annotated[Path | None, typer.Option(help="Write the JSON here, not to stdout.")] = None,
) -> None:
    """Extract one invoice to JSON. Values are as printed until normalization exists."""
    try:
        result = pipeline.run(
            file,
            VisionLLMExtractor(),
            max_mb=float(os.getenv("MAX_FILE_SIZE_MB") or MAX_FILE_SIZE_MB),
            max_pages=int(os.getenv("MAX_PAGES") or MAX_PAGES),
            usd_jpy=float(os.getenv("USD_JPY") or pipeline.USD_JPY),
        )
    except (InputError, ExtractionError) as error:
        typer.echo(f"Error: {error}", err=True)
        raise typer.Exit(1) from error

    text = result.model_dump_json(indent=2)
    if out:
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(text + "\n", encoding="utf-8")
    else:
        typer.echo(text)
