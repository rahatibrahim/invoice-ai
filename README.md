# invoice-ai

Extracts structured data (vendor, dates, amounts, tax, line items) from Japanese invoices using LLMs, and flags results that look wrong instead of silently accepting them.

> **Status:** early development. Extraction returns values as printed; normalization and validation are not built yet. Release 1 (command-line pipeline) is planned for December 2026 – April 2027. See the [roadmap](docs/04-roadmap.md).

## What it will do

- Read an invoice as PDF (text-based or scanned) or image (PNG, JPG, phone photo)
- Extract vendor, registration number, invoice number, dates, currency, subtotal, tax per rate, total, withholding tax, and line items
- Normalize values: Japanese era dates, `¥` / `円` / full-width digits
- Validate totals and tax, and report missing qualified-invoice (適格請求書) items
- Output JSON or CSV
- Measure its own accuracy against a labeled test set

## Setup

Requires Python 3.12+ and [uv](https://docs.astral.sh/uv/).

```bash
git clone https://github.com/rahatibrahim/invoice-ai.git
cd invoice-ai
uv sync
cp .env.example .env      # then add your API key
```

## Usage

```bash
uv run invoice-ai extract path/to/invoice.pdf                  # JSON to the terminal
uv run invoice-ai extract path/to/invoice.pdf --out out.json   # JSON to a file
uv run pytest
```

The accuracy report (`python -m eval.run --split dev`) is not built yet.

## Docs

- [Requirements](docs/01-requirements.md): scope, fields, what "done" means
- [Architecture](docs/02-architecture.md): pipeline, normalization and validation rules, output schema
- [Evaluation plan](docs/03-evaluation-plan.md): test set, labels, metrics
- [Roadmap](docs/04-roadmap.md): phases and dates
- [Decisions](docs/decisions/): why the bigger choices were made

## Data and privacy

The repository is public. It never contains real invoices: test invoices are synthetic or publicly licensed and live in the git-ignored `data/` folder. API keys go in `.env`, which is also git-ignored.

## License

[MIT](LICENSE)
