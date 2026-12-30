"""Water layers: scarcity and nitrogen scores, reservoirs, and river flow in a scenario."""

from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely
import xarray as xr
from rasterio.features import rasterize
from rasterio.transform import from_origin

from . import regions

STEP = 60  # helper cells per degree
NORTH, SOUTH, WEST, EAST = 73, 27, -32, 46
MODELS = ["gfdl-esm4", "ipsl-cm6a-lr", "mpi-esm1-2-hr", "mri-esm2-0", "ukesm1-0-ll"]
MIN_FLOW = 0.1  # m3/s; below this the river model is not reliable (limit of its authors)
MIN_CELLS = 5  # river cells a region needs
MIN_AGREE = 4  # of the five climate models


def paint(shapes, ids):
    """Region number of every 1/60 degree cell, 0 outside. Small regions are painted last."""
    order = np.argsort(-shapes.to_crs(3035).area.to_numpy())
    size = ((NORTH - SOUTH) * STEP, (EAST - WEST) * STEP)
    corner = from_origin(WEST, NORTH, 1 / STEP, 1 / STEP)
    geometry = shapes.geometry.to_numpy()
    label = rasterize(((geometry[i], i + 1) for i in order), size, transform=corner, dtype="int32")
    for i in np.flatnonzero(np.bincount(label.ravel(), minlength=len(ids) + 1)[1:] == 0):
        point = geometry[i].representative_point()  # region smaller than a cell
        label[int((NORTH - point.y) * STEP), int((point.x - WEST) * STEP)] = i + 1
    return label


def _pieces(label, other, count):
    """Pairs of region and cell of another grid with their area weight."""
    y, x = np.nonzero(label)
    pair = (label[y, x].astype(np.int64) - 1) * count + other(y, x)
    unique, position = np.unique(pair, return_inverse=True)
    weight = np.bincount(position, np.cos(np.radians(NORTH - (y + 0.5) / STEP)))
    return unique // count, unique % count, weight


def scores(raw, label, count):
    """Scarcity and nitrogen score: mean of the source units, if at least half the region has one."""
    source = "zip://" + str(Path(raw) / "water/sbtn_son_water_v2_adm1_shp.zip") + "!sbtn_son_water_v2_adm1.shp"
    units = gpd.read_file(source, bbox=(WEST, SOUTH, EAST, NORTH)).to_crs(4326)
    units = units[units.geometry.notna()].reset_index(drop=True)
    corner = from_origin(WEST, NORTH, 1 / STEP, 1 / STEP)
    painted = rasterize(((g, i + 1) for i, g in enumerate(units.geometry)), label.shape, transform=corner, dtype="int32")
    region, unit, weight = _pieces(label, lambda y, x: painted[y, x], len(units) + 1)
    out = []
    for column in ("wa_max_n", "nox_n"):
        value = pd.to_numeric(units[column], errors="coerce").to_numpy()
        value = np.r_[np.nan, np.where((value >= 1) & (value <= 5), value, np.nan)][unit]
        known = np.isfinite(value)
        total = np.bincount(region, weight, count)
        found = np.bincount(region[known], weight[known], count)
        mean = np.bincount(region[known], (weight * value)[known], count)
        with np.errstate(divide="ignore", invalid="ignore"):
            out.append(np.where(found / total >= 0.5, mean / found, np.nan))
    return out


def reservoirs(raw, shapes):
    """Reservoir volume per region in million m3.

    Left out: unreliable entries, locks, removed and planned dams, and dams at the outlet of
    natural lakes, because the source counts the water of the lake as well.
    """
    folder = Path(raw) / "water/GDW_v1_0_shp"
    dams = gpd.read_file(next(folder.rglob("*barriers*.shp")), ignore_geometry=True)
    bad = (
        dams.QUALITY.str.startswith("5") | (dams.DAM_TYPE == "Lock")
        | dams.TIMELINE.isin(["Removed", "Destroyed", "Planned", "Under construction", "Subsumed"])
        | dams.LAKE_CTRL.isin(["Yes", "Maybe", "Enlarged"])
    )
    dams = dams[~bad & (dams.CAP_MCM > 0) & dams.LONG_RIV.between(WEST, EAST) & dams.LAT_RIV.between(SOUTH, NORTH)]
    geometry = shapely.make_valid(shapes.geometry.to_numpy())
    tree = shapely.STRtree(geometry)
    points = shapely.points(dams.LONG_RIV.to_numpy(float), dams.LAT_RIV.to_numpy(float))
    place = np.full(len(points), -1)
    dam, region = tree.query(points, predicate="intersects")
    place[dam[::-1]] = region[::-1]
    return np.bincount(place[place >= 0], dams.CAP_MCM.to_numpy(float)[place >= 0], len(shapes))


def _weighted_median(region, value, weight, count):
    order = np.lexsort((value, region))
    region, value, weight = region[order], value[order], weight[order]
    total = np.bincount(region, weight, count)
    running = np.cumsum(weight) - np.r_[0, np.cumsum(total)[:-1]][region]
    first = np.unique(region[running >= total[region] / 2], return_index=True)
    out = np.full(count, np.nan)
    out[first[0]] = value[running >= total[region] / 2][first[1]]
    return out


def river_flow(raw, label, count):
    """Change of river flow 2041-2060 against 2005-2020 in percent, scenario SSP3-7.0.

    Median of the river cells, then of the five models. Empty if fewer than four models agree
    on the direction.
    """
    columns = 360 * 12  # the model grid has 5 arc minutes
    row0, col0 = (90 - NORTH) * STEP, (180 + WEST) * STEP
    region, cell, weight = _pieces(
        label, lambda y, x: (y + row0) // 5 * columns + (x + col0) // 5, 180 * 12 * columns
    )
    changes = []
    for model in MODELS:
        flow = []
        for period in ("2005_2020", "2041_2060"):
            file = next((Path(raw) / "water/dynqual" / model).glob(f"discharge_*_ssp370_{period}.nc"))
            with xr.open_dataset(file) as data:
                grid = data["dis"].transpose("time", "lat", "lon")
                if not (float(grid.lat[0]) > 0 > float(grid.lon[0])):
                    raise ValueError(f"{file.name}: unexpected grid order")
                flow.append(grid.isel(time=0).values.astype("float32").ravel()[cell])
        river = flow[0] >= MIN_FLOW
        with np.errstate(divide="ignore", invalid="ignore"):
            change = (flow[1] / flow[0] - 1) * 100
        use = river & np.isfinite(change)
        median = _weighted_median(region[use], change[use], weight[use], count)
        changes.append(np.where(np.bincount(region[river], minlength=count) < MIN_CELLS, np.nan, median))
    changes = np.array(changes)
    agree = np.maximum((changes > 0).sum(axis=0), (changes < 0).sum(axis=0))
    return np.where(agree >= MIN_AGREE, np.median(changes, axis=0), np.nan)


def build(raw, ids, people):
    """Water table. people: inhabitants of every region, in the order of `ids`."""
    shapes = regions.load(raw, ids, crs=4326)
    label = paint(shapes, ids)
    scarcity, nitrogen = scores(raw, label, len(ids))
    volume = reservoirs(raw, shapes)
    people = np.asarray(people, float)
    return pd.DataFrame({
        "region_id": ids,
        "water_scarcity": scarcity.round(4),
        "nitrogen_pollution": nitrogen.round(4),
        "reservoir_volume_mcm": volume.round(3),
        "reservoir_capacity_m3_per_person": np.where(people >= 1000, volume * 1e6 / np.maximum(people, 1), np.nan).round(3),
        "river_flow_change_pct": river_flow(raw, label, len(ids)).round(4),
    })
