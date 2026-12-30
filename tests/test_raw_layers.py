"""Steps behind the map layers, with small made-up inputs, and the table in docs/RAW_DATA.md."""

import re

import numpy as np
import pandas as pd
import pytest

pytest.importorskip("geopandas")
pytest.importorskip("rasterio")
pytest.importorskip("scipy")
import geopandas as gpd
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import box

from forest_on_paper import indices
from forest_on_paper.raw import (
    __main__ as command,
)
from forest_on_paper.raw import (
    active_fires,
    effis,
    equal_area,
    fine_grid,
    forest_tiles,
    layers,
    osm_green,
    worldcover,
)


def test_every_layer_has_a_source(root):
    catalogue, _ = indices.load_layers(root)
    assert set(catalogue.layer_id) == set(layers.SOURCES) | set(layers.FROM_TABLES)
    steps = {*command.SIMPLE, *command.EARTH_ENGINE, *command.OTHER}
    assert {step for step, _, _ in layers.SOURCES.values()} <= steps
    text = (root / "docs/RAW_DATA.md").read_text(encoding="utf-8")
    listed = dict(re.findall(r"^\| `(\w+)` \| `([\w.-]+)` \| `[^|]+\.py` \|", text, flags=re.MULTILINE))
    assert listed == {**{k: v[0] for k, v in layers.SOURCES.items()}, **layers.FROM_TABLES}


def test_layers_from_the_region_tables(root):
    _, published = indices.load_layers(root)
    made = layers.from_tables(root)
    for name in made:
        for period, values in made[name].items():
            rounded = layers._rounded(values, layers.DECIMALS.get(name))
            old = published[name][period].reindex(values.index).astype(float)
            assert rounded.isna().equals(old.isna()) and (rounded - old).abs().max() == 0, name


def test_fine_grid_uses_the_nearest_cell():
    shapes = gpd.GeoDataFrame(geometry=[box(10, 40, 10.5, 40.5), box(20, 50, 20.01, 50.01)], crs=4326)
    painted = fine_grid.FineRegions(shapes)
    lat, lon = np.arange(60, 29.9, -0.25), np.arange(0, 30.1, 0.25)
    values = np.full((len(lat), len(lon)), 7.0)
    assert painted.mean(values, lat, lon)[0] == pytest.approx(7)
    values[:, :] = np.nan
    values[np.argmin(abs(lat - 50.25)), np.argmin(abs(lon - 20.25))] = 3
    out = painted.mean(values, lat, lon)
    assert np.isnan(out[0]) and out[1] == 3  # filled cell within 0.75 degrees of the small region


def test_fire_detections_count_once_per_cell_and_day():
    records = pd.DataFrame({
        "latitude": [40.0, 40.0001, 40.0, 40.0, 41.0], "longitude": [30.0, 30.0001, 30.0, 30.0, 30.0],
        "acq_date": ["2024-07-01", "2024-07-01", "2024-07-02", "2024-07-03", "2024-07-01"],
        "confidence": [80, 90, 60, 20, 50],
    })
    assert sorted(active_fires.cell_days(records).days) == [1, 2]  # the third day has low confidence


def test_fire_details():
    shapes = gpd.GeoDataFrame(
        {"region_id": ["A", "B"]}, geometry=[box(0, 0, 10000, 10000), box(10000, 0, 20000, 10000)], crs=3035
    )
    names = sorted({c for columns in effis.GROUPS.values() for c in columns})
    fires = gpd.GeoDataFrame({c: [0] for c in names}, geometry=[box(9000, 0, 11000, 1000)], crs=3035)
    fires["id"], fires["CONIFER"], fires["PERCNA2K"] = 1, 50, 100
    out = effis.fire_details(fires, shapes)
    assert out.fires.tolist() == [1, 1]  # a fire across the border counts in both
    assert out.burned_km2.tolist() == pytest.approx([1, 1])
    assert out.forest_km2.tolist() == pytest.approx([0.5, 0.5]) and out.natura_km2.tolist() == pytest.approx([1, 1])


def test_forest_tile_and_loss(tmp_path, monkeypatch):
    size = 0.06  # degrees; 720 JRC cells and 240 Hansen cells
    forest, loss = np.zeros((720, 720), "uint8"), np.zeros((240, 240), "uint8")
    forest[:360] = 1  # northern half is forest
    loss[:60] = 21  # a quarter of the tile is lost in 2021, all of it forest
    loss[200:] = 22  # loss outside the forest does not count
    for name, cells in (("forest", forest), ("loss", loss)):
        step = size / len(cells)
        with rasterio.open(
            tmp_path / f"{name}.tif", "w", driver="GTiff", width=len(cells), height=len(cells), count=1,
            dtype="uint8", crs=4326, transform=from_origin(20, 50, step, step),
        ) as target:
            target.write(cells, 1)
    monkeypatch.setattr(forest_tiles, "_shapes", gpd.GeoDataFrame(geometry=[box(19, 49, 21, 51)], index=["A"], crs=4326))
    row = forest_tiles._tile((str(tmp_path / "forest.tif"), str(tmp_path / "loss.tif"))).loc["A"]
    assert row.forest_2020_km2 / row.grid_km2 == pytest.approx(0.5, abs=1e-3)
    assert row.loss_2021_km2 / row.forest_2020_km2 == pytest.approx(0.5, abs=1e-3)
    assert row.loss_2022_km2 == 0
    alone = forest_tiles._tile((str(tmp_path / "forest.tif"), None)).loc["A"]
    assert alone.forest_2020_km2 == pytest.approx(row.forest_2020_km2, rel=1e-6) and np.isnan(alone.loss_2021_km2)


def test_parts_of_a_cell():
    label = np.zeros((4000, 4000), "int32")
    label[:10, :15] = 1  # one and a half cells of 1 km
    region, cell, share = equal_area._parts(label, 1)
    assert region.tolist() == [0, 0] and cell.tolist() == [0, 1] and share.tolist() == [1, 0.5]


def test_surroundings_of_an_even_population():
    side = equal_area.BLOCK + 2 * equal_area.PAD
    transform = from_origin(-18041000, 9000000, 1000, 1000)
    density = equal_area.surroundings(np.full((side, side), 40.0), transform, 4000, 19000)
    assert density == pytest.approx(np.full((equal_area.BLOCK, equal_area.BLOCK), 40.0))


def test_land_cover_of_a_tile():
    assert worldcover.tile_name(36, 27) == "N36E027" and worldcover.tile_name(36, -9) == "N36W009"
    cells = np.full((worldcover.SIDE, worldcover.SIDE), 10, "uint8")
    cells[:, worldcover.SIDE // 2 :] = 40
    area = worldcover.class_areas(cells, [box(27.5, 37, 29.5, 38)], 36, 27)[0]
    names = list(worldcover.CLASSES.values())
    assert area[names.index("tree_cover")] == pytest.approx(area[names.index("cropland")], rel=1e-2)
    assert area.sum() == pytest.approx(19500, rel=0.02)  # 2 by 1 degree at 37.5 north


def test_buildings(tmp_path):
    region = gpd.GeoDataFrame({"geometry": [box(4321000, 3210000, 4322000, 3211000)]}, index=["A"], crs=3035)
    house = gpd.GeoSeries([box(4321100, 3210100, 4321200, 3210200)], crs=3035).to_crs(4326).iloc[0]
    lines = [{"building": "yes"}, {"building": "no"}, {"leisure": "park"}]
    file = tmp_path / "x.geojsonseq"
    import json

    file.write_text("".join(
        "\x1e" + json.dumps({"type": "Feature", "properties": p, "geometry": house.__geo_interface__}) + "\n" for p in lines
    ), encoding="utf-8")
    row = osm_green.buildings(file, region).iloc[0]
    assert row.buildings_per_km2 == pytest.approx(1) and row.buildings_pct == pytest.approx(1, abs=0.01)
