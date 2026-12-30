"""People living near forest: GHS-POP 2020 around the Copernicus forest cells."""

from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject
from scipy.ndimage import uniform_filter

from . import regions

LEFT, TOP, WIDTH, HEIGHT = 900_000, 5_500_000, 6600, 4800  # 1 km grid in EPSG:3035
FOREST = (1, 2, 3)


def near_forest(forest, population, label, count):
    """Forest-weighted mean population density of the 5 x 5 km around each cell.

    forest: forest share of each 1 km cell, population: people per cell,
    label: region number of each cell (0 outside), count: number of regions.
    Regions with half a square kilometre of forest or less stay empty.
    """
    around = uniform_filter(population, 5, mode="constant")
    area = np.bincount(label.ravel(), forest.ravel(), count + 1)[1:]
    total = np.bincount(label.ravel(), (forest * around).ravel(), count + 1)[1:]
    return np.divide(total, area, out=np.full(count, np.nan), where=area > 0.5)


def build(raw, ids):
    """Table forest_population.csv."""
    raw = Path(raw)
    corner = from_origin(LEFT, TOP, 1000, 1000)
    forest = np.zeros((HEIGHT, WIDTH), "float32")
    for file in (raw / "hrl/forest_100m/2024").glob("*_03035_*.tif"):
        with rasterio.open(file) as source:
            cells, bounds = source.read(1), source.bounds
        row, col = int((TOP - bounds.top) / 1000), int((bounds.left - LEFT) / 1000)
        if row < 0 or col < 0 or row + 100 > HEIGHT or col + 100 > WIDTH:
            continue  # tiles outside the study area
        share = np.isin(cells, FOREST).reshape(100, 10, 100, 10).sum((1, 3)) / 100
        forest[row : row + 100, col : col + 100] = share
    population = np.zeros((HEIGHT, WIDTH), "float32")
    with rasterio.open(next((raw / "ghsl").glob("GHS_POP_E2020_*_54009_1000_*.tif"))) as source:
        reproject(
            rasterio.band(source, 1), population, dst_transform=corner, dst_crs="EPSG:3035",
            resampling=Resampling.bilinear, src_nodata=source.nodata, dst_nodata=0,
        )
    population = np.clip(np.nan_to_num(population), 0, None)
    shapes = regions.load(raw, ids).geometry
    label = rasterize(
        ((shape, i + 1) for i, shape in enumerate(shapes)), (HEIGHT, WIDTH),
        transform=corner, dtype="int32",
    )
    values = near_forest(forest, population, label, len(ids))
    return pd.DataFrame({"region_id": ids, "population_near_forest": values.round(3)})
