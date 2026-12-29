"""Unit conversion. Each factor converts the unit to the engine's base unit."""

UNITS = {
    "length": {"m": 1.0, "mm": 0.001, "cm": 0.01, "inch": 0.0254},
    "speed": {"rpm": 1.0, "rev/s": 60.0},                  # base: rpm
    "density": {"kg/m³": 1.0, "g/cm³": 1000.0},
    "viscosity": {"Pa·s": 1.0, "cP": 0.001, "mPa·s": 0.001},
}


def to_base(value: float, quantity: str, unit: str) -> float:
    return value * UNITS[quantity][unit]


def convert(value: float, quantity: str, old: str, new: str) -> float:
    return value * UNITS[quantity][old] / UNITS[quantity][new]
