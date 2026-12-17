"""Generate 27 synthetic Japanese invoices with labels, metadata.csv and split.json.

Needs: reportlab, pillow, pypdfium2, and a Japanese TrueType font (FONT below).
All companies, people and numbers are fictional.

    python eval/generate_invoices.py
"""

import csv
import io
import json
import math
import random
from datetime import date, timedelta
from decimal import ROUND_DOWN, Decimal
from pathlib import Path

import pypdfium2 as pdfium
from PIL import Image, ImageChops, ImageDraw, ImageFilter
from reportlab.lib.colors import Color, black, grey, white
from reportlab.lib.pagesizes import A4, landscape
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

FONT = "/System/Library/Fonts/Supplemental/Arial Unicode.ttf"
DATA = Path(__file__).resolve().parent.parent / "data"
W, H = A4
D = Decimal
pdfmetrics.registerFont(TTFont("jp", FONT))

VENDORS = [
    "株式会社サンプル商事", "有限会社テスト工房", "架空デザイン合同会社", "株式会社みほん物流",
    "ダミー電機株式会社", "株式会社ためし食品", "例示システムズ株式会社", "合同会社ひな形企画",
]
RECIPIENTS = ["株式会社テストクライアント", "見本建設株式会社", "山田 太郎", "仮名出版株式会社"]

GOODS = [("コピー用紙 A4", 2800), ("トナーカートリッジ", 9800), ("事務用ファイル", 320),
         ("LANケーブル 5m", 780), ("デスクライト", 4500), ("梱包資材セット", 1650)]
FOOD = [("緑茶ペットボトル ※", 120), ("コーヒー豆 1kg ※", 2400), ("会議用弁当 ※", 980)]
WORK = [("Webサイト保守費用", 50000), ("ロゴデザイン制作", 80000), ("原稿執筆料", 30000),
        ("システム開発支援", 120000), ("打合せ・進行管理", 15000)]


def num(v):
    """Decimal -> int or float for JSON."""
    if v is None:
        return None
    return int(v) if v == int(v) else float(v)


def money(v, usd=False, fullwidth=False):
    s = f"{abs(v):,.2f}" if usd else f"{int(abs(v)):,}"
    s = ("$" if usd else "¥") + s
    if v < 0:
        s = "△" + s
    if fullwidth:
        s = s.translate({c: c + 0xFEE0 for c in range(0x21, 0x7F)}).replace("¥", "￥")
    return s


def fmt_date(d, style):
    if style == "iso":
        return f"{d:%Y/%m/%d}"
    if style == "era":
        return f"令和{d.year - 2018}年{d.month}月{d.day}日"
    if style == "short_era":
        return f"R{d.year - 2018}.{d.month}.{d.day}"
    return f"{d.year}年{d.month}月{d.day}日"


# Each spec lists only what differs from the default.
SPECS = [
    dict(kind="pdf"),
    dict(kind="pdf", mixed=True, seal=True),
    dict(kind="pdf", basis="inclusive", date_style="era"),
    dict(kind="pdf", work=True, withholding=True, recipient=2),
    dict(kind="scan", mixed=True, discount=True),
    dict(kind="pdf", n_lines=55, mixed=True),
    dict(kind="photo", date_style="iso", seal=True),
    dict(kind="pdf", reg=None),
    dict(kind="scan", expense=True, work=True, seal=True),
    dict(kind="pdf", error="total"),
    dict(kind="photo", mixed=True, basis="inclusive"),
    dict(kind="pdf", currency="USD", work=True),
    dict(kind="scan", fullwidth=True, date_style="short_era", image="png"),
    dict(kind="pdf", recipient=None),
    dict(kind="pdf", error="line"),
    dict(kind="photo", work=True, withholding=True, expense=True, date_style="era"),
    dict(kind="scan", n_lines=40),
    dict(kind="pdf", error="tax_rate", mixed=True),
    dict(kind="pdf", error="due", discount=True),
    dict(kind="scan", error="reg", image="png"),
    dict(kind="scan", n_lines=40, mixed=True),
    # Other layouts, in pairs: the first of each pair is dev, the second held out.
    dict(kind="pdf", layout="boxed", mixed=True),
    dict(kind="scan", layout="boxed", basis="inclusive", seal=True),
    dict(kind="photo", layout="grid", mixed=True, discount=True, date_style="era"),
    dict(kind="pdf", layout="grid", mixed=True, seal=True),
    dict(kind="pdf", layout="minimal", work=True, withholding=True, recipient=2),
    dict(kind="scan", layout="minimal", work=True, expense=True, date_style="iso"),
]
HELD_OUT = {3, 6, 8, 11, 13, 15, 17, 20, 23, 25, 27}


def build(i, spec, rng):
    usd = spec.get("currency") == "USD"
    basis = spec.get("basis", "exclusive")
    pool = WORK if spec.get("work") else GOODS
    n = spec.get("n_lines", rng.randint(3, 6))

    lines = []
    for k in range(n):
        food = spec.get("mixed") and k % 3 == 1
        desc, price = rng.choice(FOOD if food else pool)
        if n > 20:
            desc = f"{desc}（{k + 1:02d}）"
        price = D(price) / 100 if usd else D(price)
        qty = 1 if spec.get("work") else rng.randint(1, 12)
        if spec.get("layout") == "grid":
            desc = desc.replace("※", "＊")
        lines.append(dict(description=desc, quantity=qty, unit_price=price,
                          amount=price * qty, tax_rate=D("0.08" if food else "0.10")))
    if spec.get("discount"):
        lines.append(dict(description="お値引き", quantity=None, unit_price=None,
                          amount=D(-1000), tax_rate=D("0.10")))
    non_taxable = None
    if spec.get("expense"):
        non_taxable = D(rng.randint(8, 60) * 110)
        lines.append(dict(description="立替金（交通費）", quantity=None, unit_price=None,
                          amount=non_taxable, tax_rate=D(0)))

    unit = D("0.01") if usd else D(1)
    breakdown = []
    for rate in (D("0.10"), D("0.08")):
        base = sum(l["amount"] for l in lines if l["tax_rate"] == rate)
        if not base:
            continue
        tax = base * rate if basis == "exclusive" else base * rate / (1 + rate)
        breakdown.append(dict(rate=rate, taxable_amount=base,
                              tax_amount=tax.quantize(unit, ROUND_DOWN)))

    error = spec.get("error")
    flags = []
    if error == "tax_rate":
        breakdown[0]["tax_amount"] += 300
        flags.append(("tax_breakdown", "tax_rate_mismatch"))
    base_sum = sum(b["taxable_amount"] for b in breakdown)
    tax = sum(b["tax_amount"] for b in breakdown)
    subtotal = base_sum if basis == "exclusive" else None
    total = base_sum + (tax if basis == "exclusive" else 0) + (non_taxable or 0)
    if error == "total":
        total += 1000
        flags.append(("total_amount", "total_mismatch"))
    if error == "line":
        lines[0]["amount"] += 500  # subtotal and totals stay as they were
        flags.append(("line_items", "line_items_mismatch"))

    issued = date(2026, 9, 1) + timedelta(days=rng.randint(0, 90))
    due = issued + timedelta(days=30)
    if error == "due":
        due = issued - timedelta(days=20)
        flags.append(("due_date", "due_before_invoice_date"))

    reg = f"T{i:013d}" if spec.get("reg", True) else None
    if error == "reg":
        reg = reg[:-1]
        flags.append(("vendor_registration_number", "invalid_registration_number"))

    recipient = spec.get("recipient", rng.randrange(len(RECIPIENTS)))
    recipient = None if recipient is None else RECIPIENTS[recipient]

    withholding = None
    if spec.get("withholding"):
        fee = sum(l["amount"] for l in lines if l["tax_rate"] > 0)
        first = min(fee, D(1_000_000))
        withholding = (first * D("0.1021") + (fee - first) * D("0.2042")).quantize(D(1), ROUND_DOWN)

    fields = dict(
        vendor_name=VENDORS[(i - 1) % len(VENDORS)],
        vendor_registration_number=reg,
        recipient_name=recipient,
        invoice_number=f"INV-2026-{i * 37 + 100:04d}",
        invoice_date=issued,
        due_date=due,
        currency="USD" if usd else "JPY",
        tax_basis=basis,
        subtotal=subtotal,
        tax_amount=tax,
        tax_breakdown=breakdown,
        non_taxable_amount=non_taxable,
        total_amount=total,
        withholding_tax=withholding,
        line_items=lines,
    )
    missing = []
    if reg is None or len(reg) != 14:
        missing.append("registration_number")
    if recipient is None:
        missing.append("recipient_name")
    return fields, flags, missing


def rate_text(rate):
    return "対象外" if rate == 0 else f"{int(rate * 100)}%"


def draw_seal(c, x, y, name):
    c.saveState()
    red = Color(0.85, 0.08, 0.08, alpha=0.6)
    c.setStrokeColor(red)
    c.setFillColor(red)
    c.setLineWidth(2)
    c.rect(x - 24, y - 24, 48, 48)
    text = (name.replace("株式会社", "").replace("合同会社", "").replace("有限会社", "") + "之印印印")[:4]
    c.setFont("jp", 17)
    for k, ch in enumerate(text):  # read top to bottom, right to left
        c.drawCentredString(x + 11 - 22 * (k // 2), y + 5 - 21 * (k % 2), ch)
    c.restoreState()


def rule(c, x1, x2, y):
    c.line(x1, y, x2, y)


def make_boxed(c, f, spec, text, m):
    """Accounting-software style: issuer on the left, summary boxes above the items."""
    style = spec.get("date_style", "ja")
    c.setFillColor(Color(0.13, 0.3, 0.55))
    c.rect(0, H - 14, W, 14, fill=1, stroke=0)
    text(W - 50, H - 60, "御請求書", 24, right=True)
    c.setFillColor(black)
    text(50, H - 55, f["vendor_name"], 13)
    text(50, H - 71, "東京都見本区架空町1-2-3", 9)
    text(50, H - 84, f"登録番号 {f['vendor_registration_number']}", 9)
    if spec.get("seal"):
        draw_seal(c, 50 + c.stringWidth(f["vendor_name"], "jp", 13), H - 62, f["vendor_name"])
    name = f["recipient_name"]
    text(50, H - 130, f"{name} {'様' if ' ' in name else '御中'}", 15)
    rule(c, 50, 300, H - 136)
    text(W - 50, H - 100, f"請求日  {fmt_date(f['invoice_date'], style)}", right=True)
    text(W - 50, H - 115, f"請求番号  {f['invoice_number']}", right=True)
    text(W - 50, H - 130, f"振込期限  {fmt_date(f['due_date'], style)}", right=True)

    inclusive = f["tax_basis"] == "inclusive"
    boxes = [] if inclusive else [("小計", f["subtotal"])]
    boxes += [("内消費税" if inclusive else "消費税", f["tax_amount"]), ("請求金額", f["total_amount"])]
    x = 50
    for label, value in boxes:
        c.setFillColor(Color(0.86, 0.9, 0.96))
        c.rect(x, H - 180, 130, 18, fill=1)
        c.setFillColor(black)
        c.rect(x, H - 212, 130, 32)
        text(x + 8, H - 175, label)
        text(x + 122, H - 202, m(value), 15, right=True)
        x += 130

    y = H - 250
    for x, s in ((56, "摘要"), (330, "数量"), (420, "単価"), (505, "金額"), (540, "税率")):
        text(x, y, s, 9, right=x > 56)
    rule(c, 50, W - 50, y - 6)
    y -= 22
    for l in f["line_items"]:
        text(56, y, l["description"])
        if l["quantity"] is not None:
            text(330, y, str(l["quantity"]), right=True)
            text(420, y, m(l["unit_price"]), right=True)
        text(505, y, m(l["amount"]), right=True)
        text(540, y, rate_text(l["tax_rate"]), right=True)
        y -= 18
    rule(c, 50, W - 50, y + 8)
    y -= 14
    text(330, y, "税率区分", 9)
    text(470, y, "対象額（税込）" if inclusive else "対象額（税抜）", 9, right=True)
    text(540, y, "消費税", 9, right=True)
    for b in f["tax_breakdown"]:
        y -= 16
        text(330, y, f"{rate_text(b['rate'])}対象")
        text(470, y, m(b["taxable_amount"]), right=True)
        text(540, y, m(b["tax_amount"]), right=True)
    if any(b["rate"] == D("0.08") for b in f["tax_breakdown"]):
        text(50, y, "※ 軽減税率対象", 9)


def make_grid(c, f, spec, text, m):
    """Excel-template style: landscape, fully ruled, with blank rows."""
    style = spec.get("date_style", "ja")
    width, height = landscape(A4)
    c.setPageSize((width, height))
    c.setLineWidth(0.7)
    c.rect(40, height - 62, width - 80, 30)
    c.setFont("jp", 18)
    c.drawCentredString(width / 2, height - 54, "請　求　書")
    name = f["recipient_name"]
    text(40, height - 95, f"{name} {'様' if ' ' in name else '御中'}", 14)
    rule(c, 40, 300, height - 100)
    for k, (label, value) in enumerate((("No.", f["invoice_number"]),
                                        ("請求日", fmt_date(f["invoice_date"], style)),
                                        ("お支払期日", fmt_date(f["due_date"], style)))):
        y = height - 122 - 18 * k
        c.rect(40, y - 5, 80, 18)
        c.rect(120, y - 5, 180, 18)
        text(46, y, label)
        text(126, y, value)
    text(560, height - 95, f["vendor_name"], 12)
    text(560, height - 111, "東京都見本区架空町1-2-3", 9)
    text(560, height - 124, f"事業者登録番号：{f['vendor_registration_number']}", 9)
    if spec.get("seal"):
        draw_seal(c, 560 + c.stringWidth(f["vendor_name"], "jp", 12), height - 101, f["vendor_name"])

    edges = (40, 70, 390, 450, 500, 600, 710, width - 40)
    top = height - 190
    lines = f["line_items"]
    unit_head = "単価（税込）" if f["tax_basis"] == "inclusive" else "単価（税抜）"
    rows = [("No", "品名", "数量", "単位", unit_head, "金額", "税率")]
    for k, l in enumerate(lines, 1):
        has = l["quantity"] is not None
        rows.append((str(k), l["description"], str(l["quantity"]) if has else "", "個" if has else "",
                     m(l["unit_price"]) if has else "", m(l["amount"]), rate_text(l["tax_rate"])))
    rows += [("",) * 7] * (12 - len(lines))
    for r, row in enumerate(rows):
        y = top - 18 * r
        for k, value in enumerate(row):
            c.rect(edges[k], y - 5, edges[k + 1] - edges[k], 18)
            if k in (2, 4, 5) and r:
                text(edges[k + 1] - 5, y, value, right=True)
            else:
                text(edges[k] + 5, y, value)

    inclusive = f["tax_basis"] == "inclusive"
    summary = [] if inclusive else [("小計", f["subtotal"])]
    for b in f["tax_breakdown"]:
        r = rate_text(b["rate"])
        summary.append((f"{r}対象", b["taxable_amount"]))
        summary.append((f"{r}消費税", b["tax_amount"]))
    summary += [("消費税額計", f["tax_amount"]), ("合計金額", f["total_amount"])]
    y = top - 18 * len(rows) - 8
    for label, value in summary:
        c.rect(500, y - 5, 100, 16)
        c.rect(600, y - 5, width - 640, 16)
        text(506, y, label, 9)
        text(width - 45, y, m(value), right=True)
        y -= 16
    text(40, top - 18 * len(rows) - 8, "「＊」は軽減税率（8%）の対象です。", 9)


def make_minimal(c, f, spec, text, m):
    """Freelancer style: centred, no table borders, wide white space."""
    style = spec.get("date_style", "ja")
    name = f["recipient_name"]
    text(70, H - 80, f"{name} {'様' if ' ' in name else '御中'}", 13)
    c.setFont("jp", 16)
    c.drawCentredString(W / 2, H - 140, "ご　請　求　書")
    text(70, H - 180, f"請求No. {f['invoice_number']}", 9)
    text(70, H - 194, f"作成日 {fmt_date(f['invoice_date'], style)}", 9)
    y = H - 235
    for l in f["line_items"]:
        text(70, y, l["description"], 11)
        text(W - 70, y, m(l["amount"]), 11, right=True)
        if l["quantity"] is not None:
            detail = f"{m(l['unit_price'])} × {l['quantity']}　（税率 {rate_text(l['tax_rate'])}）"
        else:
            detail = "（非課税）"
        text(82, y - 13, detail, 8)
        y -= 36
    rule(c, 70, W - 70, y + 8)
    rows = [("小計（税抜）", f["subtotal"])]
    for b in f["tax_breakdown"]:
        r = rate_text(b["rate"])
        rows += [(f"{r}対象", b["taxable_amount"]), (f"消費税 {r}", b["tax_amount"])]
    rows.append(("消費税 計", f["tax_amount"]))
    if f["non_taxable_amount"]:
        rows.append(("立替金", f["non_taxable_amount"]))
    rows.append(("合計", f["total_amount"]))
    if f["withholding_tax"]:
        rows.append(("源泉所得税", -f["withholding_tax"]))
        rows.append(("お振込金額", f["total_amount"] - f["withholding_tax"]))
    for label, value in rows:
        y -= 16
        text(320, y, label)
        text(W - 70, y, m(value), right=True)
    y -= 50
    text(70, y, f"{fmt_date(f['due_date'], style)}までに下記へお振込みください。", 9)
    text(70, y - 15, "見本銀行 架空支店 普通 0000000", 9)
    text(W - 70, y - 50, f["vendor_name"], 11, right=True)
    text(W - 70, y - 65, "東京都見本区架空町1-2-3", 8, right=True)
    text(W - 70, y - 77, f"登録番号：{f['vendor_registration_number']}", 8, right=True)


LAYOUTS = {"boxed": make_boxed, "grid": make_grid, "minimal": make_minimal}


def make_pdf(f, spec):
    usd = f["currency"] == "USD"
    fw = spec.get("fullwidth", False)
    style = spec.get("date_style", "ja")
    m = lambda v: money(v, usd, fw)
    buf = io.BytesIO()
    c = canvas.Canvas(buf, pagesize=A4)
    lines, per_page = f["line_items"], (22, 36)
    pages, rest = [lines[:per_page[0]]], lines[per_page[0]:]
    while rest:
        pages.append(rest[:per_page[1]])
        rest = rest[per_page[1]:]

    def text(x, y, s, size=10, right=False):
        c.setFont("jp", size)
        (c.drawRightString if right else c.drawString)(x, y, s)

    if spec.get("layout"):  # single page only
        LAYOUTS[spec["layout"]](c, f, spec, text, m)
        c.setFillColor(grey)
        text(50, 20, "これはテスト用の架空の請求書です。", 8)
        c.showPage()
        c.save()
        return buf.getvalue(), 1

    for p, chunk in enumerate(pages):
        if p == 0:
            c.setFont("jp", 22)
            c.drawCentredString(W / 2, H - 60, "請 求 書")
            text(W - 50, H - 90, f"請求書番号: {f['invoice_number']}", right=True)
            text(W - 50, H - 105, f"発行日: {fmt_date(f['invoice_date'], style)}", right=True)
            if f["recipient_name"]:
                name = f["recipient_name"]
                text(50, H - 130, f"{name} {'様' if ' ' in name else '御中'}", 14)
                c.line(50, H - 135, 290, H - 135)
            text(350, H - 140, f["vendor_name"], 12)
            text(350, H - 156, "東京都見本区架空町1-2-3", 9)
            text(350, H - 169, "TEL 00-0000-0000", 9)
            if f["vendor_registration_number"]:
                text(350, H - 182, f"登録番号: {f['vendor_registration_number']}", 9)
            if spec.get("seal"):
                draw_seal(c, 350 + c.stringWidth(f["vendor_name"], "jp", 12) - 6, H - 146, f["vendor_name"])
            text(50, H - 175, "下記のとおりご請求申し上げます。")
            payable = f["total_amount"] - (f["withholding_tax"] or 0)
            text(50, H - 210, f"ご請求金額  {m(payable)}", 16)
            c.line(50, H - 216, 290, H - 216)
            text(50, H - 235, f"お支払期限: {fmt_date(f['due_date'], style)}")
            y = H - 265
        else:
            text(50, H - 50, f"請求書番号: {f['invoice_number']}（続き）")
            y = H - 80

        c.setFillColor(Color(0.9, 0.9, 0.9))
        c.rect(50, y - 5, W - 100, 18, fill=1, stroke=0)
        c.setFillColor(black)
        unit_note = "（税込）" if f["tax_basis"] == "inclusive" else "（税抜）"
        text(56, y, "品目")
        text(335, y, "数量", right=True)
        text(415, y, "単価" + unit_note, right=True)
        text(495, y, "金額", right=True)
        text(540, y, "税率", right=True)
        y -= 18
        for l in chunk:
            text(56, y, l["description"])
            if l["quantity"] is not None:
                text(335, y, m(l["quantity"]).lstrip("¥$￥"), right=True) if fw else text(335, y, str(l["quantity"]), right=True)
                text(415, y, m(l["unit_price"]), right=True)
            text(495, y, m(l["amount"]), right=True)
            text(540, y, rate_text(l["tax_rate"]), right=True)
            c.setStrokeColor(grey)
            c.line(50, y - 5, W - 50, y - 5)
            c.setStrokeColor(black)
            y -= 17

        if p == len(pages) - 1:
            rows = []
            if f["tax_basis"] == "exclusive":
                rows.append(("小計", m(f["subtotal"])))
                for b in f["tax_breakdown"]:
                    r = rate_text(b["rate"])
                    rows.append((f"{r}対象", m(b["taxable_amount"])))
                    rows.append((f"消費税（{r}）", m(b["tax_amount"])))
                rows.append(("消費税合計", m(f["tax_amount"])))
            else:
                for b in f["tax_breakdown"]:
                    r = rate_text(b["rate"])
                    rows.append((f"{r}対象（税込）", m(b["taxable_amount"])))
                    rows.append((f"内消費税（{r}）", m(b["tax_amount"])))
                rows.append(("内消費税合計", m(f["tax_amount"])))
            if f["non_taxable_amount"]:
                rows.append(("立替金（非課税）", m(f["non_taxable_amount"])))
            rows.append(("合計" + ("（税込）" if f["tax_basis"] == "inclusive" else ""), m(f["total_amount"])))
            if f["withholding_tax"]:
                rows.append(("源泉徴収税額", m(-f["withholding_tax"])))
                rows.append(("差引お支払額", m(f["total_amount"] - f["withholding_tax"])))
            y -= 12
            for label, value in rows:
                text(330, y, label)
                text(540, y, value, right=True)
                c.line(325, y - 4, W - 50, y - 4)
                y -= 16
            if any(l["tax_rate"] == D("0.08") for l in lines):
                text(50, y - 4, "※は軽減税率（8%）対象品目です。", 9)
            text(50, y - 24, "お振込先: 見本銀行 架空支店 普通 0000000", 9)

        c.setFillColor(grey)
        text(50, 30, "これはテスト用の架空の請求書です。", 8)
        text(W - 50, 30, f"{p + 1} / {len(pages)}", 8, right=True)
        c.setFillColor(black)
        c.showPage()
    c.save()
    return buf.getvalue(), len(pages)


def render(pdf_bytes, dpi=150):
    doc = pdfium.PdfDocument(pdf_bytes)
    return [page.render(scale=dpi / 72).to_pil().convert("RGB") for page in doc]


def add_noise(img, rng, strength):
    noise = Image.frombytes("L", img.size, rng.randbytes(img.width * img.height))
    noise = noise.point(lambda v: 128 + int((v - 128) * strength)).convert(img.mode)
    return ImageChops.add(img, noise, offset=-128)


def as_scan(img, rng, color=False):
    img = img if color else img.convert("L")
    img = img.rotate(rng.uniform(-1.2, 1.2), Image.BICUBIC, fillcolor="white")
    img = img.filter(ImageFilter.GaussianBlur(0.6))
    return add_noise(img, rng, 0.18)


def perspective_coeffs(dst, src):
    """Coefficients mapping output points (dst) back to input points (src)."""
    a = []
    for (x, y), (u, v) in zip(dst, src):
        a.append([x, y, 1, 0, 0, 0, -u * x, -u * y, u])
        a.append([0, 0, 0, x, y, 1, -v * x, -v * y, v])
    for col in range(8):  # Gauss-Jordan
        pivot = max(range(col, 8), key=lambda r: abs(a[r][col]))
        a[col], a[pivot] = a[pivot], a[col]
        for r in range(8):
            if r != col:
                k = a[r][col] / a[col][col]
                a[r] = [p - k * q for p, q in zip(a[r], a[col])]
    return [a[r][8] / a[r][r] for r in range(8)]


def as_photo(img, rng):
    w, h = img.size
    size = (w + 200, h + 200)
    j = lambda: rng.randint(-45, 45)
    src = [(0, 0), (w, 0), (w, h), (0, h)]
    dst = [(100 + j(), 100 + j()), (w + 100 + j(), 100 + j()),
           (w + 100 + j(), h + 100 + j()), (100 + j(), h + 100 + j())]
    k = perspective_coeffs(dst, src)
    warp = lambda im: im.transform(size, Image.PERSPECTIVE, k, Image.BICUBIC)
    desk = Image.new("RGB", size, (92, 72, 55))
    desk.paste(warp(img), (0, 0), warp(Image.new("L", img.size, 255)))
    angle = rng.uniform(0, 2 * math.pi)
    light = Image.linear_gradient("L").rotate(math.degrees(angle)).crop((40, 40, 216, 216))
    light = light.resize(size).point(lambda v: 185 + v * 70 // 255)
    desk = ImageChops.multiply(desk, Image.merge("RGB", [light, light, light.point(lambda v: v * 95 // 100)]))
    return add_noise(desk.filter(ImageFilter.GaussianBlur(0.7)), rng, 0.12)


def main():
    (DATA / "invoices").mkdir(parents=True, exist_ok=True)
    (DATA / "labels").mkdir(exist_ok=True)
    meta, split = [], {"dev": [], "held_out": []}
    for i, spec in enumerate(SPECS, 1):
        rng = random.Random(1000 + i)
        fields, flags, missing = build(i, spec, rng)
        pdf, pages = make_pdf(fields, spec)
        name = f"inv-{i:04d}"
        kind = spec["kind"]
        if kind == "pdf":
            path = DATA / "invoices" / f"{name}.pdf"
            path.write_bytes(pdf)
        elif kind == "photo":
            assert pages == 1
            path = DATA / "invoices" / f"{name}.jpg"
            as_photo(render(pdf)[0], rng).save(path, quality=82)
        else:
            images = [as_scan(p, rng, color=spec.get("seal", False)) for p in render(pdf)]
            if spec.get("image") == "png":
                assert pages == 1
                path = DATA / "invoices" / f"{name}.png"
                images[0].save(path)
            else:  # image-only PDF, no text layer
                path = DATA / "invoices" / f"{name}.pdf"
                images[0].save(path, save_all=True, append_images=images[1:], resolution=150)

        out = dict(fields)
        out["invoice_date"] = fields["invoice_date"].isoformat()
        out["due_date"] = fields["due_date"].isoformat()
        for key in ("subtotal", "tax_amount", "non_taxable_amount", "total_amount", "withholding_tax"):
            out[key] = num(fields[key])
        out["tax_breakdown"] = [{k: num(v) for k, v in b.items()} for b in fields["tax_breakdown"]]
        out["line_items"] = [{k: v if k in ("description", "quantity") else num(v) for k, v in l.items()}
                             for l in fields["line_items"]]
        label = dict(fields=out,
                     expected_flags=[dict(field=a, code=b) for a, b in flags],
                     expected_missing_qualified_items=missing)
        (DATA / "labels" / f"{name}.json").write_text(
            json.dumps(label, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

        split["held_out" if i in HELD_OUT else "dev"].append(name)
        traits = [k for k in ("mixed", "discount", "withholding", "expense", "seal", "fullwidth") if spec.get(k)]
        if spec.get("error"):
            traits.append(f"error_{spec['error']}")
        meta.append(dict(id=name, file=path.name,
                         file_type={"pdf": "text_pdf", "scan": "scan", "photo": "phone_photo"}[kind],
                         pages=pages, layout=spec.get("layout", "standard"), tax_basis=fields["tax_basis"], currency=fields["currency"],
                         qualified="no" if "registration_number" in missing else ("missing_items" if missing else "yes"),
                         date_style=spec.get("date_style", "ja"), traits=";".join(traits)))

    with (DATA / "metadata.csv").open("w", newline="", encoding="utf-8") as fh:
        writer = csv.DictWriter(fh, fieldnames=list(meta[0]))
        writer.writeheader()
        writer.writerows(meta)
    (DATA / "split.json").write_text(json.dumps(split, indent=2) + "\n", encoding="utf-8")
    for row in meta:
        print(row["file"], row["file_type"], row["pages"], row["qualified"], row["traits"])


if __name__ == "__main__":
    main()
