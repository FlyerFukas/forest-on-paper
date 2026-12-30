import json
import shutil
import subprocess

import numpy as np
import pandas as pd
import pytest

from forest_on_paper import indices
from forest_on_paper.config import WITHHELD


def test_scale_by_hand():
    values = pd.Series([0.0, 5.0, 10.0, 20.0, np.nan])
    assert indices.scale(values, [0, 10]).tolist()[:4] == [0, 0.5, 1, 1]
    assert indices.scale(values, [0, 10], direction=-1).tolist()[:4] == [1, 0.5, 0, 0]
    assert indices.scale(pd.Series([9.0]), [0, 99], log=True)[0] == pytest.approx(0.5)


def test_combine_by_hand():
    columns = [np.array([1.0, 0.0, 0.25]), np.array([1.0, 1.0, 1.0])]
    assert indices.combine(columns, [1, 1], "mean") == pytest.approx([100, 50, 62.5])
    assert indices.combine(columns, [1, 1], "multiply") == pytest.approx([100, 0, 50])
    assert indices.combine(columns, [1, 1], "topsis") == pytest.approx([100, 50, 100 * 17**0.5 / (3 + 17**0.5)])


def test_definitions_are_complete(root):
    _, layers = indices.load_layers(root)
    limits = indices.load_limits(root)
    found = indices.definitions(root, layers)
    assert [i["id"] for i in found] == [
        "forest", "green", "farming", "heat_drought", "water_stress", "fire", "human_pressure",
    ]
    for index in found:
        assert sum(p["weight"] for p in index["parts"]) == 100
        assert all(p["id"] in limits.index and p["limits"][0] < p["limits"][1] for p in index["parts"])


def test_study_limits_come_from_the_layers(root):
    # protected_area is left out: its limits were set with the official sites of Turkey
    _, layers = indices.load_layers(root)
    limits = indices.load_limits(root).drop("protected_area")
    for layer, row in limits.iterrows():
        value = indices.main_value(layers[layer], bool(row.average))
        assert indices.percentiles(value) == [row.study_low, row.study_high], layer


def test_same_as_the_original_map(root, results):
    reference = pd.read_csv(root / "data/reference/indices.csv", index_col="region_id")
    scores = results["indices"]
    turkey = scores.index.str.startswith("TR")
    assert reference.green[turkey].isna().all() and scores.green[turkey].notna().all()
    for column in reference:
        use = ~turkey if column == "green" else np.ones(len(scores), bool)
        assert scores[column][use].isna().equals(reference[column][use].isna()), column
        assert (scores[column] - reference[column]).abs().max() == 0, column


def test_withheld_regions(results):
    scores = results["indices"].loc[list(WITHHELD)]
    assert scores[["forest", "fire"]].isna().all().all()  # they contain a fire layer
    assert scores[["farming", "water_stress"]].notna().all().all()


@pytest.mark.skipif(shutil.which("node") is None, reason="Node.js is not installed")
def test_page_gives_the_same_scores(root, results):
    code = """
      global.window = {};
      const fs = require('fs'), S = require(process.argv[1] + '/score.js');
      eval(fs.readFileSync(process.argv[1] + '/data.js', 'utf8'));
      const D = window.MAP_DATA, L = Object.fromEntries(D.layers.map((l) => [l.id, l]));
      console.log(JSON.stringify(Object.fromEntries(D.indices.map((x) => [x.id, Array.from(S.combine(
        x.parts.map((p) => S.scale(S.mainValue(L[p.id].values, L[p.id].index.average), p.limits, L[p.id].index.log, p.direction)),
        x.parts.map((p) => p.weight), x.method))]))));
    """
    run = subprocess.run(["node", "-e", code, str(root / "map")], capture_output=True, text=True, check=True)
    for name, page in json.loads(run.stdout).items():
        python = results["indices"][name].to_numpy()
        known = np.isfinite(python)
        assert np.abs(np.array(page, float)[known] - python[known]).max() < 0.00501, name
