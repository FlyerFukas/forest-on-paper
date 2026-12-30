import json
import re
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from forest_on_paper import borders, map_data
from forest_on_paper.config import WITHHELD


@pytest.fixture(scope="module")
def page(root):
    text = (root / "map/data.js").read_text(encoding="utf-8")
    return json.loads(text[len("window.MAP_DATA=") : text.rindex(";")])


def test_file_is_up_to_date(root, page):
    assert page == json.loads(json.dumps(map_data.build(root)))


def test_every_value_comes_from_the_tables(root, page):
    ids = [region[0] for region in page["regions"]]
    tables = [pd.read_csv(root / "data/map" / f, index_col="region_id") for f in ("layers.csv", "layers_osm.csv")]
    wide = pd.concat(tables, axis=1).loc[ids]
    seen = 0
    for layer in page["layers"]:
        for period, values in layer["values"].items():
            column = wide[f"{layer['id']}__{period.replace('-', '_')}"].to_numpy(float)
            assert np.array_equal(np.array(values, float), column, equal_nan=True)
            seen += 1
    assert seen == wide.shape[1]
    assert len(page["layers"]) == 56


def test_layers_agree_with_the_region_tables(page, data, results):
    ids = [region[0] for region in page["regions"]]
    layers = {layer["id"]: layer["values"] for layer in page["layers"]}
    mean = data["fire_weather_yearly"].groupby("region_id").fwi_summer.mean()
    assert np.nanmax(np.abs(np.array(layers["fire_weather"]["mean"], float) - mean[ids])) < 0.0501
    shown = pd.Series(layers["priority"]["2016-2026"], ids, dtype=float)
    ranking = results["ranking"].priority_probability.drop(list(WITHHELD)) * 100
    assert (shown.dropna() - ranking).abs().max() < 0.0051
    assert shown.notna().sum() == 1076


def test_withheld_regions_have_no_result(page):
    position = [region[0] for region in page["regions"]]
    for layer in page["layers"]:
        if layer["group"] == "Priority":
            for values in layer["values"].values():
                assert all(values[position.index(region)] is None for region in WITHHELD)


def test_page_needs_no_network(root):
    for name in ("index.html", "app.js", "score.js", "style.css"):
        text = (root / "map" / name).read_text(encoding="utf-8")
        text = text.replace("http://www.w3.org/2000/svg", "")
        assert not re.search(r"https?://|fetch\(|import ", text), name


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_browser_arithmetic_matches_python(root):
    rng = np.random.default_rng(3)
    u, w = rng.random((3, 200)), np.array([5.0, 2.0, 3.0])
    u[0, 0] = 0
    code = (
        "const S=require(process.argv[1]);const d=JSON.parse(require('fs').readFileSync(0));"
        "console.log(JSON.stringify(['multiply','topsis','mean'].map(m=>Array.from(S.combine(d.u,d.w,m)))))"
    )
    run = subprocess.run(
        ["node", "-e", code, str(root / "map/score.js")],
        input=json.dumps({"u": u.tolist(), "w": w.tolist()}), capture_output=True, text=True, check=True,
    )
    multiply, topsis, mean = np.array(json.loads(run.stdout))
    share = (w / w.sum())[:, None]
    with np.errstate(divide="ignore"):
        assert multiply == pytest.approx(100 * np.exp((share * np.log(u)).sum(axis=0)), abs=1e-6)
    best = np.sqrt(((share * (1 - u)) ** 2).sum(axis=0))
    worst = np.sqrt(((share * u) ** 2).sum(axis=0))
    assert topsis == pytest.approx(100 * worst / (best + worst), abs=1e-6)
    assert mean == pytest.approx(100 * (share * u).sum(axis=0), abs=1e-6)


def test_borders_are_simplified():
    square = [[0, 0], [1000, 0], [1000, 40], [1000, 1000], [0, 1000], [0, 0]]
    islet = [[5000, 5000], [5020, 5000], [5020, 5020], [5000, 5000]]
    shape = {"type": "MultiPolygon", "coordinates": [[square], [islet]]}
    text = json.dumps({"features": [
        {"properties": {"NUTS_ID": "AA111"}, "geometry": shape},
        {"properties": {"NUTS_ID": "ZZ999"}, "geometry": {"type": "Polygon", "coordinates": [square]}},
    ]})
    out = borders.simplify(text, ["AA111"])
    assert out == {"AA111": ["M0 0l10 0 0 -10 -10 0z", [0, -10, 10, 0]]}
    with pytest.raises(ValueError, match="BB222"):
        borders.simplify(text, ["AA111", "BB222"])


def test_data_file_has_no_borders(page):
    assert all(len(region) == 4 for region in page["regions"])


def test_downloaded_borders_fit_the_regions(root, page):
    file = root / "map/borders.js"
    if not file.exists():
        pytest.skip("borders not downloaded")
    text = file.read_text(encoding="utf-8")
    shapes = json.loads(text[text.index("{") : text.rindex(";")])
    assert set(shapes) == {region[0] for region in page["regions"]}
