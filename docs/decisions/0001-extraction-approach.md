# 0001 — Extraction approach (2026-12-17)

**Decision:** Claude Haiku 5.5 (Anthropic) reads the invoice directly, with no OCR step.

**Why:** an early test on 27 dev invoices was accurate enough and well under the cost target, and one step handles PDFs, scans and photos.

**Not tested:** OCR + LLM, and other models or providers. So we don't know if they are better or worse. The model sits behind a swappable extractor, so others can be tried later.

**Downside:** there is no separate OCR text to check the model's values against.

**Current accuracy, time and cost:** see [the results](../results/2026-12-23-dev.md).
