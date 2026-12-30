"""The seven ready-made indices of the map, computed in Python.

Every layer is scaled between two limits, turned around if a high value is bad, and the layers
are combined with fixed weights. The definitions are tables: data/map/indices.csv,
index_weights.csv and index_limits.csv. The page does the same arithmetic in map/score.js.
"""

import math

import numpy as np
import pandas as pd

from .config import WITHHELD
from .tables import study_regions

FIRE_INDEX_MIN_FOREST = {"percent": 5, "km2": 50}


def load_layers(root):
    """Catalogue and map layers as {layer: {period: Series}} in the order of the catalogue."""
    folder = root / "data/map"
    files = [pd.read_csv(folder / f, index_col="region_id") for f in ("layers.csv", "layers_osm.csv")]
    wide = pd.concat(files, axis=1)
    catalogue = pd.read_csv(folder / "layer_catalog.csv", keep_default_na=False)
    layers = {layer: {} for layer in catalogue.layer_id}
    for column in wide.columns:
        layer, period = column.split("__")
        layers[layer][period.replace("_", "-")] = wide[column]
    return catalogue, layers


def load_limits(root):
    """Ends of the 0-1 scale per layer.

    study: 5th and 95th percentile of the regions of the EU and Turkey. world: the same for the
    regions of the whole world, so that a score can be compared across continents. The world
    values cannot be computed from this repository and are given as numbers.
    """
    return pd.read_csv(root / "data/map/index_limits.csv", index_col="layer_id")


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


def percentiles(values, low=0.05, high=0.95):
    """Limits of a layer: two percentiles, rounded to three digits."""
    ordered = np.sort(values.dropna().to_numpy(float))
    return [three_digits(float(ordered[math.floor(p * (len(ordered) - 1))])) for p in (low, high)]


def scale(values, limits, log=False, direction=1):
    """Scale to 0-1 between two limits; direction -1 turns the scale around."""
    function = np.log10 if log else None
    low, high = limits
    if function:
        values, low, high = function(1 + values), function(1 + low), function(1 + high)
    scaled = ((values - low) / (high - low)).clip(0, 1)
    return scaled if direction > 0 else 1 - scaled


def combine(columns, weights, method):
    """Score 0-100 of scaled layers: "multiply", "topsis" or "mean". Missing values stay missing."""
    u = np.column_stack(columns)
    w = np.asarray(weights, float) / np.sum(weights)
    if method == "topsis":
        best = np.sqrt(((w * (1 - u)) ** 2).sum(axis=1))
        worst = np.sqrt(((w * u) ** 2).sum(axis=1))
        return 100 * worst / (best + worst)
    if method == "mean":
        return 100 * (u * w).sum(axis=1)
    with np.errstate(divide="ignore", invalid="ignore"):
        product = 100 * np.exp((w * np.log(u)).sum(axis=1))
    missing = np.isnan(u).any(axis=1)
    return np.where(missing, np.nan, np.where((u <= 0).any(axis=1), 0, product))


def definitions(root, layers):
    """The indices with their layers, weights, directions, limits and allowed regions."""
    folder = root / "data/map"
    limits = load_limits(root)
    weights = pd.read_csv(folder / "index_weights.csv")
    regions = study_regions(root)
    out = []
    for index in pd.read_csv(folder / "indices.csv", keep_default_na=False).itertuples():
        parts = weights[weights.index_id == index.index_id]
        allowed = pd.Series(True, regions.index)
        if index.limits == "own":  # the fire index: smallest and largest value of regions with forest
            forest = main_value(layers["forest_area"])
            allowed = (forest >= FIRE_INDEX_MIN_FOREST["percent"]) & (
                forest / 100 * regions.area_km2 >= FIRE_INDEX_MIN_FOREST["km2"]
            )
            ends = {k: percentiles(main_value(layers[k])[allowed], 0, 1) for k in parts.layer_id}
        else:
            ends = {
                k: limits.loc[k, [f"{index.limits}_low", f"{index.limits}_high"]].tolist()
                for k in parts.layer_id
            }
        out.append({
            "id": index.index_id, "label": index.label, "question": index.question, "note": index.note,
            "method": index.method, "scale": index.limits,
            "parts": [
                {"id": p.layer_id, "weight": int(p.weight), "direction": int(p.direction), "limits": ends[p.layer_id]}
                for p in parts.itertuples()
            ],
            "allowed": None if allowed.all() else allowed,
        })
    return out


def scores(root):
    """Score of every index for every study region, rounded to two decimals.

    An index that uses a fire layer has no result for the two withheld provinces.
    """
    catalogue, layers = load_layers(root)
    limits = load_limits(root)
    fire = set(catalogue.layer_id[catalogue.group == "Fire"])
    out = pd.DataFrame(index=study_regions(root).index)
    for index in definitions(root, layers):
        columns = [
            scale(
                main_value(layers[p["id"]], bool(limits.average[p["id"]])).reindex(out.index).astype(float),
                p["limits"], bool(limits.log[p["id"]]), p["direction"],
            )
            for p in index["parts"]
        ]
        score = pd.Series(combine(columns, [p["weight"] for p in index["parts"]], index["method"]), out.index)
        if index["allowed"] is not None:
            score[~index["allowed"].reindex(out.index)] = np.nan
        if fire & {p["id"] for p in index["parts"]}:
            score[list(WITHHELD)] = np.nan
        out[index["id"]] = score.round(2)
    return out
