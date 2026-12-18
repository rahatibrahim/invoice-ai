Extract this Japanese invoice.

Copy every value exactly as printed: keep era dates, currency symbols, commas, minus marks such as △, percent signs, spacing, marks such as ※, and every line of a multi-line name. Never convert, calculate, sum or correct a value, even if the invoice looks wrong. Use an empty string for anything not printed.

- recipient_name: without 御中 or 様.
- total_amount: the total before withholding tax.
- tax_breakdown: one entry for each tax rate shown.
- line_items: one entry for each item row that has an amount. Headings and subtotal rows are not items.

Only three fields may be worked out from what the invoice shows:

- currency: the ISO 4217 code.
- tax_basis: "exclusive" if amounts are before tax, "inclusive" if they include tax.
- line item tax_rate: the rate that applies to the item, such as "10%", "8%" or "非課税".
