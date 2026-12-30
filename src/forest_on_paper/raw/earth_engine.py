"""Region sums and means computed on Google Earth Engine. Only the tables are downloaded.

Needs an Earth Engine account; pass the name of your own cloud project with --project.
"""

import json

import pandas as pd

from . import regions


def _layers(ee, name):
    """Image, reducer and scale in metres of one product."""
    area = ee.Image.pixelArea().divide(1e6)
    if name == "modis_burned":
        # Burned area on natural land. The land type is read from the map of the year before
        # the fire, so that the burned surface does not change it. The 2025 map is incomplete.
        bands = []
        for year in range(2016, 2027):
            burned = (
                ee.ImageCollection("MODIS/061/MCD64A1").filterDate(f"{year}-01-01", f"{year + 1}-01-01")
                .select("BurnDate").map(lambda image: image.gt(0)).max().unmask(0)
            )
            map_year = min(year - 1, 2024)
            land = (
                ee.ImageCollection("MODIS/061/MCD12Q1")
                .filterDate(f"{map_year}-01-01", f"{map_year + 1}-01-01")
                .first().select("LC_Type1").unmask(0)
            )
            natural = land.gte(1).And(land.lte(11))  # forest, shrub, savanna, grass, wetland
            bands.append(area.multiply(burned).multiply(natural).rename(f"modis_natural_km2_{year}"))
        return ee.Image.cat(bands), ee.Reducer.sum(), 500
    if name == "tree_cover_loss":
        loss = ee.Image("UMD/hansen/global_forest_change_2025_v1_13").select("lossyear")
        bands = [
            area.multiply(loss.eq(year - 2000)).rename(f"tree_cover_loss_km2_{year}")
            for year in range(2019, 2026)
        ]
        return ee.Image.cat(bands), ee.Reducer.sum(), 90
    if name == "weather":
        era = ee.ImageCollection("ECMWF/ERA5_LAND/MONTHLY_AGGR")
        bands = []
        for year in range(2019, 2026):
            summer = era.filterDate(f"{year}-06-01", f"{year}-09-01")
            whole = era.filterDate(f"{year}-01-01", f"{year + 1}-01-01")
            t = summer.select("temperature_2m").mean().subtract(273.15)
            dew = summer.select("dewpoint_temperature_2m").mean().subtract(273.15)
            humidity = dew.expression(
                "100*exp(17.625*d/(243.04+d))/exp(17.625*t/(243.04+t))", {"d": dew, "t": t}
            )
            east = summer.select("u_component_of_wind_10m").mean()
            north = summer.select("v_component_of_wind_10m").mean()
            bands += [
                t.rename(f"temperature_summer_c_{year}"),
                summer.select("temperature_2m_max").mean().subtract(273.15).rename(f"tmax_summer_c_{year}"),
                humidity.rename(f"humidity_summer_pct_{year}"),
                east.hypot(north).rename(f"wind_summer_ms_{year}"),
                summer.select("volumetric_soil_water_layer_1").mean().rename(f"soil_moisture_summer_{year}"),
                whole.select("total_precipitation_sum").sum().multiply(1000)
                .rename(f"precipitation_annual_mm_{year}"),
            ]
        return ee.Image.cat(bands), ee.Reducer.mean(), 5000
    raise ValueError(f"unknown product {name}")


def build(raw, ids, name, project):
    """Region-year table of one product, requested country by country."""
    import ee

    ee.Initialize(project=project)
    shapes = regions.load(raw, ids)
    shapes["geometry"] = shapes.geometry.simplify(20, preserve_topology=True)  # keeps requests small
    shapes = shapes.to_crs(4326)
    image, reducer, scale = _layers(ee, name)
    rows = []
    for _, part in shapes.groupby("CNTR_CODE"):
        features = json.loads(part[["geometry"]].rename_axis("region_id").reset_index().to_json())
        collection = ee.FeatureCollection([
            ee.Feature(ee.Geometry(f["geometry"], None, False), f["properties"])
            for f in features["features"]
        ])
        result = image.reduceRegions(collection=collection, reducer=reducer, scale=scale, tileScale=4)
        rows += [f["properties"] for f in result.getInfo()["features"]]
    wide = pd.DataFrame(rows).set_index("region_id").loc[ids]
    wide.columns = pd.MultiIndex.from_tuples([(c[:-5], int(c[-4:])) for c in wide.columns])
    long = wide.stack(future_stack=True).rename_axis(["region_id", "year"]).reset_index()
    return long.sort_values(["region_id", "year"])
