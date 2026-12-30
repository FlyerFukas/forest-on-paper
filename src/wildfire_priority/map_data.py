"""Writes map/data.js: names, layers and index settings. The borders are separate, see borders.py."""

import json
import math

import numpy as np
import pandas as pd

from .config import WITHHELD, WITHHELD_REASON
from .tables import study_regions

PALETTES = {
    "forest": ["#dcefdc", "#a9d3a6", "#6fb070", "#35803f", "#145a2c"],
    "fire": ["#fde3d0", "#f9b48c", "#ec7a4b", "#c2401d", "#7f1d0c"],
    "weather": ["#ebe2f6", "#c8b0e6", "#9f7ccd", "#7349a8", "#432272"],
    "land": ["#eee5da", "#d0b999", "#ab8a60", "#7d5f3a", "#48341c"],
    "population": ["#fadfea", "#f1abc6", "#d96a98", "#a92e64", "#6b0f3b"],
    "green": ["#d6f0ea", "#98d6c7", "#4fb09d", "#1a7a6e", "#07504a"],
    "priority": ["#f6ebc8", "#ecd07a", "#b88d1c", "#5a4200"],
    "change": ["#805008", "#c08a3a", "#e6cc9c", "#f3f1ea", "#a9d3a6", "#4d9553", "#145a2c"],
}

# The fire index of the index builder: same six topics as the ranking, one fixed set of weights.
# Its values come from the map layers, so forest and people near forest use the JRC forest map.
FIRE_INDEX = {
    "burned_area": 18, "fire_weather": 11, "dryness": 11,
    "forest_loss": 14, "green_area": 14, "people_near_forest": 32,
}
FIRE_INDEX_MIN_FOREST = {"percent": 5, "km2": 50}


def load_layers(root):
    """Map layers as {layer: {period: Series}} in the order of the catalogue."""
    folder = root / "data/map"
    wide = pd.concat(
        [pd.read_csv(folder / f, index_col="region_id") for f in ("layers.csv", "layers_osm.csv")],
        axis=1,
    )
    catalogue = pd.read_csv(folder / "layer_catalog.csv", keep_default_na=False)
    layers = {layer: {} for layer in catalogue.layer_id}
    for column in wide.columns:
        layer, period = column.split("__")
        layers[layer][period.replace("_", "-")] = wide[column]
    return catalogue, layers


def main_value(periods, average=False):
    """One value per region: the mean if there is one, else the last period or the average."""
    if "mean" in periods:
        return periods["mean"]
    table = pd.concat(periods.values(), axis=1)
    return table.mean(axis=1) if average else table.iloc[:, -1]


def three_digits(value):
    """Round to three significant digits."""
    if value == 0:
        return 0.0
    return round(value, 2 - math.floor(math.log10(abs(value))))


def limits(values, low=0.05, high=0.95):
    """Ends of the 0-100 scale of a layer: by default the 5th and 95th percentile."""
    ordered = np.sort(values.dropna().to_numpy(float))
    pick = [ordered[math.floor(p * (len(ordered) - 1))] for p in (low, high)]
    return [three_digits(float(v)) for v in pick]


def _fire_index(layers, regions):
    forest = main_value(layers["forest_area"])
    allowed = (forest >= FIRE_INDEX_MIN_FOREST["percent"]) & (
        forest / 100 * regions.area_km2 >= FIRE_INDEX_MIN_FOREST["km2"]
    )
    ranges = {k: limits(main_value(layers[k])[allowed], 0, 1) for k in FIRE_INDEX}
    return {"weights": FIRE_INDEX, "limits": ranges, "allowed": allowed.astype(int).tolist()}


def _numbers(series):
    return [None if pd.isna(v) else int(v) if float(v).is_integer() else float(v) for v in series]


def build(root):
    """Everything the map needs, as one dictionary."""
    regions = study_regions(root)
    catalogue, layers = load_layers(root)
    entries = []
    for row in catalogue.itertuples():
        entry = {
            "id": row.layer_id, "group": row.group, "label": row.label, "more": row.higher_means,
            "unit": row.unit, "breaks": [float(b) for b in row.breaks.split("|")],
            "colors": PALETTES[row.palette], "text": row.description, "method": row.method,
            "source": row.source, "licence": row.licence, "note": row.note, "empty": row.empty_means,
            "values": {p: _numbers(s.reindex(regions.index)) for p, s in layers[row.layer_id].items()},
        }
        if len(entry["colors"]) != len(entry["breaks"]) + 1:
            raise ValueError(f"{row.layer_id}: colours and breaks do not match")
        if row.in_index:
            value = main_value(layers[row.layer_id], bool(row.index_average))
            entry["index"] = {
                "log": row.index_log, "average": row.index_average, "limits": limits(value),
            }
        entries.append(entry)
    return {
        "regions": [
            [i, r["name"], r.country, round(r.area_km2, 1)] for i, r in regions.iterrows()
        ],
        "layers": entries,
        "fireIndex": _fire_index(layers, regions),
        "withheld": {"ids": list(WITHHELD), "reason": WITHHELD_REASON},
    }


def write(root, target=None):
    """Write map/data.js and return its path."""
    target = target or root / "map/data.js"
    text = json.dumps(build(root), ensure_ascii=False, separators=(",", ":"))
    target.write_text(f"window.MAP_DATA={text};\n", encoding="utf-8", newline="\n")
    return target
