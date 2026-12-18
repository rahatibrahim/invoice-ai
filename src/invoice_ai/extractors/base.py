"""The extractor interface (step 3). Swap implementations behind it."""

from dataclasses import dataclass
from typing import Protocol

from invoice_ai.preprocess import PreparedDocument
from invoice_ai.schema import RawFields


class ExtractionError(Exception):
    pass


@dataclass(frozen=True)
class RawExtraction:
    fields: RawFields
    model: str
    prompt_version: str
    input_tokens: int
    output_tokens: int
    cost_usd: float


class Extractor(Protocol):
    name: str

    def extract(self, doc: PreparedDocument) -> RawExtraction: ...
