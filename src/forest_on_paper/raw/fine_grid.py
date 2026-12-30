"""Weather layers of the map: grid cells to regions through a 0.025 degree helper grid.

Danger days, long drought, soil moisture and the pressure anomaly are read this way. The
yearly tables fire_weather_yearly.csv and dryness use the methods in grids.py.
"""

import re
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr
from rasterio.features import rasterize
from rasterio.transform import from_origin
from scipy.spatial import cKDTree

from ..config import WEATHER_YEARS
from . import regions

STEP = 0.025
NORTH, SOUTH, WEST, EAST = 73, 27, -32, 46
REACH = 0.75  # degrees; how far a region without a filled cell may look for one
SUMMER = [6, 7, 8]
VERY_HIGH = 38  # Fire Weather Index


class FineRegions:
    """Regions painted on the helper grid."""

    def __init__(self, shapes):
        size = (round((NORTH - SOUTH) / STEP), round((EAST - WEST) / STEP))
        corner = from_origin(WEST, NORTH, STEP, STEP)
        geometry = ((g, i + 1) for i, g in enumerate(shapes.geometry))
        label = rasterize(geometry, size, transform=corner, dtype="int32")
        y, x = np.nonzero(label)
        self.count = len(shapes)
        self.region = label[y, x] - 1
        self.lat, self.lon = NORTH - STEP * (y + 0.5), WEST + STEP * (x + 0.5)
        self.weight = np.cos(np.radians(self.lat))
        self.points = shapes.geometry.representative_point()

    def mean(self, values, lat, lon):
        """Weighted mean of a grid with falling latitude and rising longitude (cell centres)."""
        values = np.asarray(values, float)
        step = lon[1] - lon[0]
        row = np.rint((lat[0] - self.lat + 1e-9) / step).astype(int)
        col = np.rint((self.lon - lon[0] + 1e-9) / step).astype(int)
        inside = (row >= 0) & (row < len(lat)) & (col >= 0) & (col < len(lon))
        cell = np.full(len(row), np.nan)
        cell[inside] = values[row[inside], col[inside]]
        known = np.isfinite(cell)
        weight = np.bincount(self.region[known], self.weight[known], self.count)
        total = np.bincount(self.region[known], (self.weight * cell)[known], self.count)
        out = np.divide(total, weight, out=np.full(self.count, np.nan), where=weight > 0)
        empty = np.flatnonzero(weight == 0)
        if len(empty):  # small islands: nearest filled cell
            y, x = np.nonzero(np.isfinite(values))
            points = self.points.iloc[empty]
            distance, nearest = cKDTree(np.c_[lon[x], lat[y]]).query(np.c_[points.x, points.y])
            out[empty] = np.where(distance <= REACH, values[y[nearest], x[nearest]], np.nan)
        return out


def _painted(raw, ids):
    return FineRegions(regions.load(raw, ids, crs=4326))


def _table(columns, ids, name):
    parts = [pd.DataFrame({"region_id": ids, "year": year, name: v}) for year, v in columns.items()]
    return pd.concat(parts).sort_values(["region_id", "year"]).round({name: 4})


def _field(data):
    """2-D array with falling latitude and rising longitude from -180, and its coordinates."""
    names = {a: b for a, b in (("lat", "latitude"), ("lon", "longitude")) if a in data.dims}
    data = data.rename(names)
    data = data.assign_coords(longitude=(data.longitude + 180) % 360 - 180)
    data = data.sortby("longitude").sortby("latitude", ascending=False)
    data = data.sel(latitude=slice(NORTH, SOUTH), longitude=slice(WEST, EAST)).squeeze(drop=True)
    return data.transpose("latitude", "longitude").values, data.latitude.values, data.longitude.values


def danger_days(raw, ids):
    """Summer days with a Fire Weather Index of 38 or more, from fwi_summer/*.nc."""
    painted, columns = _painted(raw, ids), {}
    files = [xr.open_dataset(f) for f in sorted((Path(raw) / "fwi_summer").glob("*.nc"))]
    for year in WEATHER_YEARS:
        for data in files:
            time = data.valid_time.dt
            index = data.fwinx.isel(valid_time=np.flatnonzero((time.year == year) & time.month.isin(SUMMER)))
            if not index.sizes["valid_time"]:
                continue
            if index.sizes["valid_time"] != 92:
                raise ValueError(f"{year}: {index.sizes['valid_time']} summer days instead of 92")
            index = index.load()
            days = (index >= VERY_HIGH).sum("valid_time").where(index.notnull().all("valid_time"))
            columns[year] = painted.mean(*_field(days))
    return _table(columns, ids, "danger_days")


def long_drought(raw, ids):
    """December SPEI-12 with the sign turned, from spei/spei12_12.zip."""
    painted, columns = _painted(raw, ids), {}
    archive = Path(raw) / "spei/spei12_12.zip"
    with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(archive) as files:
        files.extractall(folder)
        for name in files.namelist():
            with xr.open_dataset(Path(folder) / name) as data:
                variable = next(v for v in data.data_vars if v.upper().startswith("SPEI"))
                values, lat, lon = _field(data[variable].load())
            values = np.where(np.abs(values) < 8, values, np.nan)  # 8.2 means "not computed"
            columns[int(re.search(r"_(\d{4})12\d{0,2}\.", name)[1])] = -painted.mean(values, lat, lon)
    return _table(columns, ids, "long_drought")


def soil_moisture(raw, ids):
    """Water content of the top soil layer in summer, m3/m3, from soil_moisture/soil_YEAR.npz."""
    painted, columns = _painted(raw, ids), {}
    for file in sorted((Path(raw) / "soil_moisture").glob("soil_*.npz")):
        with np.load(file) as grid:
            columns[int(file.stem[-4:])] = painted.mean(grid["values"], grid["lat"], grid["lon"])
    return _table(columns, ids, "soil_moisture")


def pressure_anomaly(raw, ids):
    """Summer sea level pressure minus its 1991-2020 mean, hPa, from pressure/msl_monthly.nc."""
    painted = _painted(raw, ids)
    with xr.open_dataset(Path(raw) / "pressure/msl_monthly.nc") as data:
        pressure = data.msl.load()
    time = "valid_time" if "valid_time" in pressure.dims else "time"
    summer = pressure.sel({time: pressure[time].dt.month.isin(SUMMER)}).groupby(f"{time}.year").mean() / 100
    anomaly = summer - summer.sel(year=slice(1991, 2020)).mean("year")
    columns = {year: painted.mean(*_field(anomaly.sel(year=year))) for year in WEATHER_YEARS}
    return _table(columns, ids, "pressure_anomaly")
