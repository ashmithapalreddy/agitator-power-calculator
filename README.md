# Agitator Power Calculator

## Run
    pip install -r requirements.txt
    streamlit run app.py
Tests: `python -m pytest`

## Layout
- `agitator/engine.py` equations, validation, fμ lookup
- `agitator/database.py`, `data/*.csv` reference data
- `agitator/units.py` unit conversion
- `agitator/report.py` PDF report
- `app.py` user interface

## Validation against the Excel workbook (P-4, D 1.47 m, W 0.305 m, 84 rpm, 1150 kg/m³, 12 Pa·s)
| Case | fμ | Power | Motor |
|---|---|---|---|
| Workbook (fμ read by hand) | 1.2 | 37.283 kW | 43.862 kW |
| App, "Match Excel" button | 1.2 | 37.283 kW | 43.862 kW |
| App, automatic log-log lookup | 1.2149 | 37.746 kW | 44.407 kW |

## Questions to confirm with the client
1. Which fμ method is official? The workbook asks for a manual graph reading; log-log interpolation
   follows the chart's log axes but is our choice.
2. Should the 1.25 geometry exponent apply to D-6? The workbook rule keys on W/D = 1/5, which includes it.
3. D-6 has no fμ table. Can they supply one? Until then it needs a manual fμ.
4. Is fμ = 1.0 acceptable above the table range (Re > 70 straight, Re > 1000 pitched)?

## Disclaimer
The source method is for educational purposes only, not detailed equipment design without
verification and supplier consultation.

## Added features
- **Add impeller** tab: user-defined impellers, saved in `data/custom_impellers.csv`.
- **Download Excel**: the Calculation sheet has live formulas. The fμ formula is tied to one table
  interval; the "fμ check" cell says when to recalculate in the app. The speed sweep is values only.
- **2D / 3D** tab: schematic impeller views, power surface and power map.

Reference method: MyEngineeringTools.com agitator power calculator workbook (educational use).
