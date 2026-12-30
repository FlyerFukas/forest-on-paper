"""Active fire detections per region from the yearly MODIS country files of NASA FIRMS."""

import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import shapely

from ..config import WEATHER_YEARS
from . import regions

CELL = 926.625433  # metres; the 1 km cell of the MODIS sinusoidal grid
RADIUS = 6371007.181
MIN_CONFIDENCE = 50


def cell_days(records):
    """One row per 1 km cell with its mean position and the number of days with a detection."""
    records = records[records.confidence >= MIN_CONFIDENCE]
    lat, lon = np.radians(records.latitude), np.radians(records.longitude)
    records = records.assign(
        row=np.floor(RADIUS * lat / CELL).astype(int),
        col=np.floor(RADIUS * lon * np.cos(lat) / CELL).astype(int),
    ).drop_duplicates(["row", "col", "acq_date"])
    cells = records.groupby(["row", "col"])
    return cells.agg(lat=("latitude", "mean"), lon=("longitude", "mean"), days=("acq_date", "size"))


def build(raw, ids):
    """Region-year table: how many cell-days with a detection of 50 % confidence or more."""
    shapes = regions.load(raw, ids, crs=4326).geometry.to_numpy()
    parts = []
    for year in WEATHER_YEARS:
        with zipfile.ZipFile(Path(raw) / f"firms/modis_{year}.zip") as files:
            columns = ["latitude", "longitude", "acq_date", "confidence"]
            names = [n for n in files.namelist() if n.endswith(".csv")]
            records = pd.concat(pd.read_csv(files.open(n), usecols=columns) for n in names)
        cells = cell_days(records)
        tree = shapely.STRtree(shapely.points(cells.lon.to_numpy(), cells.lat.to_numpy()))
        region, cell = tree.query(shapes, predicate="contains")
        days = np.bincount(region, cells.days.to_numpy()[cell], len(ids)).astype(int)
        parts.append(pd.DataFrame({"region_id": ids, "year": year, "detections": days}))
    return pd.concat(parts).sort_values(["region_id", "year"])
