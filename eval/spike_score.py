"""P2 spike: score the results written by spike_run.py against the dev labels.

Strict comparison is NFKC + trim and (株)=株式会社, else exact. --loose also
ignores all whitespace and the ※ / * marks.

    python eval/spike_score.py synthetic [--loose]
    python eval/spike_score.py public [--loose]
"""

import argparse
import json
import re
import statistics
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
BASES = {"synthetic": ROOT / "data", "public": ROOT / "data" / "public_samples"}
REQUIRED = ("vendor_name", "invoice_number", "invoice_date", "total_amount")


def normalize(value, loose):
    if isinstance(value, str):
        value = unicodedata.normalize("NFKC", value).strip()
        if loose:
            value = re.sub(r"[\s※*]", "", value)
        return value.replace("(株)", "株式会社")
    if isinstance(value, (int, float)):
        return float(value)
    return value


def leaves(node, path=""):
    if isinstance(node, dict):
        for key, child in node.items():
            yield from leaves(child, f"{path}.{key}" if path else key)
    elif isinstance(node, list):
        for index, child in enumerate(node):
            yield from leaves(child, f"{path}[{index}]")
    else:
        yield path, node


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("set", choices=BASES)
    parser.add_argument("--loose", action="store_true")
    args = parser.parse_args()
    base = BASES[args.set]
    dev = json.loads((base / "split.json").read_text())["dev"]
    dev = [n for n in dev if (base / "labels" / f"{n}.json").exists()]  # split.json lists both sets

    total = correct = required_total = required_correct = 0
    hallucinated = invalid = perfect = 0
    costs, seconds = [], []
    for name in dev:
        result = json.loads((ROOT / "eval" / "results" / args.set / f"{name}.json").read_text())
        costs.append(result["total_cost_usd"])
        seconds.append(result["seconds"])
        label = dict(leaves(json.loads((base / "labels" / f"{name}.json").read_text())["fields"]))
        try:
            text = result["result"]
            got = dict(leaves(json.loads(text[text.index("{") : text.rindex("}") + 1])))
        except (ValueError, KeyError):
            invalid += 1
            got = {}

        errors = []
        for key, expected in label.items():
            if expected is None:
                continue
            ok = normalize(got.get(key), args.loose) == normalize(expected, args.loose)
            total += 1
            correct += ok
            if key in REQUIRED:
                required_total += 1
                required_correct += ok
            if not ok:
                errors.append((key, expected, got.get(key)))
        for key, value in got.items():
            if value is not None and label.get(key) is None:
                hallucinated += 1
                errors.append((key, None, value))

        perfect += not errors
        print(name, len(errors))
        for key, expected, value in errors:
            print(f"    {key}  label={expected!r} got={value!r}")

    print(
        f"field accuracy {correct}/{total}={correct / total:.2%}"
        f"  required {required_correct}/{required_total}  hallucinated {hallucinated}"
        f"  invalid json {invalid}  perfect invoices {perfect}/{len(dev)}"
    )
    print(
        f"cost avg ${statistics.mean(costs):.5f}"
        f"  time median {statistics.median(seconds):.1f}s max {max(seconds):.1f}s"
    )


if __name__ == "__main__":
    main()
