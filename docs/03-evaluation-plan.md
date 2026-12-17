# Evaluation plan — invoice-ai

Last updated: 2026-12-17

The goal: decide "good enough" with numbers, and compare every change (prompt, model, preprocessing) against a baseline.

## Test set

- 20 invoices in P1, about 40 by P6. Synthetic or publicly licensed only, never real invoices
- Split 60% dev / 40% held-out, recorded in `data/split.json`. Tune only on dev. Run held-out only at the end of P6 and P7
- New invoices are split 60/40 too, **before** looking at results, so the held-out set grows with the dev set
- Cover each of these a few times: text PDF / scan / phone photo; single and multi-page; qualified, non-qualified, and qualified-but-missing-items; 10% only and 10% + 8%; tax-exclusive and tax-inclusive; discounts, withholding tax, 立替金; era dates; full-width digits; company seals over text; one foreign currency; a few invoices with deliberate arithmetic errors

```
data/                 # git-ignored
├── invoices/inv-0001.pdf
├── labels/inv-0001.json
├── metadata.csv      # file type, quality, layout, tax type... (for slicing results)
└── split.json
```

## Labels

Each label has the same `fields` as the output (`02-architecture.md` §6), plus:

```json
{
  "expected_flags": [{"field": "total_amount", "code": "total_mismatch"}],
  "expected_missing_qualified_items": ["registration_number"]
}
```

Rules:
- Label what is printed, normalized. Not on the invoice → `null`
- `expected_flags`: only what a perfect extraction would raise, so empty for a correct invoice
- `subtotal` is before tax, after discounts. A tax-inclusive 小計 is not a subtotal
- Single-rate invoices still get one `tax_breakdown` entry (taxable amount = subtotal)
- Discounts are negative line items. Non-taxable lines have `tax_rate` 0
- `total_amount` is before withholding, even if the invoice highlights the amount payable
- Check every label with a blind Claude review (it sees the invoice, not the label), and spot-check a sample by hand, including scans and photos

## Metrics

| Metric | Definition |
|---|---|
| Field accuracy | Correct ÷ fields whose label is non-null (so `null` = `null` does not inflate the score) |
| Hallucinations | Values returned where the label is `null` |
| Required-field accuracy | Field accuracy for vendor_name, invoice_number, invoice_date, total_amount |
| Line items | Precision and recall, items paired by description and amount |
| Wrong-but-unflagged | Wrong fields that no flag points to ÷ all fields. A hallucinated value counts as a wrong field. **The key safety metric** |
| Flag recall / precision | Against `expected_flags`; a flag on a genuinely wrong value also counts as correct |
| Qualified-invoice check | Missing-item set equals the label |
| Time, cost, failures | Per invoice: median and max time, average cost, crash / invalid-JSON rate |

Comparison: strings after NFKC and whitespace trim, `(株)` = `株式会社`; everything else exact. Also report each metric per slice from `metadata.csv`: averages hide things like "every phone photo fails".

## Plain-prompt baseline

Answers "why not just ask an AI?". Each invoice goes to the model in one plain request, and the result is scored like the pipeline's.

- Same model, invoices, labels and comparison rules as the pipeline run it is compared with
- The prompt names the output fields and formats (ISO dates, plain numbers, `null` if absent), so it does not lose on formatting alone. It has no other extraction rules
- No preprocessing, OCR, normalization, validation or retries
- Write the prompt once, before the first run, and do not tune it
- It raises no flags, so every wrong field counts as wrong-but-unflagged. Flag metrics and the qualified-invoice check are not applicable
- Run it on dev in P4, and on held-out with the final pipeline run in P7

The README shows both side by side (field accuracy, required-field accuracy, hallucinations, wrong-but-unflagged, time, cost), whichever wins.

## Running

```bash
python -m eval.run --split dev
```

Writes `eval/results/<timestamp>/` with `summary.md`, `details.csv` (one row per invoice × field), and `run.json` (commit, model, prompt version, cost).

## Process

- Change one thing at a time. Keep it only if it helps and wrong-but-unflagged does not get worse
- One invoice is 2–5% of the set, so small differences are noise. For important comparisons, run 3 times and compare the averages
