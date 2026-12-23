"""Claude reads the PDF or image directly (docs/decisions/0001)."""

import base64
import json
from importlib import resources

import anthropic
from pydantic import ValidationError

from invoice_ai.extractors.base import ExtractionError, RawExtraction
from invoice_ai.preprocess import PreparedDocument
from invoice_ai.schema import LineItem, RawFields, TaxRow

MODEL = "claude-haiku-5-5"
PROMPT_VERSION = "extract_v2"
MAX_TOKENS = 16000
# USD per million tokens, for prompts up to 100K tokens.
INPUT_PRICE, OUTPUT_PRICE = 0.10, 0.50


def _object(properties: dict) -> dict:
    return {
        "type": "object",
        "properties": properties,
        "required": list(properties),
        "additionalProperties": False,
    }


def _schema() -> dict:
    """All values are strings, with "" for not printed, to avoid union types."""
    text = {"type": "string"}
    fields = {name: text for name in RawFields.model_fields}
    fields["tax_basis"] = {"type": "string", "enum": ["exclusive", "inclusive", ""]}
    for name, row in (("tax_breakdown", TaxRow), ("line_items", LineItem)):
        fields[name] = {"type": "array", "items": _object({key: text for key in row.model_fields})}
    return _object(fields)


def _empty_to_none(value):
    if isinstance(value, dict):
        return {key: _empty_to_none(child) for key, child in value.items()}
    if isinstance(value, list):
        return [_empty_to_none(child) for child in value]
    if isinstance(value, str) and not value.strip():
        return None
    return value


class VisionLLMExtractor:
    name = "vision_llm"

    def __init__(self, client: anthropic.Anthropic | None = None):
        # The SDK retries rate limits and timeouts with backoff.
        self._client = client or anthropic.Anthropic(timeout=60.0, max_retries=2)
        self._prompt = (
            resources.files("invoice_ai")
            .joinpath(f"prompts/{PROMPT_VERSION}.md")
            .read_text("utf-8")
        )

    def extract(self, doc: PreparedDocument) -> RawExtraction:
        input_tokens = output_tokens = 0
        for _ in range(2):  # retry once on invalid JSON
            response = self._request(doc)
            input_tokens += response.usage.input_tokens
            output_tokens += response.usage.output_tokens
            if response.stop_reason in ("refusal", "max_tokens"):
                raise ExtractionError(f"Model stopped early: {response.stop_reason}")
            try:
                text = next(block.text for block in response.content if block.type == "text")
                fields = RawFields.model_validate(_empty_to_none(json.loads(text)))
            except (StopIteration, json.JSONDecodeError, ValidationError):
                continue
            return RawExtraction(
                fields=fields,
                model=MODEL,
                prompt_version=PROMPT_VERSION,
                input_tokens=input_tokens,
                output_tokens=output_tokens,
                cost_usd=(input_tokens * INPUT_PRICE + output_tokens * OUTPUT_PRICE) / 1_000_000,
            )
        raise ExtractionError("Model returned invalid JSON twice")

    def _request(self, doc: PreparedDocument):
        kind = "document" if doc.media_type == "application/pdf" else "image"
        source = {
            "type": "base64",
            "media_type": doc.media_type,
            "data": base64.standard_b64encode(doc.data).decode("ascii"),
        }
        try:
            return self._client.messages.create(
                model=MODEL,
                max_tokens=MAX_TOKENS,
                output_config={
                    "effort": "medium",
                    "format": {"type": "json_schema", "schema": _schema()},
                },
                messages=[
                    {
                        "role": "user",
                        "content": [
                            {"type": kind, "source": source},
                            {"type": "text", "text": self._prompt},
                        ],
                    }
                ],
            )
        except anthropic.AuthenticationError as error:
            raise ExtractionError("API key or sign-in was rejected") from error
        except anthropic.APIStatusError as error:
            raise ExtractionError(f"API error {error.status_code}: {error.message}") from error
        except anthropic.APIConnectionError as error:
            raise ExtractionError("Could not reach the API") from error
        except TypeError as error:
            # The SDK raises TypeError when it finds no credentials at all.
            if "authentication" not in str(error):
                raise
            raise ExtractionError(
                "No API credentials: run `ant auth login` or set ANTHROPIC_API_KEY"
            ) from error
