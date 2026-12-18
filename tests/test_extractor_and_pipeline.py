import json
from types import SimpleNamespace

import pytest

from invoice_ai import pipeline
from invoice_ai.extractors.base import ExtractionError
from invoice_ai.extractors.vision_llm import VisionLLMExtractor
from invoice_ai.preprocess import PreparedDocument
from invoice_ai.schema import RawFields

DOC = PreparedDocument("application/pdf", b"%PDF-")


def reply(text, stop_reason="end_turn"):
    return SimpleNamespace(
        content=[SimpleNamespace(type="thinking"), SimpleNamespace(type="text", text=text)],
        stop_reason=stop_reason,
        usage=SimpleNamespace(input_tokens=1000, output_tokens=200),
    )


def fake_client(*replies):
    queue = list(replies)
    return SimpleNamespace(messages=SimpleNamespace(create=lambda **_: queue.pop(0)))


def answer(**values):
    fields = {name: "" for name in RawFields.model_fields}
    fields |= {"tax_breakdown": [], "line_items": []} | values
    return json.dumps(fields)


def test_values_stay_as_printed_and_empty_becomes_none():
    client = fake_client(reply(answer(total_amount="¥10,920", invoice_date="令和8年11月2日")))
    fields = VisionLLMExtractor(client).extract(DOC).fields
    assert fields.total_amount == "¥10,920"
    assert fields.invoice_date == "令和8年11月2日"
    assert fields.due_date is None


def test_retries_once_on_invalid_json_and_counts_both():
    raw = VisionLLMExtractor(fake_client(reply("{"), reply(answer()))).extract(DOC)
    assert (raw.input_tokens, raw.output_tokens) == (2000, 400)


@pytest.mark.parametrize(
    "replies",
    [[reply("{"), reply("{}")], [reply("", "refusal")], [reply("{", "max_tokens")]],
)
def test_failures_give_no_partial_result(replies):
    with pytest.raises(ExtractionError):
        VisionLLMExtractor(fake_client(*replies)).extract(DOC)


def test_pipeline_marks_checks_skipped_and_logs_no_contents(tmp_path):
    path = tmp_path / "a.pdf"
    from reportlab.pdfgen import canvas

    pdf = canvas.Canvas(str(path))
    pdf.showPage()
    pdf.save()
    log = tmp_path / "runs.jsonl"
    extractor = VisionLLMExtractor(fake_client(reply(answer(vendor_name="秘密商事"))))

    result = pipeline.run(path, extractor, log_file=log)

    assert result.stage == "raw"
    assert result.skipped_checks == pipeline.CHECKS
    assert result.meta.cost_jpy > 0
    assert "秘密商事" not in log.read_text(encoding="utf-8")
