"""Streamlit interface. Run with: streamlit run app.py"""
import json

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

from agitator import visuals
from agitator.database import (CATEGORIES, add_impeller, custom_impellers, delete_impeller,
                               fmu_points, load_fmu, load_impellers)
from agitator.engine import ASSUMPTIONS, METHODS, Inputs, calculate, rpm_sweep
from agitator.export import build_xlsx
from agitator.report import build_pdf
from agitator.units import UNITS, convert, to_base

st.set_page_config(page_title="Agitator Power Calculator", layout="wide")
ss = st.session_state

# Workbook sample case
SAMPLE = {"impeller": "P-4", "D": 1.47, "W": 0.305, "N": 84.0, "rho": 1150.0, "mu": 12.0, "load": 0.85}
QUANTITY = {"D": "length", "W": "length", "N": "speed", "rho": "density", "mu": "viscosity"}
BASE_UNIT = {"length": "m", "speed": "rpm", "density": "kg/m³", "viscosity": "Pa·s"}


def load_case(case, fmu_manual=None):
    if case["impeller"] not in ss.impellers.index:
        ss.notice = f"Impeller '{case['impeller']}' does not exist here. Add it first."
        return
    ss.impeller = case["impeller"]
    for k, q in QUANTITY.items():
        ss[k] = float(case[k])
        ss[f"{k}_unit"] = ss[f"{k}_prev"] = BASE_UNIT[q]
    ss.load = float(case["load"])
    ss.use_manual = fmu_manual is not None
    ss.fmu_manual = float(fmu_manual if fmu_manual is not None else 1.0)


def change_unit(k):
    """Keep the physical quantity the same when the unit is switched."""
    new = ss[f"{k}_unit"]
    ss[k] = convert(ss[k], QUANTITY[k], ss[f"{k}_prev"], new)
    ss[f"{k}_prev"] = new


def refresh_impellers():
    ss.impellers = load_impellers()
    ss.editor_version = ss.get("editor_version", 0) + 1


def add_custom():
    try:
        name = add_impeller(ss.new_name, ss.new_category, ss.new_blades, ss.new_wd, ss.new_np,
                            ss.new_angle)
    except ValueError as e:
        ss.notice = str(e)
        return
    refresh_impellers()
    ss.impeller = name


def remove_custom():
    name = ss.to_delete
    if ss.impeller == name:
        ss.impeller = SAMPLE["impeller"]
    delete_impeller(name)
    refresh_impellers()


if "impellers" not in ss:
    ss.impellers = load_impellers()
    ss.fmu_table = load_fmu()
    ss.cases = {}
    ss.editor_version = 0
    load_case(SAMPLE)

st.title("Agitator Power Calculator")
if "notice" in ss:
    st.error(ss.pop("notice"))

with st.sidebar:
    st.header("Inputs")
    b1, b2 = st.columns(2)
    b1.button("Excel sample", on_click=load_case, args=(SAMPLE,), help="Automatic fμ lookup")
    b2.button("Match Excel", on_click=load_case, args=(SAMPLE, 1.2),
              help="Sample case with the workbook's hand-read fμ = 1.2")
    st.selectbox("Impeller type", list(ss.impellers.index), key="impeller")
    for key, label in [("D", "Impeller diameter"), ("W", "Blade width"), ("N", "Rotational speed"),
                       ("rho", "Fluid density"), ("mu", "Fluid viscosity")]:
        left, right = st.columns([3, 2])
        left.number_input(label, key=key, format="%.6g")
        right.selectbox("Unit", list(UNITS[QUANTITY[key]]), key=f"{key}_unit",
                        on_change=change_unit, args=(key,), label_visibility="hidden")
    st.number_input("Actual load / maximum load", key="load", step=0.01, format="%.2f")

    with st.expander("Viscosity factor options"):
        use_manual = st.checkbox("Enter fμ manually", key="use_manual")
        fmu_manual = st.number_input("Manual fμ", key="fmu_manual", disabled=not use_manual, format="%.4g")
        method = st.selectbox("Interpolation", list(METHODS), format_func=METHODS.get, key="method")
        hold = st.checkbox("Use fμ = 1.0 above table range (with warning)", value=True)

    with st.expander("Tank and baffles (optional)"):
        use_tank = st.checkbox("Include tank and baffles")
        tank_d = st.number_input("Tank diameter (m)", value=3.0, disabled=not use_tank)
        liquid_h = st.number_input("Liquid height (m)", value=3.0, disabled=not use_tank)
        baffle_n = st.number_input("Number of baffles", 0, 12, 4, disabled=not use_tank)
        baffle_w = st.number_input("Baffle width (m)", value=0.25, format="%.3f",
                                   disabled=not use_tank or baffle_n == 0)

tab_results, tab_graphs, tab_visual, tab_cases, tab_imp, tab_params = st.tabs(
    ["Results", "Graphs", "2D / 3D", "Saved cases", "Add impeller", "Parameters"])

with tab_imp:
    st.caption("Saved on this computer in data/custom_impellers.csv. The category decides which "
               "fμ table is used; 'Other' has none, so enter fμ manually.")
    with st.form("new_impeller"):
        st.text_input("Name", key="new_name", placeholder="e.g. P-3")
        st.selectbox("Type", CATEGORIES, key="new_category")
        st.number_input("Number of blades", 1, 24, 4, key="new_blades")
        st.number_input("Standard W/D ratio", value=0.2, format="%.4f", key="new_wd")
        st.number_input("Standard power number (from supplier or literature)", value=1.0,
                        format="%.3f", key="new_np")
        st.number_input("Blade angle from horizontal (degrees, for drawings)", 1.0, 90.0, 45.0,
                        key="new_angle")
        st.form_submit_button("Add impeller", on_click=add_custom)
    mine = custom_impellers()
    if not mine.empty:
        st.dataframe(mine)
        st.selectbox("Custom impeller", list(mine.index), key="to_delete")
        st.button("Delete impeller", on_click=remove_custom)

# Parameters tab is rendered first so edits apply on the same run.
with tab_params:
    st.caption("Edits apply to this session only. The original data is in the data/ folder.")
    edited_imp = st.data_editor(ss.impellers, key=f"imp_editor_{ss.editor_version}",
                                disabled=["category", "blades", "angle"])
    edited_fmu = st.data_editor(ss.fmu_table, key="fmu_editor", num_rows="dynamic", hide_index=True)
    override_exp = st.checkbox("Override geometry exponent (default: 1.25 if standard W/D = 1/5, else 1)")
    exponent = st.number_input("Exponent", value=1.25, disabled=not override_exp)

imp = edited_imp.loc[ss.impeller]
si = {k: to_base(ss[k], QUANTITY[k], ss[f"{k}_unit"]) for k in QUANTITY}
inputs = Inputs(
    impeller=ss.impeller, category=imp["category"], np_standard=float(imp["np_standard"]),
    wd_standard=float(imp["wd_standard"]), load=ss.load, method=method, hold_above_range=hold,
    fmu_manual=fmu_manual if use_manual else None, exponent=exponent if override_exp else None,
    tank_diameter=tank_d if use_tank else None, liquid_height=liquid_h if use_tank else None,
    baffle_count=int(baffle_n) if use_tank else 4,
    baffle_width=baffle_w if use_tank and baffle_n else None, **si)
points = fmu_points(edited_fmu, imp["category"])

try:
    result = calculate(inputs, points)
except ValueError as e:
    with tab_results:
        st.error(str(e))
    st.stop()

edited = (not edited_imp.equals(load_impellers()) or
          not edited_fmu.reset_index(drop=True).equals(load_fmu()))
if edited:
    result.warnings.append("Reference data has been edited and differs from the Excel workbook.")
if ss.impeller in custom_impellers().index:
    result.warnings.append("This is a user-added impeller. Its data is not from the Excel "
                           "workbook; check Np, W/D and whether the fμ table applies.")

input_rows = [["Impeller", f"{inputs.impeller} ({inputs.category})"]]
for key, label in [("D", "Impeller diameter"), ("W", "Blade width"), ("N", "Rotational speed"),
                   ("rho", "Density"), ("mu", "Viscosity")]:
    entered = f"{ss[key]:.6g} {ss[f'{key}_unit']}"
    base = BASE_UNIT[QUANTITY[key]]
    if ss[f"{key}_unit"] != base:
        entered += f" = {si[key]:.6g} {base}"
    input_rows.append([label, entered])
input_rows += [["Load fraction", f"{inputs.load:g}"], ["Standard Np", f"{inputs.np_standard:g}"],
               ["Standard W/D", f"{inputs.wd_standard:.6g}"]]
if use_tank:
    input_rows += [["Tank diameter", f"{tank_d:g} m"], ["Liquid height", f"{liquid_h:g} m"],
                   ["Baffles", f"{inputs.baffle_count}" +
                    (f" × {inputs.baffle_width:g} m wide" if inputs.baffle_width else "")]]

max_rpm = max(inputs.N * 1.5, 10.0)
sweep = rpm_sweep(inputs, points, np.linspace(max_rpm / 200, max_rpm, 200))

with tab_results:
    v = result.values
    if result.complete:
        c1, c2, c3 = st.columns(3)
        c1.metric("Agitator power", f"{v['P_kW']:.3f} kW", f"{v['P']:,.0f} W", delta_color="off")
        c2.metric("Estimated motor capacity", f"{v['P_motor_kW']:.3f} kW",
                  f"{v['P_motor']:,.0f} W", delta_color="off")
        motor = v["standard_motor_kW"]
        c3.metric("Next standard motor", f"{motor:g} kW" if motor else "Above 315 kW")
        st.caption("The standard motor size is a convenience from the IEC series, "
                   "not part of the Excel method. Confirm with a supplier.")
    else:
        st.error("Power could not be calculated. See the warnings below.")
    st.subheader("Engineering warnings")
    for w in result.warnings:
        st.warning(w)
    if not result.warnings:
        st.success("No warnings.")
    st.subheader("Inputs")
    st.table(pd.DataFrame(input_rows, columns=["Parameter", "Value"]).set_index("Parameter"))
    st.subheader("Calculation trace")
    trace = pd.DataFrame(result.trace)
    trace["Result"] = trace["Result"].map(lambda x: f"{x:,.6g}")
    st.dataframe(trace, hide_index=True, width="stretch")
    with st.expander("Assumptions"):
        for a in ASSUMPTIONS:
            st.markdown(f"- {a}")
    name = st.text_input("Case name", value=f"Case {len(ss.cases) + 1}")
    c1, c2, c3 = st.columns(3)
    if c1.button("Save case"):
        ss.cases[name] = {
            "inputs": {"impeller": inputs.impeller, "load": inputs.load, **si},
            "fmu_manual": inputs.fmu_manual,
            "summary": {"Impeller": inputs.impeller, **si, "Baffles": inputs.baffle_count,
                        "Baffle width (m)": inputs.baffle_width, "Re": v["Re"], "fμ": v.get("fmu"),
                        "Np actual": v.get("Np_actual"), "Power kW": v.get("P_kW"),
                        "Motor kW": v.get("P_motor_kW")}}
        st.success(f"Saved '{name}'.")
    c2.download_button("Download PDF report", build_pdf(name, input_rows, result, sweep),
                       file_name="agitator_report.pdf", mime="application/pdf")
    c3.download_button("Download Excel", build_xlsx(name, inputs, result, points, sweep),
                       file_name="agitator_report.xlsx",
                       mime="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet")

with tab_graphs:
    df = pd.DataFrame(sweep)
    if inputs.fmu_manual is not None:
        st.info("Graphs hold your manual fμ constant at all speeds.")
    elif df["P_kW"].isna().any():
        st.info("Gaps mean fμ is not available at those speeds.")

    def plot(x, y, xlabel, ylabel, point, log_x=False):
        fig = go.Figure(go.Scatter(x=df[x], y=df[y], mode="lines", name=ylabel, connectgaps=False))
        if point[1] is not None:
            fig.add_scatter(x=[point[0]], y=[point[1]], mode="markers",
                            marker_size=11, name="Current case")
        fig.update_layout(title=f"{ylabel} vs {xlabel}", xaxis_title=xlabel, yaxis_title=ylabel)
        if log_x:
            fig.update_xaxes(type="log")
        st.plotly_chart(fig)

    plot("rpm", "P_kW", "Speed (rpm)", "Power (kW)", (inputs.N, v.get("P_kW")))
    plot("rpm", "Re", "Speed (rpm)", "Reynolds number", (inputs.N, v["Re"]))
    plot("Re", "P_kW", "Reynolds number", "Power (kW)", (v["Re"], v.get("P_kW")), log_x=True)

with tab_visual:
    geometry = (inputs.category, inputs.D, inputs.W, int(imp["blades"]), float(imp["angle"]),
                inputs.tank_diameter, inputs.liquid_height,
                inputs.baffle_count, inputs.baffle_width)
    st.caption("Schematic views. Turn on 'Include tank and baffles' in the sidebar to show them.")
    st.plotly_chart(visuals.impeller_3d(*geometry))
    st.plotly_chart(visuals.impeller_2d(*geometry))
    rpm_axis, mu_axis, grid = visuals.power_grid(inputs, points)
    if np.isnan(grid).all():
        st.info("The power surface needs fμ data or a manual fμ.")
    else:
        if inputs.fmu_manual is not None:
            st.info("The surface holds your manual fμ constant.")
        st.plotly_chart(visuals.surface_3d(rpm_axis, mu_axis, grid, inputs, v.get("P_kW")))
        st.plotly_chart(visuals.contour_2d(rpm_axis, mu_axis, grid, inputs))

with tab_cases:
    upload = st.file_uploader("Load saved cases (JSON)", type="json")
    if upload is not None and ss.get("loaded_file") != upload.file_id:
        try:
            data = json.load(upload)
            assert all({"inputs", "summary", "fmu_manual"} <= set(c) for c in data.values())
            ss.cases.update(data)
            ss.loaded_file = upload.file_id
        except (ValueError, AssertionError, AttributeError, TypeError):
            st.error("This is not a saved-cases file.")
    if not ss.cases:
        st.info("No saved cases yet. Use 'Save case' on the Results tab.")
    else:
        table = pd.DataFrame({k: c["summary"] for k, c in ss.cases.items()}).T
        st.dataframe(table.rename(columns={"D": "D (m)", "W": "W (m)", "N": "N (rpm)",
                                           "rho": "ρ (kg/m³)", "mu": "μ (Pa·s)"}))
        fig = go.Figure([go.Bar(name=label, x=list(table.index), y=table[label])
                         for label in ("Power kW", "Motor kW")])
        fig.update_layout(barmode="group", yaxis_title="kW")
        st.plotly_chart(fig)
        chosen = st.selectbox("Case", list(ss.cases))
        c1, c2, c3 = st.columns(3)
        c1.button("Load into inputs", on_click=load_case,
                  args=(ss.cases[chosen]["inputs"], ss.cases[chosen]["fmu_manual"]))
        c2.button("Delete", on_click=ss.cases.pop, args=(chosen, None))
        c3.download_button("Download all (JSON)", json.dumps(ss.cases, indent=2),
                           file_name="agitator_cases.json", mime="application/json")
