# Requirements — invoice-ai

Last updated: 2026-12-22

## Purpose

Small businesses and freelancers in Japan receive invoices as PDFs, scans, and photos, and type the data into spreadsheets by hand. invoice-ai extracts that data into structured output and flags results that look wrong instead of silently accepting them.

Release 1 is a command-line pipeline for Japanese invoices (請求書), including qualified invoices (適格請求書). A web app may follow if Release 1 works; it is not planned yet.

## Scope (Release 1)

**In**
- PDF (text-based or scanned), PNG, JPG; single or multi-page; one invoice per file
- Extract the fields below, normalize them, validate them, and check qualified-invoice items
- Output as JSON and CSV
- An evaluation script that measures accuracy on a labeled test set

**Out**
- Handwritten invoices; receipts, quotations, and other document types
- Statements that carry over balances from earlier invoices (前回御請求額, ご入金額, 繰越金額)
- Invoices from other countries or in other languages
- Verifying registration numbers against the National Tax Agency registry
- Anything web: UI, accounts, storage

## Fields

| Field | Type | Required | Notes |
|---|---|---|---|
| vendor_name | string | yes | Issuer |
| vendor_registration_number | string | no | 登録番号: `T` + 13 digits |
| recipient_name | string | no | 宛名 |
| invoice_number | string | yes | |
| invoice_date | date | yes | ISO 8601; source may be an era date (`令和8年11月2日`) |
| due_date | date | no | 支払期限 |
| currency | string | yes | ISO 4217, usually JPY |
| tax_basis | `exclusive` / `inclusive` | no | Amounts printed before tax (税抜, 外税) or including tax (税込, 内税) |
| subtotal | decimal | no | Amount before tax, after discounts. `null` if not printed |
| tax_amount | decimal | no | Total consumption tax |
| tax_breakdown | list | no | Per rate (10% / 8%): rate, taxable amount (on `tax_basis`), tax amount |
| non_taxable_amount | decimal | no | Amount outside consumption tax (e.g. 立替金) added **after** the subtotal |
| total_amount | decimal | yes | subtotal + tax + non-taxable amount, **before** withholding tax |
| withholding_tax | decimal | no | 源泉徴収税額, positive. Amount payable = total − withholding |
| line_items | list | no | description, quantity, unit_price, amount (negative for discounts), tax_rate (0.10, 0.08, or 0 if non-taxable) |

## Requirements

1. Reject unsupported files, files over 10 MB, and files over 5 pages, with a clear message
2. Extract the fields above
3. Normalize values to the types above (rules: `02-architecture.md` §3)
4. Validate the values and flag problems. Never fill in a guessed value; missing or unparseable values are `null` (rules: `02-architecture.md` §4)
5. Report which qualified-invoice items are missing (`02-architecture.md` §5)
6. Log each run: model, prompt version, time, cost, errors. Never log invoice contents
7. Never commit secrets or invoices. The repository is public

## Done when

1. Every test-set invoice runs end to end from the CLI
2. Accuracy, time, and cost targets are met on the held-out set, or the gap is measured and explained. Starting targets, to be fixed in P6: ≥ 90% field accuracy, ≥ 95% required-field accuracy, < 15 s and < ¥5 per invoice
3. Someone else can set up the project and run the evaluation from the README

## Decisions

- Extraction: vision LLM only, no OCR, using Claude Haiku 5.5 (Anthropic). OCR + LLM was not tested (`decisions/0001-extraction-approach.md`)

## Open questions

- Does Anthropic keep or train on submitted data? That matters if a web app ever sends users' invoices to it
- Multi-page invoices: one request, or page by page and merged?
