# Agitator Power Calculator

A Streamlit application that calculates agitator power and estimated motor capacity from impeller geometry, rotational speed and fluid properties. Every result can be traced to its equation and input values.

## Features

- Five built-in impellers: P-4, P-6 (pitched blade), S-4, S-6 (straight blade) and D-6 (disc)
- Add and delete your own impellers
- Tank and baffle inputs shown in the 2D and 3D views
- Unit conversion for dimensions, speed, density and viscosity
- Input validation and engineering warnings
- Automatic or manual viscosity correction factor (fμ)
- Editable reference data
- Graphs of power and Reynolds number
- 2D drawings, 3D impeller model, power surface and power map
- Save, compare, export and reload calculation cases
- PDF and Excel reports
- Tip speed, shaft torque, power per volume and suggested standard motor size

## Installation

Requires Python 3.11 or newer.

```
python -m pip install -r requirements.txt
python -m streamlit run app.py
```

The app opens at http://localhost:8501.

## How to use

1. Choose an impeller and enter the inputs in the sidebar.
2. Read the power, motor capacity, warnings and calculation steps on the **Results** tab.
3. Use the other tabs for graphs, 2D/3D views, saved cases, new impellers and reference data.
4. Download a PDF or Excel report from the **Results** tab.

Saved cases last for the current session. Download them as JSON to keep them.

## Inputs

| Input | Base unit | Other units |
|---|---|---|
| Impeller diameter (D) | m | mm, cm, inch |
| Blade width (W) | m | mm, cm, inch |
| Rotational speed (N) | rpm | rev/s |
| Fluid density (ρ) | kg/m³ | g/cm³ |
| Fluid viscosity (μ) | Pa·s | cP, mPa·s |
| Actual load / maximum load (L) | fraction, default 0.85 | |

## Tank and baffles (optional)

Turn on **Include tank and baffles** to enter tank diameter, liquid height, number of baffles (0 to 12) and baffle width. They appear in the 2D and 3D views, and the tank gives power per volume.

Baffle number and width **do not change the calculated power**. The method assumes 4 baffles, and a warning is shown for a different number, or a width outside 1/12 to 1/10 of the tank diameter.

## Calculation method

With n = N / 60:

| Step | Equation |
|---|---|
| Geometry ratio | R = (W/D) / (W/D standard) |
| Corrected power number | Np = Np standard × R^a |
| Reynolds number | Re = D² × n × ρ / μ |
| Actual power number | Np actual = fμ × Np |
| Agitator power | P = Np actual × ρ × n³ × D⁵ |
| Motor capacity | P motor = P / L |

The exponent a is 1.25 when the standard W/D is 1/5, and 1 otherwise. It can be overridden.

### Impeller data

| Impeller | Type | Standard W/D | Standard Np |
|---|---|---|---|
| P-4 | Pitched blade | 1/5 | 1.37 |
| P-6 | Pitched blade | 1/5 | 1.70 |
| S-4 | Straight blade | 1/6 | 2.96 |
| S-6 | Straight blade | 1/6 | 3.86 |
| D-6 | Disc | 1/5 | 5.46 |

### Viscosity correction factor

fμ is interpolated from a table against Reynolds number. Log-log interpolation is the default; semi-log, linear and smooth (PCHIP) are also available.

- Straight blade data covers Re 1 to 70, and pitched blade data Re 1 to 1000.
- Below the range, fμ must be entered manually.
- Above the range, fμ = 1.0 is assumed and a warning is shown (this can be turned off).
- Disc impellers have no table, so fμ must be entered manually.

## Sample case

P-4, D = 1.47 m, W = 0.305 m, N = 84 rpm, ρ = 1150 kg/m³, μ = 12 Pa·s, L = 0.85

| fμ | Power | Motor capacity |
|---|---|---|
| 1.2 (manual) | 37.283 kW | 43.862 kW |
| 1.2149 (automatic) | 37.746 kW | 44.407 kW |

## Project structure

| Path | Purpose |
|---|---|
| `app.py` | User interface |
| `agitator/engine.py` | Equations, validation and fμ lookup |
| `agitator/database.py` | Impeller and fμ data handling |
| `agitator/units.py` | Unit conversion |
| `agitator/visuals.py` | 2D and 3D views |
| `agitator/report.py` | PDF report |
| `agitator/export.py` | Excel report |
| `data/` | Reference data |
| `tests/` | Automated tests |

## Tests

```
python -m pytest
```

## Limitations

- For educational use only. Do not use it for detailed equipment design without verification and supplier consultation.
- Assumes a Newtonian fluid and a tank with 4 equally spaced baffles.
- Drive losses and start-up torque are not modelled.
- 2D and 3D impeller views are schematic.
- In the Excel report, recalculate in the app if the "fμ check" cell says so. The speed sweep holds fixed values.
