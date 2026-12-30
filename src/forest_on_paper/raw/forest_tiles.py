"""Forest area 2020 (JRC) and the loss inside it (Hansen), cell by cell in 10 degree tiles.

The JRC cell of 10 m is a third of the Hansen cell of 30 m, so the two maps fit exactly.
Region borders are painted at 60 m. Where no Hansen tile exists (Azores) only the forest area
is computed, at 100 m.
"""

from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import Window

from . import regions

LOSS_YEARS = range(2021, 2026)
RADIUS = 6371.007181  # km
ROWS = 1000  # border cells per block
COLUMNS = ["grid_km2", "forest_2020_km2", *(f"loss_{year}_km2" for year in LOSS_YEARS)]
_shapes = None


def _start(raw, ids):
    global _shapes
    _shapes = regions.load(raw, ids, crs=4326)[["geometry"]]


def _tile(job):
    forest_file, loss_file = job
    source = rasterio.open(forest_file)
    loss_source = rasterio.open(loss_file) if loss_file else None
    with source:
        part = 6 if loss_source else 10  # JRC cells per border cell
        bounds, size = source.bounds, part * source.transform.a
        near = _shapes[_shapes.intersects(shapely.box(*bounds))]
        if near.empty:
            return None
        if loss_source and (source.width != 3 * loss_source.width or not np.allclose(bounds, loss_source.bounds)):
            raise ValueError(f"{Path(forest_file).name}: the JRC and Hansen tiles do not fit")
        geometry, width = near.geometry.to_numpy(), source.width // part
        out = np.zeros((len(near) + 1, len(COLUMNS)))
        for start in range(0, source.height // part, ROWS):
            top = bounds.top - start * size
            block = shapely.box(bounds.left, top - ROWS * size, bounds.right, top)
            touched = np.flatnonzero(shapely.intersects(geometry, block))
            if not len(touched):
                continue
            rows = min(ROWS, source.height // part - start)
            corner = from_origin(bounds.left, top, size, size)
            label = rasterize(((geometry[i], int(i) + 1) for i in touched), (rows, width), transform=corner, dtype="int32")
            forest = source.read(1, window=Window(0, start * part, source.width, rows * part)) == 1
            lat = np.radians(top - (np.arange(rows) + 0.5) * size)
            cell = (np.radians(size) * RADIUS) ** 2 * np.cos(lat)  # km2
            count = len(out)
            if loss_source:
                thirds = forest.reshape(rows * 2, 3, width * 2, 3).sum(axis=(1, 3), dtype="uint8")
                share = thirds.reshape(rows, 2, width, 2).sum(axis=(1, 3), dtype="uint8") / 36
                loss = loss_source.read(1, window=Window(0, start * 2, width * 2, rows * 2))
                y, x = np.nonzero(loss > 20)
                region, year = label[y // 2, x // 2], loss[y, x].astype(int) + 2000
                lost = cell[y // 2] / 4 * thirds[y, x] / 9
                for k, wanted in enumerate(LOSS_YEARS):
                    use = year == wanted
                    out[:, 2 + k] += np.bincount(region[use], lost[use], count)
            else:
                share = forest.reshape(rows, part, width, part).sum(axis=(1, 3), dtype="uint16") / part**2
            inside = label > 0
            weight = np.broadcast_to(cell[:, None], label.shape)[inside]
            out[:, 0] += np.bincount(label[inside], weight, count)
            out[:, 1] += np.bincount(label[inside], weight * share[inside], count)
    table = pd.DataFrame(out[1:], index=near.index, columns=COLUMNS)
    if loss_source:
        loss_source.close()
    else:
        table[COLUMNS[2:]] = np.nan
    return table[table.grid_km2 > 0]


def build(raw, ids, workers=2):
    """Table with the painted area, the forest of 2020 and its loss in each year, km2."""
    raw = Path(raw)
    jobs = []
    for file in sorted((raw / "jrc_forest_2020").glob("*.tif")):
        loss = raw / "hansen" / file.name
        jobs.append((str(file), str(loss) if loss.exists() else None))
    if not jobs:
        raise FileNotFoundError(f"no tiles in {raw / 'jrc_forest_2020'}")
    with ProcessPoolExecutor(workers, initializer=_start, initargs=(str(raw), ids)) as pool:
        parts = [part for part in pool.map(_tile, jobs) if part is not None]
    table = pd.concat(parts).groupby(level=0).sum(min_count=1).reindex(ids)
    return table.round(5).rename_axis("region_id").reset_index()
