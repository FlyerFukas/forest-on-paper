"""Land cover classes from ESA WorldCover 2021, read from its public storage without an account.

The 20 m overview of every 3 degree tile is read and sampled at 40 m. The area of a cell is
that of the sphere at its latitude.
"""

import os
from concurrent.futures import ProcessPoolExecutor

import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin

from . import regions

URL = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{}_Map.tif"
CLASSES = {
    10: "tree_cover", 20: "shrubland", 30: "grassland", 40: "cropland", 50: "built_up", 60: "bare_land",
    70: "snow_ice", 80: "water", 90: "wetland", 95: "mangrove", 100: "moss",
}
SIDE = 9000  # sampled cells per tile side
RADIUS = 6371.0072  # km
_shapes = None


def _start(raw, ids):
    global _shapes
    os.environ.update(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR", GDAL_HTTP_MAX_RETRY="8", GDAL_HTTP_RETRY_DELAY="3")
    _shapes = regions.load(raw, ids, crs=4326)[["geometry"]]


def tile_name(lat, lon):
    """Name of the tile with this lower left corner, for example N36E027."""
    return f"{'N' if lat >= 0 else 'S'}{abs(lat):02d}{'E' if lon >= 0 else 'W'}{abs(lon):03d}"


def class_areas(cells, geometry, lat, lon):
    """km2 of each class per shape. cells: 3 x 3 degree tile sampled to SIDE x SIDE."""
    step = 3 / SIDE
    top, left = lat + 3 + step / 4, lon - step / 4  # the sampled cell is the upper left of four
    label = rasterize(
        ((g, i + 1) for i, g in enumerate(geometry)), cells.shape,
        transform=from_origin(left, top, step, step), dtype="int32",
    )
    centre = top - step * (np.arange(SIDE) + 0.5)
    height = np.sin(np.radians(centre + step / 2)) - np.sin(np.radians(centre - step / 2))
    area = np.repeat((height * np.radians(step) * RADIUS**2)[:, None], SIDE, axis=1)
    position = np.zeros(256, int)
    position[list(CLASSES)] = np.arange(1, len(CLASSES) + 1)
    use = (label > 0) & (cells > 0)
    size = len(CLASSES) + 1
    pair = label[use] * size + position[cells[use]]
    return np.bincount(pair, area[use], (len(geometry) + 1) * size).reshape(-1, size)[1:, 1:]


def _tile(corner):
    lat, lon = corner
    near = _shapes[_shapes.intersects(shapely.box(lon, lat, lon + 3, lat + 3))]
    if near.empty:
        return None
    try:
        with rasterio.open("/vsicurl/" + URL.format(tile_name(lat, lon))) as source:
            cells = source.read(1, out_shape=(2 * SIDE, 2 * SIDE))[::2, ::2].copy()
    except rasterio.errors.RasterioIOError as error:
        if "404" in str(error):
            return None  # open sea: there is no tile
        raise
    return pd.DataFrame(class_areas(cells, near.geometry.to_numpy(), lat, lon), near.index, list(CLASSES.values()))


def build(raw, ids, workers=4):
    """Table with the area of every class in km2."""
    bounds = regions.load(raw, ids, crs=4326).bounds
    corners = set()
    for x0, y0, x1, y1 in bounds.to_numpy():
        for lat in range(int(y0 // 3) * 3, int(y1 // 3) * 3 + 1, 3):
            corners.update((lat, lon) for lon in range(int(x0 // 3) * 3, int(x1 // 3) * 3 + 1, 3))
    with ProcessPoolExecutor(workers, initializer=_start, initargs=(str(raw), ids)) as pool:
        parts = [part for part in pool.map(_tile, sorted(corners)) if part is not None]
    return pd.concat(parts).groupby(level=0).sum().reindex(ids).round(5).rename_axis("region_id").reset_index()
