"""Calculation engine. All inputs are in SI units (speed in rpm).

Every number produced is recorded in Result.trace with its equation and the
values substituted into it, so it can be checked by hand.
"""
import math
from dataclasses import dataclass, field

import numpy as np
from scipy.interpolate import PchipInterpolator

METHODS = {
    "log-log": "Log-log linear (matches the workbook chart axes)",
    "semi-log": "Linear in fμ against log(Re)",
    "linear": "Linear",
    "pchip": "Smooth curve on log-log (PCHIP)",
}

# Standard motor ratings in kW (IEC preferred series). Not part of the Excel method.
STANDARD_MOTORS_KW = [0.37, 0.55, 0.75, 1.1, 1.5, 2.2, 3, 4, 5.5, 7.5, 11, 15, 18.5, 22,
                      30, 37, 45, 55, 75, 90, 110, 132, 160, 200, 250, 315]


@dataclass
class Inputs:
    impeller: str
    category: str
    D: float               # m
    W: float               # m
    N: float               # rpm
    rho: float             # kg/m3
    mu: float              # Pa.s
    np_standard: float
    wd_standard: float
    load: float = 0.85
    fmu_manual: float | None = None
    method: str = "log-log"
    hold_above_range: bool = True
    exponent: float | None = None      # None = Excel rule
    tank_diameter: float | None = None
    liquid_height: float | None = None
    baffle_count: int = 4              # drawings and warnings only
    baffle_width: float | None = None  # m; does not enter the power equations


@dataclass
class Result:
    values: dict = field(default_factory=dict)
    trace: list = field(default_factory=list)
    warnings: list = field(default_factory=list)
    complete: bool = False

    def step(self, key, name, equation, substitution, value, unit=""):
        self.values[key] = value
        self.trace.append({"Quantity": name, "Equation": equation,
                           "Substitution": substitution, "Result": value, "Unit": unit})


def validate(inp: Inputs) -> list[str]:
    errors = []
    positive = {"Impeller diameter": inp.D, "Blade width": inp.W, "Rotational speed": inp.N,
                "Density": inp.rho, "Viscosity": inp.mu,
                "Standard power number": inp.np_standard, "Standard W/D": inp.wd_standard}
    optional = {"Manual fμ": inp.fmu_manual, "Geometry exponent": inp.exponent,
                "Tank diameter": inp.tank_diameter, "Liquid height": inp.liquid_height}
    if inp.baffle_count and inp.baffle_width is not None:
        optional["Baffle width"] = inp.baffle_width
    positive.update({k: v for k, v in optional.items() if v is not None})
    for name, v in positive.items():
        if v is None or not math.isfinite(v) or v <= 0:
            errors.append(f"{name} must be greater than zero.")
    if inp.load is None or not 0 < inp.load <= 1:
        errors.append("Load fraction must be greater than 0 and at most 1.")
    if inp.baffle_count < 0:
        errors.append("Number of baffles cannot be negative.")
    if (inp.baffle_count and inp.baffle_width and inp.tank_diameter
            and inp.baffle_width >= inp.tank_diameter / 2):
        errors.append("Baffle width must be less than the tank radius.")
    if inp.method not in METHODS:
        errors.append(f"Unknown interpolation method: {inp.method}")
    return errors


def lookup_fmu(re: float, points, method="log-log", hold_above_range=True):
    """Return (fmu or None, explanation, warning or None). Never extrapolates silently."""
    if len(points) < 2:
        return None, "no table", "No fμ reference data for this impeller category."
    res, fs = (np.array(a, dtype=float) for a in zip(*points))
    if np.any(res <= 0) or np.any(fs <= 0) or np.any(np.diff(res) <= 0):
        return None, "invalid table", "The fμ table needs positive values and unique Re values."
    lo, hi = res[0], res[-1]
    if re < lo and not math.isclose(re, lo):
        return (None, "below table",
                f"Re = {re:.3g} is below the table minimum ({lo:g}). No extrapolation is done; "
                "enter fμ manually from a validated source.")
    if re > hi and not math.isclose(re, hi):
        if hold_above_range and math.isclose(fs[-1], 1.0):
            return (1.0, f"held at 1.0 above Re = {hi:g}",
                    f"Re = {re:.4g} is above the table maximum ({hi:g}). fμ = 1.0 is ASSUMED "
                    "(the table has reached 1.0 at its last point).")
        return (None, "above table",
                f"Re = {re:.4g} is above the table maximum ({hi:g}). Enter fμ manually.")
    re = float(min(max(re, lo), hi))
    i = int(min(np.searchsorted(res, re, side="right") - 1, len(res) - 2))
    between = f"between Re {res[i]:g} (fμ {fs[i]:g}) and Re {res[i+1]:g} (fμ {fs[i+1]:g})"
    if method == "linear":
        f = np.interp(re, res, fs)
    elif method == "semi-log":
        f = np.interp(math.log(re), np.log(res), fs)
    elif method == "pchip":
        f = math.exp(PchipInterpolator(np.log(res), np.log(fs))(math.log(re)))
    else:
        f = math.exp(np.interp(math.log(re), np.log(res), np.log(fs)))
    return float(f), f"{method} interpolation {between}", None


def calculate(inp: Inputs, points) -> Result:
    """Run the full sequence. Raises ValueError for invalid inputs."""
    errors = validate(inp)
    if errors:
        raise ValueError(" ".join(errors))
    r = Result()
    n = inp.N / 60
    r.step("n", "Rotational speed", "n = N / 60", f"{inp.N:g} / 60", n, "rev/s")

    wd = inp.W / inp.D
    r.step("wd", "Actual W/D", "W / D", f"{inp.W:g} / {inp.D:g}", wd)
    ratio = wd / inp.wd_standard
    r.step("R", "Geometry ratio R", "(W/D actual) / (W/D standard)",
           f"{wd:.6g} / {inp.wd_standard:.6g}", ratio)
    exp = inp.exponent
    if exp is None:
        exp = 1.25 if math.isclose(inp.wd_standard, 0.2) else 1.0
    np_geo = inp.np_standard * ratio ** exp
    r.step("Np", "Corrected power number", "Np = Np_std × R^a",
           f"{inp.np_standard:g} × {ratio:.6g}^{exp:g}", np_geo)

    re = inp.D ** 2 * n * inp.rho / inp.mu
    r.step("Re", "Reynolds number", "Re = D² × n × ρ / μ",
           f"{inp.D:g}² × {n:.6g} × {inp.rho:g} / {inp.mu:g}", re)

    if inp.category == "Disc type" and math.isclose(exp, 1.25):
        r.warnings.append("The workbook rule applies exponent 1.25 to any standard W/D of 1/5, "
                          "which includes the disc impeller. Confirm this with the client.")
    if inp.W >= inp.D:
        r.warnings.append("Blade width is not smaller than the impeller diameter. Check inputs.")
    if not 0.5 <= ratio <= 2:
        r.warnings.append(f"W/D is {ratio:.2f} times the standard value; the geometry correction "
                          "may not be reliable that far from standard.")

    if inp.baffle_count != 4:
        r.warnings.append(f"The method assumes 4 baffles, but {inp.baffle_count} are entered. "
                          "The calculated power does NOT account for this.")
    if inp.baffle_count and inp.baffle_width and inp.tank_diameter:
        share = inp.baffle_width / inp.tank_diameter
        if not 1 / 12 - 1e-3 <= share <= 1 / 10 + 1e-3:
            r.warnings.append(f"Baffle width is {share:.3f} × tank diameter; common practice is "
                              "1/12 to 1/10. The calculated power does NOT account for this.")

    if inp.fmu_manual is not None:
        fmu, how = inp.fmu_manual, "manual entry"
        r.warnings.append(f"fμ = {fmu:g} was entered manually and is not from the table lookup.")
    else:
        fmu, how, warning = lookup_fmu(re, points, inp.method, inp.hold_above_range)
        if warning:
            r.warnings.append(warning)
    if fmu is None:
        r.warnings.append("Power and motor capacity were NOT calculated because fμ is unavailable.")
        return r
    r.step("fmu", "Viscosity power factor", "fμ (table or manual)", how, fmu)

    np_act = fmu * np_geo
    r.step("Np_actual", "Actual power number", "Np_act = fμ × Np", f"{fmu:.6g} × {np_geo:.6g}", np_act)
    p = np_act * inp.rho * n ** 3 * inp.D ** 5
    r.step("P", "Agitator power", "P = Np_act × ρ × n³ × D⁵",
           f"{np_act:.6g} × {inp.rho:g} × {n:.6g}³ × {inp.D:g}⁵", p, "W")
    r.step("P_kW", "Agitator power", "P / 1000", f"{p:.6g} / 1000", p / 1000, "kW")
    pm = p / inp.load
    r.step("P_motor", "Estimated motor capacity", "P_motor = P / L", f"{p:.6g} / {inp.load:g}", pm, "W")
    r.step("P_motor_kW", "Estimated motor capacity", "P_motor / 1000", f"{pm:.6g} / 1000", pm / 1000, "kW")

    r.step("tip_speed", "Tip speed", "π × D × n", f"π × {inp.D:g} × {n:.6g}", math.pi * inp.D * n, "m/s")
    r.step("torque", "Shaft torque", "T = P / (2π n)", f"{p:.6g} / (2π × {n:.6g})",
           p / (2 * math.pi * n), "N·m")
    if inp.tank_diameter and inp.liquid_height:
        vol = math.pi * inp.tank_diameter ** 2 * inp.liquid_height / 4
        r.step("V", "Liquid volume", "π × D_tank² × H / 4",
               f"π × {inp.tank_diameter:g}² × {inp.liquid_height:g} / 4", vol, "m³")
        r.step("PV", "Power per volume", "P / V", f"{p:.6g} / {vol:.6g}", p / vol, "W/m³")
        if inp.D >= inp.tank_diameter:
            r.warnings.append("Impeller diameter is not smaller than the tank diameter.")

    motor = next((m for m in STANDARD_MOTORS_KW if m >= pm / 1000), None)
    r.values["standard_motor_kW"] = motor
    r.complete = True
    return r


def rpm_sweep(inp: Inputs, points, rpm_values):
    """Re and power over a range of speeds. Unavailable points are None."""
    from dataclasses import replace

    rows = []
    for rpm in rpm_values:
        res = calculate(replace(inp, N=float(rpm)), points)
        rows.append({"rpm": float(rpm), "Re": res.values["Re"], "P_kW": res.values.get("P_kW"),
                     "P_motor_kW": res.values.get("P_motor_kW")})
    return rows


ASSUMPTIONS = [
    "Tank has 4 equally spaced baffles, running the height of the tank.",
    "Baffle number and width are used for drawings and warnings only; they do not change power.",
    "Fluid is Newtonian with constant density and viscosity.",
    "Motor capacity = agitator power / load fraction. Gearbox, seal and drive losses and "
    "start-up torque are not separately modelled.",
    "Educational method (from the reference workbook): do not use for detailed design without "
    "verification and supplier consultation.",
]
