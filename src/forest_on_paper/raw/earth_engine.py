"""Region sums and means computed on Google Earth Engine. Only the tables are downloaded.

Needs an Earth Engine account; pass the name of your own cloud project with --project.
"""

import json
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import shapely

from . import equal_area, fine_grid, regions

PER_REQUEST = 40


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
    if name == "corine":
        cover = ee.Image("COPERNICUS/CORINE/V20/100m/2018").select("landcover")
        forest = cover.gte(311).And(cover.lte(313))
        name = "forest_corine_km2_2018"  # with a single band the result takes the name of the reducer
        return area.multiply(forest).rename(name), ee.Reducer.sum().setOutputs([name]), 100
    if name == "dynamic_world":
        bands = []
        for year in range(2019, 2026):  # mean probability of trees times area: an expected area
            images = ee.ImageCollection("GOOGLE/DYNAMICWORLD/V1").filterDate(f"{year}-01-01", f"{year + 1}-01-01")
            bands.append(area.multiply(images.select("trees").mean()).rename(f"trees_km2_{year}"))
        return ee.Image.cat(bands), ee.Reducer.sum(), 300  # read every 300 m: 100 m exceeds the free quota
    raise ValueError(f"unknown product {name}")


def build(raw, ids, name, project):
    """Region-year table of one product, requested country by country, at most 40 regions at a time."""
    import ee

    ee.Initialize(project=project)
    shapes = regions.load(raw, ids)
    shapes["geometry"] = shapes.geometry.simplify(20, preserve_topology=True)  # keeps requests small
    shapes = shapes.to_crs(4326)
    image, reducer, scale = _layers(ee, name)
    rows = []
    for _, country in shapes.groupby("CNTR_CODE"):
        for start in range(0, len(country), PER_REQUEST):
            part = country.iloc[start : start + PER_REQUEST]
            features = json.loads(part[["geometry"]].rename_axis("region_id").reset_index().to_json())
            collection = ee.FeatureCollection([
                ee.Feature(ee.Geometry(f["geometry"], None, False), f["properties"])
                for f in features["features"]
            ])
            result = image.reduceRegions(collection=collection, reducer=reducer, scale=scale, tileScale=8)
            rows += [f["properties"] for f in result.getInfo()["features"]]
    wide = pd.DataFrame(rows).set_index("region_id").loc[ids]
    wide.columns = pd.MultiIndex.from_tuples([(c[:-5], int(c[-4:])) for c in wide.columns])
    long = wide.stack(future_stack=True).rename_axis(["region_id", "year"]).reset_index()
    return long.sort_values(["region_id", "year"])


def _pixels(ee, image, width, height, step, left, top, **crs):
    transform = {"scaleX": step, "shearX": 0, "translateX": left, "shearY": 0, "scaleY": -step, "translateY": top}
    grid = {"dimensions": {"width": width, "height": height}, "affineTransform": transform, **crs}
    pixels = ee.data.computePixels({"expression": image, "fileFormat": "NUMPY_NDARRAY", "grid": grid})
    return pixels[pixels.dtype.names[0]]


def tiles(raw, ids, name, project):
    """Tiles of 1,000 km on the grid of the population map, for equal_area.py.

    modis_forest: 500 m; bit 0 to 5 say whether a cell is forest in 2019 to 2024.
    jrc_forest_share: 1 km; share of forest in the JRC map, in 1/10,000.
    """
    import ee

    ee.Initialize(project=project)
    folder = Path(raw) / name
    folder.mkdir(parents=True, exist_ok=True)
    with rasterio.open(equal_area.population_file(raw)) as source:
        wkt, transform = source.crs.to_wkt(), source.transform
    if name == "modis_forest":
        step, image = 500, ee.Image(0)
        for bit, year in enumerate(equal_area.MODIS_YEARS):
            maps = ee.ImageCollection("MODIS/061/MCD12Q1").filterDate(f"{year}-01-01", f"{year + 1}-01-01")
            land = maps.first().select("LC_Type1")
            image = image.add(land.gte(1).And(land.lte(5)).unmask(0).multiply(1 << bit))
        image = image.toUint8()
    else:
        # The map has values only where there is forest, so its mask is the forest share.
        step, forest = 1000, ee.Image("JRC/GFC2020/V4").select(0).mask()
        fine = forest.reproject(ee.Projection(wkt).atScale(200))
        image = fine.reduceResolution(ee.Reducer.mean(), False, 256).multiply(10000).round().toUint16()
    geometry = equal_area.project(regions.load(raw, ids, crs=4326))
    tree, side = shapely.STRtree(geometry), equal_area.TILE * 1000
    x0, y0, x1, y1 = shapely.total_bounds(geometry)
    for row in range(int((transform.f - y1) // side), int((transform.f - y0) // side) + 1):
        for col in range(int((x0 - transform.c) // side), int((x1 - transform.c) // side) + 1):
            left, top = transform.c + col * side, transform.f - row * side
            file = folder / f"{row * equal_area.TILE}_{col * equal_area.TILE}.npy"
            if file.exists() or not len(tree.query(shapely.box(left, top - side, left + side, top), "intersects")):
                continue
            np.save(file, _pixels(ee, image, side // step, side // step, step, left, top, crsWkt=wkt))


def soil_grids(raw, project):
    """Summer mean of the soil water content on the 0.1 degree grid of ERA5-Land."""
    import ee

    ee.Initialize(project=project)
    folder = Path(raw) / "soil_moisture"
    folder.mkdir(parents=True, exist_ok=True)
    lat = np.arange(fine_grid.NORTH * 10, fine_grid.SOUTH * 10 - 1, -1) / 10
    lon = np.arange(fine_grid.WEST * 10, fine_grid.EAST * 10 + 1) / 10
    months = ee.ImageCollection("ECMWF/ERA5_LAND/MONTHLY_AGGR").select("volumetric_soil_water_layer_1")
    for year in range(2019, 2026):
        file = folder / f"soil_{year}.npz"
        if file.exists():
            continue
        image = months.filterDate(f"{year}-06-01", f"{year}-09-01").mean().unmask(-9999).toFloat()
        values = _pixels(ee, image, len(lon), len(lat), 0.1, lon[0] - 0.05, lat[0] + 0.05, crsCode="EPSG:4326")
        np.savez(file, values=np.where(values < -999, np.nan, values), lat=lat, lon=lon)
