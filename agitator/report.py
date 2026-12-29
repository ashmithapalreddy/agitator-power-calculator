"""PDF report built with ReportLab (charts are drawn natively, no browser needed)."""
import io
from datetime import datetime
from xml.sax.saxutils import escape

from reportlab.graphics.charts.lineplots import LinePlot
from reportlab.graphics.shapes import Drawing, String
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from .engine import ASSUMPTIONS

# The built-in PDF fonts lack Greek letters and some superscripts.
_PLAIN = str.maketrans({"ρ": "rho", "μ": "mu", "π": "pi", "⁵": "^5", "³": "^3", "²": "^2"})


def _text(value) -> str:
    return str(value).translate(_PLAIN)


def _fmt(v) -> str:
    return f"{v:,.6g}" if isinstance(v, (int, float)) else str(v)


def _table(rows, widths, cell):
    data = [[Paragraph(escape(_text(c)), cell) for c in row] for row in rows]
    t = Table(data, colWidths=widths, repeatRows=1)
    t.setStyle(TableStyle([("GRID", (0, 0), (-1, -1), 0.4, colors.grey),
                           ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#dce6f2")),
                           ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    return t


def _chart(title, xs, ys):
    d = Drawing(480, 170)
    pts = [(x, y) for x, y in zip(xs, ys) if y is not None]
    d.add(String(0, 158, _text(title), fontSize=10))
    if len(pts) < 2:
        d.add(String(40, 80, "Not enough data to plot", fontSize=9))
        return d
    lp = LinePlot()
    lp.x, lp.y, lp.width, lp.height = 45, 20, 420, 125
    lp.data = [pts]
    lp.lines[0].strokeColor = colors.HexColor("#1f5fa8")
    d.add(lp)
    return d


def build_pdf(case_name, input_rows, result, sweep) -> bytes:
    buf = io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm, rightMargin=15 * mm,
                            title="Agitator Power Report")
    s = getSampleStyleSheet()
    cell = s["BodyText"].clone("cell", fontSize=8, leading=10)
    story = [Paragraph("Agitator Power Calculation Report", s["Title"]),
             Paragraph(escape(f"Case: {_text(case_name)} | {datetime.now():%d %b %Y %H:%M}"), s["Normal"])]

    def head(t):
        story.extend([Spacer(1, 8), Paragraph(t, s["Heading2"])])

    head("Results")
    if result.complete:
        v = result.values
        story.append(_table([["Quantity", "Value"],
                             ["Agitator power", f"{v['P']:,.1f} W  ({v['P_kW']:.3f} kW)"],
                             ["Estimated motor capacity",
                              f"{v['P_motor']:,.1f} W  ({v['P_motor_kW']:.3f} kW)"]],
                            [60 * mm, 120 * mm], cell))
    else:
        story.append(Paragraph("Power and motor capacity could not be calculated. See warnings.", s["Normal"]))
    head("Inputs")
    story.append(_table([["Parameter", "Value"], *input_rows], [60 * mm, 120 * mm], cell))
    head("Calculation trace")
    story.append(_table([["Quantity", "Equation", "Substitution", "Result"]] +
                        [[t["Quantity"], t["Equation"], t["Substitution"],
                          f"{_fmt(t['Result'])} {t['Unit']}"] for t in result.trace],
                        [38 * mm, 45 * mm, 65 * mm, 32 * mm], cell))
    head("Warnings")
    for w in result.warnings or ["None."]:
        story.append(Paragraph("• " + escape(_text(w)), s["Normal"]))
    head("Assumptions")
    for a in ASSUMPTIONS:
        story.append(Paragraph("• " + escape(_text(a)), s["Normal"]))
    head("Graphs")
    rpm = [r["rpm"] for r in sweep]
    story.append(_chart("Power (kW) vs speed (rpm)", rpm, [r["P_kW"] for r in sweep]))
    story.append(_chart("Reynolds number vs speed (rpm)", rpm, [r["Re"] for r in sweep]))
    story.append(_chart("Power (kW) vs Reynolds number", [r["Re"] for r in sweep],
                        [r["P_kW"] for r in sweep]))
    doc.build(story)
    return buf.getvalue()
