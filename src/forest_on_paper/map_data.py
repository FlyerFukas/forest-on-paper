"""Writes map/data.js: names, layers and indices. The borders are separate, see borders.py."""

import json

import numpy as np
import pandas as pd

from . import indices
from .config import WITHHELD, WITHHELD_REASON
from .tables import study_regions

PALETTES = {
    "forest": ["#dcefdc", "#a9d3a6", "#6fb070", "#35803f", "#145a2c"],
    "fire": ["#fde3d0", "#f9b48c", "#ec7a4b", "#c2401d", "#7f1d0c"],
    "weather": ["#ebe2f6", "#c8b0e6", "#9f7ccd", "#7349a8", "#432272"],
    "water": ["#d9f1f5", "#9dd6e1", "#52afc4", "#1c7a93", "#0a485c"],
    "land": ["#eee5da", "#d0b999", "#ab8a60", "#7d5f3a", "#48341c"],
    "population": ["#fadfea", "#f1abc6", "#d96a98", "#a92e64", "#6b0f3b"],
    "green": ["#d6f0ea", "#98d6c7", "#4fb09d", "#1a7a6e", "#07504a"],
    "priority": ["#f6ebc8", "#ecd07a", "#b88d1c", "#5a4200"],
    "change": ["#805008", "#c08a3a", "#e6cc9c", "#f3f1ea", "#a9d3a6", "#4d9553", "#145a2c"],
    "flow": ["#7a3f08", "#bd7f33", "#e6cc9c", "#f3f1ea", "#a5d8e3", "#4a9fb6", "#0a485c"],
    "difference": ["#0b5f73", "#4e98a8", "#a5d0d8", "#f3f1ea", "#e6cc9c", "#c08a3a", "#805008"],
}


def digits(value, decimals=None):
    """Precision of the map: fixed decimals, or three significant digits for small shares."""
    if not np.isfinite(value):
        return np.nan
    if decimals is None:
        return float(f"{value:.3g}") if abs(value) < 100 else round(value, 1)
    return float(np.round(value, decimals)) or (float(f"{value:.1g}") if value else 0.0)


def numbers(series):
    """Values for JSON: whole numbers without a decimal point, missing values as null."""
    return [None if pd.isna(v) else int(v) if float(v).is_integer() else float(v) for v in series]


def layer_entry(row, periods, regions):
    """One layer as the page reads it. row: a row of the layer catalogue."""
    entry = {
        "id": row.layer_id, "group": row.group, "label": row.label, "more": row.higher_means,
        "unit": row.unit, "breaks": [float(b) for b in row.breaks.split("|")],
        "colors": PALETTES[row.palette], "text": row.description, "method": row.method,
        "source": row.source, "licence": row.licence, "note": row.note, "empty": row.empty_means,
        "values": {p: numbers(s.reindex(regions.index)) for p, s in periods.items()},
    }
    if len(entry["colors"]) != len(entry["breaks"]) + 1:
        raise ValueError(f"{row.layer_id}: colours and breaks do not match")
    return entry


def build(root):
    """Everything the map needs except the borders, as one dictionary."""
    regions = study_regions(root)
    catalogue, layers = indices.load_layers(root)
    limits = indices.load_limits(root)
    entries = []
    for row in catalogue.itertuples():
        entry = layer_entry(row, layers[row.layer_id], regions)
        if row.layer_id in limits.index:
            own = limits.loc[row.layer_id]
            entry["index"] = {
                "log": int(own.log), "average": int(own.average), "limits": [own.study_low, own.study_high],
            }
        entries.append(entry)
    presets = indices.definitions(root, layers)
    for preset in presets:
        if preset["allowed"] is not None:
            preset["allowed"] = preset["allowed"].reindex(regions.index).astype(int).tolist()
    return {
        "regions": [[i, r["name"], r.country, round(r.area_km2, 1)] for i, r in regions.iterrows()],
        "layers": entries,
        "indices": presets,
        "withheld": {"ids": list(WITHHELD), "reason": WITHHELD_REASON},
    }


def write(root, target=None):
    """Write map/data.js and return its path."""
    target = target or root / "map/data.js"
    text = json.dumps(build(root), ensure_ascii=False, separators=(",", ":"))
    target.write_text(f"window.MAP_DATA={text};\n", encoding="utf-8", newline="\n")
    return target
