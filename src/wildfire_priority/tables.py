"""Reads the region tables, checks them and joins them on region and year."""

import numpy as np
import pandas as pd

from .config import BURNED_YEARS, LOSS_YEARS, WEATHER_YEARS

YEARLY = {
    "burned_area_yearly.csv": BURNED_YEARS,
    "fire_weather_yearly.csv": BURNED_YEARS,
    "weather_yearly.csv": WEATHER_YEARS,
    "forest_loss_yearly.csv": LOSS_YEARS,
}
SINGLE = ["forest_grassland.csv", "forest_population.csv", "osm_green.csv"]


class TableError(ValueError):
    """A region table breaks one of the rules in check_table."""


def study_regions(root):
    """Regions of the study: the five French overseas regions have no fire data and drop out."""
    regions = pd.read_csv(root / "data/processed/regions.csv")
    return regions[regions.in_study == 1].drop(columns="in_study").set_index("region_id")


def check_table(table, name, regions, years=None):
    """Stop on repeated rows, unknown or missing regions, missing years and impossible values."""
    key = ["region_id", "year"] if years is not None else ["region_id"]
    problems = []
    if table.duplicated(key).any():
        problems.append("repeated rows")
    if set(table.region_id) != set(regions.index):
        problems.append("the region list differs from regions.csv")
    if years is not None and set(table.year) != set(years):
        problems.append(f"expected the years {min(years)}-{max(years)}")
    if len(table) != len(regions) * (len(years) if years is not None else 1):
        problems.append("wrong number of rows")
    for column in table.columns.difference(["region_id", "year"]):
        values = table[column]
        if column.endswith(("_km2", "_pct")) and (values < 0).any():
            problems.append(f"{column} has negative values")
        if column.endswith("_pct") and (values > 100 + 1e-6).any():
            problems.append(f"{column} is above 100 %")
        if column.endswith("_km2") and years is not None:
            area = table.region_id.map(regions.area_km2)
            if (values > area * 1.02).any():
                problems.append(f"{column} is larger than the region")
    if problems:
        raise TableError(f"{name}: " + "; ".join(problems))
    return table


def load_tables(root):
    """Return {file name without .csv: checked table} for all region tables."""
    regions = study_regions(root)
    tables = {"regions": regions}
    for name, years in YEARLY.items():
        tables[name[:-4]] = check_table(
            pd.read_csv(root / "data/processed" / name), name, regions, years
        )
    burned = tables["burned_area_yearly"]
    mean = (burned.effis_natural_km2 + burned.modis_natural_km2) / 2
    if not np.allclose(mean, burned.burned_natural_km2, atol=2e-6):
        raise TableError("burned_natural_km2 is not the mean of EFFIS and MODIS")
    for name in SINGLE:
        table = check_table(pd.read_csv(root / "data/processed" / name), name, regions)
        tables[name[:-4]] = table.set_index("region_id").reindex(regions.index)
    return tables


def yearly_table(tables):
    """One row per region and year with burned area, fire weather, weather and tree cover loss.

    Years a source does not cover stay empty. Nothing is filled with an estimate.
    """
    regions = tables["regions"]
    index = pd.MultiIndex.from_product([regions.index, BURNED_YEARS], names=["region_id", "year"])
    out = pd.DataFrame(index=index)
    for name in YEARLY:
        table = tables[name[:-4]].set_index(["region_id", "year"])
        shared = [c for c in table.columns if c in out.columns]
        for column in shared:  # the same quantity in two tables has to be the same number
            pair = pd.concat([out[column], table[column]], axis=1).dropna()
            if not np.allclose(pair.iloc[:, 0], pair.iloc[:, 1], atol=1e-4):
                raise TableError(f"{column} differs between two tables")
        out = out.join(table.drop(columns=shared), how="left")
    out = out.reset_index()
    out.insert(1, "country", out.region_id.map(regions.country))
    return out
