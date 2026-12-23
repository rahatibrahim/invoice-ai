"""Measure the app on the dev invoices. Held-out files are never run.

Values are returned as printed, so their format (commas, yen marks, era dates,
percentages) is converted here before comparing with the labels.

    python eval/score_app.py --run      # call the API for each file, then score
    python eval/score_app.py            # score the saved outputs again
"""

import argparse
import json
import re
import statistics
import subprocess
import unicodedata
from pathlib import Path

from spike_score import BASES, REQUIRED, ROOT, leaves, normalize

NUM = {"subtotal", "tax_amount", "taxable_amount", "non_taxable_amount", "total_amount",
       "withholding_tax", "quantity", "unit_price", "amount"}
ERA = {"令和": 2018, "R": 2018, "平成": 1988, "H": 1988}


def convert(key,v):
    if v is None: return None
    k=key.split('.')[-1]; t=unicodedata.normalize('NFKC',v).strip(); c=re.sub(r'\s','',t)
    if k in NUM:
        n=re.sub(r'[,¥\\円]','',c)
        neg=bool(re.match(r'^[△▲\-−(]',n))
        m=re.search(r'\d+(\.\d+)?',n)
        if not m: return v
        x=float(m.group()); return -x if neg and k!='withholding_tax' else x
    if k in ('rate','tax_rate'):
        m=re.search(r'(\d+)%',c)
        if m: return int(m.group(1))/100
        return 0.0 if re.search('非課税|対象外|不課税',c) else v
    if k.endswith('_date'):
        m=re.match(r'(令和|平成|R|H)?\.?(\d+|元)[年/.\-](\d+)[月/.\-](\d+)日?',c)
        if not m: return v
        y=1 if m[2]=='元' else int(m[2]); y+=ERA.get(m[1],0)
        return f'{y:04d}-{int(m[3]):02d}-{int(m[4]):02d}'
    if k=='vendor_registration_number': return re.sub(r'[\s\-]','',t)
    return v


def dev_files(base):
    names = json.loads((base / "split.json").read_text())["dev"]
    return [n for n in names if (base / "labels" / f"{n}.json").exists()]


def run_app(out):
    for name_of_set, base in BASES.items():
        invoices = base / "invoices" if name_of_set == "synthetic" else base
        for name in dev_files(base):
            path = next(p for p in invoices.glob(name + ".*") if p.suffix in (".pdf", ".png", ".jpg"))
            (out / f"{name}.json").unlink(missing_ok=True)  # a failed run must not reuse old output
            command = ["invoice-ai", "extract", str(path), "--out", str(out / f"{name}.json")]
            if subprocess.run(command, cwd=ROOT).returncode:
                print("FAILED", name)


def score(out, name_of_set, base, loose):
    total = correct = required_total = required_correct = extra = perfect = failed = 0
    costs, seconds, errors = [], [], []
    names = dev_files(base)
    for name in names:
        label = dict(leaves(json.loads((base / "labels" / f"{name}.json").read_text())["fields"]))
        got = {}
        saved = out / f"{name}.json"
        if saved.exists():
            result = json.loads(saved.read_text())
            got = dict(leaves(result["fields"]))
            costs.append(result["meta"]["cost_jpy"])
            seconds.append(result["meta"]["duration_ms"] / 1000)
        else:
            failed += 1
        wrong = []
        for key, expected in label.items():
            if expected is None:
                continue
            ok = normalize(convert(key, got.get(key)), loose) == normalize(expected, loose)
            total += 1
            correct += ok
            if key in REQUIRED:
                required_total += 1
                required_correct += ok
            if not ok:
                wrong.append((key, expected, got.get(key)))
        for key, value in got.items():
            if value is not None and label.get(key) is None:
                extra += 1
                wrong.append((key, None, value))
        perfect += not wrong
        errors += [(name, *item) for item in wrong]

    print(
        f"{name_of_set} {'loose' if loose else 'strict'}: fields {correct}/{total}={correct / total:.2%}"
        f"  required {required_correct}/{required_total}  no-label values {extra}"
        f"  perfect {perfect}/{len(names)}  failed {failed}"
    )
    if costs:
        print(
            f"  cost avg ¥{statistics.mean(costs):.3f}"
            f"  time median {statistics.median(seconds):.1f}s max {max(seconds):.1f}s"
        )
    if loose:
        for name, key, expected, value in errors:
            print(f"    {name} {key}  label={expected!r} got={value!r}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--run", action="store_true")
    parser.add_argument("--out", type=Path, default=ROOT / "eval" / "results" / "app")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True, exist_ok=True)
    if args.run:
        run_app(out)
    for name_of_set, base in BASES.items():
        for loose in (False, True):
            score(out, name_of_set, base, loose)


if __name__ == "__main__":
    main()
