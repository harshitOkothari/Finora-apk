"""Finora PDF statement: charts, tables and a verification seal on the last page."""
import calendar
import datetime as dt
import hashlib
import io
import math
import re
import secrets
from pathlib import Path

from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.shapes import Circle, Drawing, Line, Rect, String
from reportlab.lib.colors import HexColor, white
from reportlab.lib.pagesizes import A4
from reportlab.lib.pdfencrypt import StandardEncryption
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas as rl_canvas
from reportlab.platypus import Flowable, KeepTogether, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

FONTS = Path(__file__).parent / "fonts"      # local_api.init points this at the copy inside the app
INK, ACC, PAPER = HexColor("#111214"), HexColor("#3DD6A5"), HexColor("#F8F8F6")
ACD = HexColor("#0F7B5F")
CARD, LINE, MUTED = HexColor("#FFFFFF"), HexColor("#E8E8E4"), HexColor("#6C7078")
POS, NEG, CORAL = HexColor("#0F7B5F"), HexColor("#C2412D"), HexColor("#C9873F")
CATS = ["Food & Dining", "Shopping", "Travel", "Utilities", "Bills & EMI", "Health", "Entertainment", "Education", "Friends & Family", "Others"]
PAL = [HexColor(h) for h in ("#D9954A", "#C9788F", "#5B8FC7", "#4FA58A", "#C7A64B", "#8CA652", "#C4675C", "#4EA5B0", "#B89B7A", "#A3A7AE")]
KIND = {"stocks": "Stocks", "mf": "Mutual funds", "sip": "SIP", "gold": "Gold", "fd": "FD / Savings", "crypto": "Crypto", "other": "Other"}


def _fonts():
    try:
        pdfmetrics.registerFont(TTFont("FinF", str(FONTS / "DejaVuSans.ttf")))
        pdfmetrics.registerFont(TTFont("FinB", str(FONTS / "DejaVuSans-Bold.ttf")))
        pdfmetrics.registerFontFamily("FinF", normal="FinF", bold="FinB", italic="FinF", boldItalic="FinB")
        return "FinF", "FinB", "₹"
    except Exception:
        return "Helvetica", "Helvetica-Bold", "Rs "


def pdf_name(m, name=""):
    """Transactions_December_2026.pdf"""
    return f"Transactions_{dt.date(int(m[:4]), int(m[5:]), 1).strftime('%B_%Y')}.pdf"


def inr2(v):
    """Indian digit grouping with paise: 1234567.5 -> 12,34,567.50"""
    whole, frac = f"{abs(v):.2f}".split(".")
    if len(whole) > 3:
        head, tail, groups = whole[:-3], whole[-3:], []
        while len(head) > 2:
            groups.insert(0, head[-2:])
            head = head[:-2]
        if head:
            groups.insert(0, head)
        whole = ",".join(groups + [tail])
    return f"{whole}.{frac}"


def inr0(v):
    return inr2(round(v)).rsplit(".", 1)[0]


class Signature(Flowable):
    """A pen-style signature, drawn from the account holder's name (the same name always gives the same signature)."""
    def __init__(self, name, width=62 * mm, height=17 * mm):
        super().__init__()
        self.name, self.width, self.height = name or "Finora", width, height

    def wrap(self, *_):
        return self.width, self.height

    def draw(self):
        import random
        c, w, h = self.canv, self.width, self.height
        rnd = random.Random(int(hashlib.sha1(self.name.encode()).hexdigest()[:8], 16))
        c.saveState()
        c.setStrokeColor(HexColor("#1B2A4A"))
        c.setLineCap(1)
        c.setLineJoin(1)
        c.setLineWidth(1.25)
        p = c.beginPath()
        x, y = 3 * mm, h * 0.42
        p.moveTo(x, y)
        letters = max(4, min(len(self.name), 9))
        step = (w - 14 * mm) / letters
        for i in range(letters):
            amp = rnd.uniform(0.35, 0.95) * h * (0.9 if i == 0 else 0.55)
            p.curveTo(x + step * 0.25, y + amp, x + step * 0.55, y - amp * 0.55, x + step, y + rnd.uniform(-0.1, 0.12) * h)
            x += step
        p.curveTo(x + 4 * mm, y + 3 * mm, x + 8 * mm, y - 3 * mm, w - 2 * mm, h * 0.3)
        c.drawPath(p, stroke=1, fill=0)
        c.setLineWidth(0.9)
        u = c.beginPath()
        u.moveTo(6 * mm, h * 0.14)
        u.curveTo(w * 0.35, h * 0.02, w * 0.65, h * 0.2, w - 6 * mm, h * 0.1)
        c.drawPath(u, stroke=1, fill=0)
        c.restoreState()


class Seal(Flowable):
    """Round 'verified' stamp. Text runs around the ring, the Finora mark sits in the middle."""
    def __init__(self, date_txt, code, size=46 * mm, font="FinB"):
        super().__init__()
        self.d, self.code, self.size, self.font = date_txt, code, size, font
        self.width = self.height = size

    def wrap(self, *_):
        return self.width, self.height

    def _ring(self, c, text, r, size, start, span):
        c.setFont(self.font, size)
        step = span / max(len(text) - 1, 1)
        for i, ch in enumerate(text):
            a = math.radians(start - i * step)
            c.saveState()
            c.translate(r * math.cos(a), r * math.sin(a))
            c.rotate(math.degrees(a) - 90)
            c.drawCentredString(0, 0, ch)
            c.restoreState()

    def draw(self):
        c, R = self.canv, self.size / 2
        c.saveState()
        c.translate(R, R)
        c.rotate(-8)
        c.setStrokeColor(INK)
        c.setFillColor(INK)
        c.circle(0, 0, R, fill=1, stroke=0)
        c.setStrokeColor(ACC)
        c.setLineWidth(1.4)
        c.circle(0, 0, R - 1.6 * mm, fill=0, stroke=1)
        c.setLineWidth(0.5)
        c.circle(0, 0, R - 9.5 * mm, fill=0, stroke=1)
        c.setFillColor(ACC)
        ring = "FINORA  •  VERIFIED STATEMENT  •  "
        self._ring(c, ring, R - 6.2 * mm, 6.4, 90, 360 * (len(ring) - 1) / len(ring))
        c.setFillColor(HexColor("#26272B"))
        c.roundRect(-7 * mm, 1.2 * mm, 14 * mm, 14 * mm, 3.4 * mm, fill=1, stroke=0)
        c.setStrokeColor(HexColor("#F3F3F1"))
        c.setLineWidth(2.0)
        c.setLineCap(1)
        c.line(-2.2 * mm, 3.8 * mm, -2.2 * mm, 12.8 * mm)
        c.line(-2.2 * mm, 12.8 * mm, 3.6 * mm, 12.8 * mm)
        c.line(-2.2 * mm, 8.2 * mm, 2.2 * mm, 8.2 * mm)
        c.setFillColor(ACC)
        c.circle(4.4 * mm, 4.6 * mm, 1.1 * mm, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(self.font, 6.5)
        c.drawCentredString(0, -4.2 * mm, "CERTIFIED")
        c.setFillColor(ACC)
        c.setFont(self.font, 5.6)
        c.drawCentredString(0, -8 * mm, self.d)
        c.restoreState()


class NumberedCanvas(rl_canvas.Canvas):
    """Two-pass canvas so the footer can say 'Page 2 of 3'."""
    def __init__(self, *a, **k):
        super().__init__(*a, **k)
        self._saved = []

    def showPage(self):
        self._saved.append(dict(self.__dict__))
        self._startPage()

    def save(self):
        n = len(self._saved)
        for st in self._saved:
            self.__dict__.update(st)
            self.total_pages = n
            self.draw_footer(n)
            super().showPage()
        super().save()

    def draw_footer(self, n):
        W = A4[0]
        self.setStrokeColor(LINE)
        self.setLineWidth(0.5)
        self.line(18 * mm, 14 * mm, W - 18 * mm, 14 * mm)
        self.setFont(self.footer_font, 7.2)
        self.setFillColor(MUTED)
        self.drawString(18 * mm, 9.5 * mm, self.footer_text)
        self.drawRightString(W - 18 * mm, 9.5 * mm, f"Page {self._pageNumber} of {n}")


def build_pdf(month, s, txns, who, extra, password="", uid=0):
    """Statement of account: ruled ledger with Dr / Cr / running balance, summaries, and a signed, sealed declaration."""
    F, B, R = _fonts()
    first_day = dt.date(int(month[:4]), int(month[5:]), 1)
    last_day = first_day.replace(day=calendar.monthrange(first_day.year, first_day.month)[1])
    period = first_day.strftime("%B %Y")
    W, H = A4
    code = "FIN-" + hashlib.sha1(f"{uid}{month}{dt.date.today()}".encode()).hexdigest()[:8].upper()
    code = f"{code[:8]}-{code[8:]}"
    today_txt = dt.date.today().strftime("%d %b %Y")
    CW = W - 36 * mm
    rows = extra.get("rows", [])
    amt = lambda r: float(r["amount"])
    dr_rows, cr_rows = [r for r in rows if r["type"] == "debit"], [r for r in rows if r["type"] == "credit"]
    tot_dr, tot_cr = sum(amt(r) for r in dr_rows), sum(amt(r) for r in cr_rows)
    net = tot_cr - tot_dr
    bal_txt = lambda v: f"{inr2(v)}&nbsp;{'Cr' if v >= 0 else 'Dr'}"

    def st(name, **k):
        return ParagraphStyle(name, fontName=k.pop("fontName", F), textColor=k.pop("textColor", INK), **k)
    lab, val = st("lab", fontSize=6.8, leading=9, textColor=MUTED), st("val", fontName=B, fontSize=12.5, leading=16)
    cell, cellr = st("cell", fontSize=8, leading=10.4), st("cellr", fontSize=8, leading=10.4, alignment=2)
    small = st("small", fontSize=6.6, leading=8.4, textColor=MUTED)
    body = st("body", fontSize=8.4, leading=12.5)
    DRC, CRC = "#8A2E1F", "#0F6B52"

    def section(title, note=""):
        bar = Drawing(CW, 11)
        bar.add(Rect(0, 1, 3, 9, fillColor=ACD, strokeColor=None))
        bar.add(String(8, 2.6, title.upper(), fontName=B, fontSize=8.6, fillColor=INK))
        if note:
            bar.add(String(CW, 2.8, note, fontName=F, fontSize=7, fillColor=MUTED, textAnchor="end"))
        return [Spacer(1, 12), bar, Spacer(1, 6)]

    def th(txt, right=False):
        return Paragraph(f'<font color="#FFFFFF">{txt}</font>', st("th", fontName=B, fontSize=7.4, leading=9.6, alignment=2 if right else 0))

    def plain(rws, widths, right_cols=()):
        t = Table(rws, colWidths=widths, repeatRows=1)
        cmds = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4.5), ("BOTTOMPADDING", (0, 0), (-1, -1), 4.5),
                ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE), ("LEFTPADDING", (0, 0), (-1, -1), 6), ("RIGHTPADDING", (0, 0), (-1, -1), 6),
                ("BACKGROUND", (0, 0), (-1, 0), INK)]
        t.setStyle(TableStyle(cmds))
        return t

    el = [Spacer(1, 26 * mm)]

    # ---- account details (two columns) and the summary strip
    kv = lambda k, v: [Paragraph(k, lab), Paragraph(v, st("kv", fontName=B, fontSize=8.6, leading=11))]
    det = Table([kv("ACCOUNT HOLDER", who) + kv("STATEMENT NO.", code),
                 kv("PERIOD", f"{first_day.strftime('%d %b %Y')} to {last_day.strftime('%d %b %Y')}") + kv("DATE OF ISSUE", today_txt),
                 kv("CURRENCY", "Indian Rupee (INR)") + kv("ENTRIES", f"{len(rows)}  ({len(dr_rows)} Dr, {len(cr_rows)} Cr)")],
                colWidths=[28 * mm, CW / 2 - 28 * mm, 28 * mm, CW / 2 - 28 * mm])
    det.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                             ("LINEBELOW", (0, 0), (-1, -2), 0.3, LINE), ("BOX", (0, 0), (-1, -1), 0.7, INK), ("BACKGROUND", (0, 0), (-1, -1), CARD),
                             ("LEFTPADDING", (0, 0), (-1, -1), 8)]))
    el.append(det)
    el.append(Spacer(1, 8))
    kp = [[Paragraph(x, lab) for x in ("TOTAL DEBITS (Dr)", "TOTAL CREDITS (Cr)", "NET MOVEMENT (Cr - Dr)", "CLOSING BALANCE")],
          [Paragraph(f'<font color="{DRC}">{R}{inr2(tot_dr)}</font>', val), Paragraph(f'<font color="{CRC}">{R}{inr2(tot_cr)}</font>', val),
           Paragraph(f'<font color="{CRC if net >= 0 else DRC}">{R}{inr2(abs(net))}&nbsp;{"Cr" if net >= 0 else "Dr"}</font>', val), Paragraph(f"{R}{bal_txt(net)}", val)]]
    k = Table(kp, colWidths=[CW / 4] * 4)
    k.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), CARD), ("BOX", (0, 0), (-1, -1), 0.7, INK), ("LINEAFTER", (0, 0), (-2, -1), 0.4, LINE),
                           ("LEFTPADDING", (0, 0), (-1, -1), 9), ("TOPPADDING", (0, 0), (-1, 0), 8), ("BOTTOMPADDING", (0, 1), (-1, 1), 9)]))
    el.append(k)

    # ---- the ledger
    el += section("Ledger", "Dr = money out, Cr = money in")
    wd = [20 * mm, 52 * mm, 26 * mm, 24 * mm, 24 * mm, CW - 146 * mm]
    led = [[th("Date"), th("Particulars"), th("Mode"), th("Dr (Debit)", True), th("Cr (Credit)", True), th("Balance", True)],
           [Paragraph(first_day.strftime("%d-%m-%Y"), cell), Paragraph("<b>Opening balance</b>", cell), "", "", "", Paragraph(bal_txt(0), cellr)]]
    run = 0.0
    for r in rows:
        a = amt(r)
        run += a if r["type"] == "credit" else -a
        who_txt = (r["merchant"] or "").strip()
        part = (f"Sent to {who_txt}" if r["category"] == "Friends & Family" and r["type"] == "debit" and who_txt else who_txt or ("Received" if r["type"] == "credit" else "Payment"))[:38]
        if r.get("share") is not None and abs(r["share"] - a) > 0.005:
            part += f" (your share {R}{inr0(r['share'])})"
        mode = (r["method"] or "").upper() + (f"&nbsp;..{r['last4']}" if r.get("last4") else "")
        d = r["txn_date"][:10]
        led.append([Paragraph(f"{d[8:10]}-{d[5:7]}-{d[:4]}", cell), Paragraph(f"{part}<br/><font size=\"6.4\" color=\"#6C7078\">{r['category'] or ''}</font>", cell), Paragraph(mode, cell),
                    Paragraph(f'<font color="{DRC}">{inr2(a)}</font>' if r["type"] == "debit" else "", cellr), Paragraph(f'<font color="{CRC}">{inr2(a)}</font>' if r["type"] == "credit" else "", cellr),
                    Paragraph(bal_txt(run), cellr)])
    if not rows:
        led.append([Paragraph("", cell), Paragraph("<i>No entries in this period.</i>", cell), "", "", "", ""])
    led.append([Paragraph("", cell), Paragraph("<b>Totals for the period</b>", cell), "", Paragraph(f"<b>{inr2(tot_dr)}</b>", cellr), Paragraph(f"<b>{inr2(tot_cr)}</b>", cellr), Paragraph(f"<b>{bal_txt(net)}</b>", cellr)])
    n = len(led)
    lt = Table(led, colWidths=wd, repeatRows=1)
    cmds = [("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4), ("LEFTPADDING", (0, 0), (-1, -1), 5), ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("BACKGROUND", (0, 0), (-1, 0), INK), ("BOX", (0, 0), (-1, -1), 0.8, INK), ("GRID", (0, 1), (-1, -1), 0.3, LINE),
            ("LINEAFTER", (2, 1), (2, -1), 0.5, HexColor("#C9CBC6")), ("LINEAFTER", (4, 1), (4, -1), 0.5, HexColor("#C9CBC6")), ("LINEAFTER", (3, 1), (3, -1), 0.5, HexColor("#C9CBC6")),
            ("LINEABOVE", (0, n - 1), (-1, n - 1), 1.2, INK), ("LINEBELOW", (0, n - 1), (-1, n - 1), 1.2, INK), ("BACKGROUND", (0, n - 1), (-1, n - 1), HexColor("#EDEDE8")),
            ("BACKGROUND", (0, 1), (-1, 1), HexColor("#F4F4F1"))]
    for i in range(3, n - 1, 2):
        cmds.append(("BACKGROUND", (0, i), (-1, i), HexColor("#F7F7F4")))
    lt.setStyle(TableStyle(cmds))
    el += [lt, Spacer(1, 4), Paragraph("Balance is the running total of this statement, credits minus debits, starting from zero. "
                                      "Amounts are the actual amount paid or received. Dr and Cr follow bank-statement style: Dr is money out, Cr is money in.", small)]

    # ---- analysis (from the same ledger, so every total matches)
    ccol = lambda n: PAL[CATS.index(n) if n in CATS else 9]
    if dr_rows:
        cats = {}
        for r in dr_rows:
            c = cats.setdefault(r["category"] or "Others", [0.0, 0])
            c[0] += amt(r)
            c[1] += 1
        clist = sorted(cats.items(), key=lambda kv_: -kv_[1][0])
        pie = Pie()
        pie.x, pie.y, pie.width, pie.height = 6, 6, 104, 104
        pie.data = [v[0] for _, v in clist]
        pie.slices.strokeColor, pie.slices.strokeWidth = PAPER, 2
        pie.sideLabels = 0
        for i, (nme, _) in enumerate(clist):
            pie.slices[i].fillColor = ccol(nme)
        dd = Drawing(116, 116)
        dd.add(pie)
        dd.add(Circle(58, 58, 28, fillColor=PAPER, strokeColor=None))
        dd.add(String(58, 60, f"{R}{inr0(tot_dr)}", fontName=B, fontSize=7.8, fillColor=INK, textAnchor="middle"))
        dd.add(String(58, 51, "total Dr", fontName=F, fontSize=6.4, fillColor=MUTED, textAnchor="middle"))
        rws = [[th(""), th("Head of account"), th("Entries", True), th("Share", True), th("Dr amount", True)]]
        for nme, (v, c) in clist:
            sw = Drawing(8, 8)
            sw.add(Rect(0, 0, 8, 8, rx=2, ry=2, fillColor=ccol(nme), strokeColor=None))
            rws.append([sw, Paragraph(nme, cell), Paragraph(str(c), cellr), Paragraph(f"{v / tot_dr * 100:.0f}%", cellr), Paragraph(f"{inr2(v)}", cellr)])
        rws.append(["", Paragraph("<b>Total</b>", cell), Paragraph(f"<b>{len(dr_rows)}</b>", cellr), Paragraph("<b>100%</b>", cellr), Paragraph(f"<b>{inr2(tot_dr)}</b>", cellr)])
        at = Table(rws, colWidths=[8 * mm, 50 * mm, 18 * mm, 16 * mm, CW - 44 * mm - 92 * mm], repeatRows=1)
        at.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, 0), INK), ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                                ("LINEBELOW", (0, 0), (-1, -1), 0.35, LINE), ("LINEABOVE", (0, -1), (-1, -1), 1, INK), ("BACKGROUND", (0, -1), (-1, -1), HexColor("#EDEDE8"))]))
        side = Table([[dd, at]], colWidths=[44 * mm, CW - 44 * mm])
        side.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
        el += [KeepTogether(section("Debits by head of account", "same entries as the ledger") + [side])]
        modes = {}
        for r in dr_rows:
            m = (r["method"] or "other").upper()
            c = modes.setdefault(m, [0.0, 0])
            c[0] += amt(r)
            c[1] += 1
        mrows = [[th("Mode of payment"), th("Entries", True), th("Share", True), th("Dr amount", True)]] + [
            [Paragraph(m, cell), Paragraph(str(c), cellr), Paragraph(f"{v / tot_dr * 100:.0f}%", cellr), Paragraph(inr2(v), cellr)] for m, (v, c) in sorted(modes.items(), key=lambda x: -x[1][0])]
        el += [KeepTogether(section("Debits by mode of payment") + [plain(mrows, [70 * mm, 24 * mm, 24 * mm, CW - 118 * mm])])]
        big = sorted(dr_rows, key=amt, reverse=True)[:5]
        brow = [[th("Date"), th("Particulars"), th("Category"), th("Dr amount", True)]] + [
            [Paragraph(f"{r['txn_date'][8:10]}-{r['txn_date'][5:7]}-{r['txn_date'][:4]}", cell), Paragraph((r["merchant"] or "-")[:34], cell), Paragraph(r["category"] or "", cell), Paragraph(inr2(amt(r)), cellr)] for r in big]
        el += [KeepTogether(section("Five largest debits") + [plain(brow, [24 * mm, 66 * mm, 40 * mm, CW - 130 * mm])])]

    cr = [c for c in extra.get("cards", []) if c["kind"] == "credit"]
    if cr:
        rws = [[th("Credit card"), th("Spent this month", True), th("Outstanding", True), th("Available", True), th("Next due", True)]]
        for c in cr:
            rws.append([Paragraph(f"{c['name']} ..{c['last4'] or ''}", cell), Paragraph(inr2(c["month_spent"]), cellr), Paragraph(inr2(c["outstanding"]), cellr),
                        Paragraph(inr2(c["available"]) if c["available"] is not None else "-", cellr), Paragraph(c["due_date"] or "-", cellr)])
        el += [KeepTogether(section("Credit cards") + [plain(rws, [46 * mm, 32 * mm, 32 * mm, 32 * mm, CW - 142 * mm])])]
    ppl = [p for p in extra.get("people", []) if abs(p["balance"]) > 0.5]
    if ppl:
        rws = [[th("Person"), th("Position", True), th("Principal", True), th("Interest", True), th("Total", True)]]
        for p in ppl:
            owes = p["balance"] > 0
            rws.append([Paragraph(p["name"], cell), Paragraph("receivable (Dr)" if owes else "payable (Cr)", cellr), Paragraph(inr2(p["principal"]), cellr),
                        Paragraph(inr2(p["interest"]) if p["interest"] else "-", cellr), Paragraph(f'<b>{inr2(abs(p["balance"]))}</b>', cellr)])
        el += [KeepTogether(section("Personal ledger: lending and splits", "as on " + today_txt) + [plain(rws, [48 * mm, 32 * mm, 32 * mm, 30 * mm, CW - 142 * mm])])]
    inv = extra.get("invest", [])
    if inv:
        ti, tc = sum(i["invested"] for i in inv), sum(i["current"] for i in inv)
        rws = [[th("Holding"), th("Type"), th("Invested", True), th("Current value", True), th("Gain / loss", True)]]
        for i in inv:
            g = i["current"] - i["invested"]
            rws.append([Paragraph(i["name"], cell), Paragraph(KIND.get(i["kind"], i["kind"]), cell), Paragraph(inr2(i["invested"]), cellr), Paragraph(inr2(i["current"]), cellr),
                        Paragraph(f'<font color="{CRC if g >= 0 else DRC}">{"+" if g >= 0 else "-"}{inr2(abs(g))}</font>', cellr)])
        rws.append([Paragraph("<b>Total</b>", cell), "", Paragraph(f"<b>{inr2(ti)}</b>", cellr), Paragraph(f"<b>{inr2(tc)}</b>", cellr), Paragraph(f"<b>{inr2(tc - ti)}</b>", cellr)])
        el += [KeepTogether(section("Investments") + [plain(rws, [48 * mm, 28 * mm, 32 * mm, 34 * mm, CW - 142 * mm])])]

    # ---- declaration, signature and seal
    decl = Paragraph(f"<b>Declaration.</b> I certify that the entries in this statement are a true and fair record of the transactions I made and received "
                     f"between {first_day.strftime('%d %b %Y')} and {last_day.strftime('%d %b %Y')}. Prepared by Finora from the records kept on my phone. "
                     f"This is a personal statement of account, not a bank statement.", st("de", fontSize=8, leading=12))
    sig = Table([[Signature(who)], [Paragraph(f"<b>{who}</b><br/>Account holder  |  Date: {today_txt}", st("sg", fontSize=7.6, leading=11))]], colWidths=[66 * mm])
    sig.setStyle(TableStyle([("LINEBELOW", (0, 0), (0, 0), 0.8, INK), ("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (0, 0), 1)]))
    left = Table([[decl], [Spacer(1, 6)], [sig], [Spacer(1, 4)], [Paragraph(f"Statement no. <b>{code}</b>  |  End of statement", small)]], colWidths=[CW - 54 * mm])
    left.setStyle(TableStyle([("LEFTPADDING", (0, 0), (-1, -1), 0), ("TOPPADDING", (0, 0), (-1, -1), 0), ("BOTTOMPADDING", (0, 0), (-1, -1), 0)]))
    end = Table([[left, Seal(today_txt, code, font=B)]], colWidths=[CW - 52 * mm, 52 * mm])
    end.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "BOTTOM"), ("LINEABOVE", (0, 0), (-1, 0), 0.8, INK), ("TOPPADDING", (0, 0), (-1, -1), 12), ("LEFTPADDING", (0, 0), (0, 0), 0)]))
    el += [Spacer(1, 20), KeepTogether([end])]

    def bg(c):
        c.setFillColor(PAPER)
        c.rect(0, 0, W, H, fill=1, stroke=0)

    def first(c, d):
        bg(c)
        c.setFillColor(INK)
        c.rect(0, H - 38 * mm, W, 38 * mm, fill=1, stroke=0)
        c.setFillColor(ACC)
        c.rect(0, H - 38 * mm, W, 0.9 * mm, fill=1, stroke=0)
        mx, my = 18 * mm, H - 21 * mm
        c.setFillColor(HexColor("#26272B"))
        c.setStrokeColor(HexColor("#3A3B40"))
        c.setLineWidth(0.5)
        c.roundRect(mx, my, 11 * mm, 11 * mm, 3 * mm, fill=1, stroke=1)
        c.setStrokeColor(HexColor("#F3F3F1"))
        c.setLineWidth(1.7)
        c.setLineCap(1)
        c.line(mx + 3.6 * mm, my + 2.8 * mm, mx + 3.6 * mm, my + 8.4 * mm)
        c.line(mx + 3.6 * mm, my + 8.4 * mm, mx + 8.2 * mm, my + 8.4 * mm)
        c.line(mx + 3.6 * mm, my + 5.6 * mm, mx + 7 * mm, my + 5.6 * mm)
        c.setFillColor(ACC)
        c.circle(mx + 8.4 * mm, my + 2.9 * mm, 0.95 * mm, fill=1, stroke=0)
        c.setFillColor(white)
        c.setFont(B, 16)
        c.drawString(33 * mm, H - 17 * mm, "Finora")
        c.setFont(F, 6.8)
        c.setFillColor(ACC)
        c.drawString(33 * mm, H - 21.8 * mm, "PERSONAL ACCOUNT BOOK")
        c.setFillColor(white)
        c.setFont(B, 17)
        c.drawString(18 * mm, H - 32 * mm, "STATEMENT OF ACCOUNT")
        c.setFont(F, 9)
        c.setFillColor(HexColor("#B9BCA9"))
        c.drawRightString(W - 18 * mm, H - 29.5 * mm, "Transactions")
        c.setFillColor(white)
        c.setFont(B, 12)
        c.drawRightString(W - 18 * mm, H - 35 * mm, period)

    def later(c, d):
        bg(c)
        c.setFillColor(INK)
        c.rect(0, H - 11 * mm, W, 11 * mm, fill=1, stroke=0)
        c.setFillColor(ACC)
        c.setFont(B, 8)
        c.drawString(18 * mm, H - 7 * mm, "Finora")
        c.setFillColor(white)
        c.setFont(F, 8)
        c.drawRightString(W - 18 * mm, H - 7 * mm, f"Statement of Account  |  Transactions {period}  |  {who}")

    enc = StandardEncryption(password, ownerPassword=secrets.token_urlsafe(12), canPrint=1, canModify=0, canCopy=0, canAnnotate=0, strength=128) if password else None
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=18 * mm, bottomMargin=20 * mm,
                            title=f"Transactions - {period}", author="Finora", subject=f"Statement of Account {code}", encrypt=enc)

    class Canvas(NumberedCanvas):
        footer_font, footer_text = F, f"Finora  |  Statement of Account  |  {who}  |  {code}  |  Generated {today_txt}"

    doc.build(el, onFirstPage=first, onLaterPages=later, canvasmaker=Canvas)
    return buf.getvalue()
