"""Data models for extraction and output (docs/02-architecture.md §6)."""

from pydantic import BaseModel, ConfigDict


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class TaxRow(_Strict):
    rate: str | None
    taxable_amount: str | None
    tax_amount: str | None


class LineItem(_Strict):
    description: str | None
    quantity: str | None
    unit_price: str | None
    amount: str | None
    tax_rate: str | None


class RawFields(_Strict):
    """Values as printed on the invoice. None means not printed."""

    vendor_name: str | None
    vendor_registration_number: str | None
    recipient_name: str | None
    invoice_number: str | None
    invoice_date: str | None
    due_date: str | None
    currency: str | None
    tax_basis: str | None
    subtotal: str | None
    tax_amount: str | None
    tax_breakdown: list[TaxRow]
    non_taxable_amount: str | None
    total_amount: str | None
    withholding_tax: str | None
    line_items: list[LineItem]


class Meta(BaseModel):
    extractor: str
    model: str
    prompt_version: str
    git_commit: str | None
    duration_ms: int
    input_tokens: int
    output_tokens: int
    cost_jpy: float


class Result(BaseModel):
    schema_version: str = "1.0"
    source_file: str
    # "raw": values are as printed; normalization and validation have not run.
    stage: str = "raw"
    fields: RawFields
    flags: list[dict] = []
    skipped_checks: list[str]
    qualified_invoice: dict | None = None
    meta: Meta
