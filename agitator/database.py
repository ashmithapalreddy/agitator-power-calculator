"""Reference data, loaded from the CSV files in data/ (taken from the Excel workbook)."""
from pathlib import Path

import pandas as pd

DATA_DIR = Path(__file__).resolve().parent.parent / "data"


CATEGORIES = ["Pitched blade", "Straight blade", "Disc type", "Other (manual fμ)"]
CUSTOM_FILE = DATA_DIR / "custom_impellers.csv"


def builtin_impellers() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "impellers.csv").set_index("type")


def custom_impellers() -> pd.DataFrame:
    if CUSTOM_FILE.exists():
        return pd.read_csv(CUSTOM_FILE, dtype={"type": str}).set_index("type")
    return builtin_impellers().iloc[0:0]


def load_impellers() -> pd.DataFrame:
    """Workbook impellers followed by user-added ones."""
    builtin, custom = builtin_impellers(), custom_impellers()
    return builtin if custom.empty else pd.concat([builtin, custom])


def add_impeller(name, category, blades, wd_standard, np_standard, angle) -> str:
    """Validate and store a user-defined impeller. Returns the stored name."""
    name = str(name).strip()
    if not name or len(name) > 30 or not name[0].isalnum():
        raise ValueError("Name must be 1 to 30 characters and start with a letter or number.")
    if name.lower() in (n.lower() for n in load_impellers().index):
        raise ValueError(f"An impeller called '{name}' already exists.")
    if category not in CATEGORIES:
        raise ValueError("Unknown impeller category.")
    if not (blades >= 1 and wd_standard > 0 and np_standard > 0 and 0 < angle <= 90):
        raise ValueError("Blades, W/D and Np must be positive; blade angle must be 1 to 90 degrees.")
    row = pd.DataFrame([{"type": name, "category": category, "blades": int(blades),
                         "wd_standard": float(wd_standard), "np_standard": float(np_standard),
                         "angle": float(angle)}]).set_index("type")
    custom = custom_impellers()
    (row if custom.empty else pd.concat([custom, row])).to_csv(CUSTOM_FILE)
    return name


def delete_impeller(name) -> None:
    custom_impellers().drop(index=name).to_csv(CUSTOM_FILE)


def load_fmu() -> pd.DataFrame:
    return pd.read_csv(DATA_DIR / "fmu.csv")


def fmu_points(table: pd.DataFrame, category: str) -> list[tuple[float, float]]:
    """(Re, fmu) pairs for one impeller category, sorted by Re. Empty if no data."""
    rows = table[table["category"] == category].dropna(subset=["re", "fmu"])
    return sorted((float(r), float(f)) for r, f in zip(rows["re"], rows["fmu"]))
