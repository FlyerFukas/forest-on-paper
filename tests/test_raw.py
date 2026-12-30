"""Small made-up inputs for the steps that turn source files into region tables."""

import json

import numpy as np
import pytest

gpd = pytest.importorskip("geopandas")
pytest.importorskip("rasterio")
pytest.importorskip("pyogrio")
from shapely.geometry import box

from forest_on_paper.raw import effis, grids, osm_green, population, water


def test_overlap_mean_uses_the_shared_area():
    lat, lon = np.array([0.125]), np.array([0.125, 0.375])
    region = box(0.125, 0, 0.5, 0.25)  # half of the first cell and all of the second
    weights = grids.overlap_weights([region], lat, lon)
    assert grids.overlap_mean(np.array([3.0, 6.0]), weights)[0] == pytest.approx(5)
    assert grids.overlap_mean(np.array([np.nan, 6.0]), weights)[0] == pytest.approx(6)


def test_effis_leaves_out_farmland_and_small_fires():
    shapes = gpd.GeoDataFrame({"region_id": ["A", "B"]}, geometry=[box(0, 0, 10000, 10000), box(10000, 0, 20000, 10000)], crs=3035)
    fires = gpd.GeoDataFrame({c: [0, 0] for c in effis.NATURAL}, geometry=[box(8000, 0, 10100, 1000), box(0, 5000, 500, 5500)], crs=3035)
    fires["CONIFER"] = [60, 100]
    burned = effis.burned_natural(fires, shapes)
    assert burned["A"] == pytest.approx(2.0 * 0.6)  # the 25 ha fire is too small
    assert burned["B"] == pytest.approx(0.1 * 0.6)  # part of a large fire: counts although it is 10 ha


def test_people_near_forest():
    forest, people = np.zeros((9, 9)), np.zeros((9, 9))
    forest[4, 4], people[4, 6] = 1, 250
    label = np.ones((9, 9), int)
    assert population.near_forest(forest, people, label, 1)[0] == pytest.approx(10)  # 250 / 25 cells


def test_mapped_green_counts_overlaps_once(tmp_path):
    def item(shape, tags):
        return json.dumps({"type": "Feature", "properties": tags, "geometry": shape.__geo_interface__})

    to_degrees = lambda s: gpd.GeoSeries([s], crs=3035).to_crs(4326).iloc[0]
    x, y = 4321000, 3210000
    park, forest = box(x, y, x + 500, y + 1000), box(x + 250, y, x + 750, y + 1000)
    reserve = box(x, y, x + 1000, y + 1000)
    file = tmp_path / "green.geojsonseq"
    lines = [
        item(to_degrees(park), {"leisure": "park"}), item(to_degrees(forest), {"landuse": "forest"}),
        item(to_degrees(reserve), {"leisure": "nature_reserve"}), item(to_degrees(reserve), {"building": "yes"}),
    ]
    file.write_text("\x1e" + "\n\x1e".join(lines) + "\n", encoding="utf-8")
    region = gpd.GeoDataFrame({"geometry": [box(x, y, x + 1000, y + 2000)]}, index=["A"], crs=3035)
    row = osm_green.green_shares(osm_green.read_sequence(file), region).iloc[0]
    assert row.osm_parks_pct == pytest.approx(25, abs=0.1)
    assert row.osm_green_without_protected_pct == pytest.approx(37.5, abs=0.1)
    assert row.osm_green_pct == pytest.approx(50, abs=0.1)


def test_weighted_median_per_region():
    region = np.array([0, 0, 0, 2, 2])
    value = np.array([5.0, 1.0, 9.0, 4.0, 8.0])
    weight = np.array([1.0, 1.0, 3.0, 2.0, 1.0])
    median = water._weighted_median(region, value, weight, 3)
    assert median[[0, 2]].tolist() == [9, 4] and np.isnan(median[1])


def test_small_region_is_painted():
    shapes = gpd.GeoDataFrame(geometry=[box(10, 40, 12, 42), box(20.001, 45.001, 20.002, 45.002)], crs=4326)
    label = water.paint(shapes, ["A", "B"])
    assert (label == 1).sum() == 120 * 120 and (label == 2).sum() == 1
