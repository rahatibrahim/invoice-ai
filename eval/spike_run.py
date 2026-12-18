"""P2 spike: send each dev invoice to Claude Haiku 5.5 in one request.

Uses the Claude Code CLI and its sign-in, not the API. Held-out files are never run.
Writes one result per invoice to eval/results/<set>/ (git-ignored).

    python eval/spike_run.py synthetic
    python eval/spike_run.py public
"""

import argparse
import base64
import json
import shutil
import subprocess
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MODEL = "claude-haiku-5-5"
SETS = {
    "synthetic": (ROOT / "data", ROOT / "data" / "invoices"),
    "public": (ROOT / "data" / "public_samples", ROOT / "data" / "public_samples"),
}
MEDIA = {
    ".pdf": ("document", "application/pdf"),
    ".png": ("image", "image/png"),
    ".jpg": ("image", "image/jpeg"),
}

PROMPT = """Extract this Japanese invoice. Reply with only a JSON object, no other text, with these keys:
vendor_name, vendor_registration_number, recipient_name (without 御中/様), invoice_number, invoice_date, due_date, currency (ISO 4217), tax_basis ("exclusive" or "inclusive"), subtotal (before tax), tax_amount, tax_breakdown (list of {rate, taxable_amount, tax_amount}), non_taxable_amount, total_amount (before withholding tax), withholding_tax (positive), line_items (list of {description, quantity, unit_price, amount, tax_rate}).
Dates are YYYY-MM-DD. Numbers are plain numbers, tax rates as 0.10, 0.08 or 0. Discounts are negative amounts. Use null for anything not printed.
Copy every value exactly as printed, including dates and marks such as ※ inside a text field, and every line of a multi-line name. Never calculate, sum or correct a value, even if the invoice looks wrong. If an amount is not printed on the invoice, use null. Only currency, tax_basis and line tax_rate may be worked out from what the invoice shows."""


def find_claude():
    found = shutil.which("claude")
    if found:
        return found
    bundled = sorted(
        Path.home().glob(".vscode/extensions/anthropic.claude-code-*/resources/native-binary/claude")
    )
    if not bundled:
        raise SystemExit("claude CLI not found")
    return str(bundled[-1])


def extract(binary, path, cwd):
    kind, media = MEDIA[path.suffix]
    data = base64.b64encode(path.read_bytes()).decode()
    message = {
        "type": "user",
        "message": {
            "role": "user",
            "content": [
                {"type": kind, "source": {"type": "base64", "media_type": media, "data": data}},
                {"type": "text", "text": PROMPT},
            ],
        },
    }
    command = [
        binary, "-p", "--model", MODEL,
        "--input-format", "stream-json", "--output-format", "stream-json", "--verbose",
        "--tools", "", "--system-prompt", "You extract data from documents.",
        "--setting-sources", "", "--strict-mcp-config", "--no-session-persistence", "--safe-mode",
    ]
    start = time.time()
    process = subprocess.run(
        command, input=json.dumps(message) + "\n", capture_output=True, text=True, cwd=cwd, timeout=300
    )
    events = [json.loads(line) for line in process.stdout.splitlines() if line.startswith("{")]
    result = next((e for e in events if e.get("type") == "result"), None)
    if result:
        result["seconds"] = time.time() - start
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("set", choices=SETS)
    name_of_set = parser.parse_args().set
    base, invoices = SETS[name_of_set]
    out = ROOT / "eval" / "results" / name_of_set
    out.mkdir(parents=True, exist_ok=True)
    binary = find_claude()

    # An empty working directory, so the CLI picks up nothing from this project.
    with tempfile.TemporaryDirectory() as cwd:
        for name in json.loads((base / "split.json").read_text())["dev"]:
            if not (base / "labels" / f"{name}.json").exists():
                continue  # data/split.json also lists the other set's invoices
            path = next(p for p in invoices.glob(name + ".*") if p.suffix in MEDIA)
            result = extract(binary, path, cwd)
            if not result:
                print(name, "FAILED")
                continue
            (out / f"{name}.json").write_text(json.dumps(result, ensure_ascii=False))
            usage = result["usage"]
            tokens_in = usage["input_tokens"] + usage.get("cache_creation_input_tokens", 0)
            tokens_in += usage.get("cache_read_input_tokens", 0)
            print(
                f"{name}  in {tokens_in}  out {usage['output_tokens']}"
                f"  ${result['total_cost_usd']:.5f}  {result['seconds']:.1f}s"
            )


if __name__ == "__main__":
    main()
