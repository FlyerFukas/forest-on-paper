"""Forest, forest type, tree cover change and grassland from the Copernicus High Resolution Layers."""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
from rasterio.features import rasterize
from rasterio.transform import from_origin
from shapely.geometry import box

from . import regions

FOREST = (1, 2)  # broadleaved, coniferous
GRASSLAND = (1,)
_shapes = None


def _start(raw, ids):
    global _shapes
    _shapes = regions.load(raw, ids)[["geometry"]]


def _tile(job):
    """km2 of the wanted classes and of all cells per region in one tile."""
    file, classes = job
    with rasterio.open(file) as source:
        bounds = source.bounds
        near = _shapes[_shapes.intersects(box(*bounds))]
        if near.empty:
            return None
        cells = np.isin(source.read(1), classes)
        step = round(100 / source.res[0])  # cells per 100 m
        cell_km2 = (source.res[0] / 1000) ** 2
    size = cells.shape[0] // step
    km2 = cells.reshape(size, step, size, step).sum(axis=(1, 3)) * cell_km2
    corner = from_origin(bounds.left, bounds.top, 100, 100)
    shapes = ((shape, i + 1) for i, shape in enumerate(near.geometry))
    label = rasterize(shapes, (size, size), transform=corner, dtype="int32").ravel()
    count = len(near) + 1
    return pd.DataFrame({
        "class_km2": np.bincount(label, km2.ravel(), count)[1:],
        "grid_km2": np.bincount(label, minlength=count)[1:] * 0.01,
    }, index=near.index)


def class_share(raw, ids, folder, classes, workers=4, km2=False):
    """Percent of every region covered by the classes, or with km2 the two areas behind it.

    folder: for example hrl/forest_10m/2024.
    """
    files = sorted((Path(raw) / folder).glob("*_03035_*.tif"))
    if not files:
        raise FileNotFoundError(f"no EPSG:3035 tiles in {Path(raw) / folder}")
    with ProcessPoolExecutor(workers, initializer=_start, initargs=(str(raw), ids)) as pool:
        parts = [p for p in pool.map(_tile, [(f, classes) for f in files], chunksize=4) if p is not None]
    total = pd.concat(parts).groupby(level=0).sum().reindex(ids)
    return total if km2 else total.class_km2 / total.grid_km2 * 100


def build(raw, ids, area_km2):
    """Table forest_grassland.csv. area_km2: region areas from regions.csv."""
    forest_2018 = class_share(raw, ids, "hrl/forest_10m/2018", FOREST)
    forest_2024 = class_share(raw, ids, "hrl/forest_10m/2024", FOREST)
    grassland = class_share(raw, ids, "hrl/grassland_10m/2024", GRASSLAND)
    return pd.DataFrame({
        "forest_2018_km2": forest_2018 / 100 * area_km2,
        "forest_2024_km2": forest_2024 / 100 * area_km2,
        "forest_2024_pct": forest_2024,
        "grassland_2024_pct": grassland,
    }).rename_axis("region_id").reset_index()


def forest_type(raw, ids):
    """Broadleaved and coniferous forest in 2018, 2021 and 2024, km2."""
    parts = []
    for year in (2018, 2021, 2024):
        broad = class_share(raw, ids, f"hrl/forest_10m/{year}", (1,), km2=True)
        conifer = class_share(raw, ids, f"hrl/forest_10m/{year}", (2,), km2=True)
        parts.append(pd.DataFrame({
            "region_id": ids, "year": year, "broadleaved_km2": broad.class_km2.to_numpy(),
            "coniferous_km2": conifer.class_km2.to_numpy(), "grid_km2": broad.grid_km2.to_numpy(),
        }))
    return pd.concat(parts).sort_values(["region_id", "year"]).round(5)


def tree_cover_change(raw, ids):
    """New and lost tree cover of the two three-year periods (20 m tiles), km2."""
    parts = []
    for folder, period in (("2019", "2018-2021"), ("2023", "2021-2024")):  # named after the middle year
        new = class_share(raw, ids, f"hrl/tree_change_20m/{folder}", (1,), km2=True)
        lost = class_share(raw, ids, f"hrl/tree_change_20m/{folder}", (2,), km2=True)
        parts.append(pd.DataFrame({
            "region_id": ids, "period": period, "new_km2": new.class_km2.to_numpy(),
            "lost_km2": lost.class_km2.to_numpy(), "grid_km2": new.grid_km2.to_numpy(),
        }))
    return pd.concat(parts).sort_values(["region_id", "period"]).round(5)
