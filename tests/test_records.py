"""The comparison of records and satellites, with made-up official numbers."""

import json

import pandas as pd
import pytest

from forest_on_paper import cli, records
from forest_on_paper.tables import TableError


@pytest.fixture
def official(data):
    area = data["regions"].area_km2
    rows = [("TR323", 2020, area["TR323"] * 50, 100.0), ("TR323", 2021, None, 200.0), ("PT194", 2021, None, 0.0)]
    return pd.DataFrame(rows, columns=records.COLUMNS)  # 50 ha per km2 is a share of 50 %


def test_comparison_by_hand(root, data, official):
    table, yearly = records.compare(root, official)
    jrc = pd.read_csv(root / "data/processed/forest_area_jrc.csv", index_col="region_id").forest_2020_jrc_pct
    row = table.loc["TR323"]
    assert row.forest_record_pct == pytest.approx(50)
    assert row.forest_difference_points == pytest.approx(50 - jrc["TR323"])
    assert row.burned_record_km2 == pytest.approx(3)
    burned = data["burned_area_yearly"].query("region_id == 'TR323' and year in (2020, 2021)")
    assert row.burned_satellite_km2 == pytest.approx(burned.burned_natural_km2.sum())
    assert row.large_fire_difference == 1  # 544 km2 in 2021 against 3 km2
    assert table.loc["PT194", "fire_years"] == 1  # only the year with a record counts
    assert yearly.loc["TR323", 2021] == pytest.approx(2 / data["regions"].area_km2["TR323"] * 100)


def test_wrong_tables_are_refused(root, official, tmp_path):
    with pytest.raises(TableError, match="unknown regions"):
        records.compare(root, official.replace("PT194", "XX000"))
    with pytest.raises(TableError, match="negative"):
        records.compare(root, official.assign(burned_ha=-1.0))
    with pytest.raises(TableError, match="no OGM"):
        records.read_ogm(tmp_path)


def test_ogm_tables_are_found_by_their_title(tmp_path):
    pytest.importorskip("openpyxl")
    fires = [
        ["2.14 İllere göre orman yangınlarının dağılımı, 2024", None, None, None, None, None, None, None],
        ["TR", "Türkiye", 9, 90, "TR323", "Muğla", 5, 40.5],
        ["TR100", "İstanbul", 4, 9.5, "TR423", "Bolu", "-", "-"],
    ]
    forest = [["1.8 Orman alanının il düzeyinde dağılımı, 2020"], ["TR323", "Muğla", 800000, 1, 2]]
    folder = tmp_path / "2024" / "tables"
    folder.mkdir(parents=True)
    pd.DataFrame(fires).to_excel(folder / "a.xlsx", header=False, index=False)
    pd.DataFrame(forest).to_excel(folder / "b.xlsx", header=False, index=False)
    pd.DataFrame([["Another table"]]).to_excel(folder / "c.xlsx", header=False, index=False)
    (folder / "broken.xlsx").write_text("not a workbook")
    table = records.read_ogm(tmp_path).set_index(["region_id", "year"])
    assert table.burned_ha.dropna().to_dict() == {("TR100", 2024): 9.5, ("TR323", 2024): 40.5, ("TR423", 2024): 0.0}
    assert table.forest_ha.dropna().to_dict() == {("TR323", 2020): 800000}


def test_command_with_a_csv_file(root, official, tmp_path, monkeypatch):
    file = tmp_path / "record.csv"
    official.to_csv(file, index=False)
    written = {}

    def catch(root, table, yearly):  # do not touch map/records.js of the user
        (tmp_path / "map").mkdir()
        (tmp_path / "data").mkdir()
        monkeypatch.setattr(records, "study_regions", lambda _: real_regions)
        written["file"] = original(tmp_path, table, yearly)
        return written["file"]

    real_regions, original = records.study_regions(root), records.write_map
    monkeypatch.setattr(records, "write_map", catch)
    assert cli.main(["--root", str(root), "records", "--csv", str(file), "--out", str(tmp_path / "out")]) == 0
    assert len(pd.read_csv(tmp_path / "out/record_and_satellite.csv")) == 2
    text = written["file"].read_text(encoding="utf-8")
    layers = json.loads(text[text.index("{") : text.rindex(";")])["layers"]
    assert [layer["id"] for layer in layers] == [row["layer_id"] for row in records.CATALOGUE]
    place = list(real_regions.index).index("TR323")
    assert layers[0]["values"]["2020"][place] == 50
    assert sum(v is not None for v in layers[0]["values"]["2020"]) == 1
