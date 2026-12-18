# 0001 — Extraction approach (2026-12-17)

**Question:** should a vision LLM read the invoice directly, or should OCR read the text first and an LLM structure it? And which provider and model? Accuracy matters most, then cost and token use.

**Options:** only the first was tried. Claude Haiku 5.5 read each PDF or image in one request, on dev files only.

| | Synthetic (16) | Public samples (11) |
|---|---|---|
| Field accuracy, strict | 100% | 93.6% |
| Required fields | 64/64 | 33/34 |
| Values made up | 0 | 0 |
| Average cost | $0.0016 (about ¥0.25) | $0.0020 (about ¥0.31) |
| Time, median / slowest | 5.8 s / 15.0 s | 9.5 s / 13.1 s |

Yen figures assume ¥155 per dollar. A first prompt scored 94.1% and 90.0%. Telling the model to copy values as printed and never calculate or correct them gave the results above.

Not tried: OCR + LLM, and other models or providers.

**Decision:** vision LLM, Claude Haiku 5.5 (Anthropic). It is within the cost target on dev files and needs no separate OCR step. OCR + LLM was not tested, so this is not a finding that it is worse.

**Consequences:**

- Easier: one call handles PDFs, scans and photos.
- Harder: there is no separate OCR text to check the model's values against.
- The model is kept behind a swappable extractor so others can be tried.
- Open risks: the slowest file is at the 15 s limit; the synthetic score comes from the set used to improve the prompt; public sample labels are not yet checked by hand; runs used the Claude Code CLI, not the API.
