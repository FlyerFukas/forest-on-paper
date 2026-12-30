"""Layers on the 1 km equal-area grid of the Global Human Settlement Layer (ESRI:54009).

Population density, urban population, people near forest and forest in the MODIS map. Every
cell is cut into parts of 100 m, and a region gets the parts that lie inside its border.
"""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import rasterio
import shapely
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.windows import Window

from . import regions

CRS = "ESRI:54009"
BLOCK = 400  # km
PART = 100  # metres
TILE = 1000  # km, tiles written by earth_engine.py
PAD = 12  # km around a block, for the surroundings of a cell
CITY = 30  # degree of urbanisation class "urban centre"
DENSE = 50  # people per km2
COAST = 5000  # metres
MODIS_YEARS = range(2019, 2025)


def project(shapes):
    """Region shapes in the equal-area projection, with extra points on long straight lines."""
    return gpd.GeoSeries(shapely.segmentize(shapes.geometry.to_numpy(), 0.1), crs=4326).to_crs(CRS).to_numpy()


def population_file(raw):
    return next((Path(raw) / "ghsl").glob("GHS_POP_E2020_*_54009_1000_*.tif"))


def _blocks(geometry, transform):
    """Upper left cells of the blocks that touch a region."""
    tree = shapely.STRtree(geometry)
    x0, y0, x1, y1 = shapely.total_bounds(geometry)
    for row in range(int((transform.f - y1) / 1000) // BLOCK * BLOCK, int((transform.f - y0) / 1000) + 1, BLOCK):
        for col in range(int((x0 - transform.c) / 1000) // BLOCK * BLOCK, int((x1 - transform.c) / 1000) + 1, BLOCK):
            left, top = transform.c + col * 1000, transform.f - row * 1000
            box = shapely.box(left, top - BLOCK * 1000, left + BLOCK * 1000, top)
            touched = np.sort(tree.query(box, predicate="intersects"))
            if len(touched):
                yield row, col, left, top, touched


def _paint(geometry, touched, left, top):
    side = BLOCK * 1000 // PART
    if not len(touched):
        return np.zeros((side, side), "int32")
    corner = from_origin(left, top, PART, PART)
    return rasterize(((geometry[i], int(i) + 1) for i in touched), (side, side), transform=corner, dtype="int32")


def _parts(label, per_km):
    """Region, cell and share of the cell for every pair; per_km: cells per km (1 or 2)."""
    size = 10 // per_km  # parts per cell side
    side = label.shape[0]
    place = np.flatnonzero(label)
    cell = place // side // size * (side // size) + place % side // size
    pair, count = np.unique((label.ravel()[place].astype(np.int64) - 1) * (side // size) ** 2 + cell, return_counts=True)
    return pair // (side // size) ** 2, pair % (side // size) ** 2, count / size**2


def _read(source, row, col, pad=0):
    side = BLOCK + 2 * pad
    window = Window(col - pad, row - pad, side, side)
    return np.nan_to_num(source.read(1, window=window, boundless=True, fill_value=0).astype(float)).clip(0)


def urban_population(raw, ids):
    """People in all cells and in cells of cities."""
    geometry = project(regions.load(raw, ids, crs=4326))
    out = np.zeros((2, len(ids)))
    classes = next((Path(raw) / "ghsl").glob("GHS_SMOD_E2020_*_54009_1000_*.tif"))
    with rasterio.open(population_file(raw)) as people, rasterio.open(classes) as kind:
        for row, col, left, top, touched in _blocks(geometry, people.transform):
            region, cell, share = _parts(_paint(geometry, touched, left, top), 1)
            person = _read(people, row, col).ravel()[cell] * share
            city = _read(kind, row, col).ravel()[cell] == CITY
            out[0] += np.bincount(region, person, len(ids))
            out[1] += np.bincount(region, person * city, len(ids))
    return pd.DataFrame({"region_id": ids, "people": out[0], "people_in_cities": out[1]}).round(4)


def _tiles(folder, row, col, per_km, dtype):
    """Block put together from the Earth Engine tiles. No tile means open sea: 0."""
    out = np.zeros((BLOCK * per_km, BLOCK * per_km), dtype)
    for a in range(row // TILE * TILE, row + BLOCK, TILE):
        for b in range(col // TILE * TILE, col + BLOCK, TILE):
            file = folder / f"{a}_{b}.npy"
            if not file.exists():
                continue
            y0, y1, x0, x1 = max(row, a), min(row + BLOCK, a + TILE), max(col, b), min(col + BLOCK, b + TILE)
            tile = np.load(file, mmap_mode="r")
            cut = tile[(y0 - a) * per_km : (y1 - a) * per_km, (x0 - b) * per_km : (x1 - b) * per_km]
            out[(y0 - row) * per_km : (y1 - row) * per_km, (x0 - col) * per_km : (x1 - col) * per_km] = cut
    return out


def surroundings(people, transform, row, col):
    """Mean population density of the 5 x 5 km around each cell of a block.

    people: block with PAD cells on each side. The projection keeps areas but bends
    directions, so the 25 sample points are placed by true kilometres east and north.
    """
    radius = 6378137.0
    y = transform.f - 1000 * (row + np.arange(BLOCK) + 0.5)
    x = transform.c + 1000 * (col + np.arange(BLOCK) + 0.5)
    theta = np.arcsin(np.clip(y / (np.sqrt(2) * radius), -0.99999, 0.99999))
    lat = np.arcsin(np.clip((2 * theta + np.sin(2 * theta)) / np.pi, -1, 1))
    c, cl = np.cos(theta), np.cos(lat)
    lon = np.clip(x[None] * np.pi / (2 * np.sqrt(2) * radius * c[:, None]), -np.pi, np.pi)
    east = (2 * np.sqrt(2) / np.pi * c / cl)[:, None]
    north = (np.sqrt(2) * np.pi / 4 * cl / c)[:, None]
    bend = -(np.sqrt(2) / 2) * lon * (np.sin(theta) * cl / c**2)[:, None]
    rows, cols = np.mgrid[0:BLOCK, 0:BLOCK]
    total = np.zeros((BLOCK, BLOCK))
    for n in range(-2, 3):
        for e in range(-2, 3):
            i = np.clip(np.rint(rows - n * north), -PAD, BLOCK + PAD - 1).astype(int) + PAD
            j = np.clip(np.rint(cols + e * east + n * bend), -PAD, BLOCK + PAD - 1).astype(int) + PAD
            total += people[i, j]
    return total / 25


def people_near_forest(raw, ids):
    """Forest area, forest with at least 50 people per km2 around it, and forest times density."""
    geometry = project(regions.load(raw, ids, crs=4326))
    out = np.zeros((3, len(ids)))
    with rasterio.open(population_file(raw)) as people:
        for row, col, left, top, touched in _blocks(geometry, people.transform):
            region, cell, share = _parts(_paint(geometry, touched, left, top), 1)
            forest = _tiles(Path(raw) / "jrc_forest_share", row, col, 1, "uint16").ravel()[cell] / 1e4 * share
            density = surroundings(_read(people, row, col, PAD), people.transform, row, col).ravel()[cell]
            out[0] += np.bincount(region, forest, len(ids))
            out[1] += np.bincount(region, forest * (density >= DENSE), len(ids))
            out[2] += np.bincount(region, forest * density, len(ids))
    return pd.DataFrame({
        "region_id": ids, "forest_km2": out[0], "forest_near_settlement_km2": out[1], "forest_times_density": out[2],
    }).round(4)


def modis_forest(raw, ids):
    """Forest area in the MODIS land cover maps (IGBP classes 1 to 5) and the painted area."""
    geometry = project(regions.load(raw, ids, crs=4326))
    out = np.zeros((1 + len(MODIS_YEARS), len(ids)))
    with rasterio.open(population_file(raw)) as grid:
        transform = grid.transform
    for row, col, left, top, touched in _blocks(geometry, transform):
        region, cell, share = _parts(_paint(geometry, touched, left, top), 2)
        bits = _tiles(Path(raw) / "modis_forest", row, col, 2, "uint8").ravel()[cell]
        out[0] += np.bincount(region, share / 4, len(ids))
        for k in range(len(MODIS_YEARS)):
            out[1 + k] += np.bincount(region, (bits >> k & 1) * share / 4, len(ids))
    table = pd.DataFrame({"region_id": ids, "area_km2": out[0]})
    for k, year in enumerate(MODIS_YEARS):
        table[f"forest_{year}_km2"] = out[1 + k]
    return table.round(4)


def population(raw, ids):
    """Inhabitants of every region.

    The people of a cell are spread over its parts on land, so that nobody is placed in the
    sea. People in cells that touch no land at all go to the nearest region within 5 km:
    the drawings of small islands are coarse. Land of other countries keeps its people.
    """
    geometry = project(regions.load(raw, ids, crs=4326))
    own = {i[:2] for i in ids}
    world = gpd.read_file(Path(raw) / "boundaries/geoBoundariesCGAZ_ADM0.gpkg", bbox=(-35, 25, 50, 75))
    others = project(world[~world.shapeGroup.isin(ISO[c] for c in own)].set_crs(4326, allow_override=True))
    tree, other_tree = shapely.STRtree(geometry), shapely.STRtree(others)
    out = np.zeros(len(ids))
    with rasterio.open(population_file(raw)) as people:
        grown = shapely.buffer(shapely.box(*shapely.total_bounds(geometry)), COAST)
        for row, col, left, top, _ in _blocks(np.array([grown]), people.transform):
            person = _read(people, row, col).ravel()
            box = shapely.box(left, top - BLOCK * 1000, left + BLOCK * 1000, top)
            if not person.any() or not len(tree.query(box, predicate="dwithin", distance=COAST)):
                continue
            label = _paint(geometry, np.sort(tree.query(box, predicate="intersects")), left, top)
            foreign = _paint(others, np.sort(other_tree.query(box, predicate="intersects")), left, top)
            merged = np.where(label > 0, label, np.where(foreign > 0, len(ids) + 1, 0))
            region, cell, share = _parts(merged, 1)
            land = np.bincount(cell, share, BLOCK**2)
            use = region < len(ids)
            out += np.bincount(region[use], (person[cell] * share / land[cell])[use], len(ids))
            sea = np.flatnonzero((land == 0) & (person > 0))
            points = shapely.points(left + 1000 * (sea % BLOCK + 0.5), top - 1000 * (sea // BLOCK + 0.5))
            found, nearest = tree.query_nearest(points, max_distance=COAST, all_matches=False)
            out += np.bincount(nearest, person[sea[found]], len(ids))
    return pd.DataFrame({"region_id": ids, "people": out.round(1)})


ISO = dict(zip(
    ["AT", "BE", "BG", "CY", "CZ", "DE", "DK", "EE", "EL", "ES", "FI", "FR", "HR", "HU", "IE", "IT", "LT", "LU", "LV", "MT", "NL", "PL", "PT", "RO", "SE", "SI", "SK", "TR"],
    ["AUT", "BEL", "BGR", "CYP", "CZE", "DEU", "DNK", "EST", "GRC", "ESP", "FIN", "FRA", "HRV", "HUN", "IRL", "ITA", "LTU", "LUX", "LVA", "MLT", "NLD", "POL", "PRT", "ROU", "SWE", "SVN", "SVK", "TUR"],
    strict=True,
))
