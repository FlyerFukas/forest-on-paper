"""Fire Weather Index and SPEI drought index from the Copernicus data stores."""

import re
import tempfile
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd
import xarray as xr

from ..config import WEATHER_YEARS
from . import grids, regions

BOX = [72, -25, 27, 45]  # north, west, south, east
DROUGHT_BOX = [72, -32, 27, 46]


def download_fire_weather(raw, years):
    """Daily FWI, one NetCDF per year. Needs a free account and its key in ~/.cdsapirc."""
    import cdsapi

    client = cdsapi.Client()
    folder = Path(raw) / "fwi"
    folder.mkdir(parents=True, exist_ok=True)
    for year in years:
        target = folder / f"fwi_{year}.nc"
        if target.exists():
            continue
        request = {
            "product_type": ["reanalysis"], "variable": ["fire_weather_index"],
            "dataset_type": "consolidated_dataset", "system_version": ["4_1"],
            "year": [str(year)], "month": [f"{m:02d}" for m in range(1, 13)],
            "day": [f"{d:02d}" for d in range(1, 32)],
            "grid": "0.25/0.25", "data_format": "netcdf", "area": BOX,
        }
        client.retrieve("cems-fire-historical-v1", request, str(target))


def download_drought(raw, years):
    """SPEI-3 of August, all years in one zip file. Needs the Climate Data Store key."""
    import cdsapi

    target = Path(raw) / "spei" / "spei3_08.zip"
    target.parent.mkdir(parents=True, exist_ok=True)
    request = {
        "variable": ["standardised_precipitation_evapotranspiration_index"],
        "accumulation_period": ["3"], "version": "1_0", "product_type": ["reanalysis"],
        "dataset_type": "consolidated_dataset", "year": [str(y) for y in years],
        "month": ["08"], "area": DROUGHT_BOX,
    }
    client = cdsapi.Client(url="https://cds.climate.copernicus.eu/api")
    client.retrieve("derived-drought-historical-monthly", request, str(target))


def download_map_weather(raw):
    """Source files of danger days, long drought and the pressure anomaly.

    The box reaches further west than that of the ranking, so that it covers the Azores.
    """
    import cdsapi

    raw = Path(raw)
    fires = cdsapi.Client()
    store = cdsapi.Client(url="https://cds.climate.copernicus.eu/api")
    jobs = []
    for year in WEATHER_YEARS:
        jobs.append((fires, "cems-fire-historical-v1", raw / f"fwi_summer/fwi_{year}.nc", {
            "product_type": ["reanalysis"], "variable": ["fire_weather_index"],
            "dataset_type": "consolidated_dataset", "system_version": ["4_1"], "year": [str(year)],
            "month": ["06", "07", "08"], "day": [f"{d:02d}" for d in range(1, 32)],
            "grid": "0.25/0.25", "data_format": "netcdf", "area": DROUGHT_BOX,
        }))
    jobs.append((store, "derived-drought-historical-monthly", raw / "spei/spei12_12.zip", {
        "variable": ["standardised_precipitation_evapotranspiration_index"], "accumulation_period": ["12"],
        "version": "1_0", "product_type": ["reanalysis"], "dataset_type": "consolidated_dataset",
        "year": [str(y) for y in WEATHER_YEARS], "month": ["12"], "area": DROUGHT_BOX,
    }))
    jobs.append((store, "reanalysis-era5-single-levels-monthly-means", raw / "pressure/msl_monthly.nc", {
        "product_type": ["monthly_averaged_reanalysis"], "variable": ["mean_sea_level_pressure"],
        "year": [str(y) for y in range(1991, 2026)], "month": ["06", "07", "08"], "time": ["00:00"],
        "data_format": "netcdf", "download_format": "unarchived", "area": DROUGHT_BOX,
    }))
    for client, dataset, target, request in jobs:
        target.parent.mkdir(parents=True, exist_ok=True)
        if not target.exists():
            client.retrieve(dataset, request, str(target))


def fire_weather(raw, ids):
    """Mean FWI of June to August per region and year."""
    shapes = regions.load(raw, ids, crs=4326).geometry
    weights, grid, rows = None, None, []
    for file in sorted((Path(raw) / "fwi").glob("fwi_*.nc")):
        with xr.open_dataset(file) as data:
            index = data.fwinx
            summer = index.sel(valid_time=index.valid_time.dt.month.isin([6, 7, 8]))
            values = summer.mean("valid_time").values.ravel()
            lat, lon = index.latitude.values, index.longitude.values
        if weights is None:
            grid, weights = (lat, lon), grids.overlap_weights(shapes, lat, lon)
        elif not (np.array_equal(grid[0], lat) and np.array_equal(grid[1], lon)):
            raise ValueError(f"{file.name} uses another grid")
        year = int(re.search(r"(\d{4})\.nc$", file.name)[1])
        rows.append(pd.DataFrame({
            "region_id": ids, "year": year, "fwi_summer": grids.overlap_mean(values, weights),
        }))
    return pd.concat(rows)


def drought(raw, ids):
    """August SPEI-3 per region and year. Values of 8 and above mean 'not computed'."""
    painted = grids.PaintedRegions(regions.load(raw, ids, regions.GENERAL).geometry)
    rows = []
    for archive in sorted((Path(raw) / "spei").glob("spei3_08*.zip")):
        with tempfile.TemporaryDirectory() as folder, zipfile.ZipFile(archive) as files:
            files.extractall(folder)
            for name in files.namelist():
                with xr.open_dataset(Path(folder) / name) as data:
                    variable = next(v for v in data.data_vars if v.upper().startswith("SPEI"))
                    field = data[variable].squeeze(drop=True).load()
                year = int(re.search(r"_(\d{4})\d{2}\.", name)[1])
                values = painted.mean(field.where(np.abs(field) < 8))
                rows.append(pd.DataFrame({"region_id": ids, "year": year, "spei3_august": values}))
    return pd.concat(rows)


def build(raw, ids):
    """Table fire_weather_yearly.csv."""
    table = fire_weather(raw, ids).merge(drought(raw, ids), on=["region_id", "year"], how="outer")
    return table.sort_values(["region_id", "year"]).round(5)
