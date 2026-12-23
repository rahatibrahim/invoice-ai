# Architecture — invoice-ai

Last updated: 2026-12-22

## 1. Principles

1. **The LLM reads; code decides.** The model only returns what is printed. Normalization and validation are deterministic code with unit tests.
2. **Never guess silently.** Missing or doubtful values are `null` or flagged.
3. **Swappable extraction.** The extractor sits behind an interface, so the approach or provider can change without touching the rest.
4. **Traceable.** Every run records git commit, model, and prompt version.

## 2. Pipeline

| Step | Does |
|---|---|
| 1. Input check | Check format (by content, not extension), size, page count |
| 2. Preprocess | PDF: sent as is, since the model reads it directly. Images: fix orientation, resize if very large |
| 3. Extract | Send to the extractor; get raw values **as printed** (`令和8年11月2日`, `¥10,920`) |
| 4. Normalize | Raw values → typed values (§3) |
| 5. Validate | Raise flags (§4); qualified-invoice check (§5). Never changes values |
| 6. Output | JSON (§6), optionally CSV |

```python
class Extractor(Protocol):
    name: str

    def extract(self, doc: PreparedDocument) -> RawExtraction:
        """Raw field values as printed, plus usage (tokens, cost, duration)."""
```

LLM calls: structured JSON output; on invalid JSON retry once, then fail (no partial results); prompts are versioned files (`prompts/extract_v1.md`); timeouts and backoff on rate limits.

## 3. Normalization

| Input | Output |
|---|---|
| `令和8年11月2日`, `R8.11.2`, `2026/11/02`, `2026年11月2日` | `2026-11-02` |
| `¥10,920`, `10,920円`, `１０，９２０円` | `10920` |
| `△1,000`, `▲1,000`, `-1,000` (discounts) | `-1000` |
| `１０％`, `8%（軽減）` / `非課税`, `不課税`, `対象外` | `0.10`, `0.08` / `0` |
| `源泉徴収税 -10,210` | `withholding_tax`: `10210` |
| `税抜`, `外税` / `税込`, `内税` | `tax_basis`: `exclusive` / `inclusive` |
| Anything unparseable (`¥1O,000`, `令和8年2月30日`) | `null` + `unparseable_value` flag |

Strings: Unicode NFKC. Eras: 令和 from 2019-05-01, 平成 1989-01-08 to 2019-04-30.

## 4. Validation

A check runs only if all its inputs are non-null. Otherwise it is skipped and listed in `skipped_checks`, without a flag. Missing optional fields are not flagged.

| Check | Rule | Flag (code → field) |
|---|---|---|
| `required_fields` | vendor_name, invoice_number, invoice_date, currency, total_amount present | `missing_required` → each missing field |
| `total` | subtotal + tax_amount + (non_taxable_amount or 0) = total_amount, exact | `total_mismatch` → total_amount |
| `line_items` | Sum of line amounts = subtotal (exclusive) or total_amount (inclusive), with or without non_taxable_amount | `line_items_mismatch` → line_items |
| `tax_per_rate` | Per entry, within ±1 yen: exclusive `amount × rate`, inclusive `amount × rate ÷ (1 + rate)`. Unknown basis: either passes | `tax_rate_mismatch` → tax_breakdown |
| `tax_total` | Sum of per-rate tax = tax_amount | `tax_total_mismatch` → tax_amount |
| `due_date_order` | due_date ≥ invoice_date | `due_before_invoice_date` → due_date |
| `registration_number_format` | matches `^T\d{13}$` | `invalid_registration_number` → vendor_registration_number |

Plus `unparseable_value` from normalization. These are the only flag codes.

## 5. Qualified-invoice check

Lists missing items of a 適格請求書 in `qualified_invoice.missing_items`:

| Code | Present when |
|---|---|
| `issuer_name` | vendor_name present |
| `registration_number` | vendor_registration_number present and valid format |
| `transaction_date` | invoice_date present (approximation) |
| `transaction_description` | at least one line item has a description |
| `amount_by_rate` | tax_breakdown non-empty, each entry has rate and taxable amount |
| `tax_by_rate` | tax_breakdown non-empty, each entry has tax amount |
| `recipient_name` | recipient_name present |

## 6. Output

```json
{
  "schema_version": "1.0",
  "source_file": "inv-0001.pdf",
  "fields": {
    "vendor_name": "株式会社サンプル商事",
    "vendor_registration_number": "T1234567890123",
    "recipient_name": "山田太郎",
    "invoice_number": "INV-2026-0042",
    "invoice_date": "2026-11-02",
    "due_date": "2026-11-30",
    "currency": "JPY",
    "tax_basis": "exclusive",
    "subtotal": 10000,
    "tax_amount": 920,
    "tax_breakdown": [
      {"rate": 0.10, "taxable_amount": 6000, "tax_amount": 600},
      {"rate": 0.08, "taxable_amount": 4000, "tax_amount": 320}
    ],
    "non_taxable_amount": null,
    "total_amount": 10920,
    "withholding_tax": null,
    "line_items": [
      {"description": "コピー用紙", "quantity": 2, "unit_price": 3000, "amount": 6000, "tax_rate": 0.10},
      {"description": "お茶 ※", "quantity": 10, "unit_price": 400, "amount": 4000, "tax_rate": 0.08}
    ]
  },
  "flags": [],
  "skipped_checks": [],
  "qualified_invoice": {"missing_items": []},
  "meta": {"extractor": "vision_llm", "model": "claude-haiku-5-5", "prompt_version": "extract_v1", "duration_ms": 8400, "cost_jpy": 3.2}
}
```

A flag looks like `{"field": "total_amount", "code": "total_mismatch", "message": "..."}`. Missing values are `null`, never `""`. Defined as Pydantic models in `schema.py`.

## 7. Stack (proposed, confirmed after P2)

Python 3.12+, Pydantic v2, Typer, pdfplumber + pypdfium2 (not PyMuPDF: AGPL), Pillow, pytest, uv, Ruff. AI model: Claude Haiku 5.5 (Anthropic), reading the file directly; no OCR engine (`decisions/0001-extraction-approach.md`).

## 8. Layout

```
src/invoice_ai/   cli, pipeline, schema, extractors/, prompts/, normalize/, validate/, output
eval/             run, compare, report
tests/
data/             git-ignored: invoices, labels, metadata.csv, split.json
```
