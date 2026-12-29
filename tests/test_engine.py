import math
from dataclasses import replace

import pytest

from agitator.database import fmu_points, load_fmu, load_impellers
from agitator.engine import Inputs, calculate, lookup_fmu
from agitator.units import convert, to_base

PITCHED = fmu_points(load_fmu(), "Pitched blade")
STRAIGHT = fmu_points(load_fmu(), "Straight blade")
SAMPLE = Inputs("P-4", "Pitched blade", D=1.47, W=0.305, N=84, rho=1150, mu=12,
                np_standard=1.37, wd_standard=0.2, load=0.85, fmu_manual=1.2)


def test_reproduces_excel_workbook():
    v = calculate(SAMPLE, PITCHED).values
    expected = {"Np": 1.434370032996289, "Re": 289.92074999999994, "Np_actual": 1.7212440395955466,
                "P": 37283.01885510778, "P_kW": 37.283018855107784,
                "P_motor": 43862.37512365622, "P_motor_kW": 43.862375123656214}
    for key, value in expected.items():
        assert v[key] == pytest.approx(value, rel=1e-12), key


def test_automatic_lookup_sample():
    v = calculate(replace(SAMPLE, fmu_manual=None), PITCHED).values
    assert v["fmu"] == pytest.approx(1.21491, abs=1e-4)


@pytest.mark.parametrize("method", ["log-log", "semi-log", "linear", "pchip"])
def test_interpolation_hits_table_points(method):
    for points in (PITCHED, STRAIGHT):
        for re, fmu in points:
            assert lookup_fmu(re, points, method)[0] == pytest.approx(fmu)


def test_no_silent_extrapolation():
    fmu, _, warning = lookup_fmu(0.5, PITCHED)
    assert fmu is None and warning
    fmu, _, warning = lookup_fmu(5000, PITCHED)
    assert fmu == 1.0 and "ASSUMED" in warning
    assert lookup_fmu(5000, PITCHED, hold_above_range=False)[0] is None


def test_disc_has_no_table():
    d6 = load_impellers().loc["D-6"]
    r = calculate(replace(SAMPLE, impeller="D-6", category="Disc type", fmu_manual=None,
                          np_standard=d6.np_standard), [])
    assert not r.complete and "P" not in r.values and r.warnings


def test_straight_blade_uses_exponent_one():
    r = calculate(replace(SAMPLE, wd_standard=1 / 6, np_standard=2.96), STRAIGHT)
    assert r.values["Np"] == pytest.approx(2.96 * (0.305 / 1.47) * 6)


@pytest.mark.parametrize("change", [{"D": 0}, {"W": -1}, {"N": 0}, {"rho": math.nan}, {"mu": 0},
                                    {"load": 0}, {"load": 1.01}, {"fmu_manual": 0}])
def test_rejects_bad_inputs(change):
    with pytest.raises(ValueError):
        calculate(replace(SAMPLE, **change), PITCHED)


def test_units():
    assert to_base(1470, "length", "mm") == pytest.approx(1.47)
    assert to_base(1.15, "density", "g/cm³") == pytest.approx(1150)
    assert to_base(12000, "viscosity", "cP") == pytest.approx(12)
    assert convert(84, "speed", "rpm", "rev/s") == pytest.approx(1.4)


def test_add_and_delete_impeller(tmp_path, monkeypatch):
    from agitator import database
    monkeypatch.setattr(database, "CUSTOM_FILE", tmp_path / "custom.csv")
    database.add_impeller("P-3", "Pitched blade", 3, 0.2, 1.1, 45)
    assert database.load_impellers().loc["P-3", "np_standard"] == 1.1
    for bad in ["P-3", "p-4", "", "=1+1"]:
        with pytest.raises(ValueError):
            database.add_impeller(bad, "Pitched blade", 3, 0.2, 1.1, 45)
    database.delete_impeller("P-3")
    assert "P-3" not in database.load_impellers().index


def test_baffles_warn_but_do_not_change_power():
    a = calculate(SAMPLE, PITCHED)
    b = calculate(replace(SAMPLE, baffle_count=2, baffle_width=0.5, tank_diameter=3,
                          liquid_height=3), PITCHED)
    assert a.values["P"] == b.values["P"]
    assert not a.warnings[1:] and len(b.warnings) == len(a.warnings) + 2
    with pytest.raises(ValueError):
        calculate(replace(SAMPLE, baffle_width=1.6, tank_diameter=3), PITCHED)
