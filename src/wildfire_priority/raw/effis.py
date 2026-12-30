"""Burned natural land from the EFFIS burnt area archive (fire perimeters)."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import geopandas as gpd
import pandas as pd
import pyogrio

from . import regions

# Land cover shares EFFIS gives for every perimeter. Farmland and artificial land are left out.
NATURAL = ["BROADLEA", "CONIFER", "MIXED", "SCLEROPH", "TRANSIT", "OTHERNATLC"]
# Size of the whole perimeter. The detection limit fell after 2018; one limit keeps the years comparable.
MIN_HA = 30


def burned_natural(fires, shapes):
    """km2 of natural land burned per region.

    fires: perimeters in EPSG:3035 with the EFFIS land cover columns in percent.
    A fire counts if its whole perimeter covers at least 30 hectares. Of such a fire every
    region gets the part that lies inside its own border, however small that part is.
    """
    fires = fires.copy()
    fires["geometry"] = fires.make_valid()
    natural = fires[NATURAL].apply(pd.to_numeric, errors="coerce").fillna(0).sum(axis=1)
    fires["natural"] = natural / 100
    fires["ha"] = fires.area / 1e4
    pieces = gpd.overlay(
        fires[["ha", "natural", "geometry"]], shapes, how="intersection", keep_geom_type=True
    )
    km2 = (pieces.area / 1e6 * pieces.natural).where(pieces.ha >= MIN_HA, 0)
    return km2.groupby(pieces.region_id).sum()


def _year(job):
    raw, ids, year = job
    shapes = regions.load(raw, ids)[["geometry"]].rename_axis("region_id").reset_index()
    file = Path(raw) / "effis" / "modis.ba.poly.shp"
    where = f"FIREDATE >= '{year}' AND FIREDATE < '{year + 1}'"
    fires = pyogrio.read_dataframe(file, where=where)
    fires = fires[fires.FIREDATE.astype(str).str[:4] == str(year)].to_crs(3035)
    burned = burned_natural(fires, shapes).reindex(ids).fillna(0)
    return pd.DataFrame({"region_id": ids, "year": year, "effis_natural_km2": burned.values})


def build(raw, ids, years, workers=3):
    """Region-year table. No perimeter in a region and year means zero, not unknown."""
    with ProcessPoolExecutor(workers) as pool:
        parts = list(pool.map(_year, [(str(raw), ids, year) for year in years]))
    return pd.concat(parts).sort_values(["region_id", "year"]).round(6)
