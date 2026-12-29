"""Excel export. The Calculation sheet uses live formulas so results stay traceable."""
import io

from openpyxl import Workbook
from openpyxl.chart import Reference, ScatterChart, Series
from openpyxl.styles import Alignment, Font, PatternFill

from .engine import ASSUMPTIONS

BOLD = Font(bold=True)
HEAD = PatternFill("solid", fgColor="DCE6F2")
INPUT = PatternFill("solid", fgColor="FFF2CC")


def _text(cell, value):
    """Write user-supplied text so it can never be read as a formula."""
    cell.value = str(value)
    cell.data_type = "s"


def _header(ws, values):
    ws.append(values)
    for c in ws[ws.max_row]:
        c.font, c.fill = BOLD, HEAD


def _widths(ws, widths):
    for letter, width in zip("ABCDE", widths):
        ws.column_dimensions[letter].width = width


def _fmu_formula(inp, result, points):
    """Return (fmu cell content, validity check formula or text). {Re} is the Re cell."""
    fmu = result.values.get("fmu")
    if fmu is None:
        return None, "fμ unavailable: power not calculated"
    if inp.fmu_manual is not None:
        return inp.fmu_manual, "Manual value"
    re = result.values["Re"]
    last = len(points) + 1
    if re > points[-1][0] * (1 + 1e-9):
        return fmu, f'=IF({{Re}}>fmu!A{last},"Held at 1.0 above table (assumed)","RECHECK IN APP")'
    i = max(k for k in range(len(points) - 1) if points[k][0] <= re * (1 + 1e-9))
    r1, r2 = i + 2, i + 3
    x1, x2, y1, y2 = f"fmu!A{r1}", f"fmu!A{r2}", f"fmu!B{r1}", f"fmu!B{r2}"
    check = f'=IF(AND({{Re}}>={x1},{{Re}}<={x2}),"OK","RECHECK IN APP: Re left this table interval")'
    if inp.method == "log-log":
        return (f"=EXP(LN({y1})+(LN({{Re}})-LN({x1}))*(LN({y2})-LN({y1}))/(LN({x2})-LN({x1})))",
                check)
    if inp.method == "semi-log":
        return f"={y1}+(LN({{Re}})-LN({x1}))*({y2}-{y1})/(LN({x2})-LN({x1}))", check
    if inp.method == "linear":
        return f"={y1}+({{Re}}-{x1})*({y2}-{y1})/({x2}-{x1})", check
    return fmu, "Fixed value from smooth (PCHIP) curve: does not update in Excel"


def build_xlsx(case_name, inp, result, points, sweep) -> bytes:
    wb = Workbook()
    ws = wb.active
    ws.title = "Calculation"
    cells = {}

    def row(key, label, content, unit="", is_input=False, fmt="#,##0.000000"):
        ws.append([label, None, unit])
        r = ws.max_row
        c = ws.cell(r, 2)
        if isinstance(content, str) and content.startswith("="):
            c.value = content.format(**cells)
        else:
            c.value = content
        c.number_format = fmt
        if is_input:
            c.fill = INPUT
        cells[key] = f"B{r}"

    _header(ws, ["Quantity", "Value", "Unit"])
    ws.append(["Case"])
    _text(ws.cell(ws.max_row, 2), case_name)
    ws.append(["Impeller"])
    _text(ws.cell(ws.max_row, 2), f"{inp.impeller} ({inp.category})")
    ws.append(["Yellow cells are inputs (SI units)."])
    for key, label, value, unit in [
            ("D", "Impeller diameter", inp.D, "m"), ("W", "Blade width", inp.W, "m"),
            ("N", "Rotational speed", inp.N, "rpm"), ("rho", "Density", inp.rho, "kg/m³"),
            ("mu", "Viscosity", inp.mu, "Pa·s"), ("load", "Load fraction", inp.load, ""),
            ("nps", "Standard Np", inp.np_standard, ""), ("wds", "Standard W/D", inp.wd_standard, "")]:
        row(key, label, value, unit, True, "General")
    if inp.tank_diameter:
        ws.append(["Number of baffles (not used in power)", inp.baffle_count])
        if inp.baffle_width:
            ws.append(["Baffle width (not used in power)", inp.baffle_width, "m"])
    ws.append([])
    _header(ws, ["Calculation", "Value", "Unit"])
    row("n", "Speed n = N/60", "={N}/60", "rev/s")
    row("wd", "Actual W/D", "={W}/{D}")
    row("R", "Geometry ratio R", "={wd}/{wds}")
    row("a", "Geometry exponent",
        inp.exponent if inp.exponent is not None else "=IF(ABS({wds}-0.2)<0.000001,1.25,1)")
    row("Np", "Corrected power number", "={nps}*{R}^{a}")
    row("Re", "Reynolds number", "={D}^2*{n}*{rho}/{mu}")
    fmu, check = _fmu_formula(inp, result, points)
    if fmu is not None:
        row("fmu", "Viscosity power factor fμ", fmu)
        row("check", "fμ check", check)
        row("npa", "Actual power number", "={fmu}*{Np}")
        row("P", "Agitator power", "={npa}*{rho}*{n}^3*{D}^5", "W")
        row("PkW", "Agitator power", "={P}/1000", "kW")
        row("PM", "Motor capacity", "={P}/{load}", "W")
        row("PMkW", "Motor capacity", "={PM}/1000", "kW")
        row("tip", "Tip speed", "=PI()*{D}*{n}", "m/s")
        row("T", "Shaft torque", "={P}/(2*PI()*{n})", "N·m")
        if inp.tank_diameter and inp.liquid_height:
            row("dt", "Tank diameter", inp.tank_diameter, "m", True)
            row("H", "Liquid height", inp.liquid_height, "m", True)
            row("PV", "Power per volume", "={P}/(PI()*{dt}^2*{H}/4)", "W/m³")
    else:
        ws.append([check])
    _widths(ws, [32, 42, 10])
    for r in ws.iter_rows(min_col=2, max_col=2):
        r[0].alignment = Alignment(horizontal="right")

    t = wb.create_sheet("fmu")
    _header(t, ["Re", "fmu"])
    for point in points:
        t.append(list(point))

    s = wb.create_sheet("Speed sweep")
    _header(s, ["Speed (rpm)", "Reynolds number", "Power (kW)", "Motor (kW)"])
    for p in sweep:
        s.append([p["rpm"], p["Re"], p["P_kW"], p["P_motor_kW"]])
    _widths(s, [14, 18, 14, 14])
    last = s.max_row
    for col, title, anchor in [(3, "Power (kW) vs speed", "F2"), (2, "Reynolds number vs speed", "F18")]:
        chart = ScatterChart()
        chart.title, chart.x_axis.title, chart.legend = title, "rpm", None
        chart.x_axis.delete = chart.y_axis.delete = False
        series = Series(Reference(s, min_col=col, min_row=2, max_row=last),
                        Reference(s, min_col=1, min_row=2, max_row=last))
        series.marker.symbol = "none"
        chart.series.append(series)
        s.add_chart(chart, anchor)

    n = wb.create_sheet("Notes")
    _header(n, ["Warnings and assumptions"])
    for note in result.warnings + ASSUMPTIONS + [
            "The speed sweep holds values calculated by the app (not formulas)."]:
        n.append([None])
        _text(n.cell(n.max_row, 1), note)
        n.cell(n.max_row, 1).alignment = Alignment(wrap_text=True, vertical="top")
    n.column_dimensions["A"].width = 100

    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
