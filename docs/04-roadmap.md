# Roadmap — invoice-ai

Release 1: 2026-12-07 – 2027-04-25, about 7 hours a week.

| Phase | Dates | Done when |
|---|---|---|
| P1 Test set | Dec 7 – Dec 20 | 20 labeled invoices, `metadata.csv`, fixed split |
| P2 Spike | Dec 21 – Jan 10 | Vision LLM vs OCR + LLM tried on 10 dev invoices; approach and provider chosen in `decisions/0001-extraction-approach.md`, with app numbers in `results/`. **Decided Dec 17:** vision LLM only (Claude Haiku 5.5), no OCR; OCR + LLM not tested |
| P3 Pipeline | Jan 11 – Jan 31 | `invoice-ai extract <file>` writes JSON for any dev invoice, even if values are wrong |
| P4 Eval harness | Feb 1 – Feb 14 | One command produces an accuracy report; pipeline and plain-prompt baselines recorded |
| P5 Normalize + validate | Feb 15 – Mar 7 | All rules unit-tested; flags in output and in the report |
| P6 Improve | Mar 8 – Apr 4 | About 40 invoices; targets fixed; held-out set run |
| P7 Wrap-up | Apr 5 – Apr 18 | CSV, batch error handling, README, final held-out run including the plain-prompt baseline, comparison in README, tag `v1.0.0` |
| Buffer | Apr 19 – Apr 25 | |

**If a phase slips more than a week**, cut scope instead of moving the deadline, in this order: CSV output, foreign currency, test set beyond 30.

**Later (not planned):** web app, Japanese UI, registration number verification, 電子帳簿保存法 storage, accounting software integration.
