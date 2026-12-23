Extract this Japanese invoice.

Copy every value exactly as printed: keep era dates, currency symbols, commas, minus marks such as △, percent signs, spacing, marks such as ※, and every line of a multi-line name. Never convert, calculate, sum or correct a value, even if the invoice looks wrong. Use an empty string for anything not printed.

- recipient_name: without 御中 or 様.
- total_amount: the amount including all tax, before withholding tax is taken off. Decide by what the number is, not by its label: a figure labelled 合計 or 小計 may be before or after tax.
- subtotal: the amount before tax. A sum that already includes tax is not a subtotal, even if labelled 小計.
- tax_breakdown: one entry for each tax rate shown.
- line_items: one entry for each item row that has an amount. Headings and subtotal rows are not items.

Only three fields may be worked out from what the invoice shows:

- currency: the ISO 4217 code.
- tax_basis: "exclusive" if amounts are before tax, "inclusive" if they include tax.
- line item tax_rate: the rate that applies to the item, such as "10%", "8%" or "非課税".
