import numpy as np
import pandas as pd
import pytest

from wildfire_priority import criteria, tables


def test_region_counts(root, data):
    everything = pd.read_csv(root / "data/processed/regions.csv")
    assert len(everything) == 1246
    assert (everything.country == "TR").sum() == 81
    assert set(everything.region_id[everything.in_study == 0].str[:3]) == {"FRY"}
    assert len(data["regions"]) == 1241
    assert len(criteria.decision_matrix(data)) == 1078


def test_green_share_by_hand():
    osm = pd.DataFrame({
        "osm_green_pct": [40.0], "osm_green_without_protected_pct": [30.0],
        "osm_woodland_pct": [15.0], "osm_grass_pct": [5.0],
    })
    # satellite 0.50, other mapped green 0.10, protected 0.10
    value = criteria.green_share(pd.Series([35.0]), pd.Series([15.0]), osm)[0]
    assert value == pytest.approx(100 * (1 - 0.5 * 0.9 * 0.9))


def test_burned_area_of_one_region(data):
    burned = data["burned_area_yearly"].query("region_id == 'TR323'")
    expected = burned.burned_natural_km2.sum() / 11 / data["regions"].area_km2["TR323"] * 100
    assert criteria.all_regions(data).burned_area["TR323"] == pytest.approx(expected)
    # Muğla 2021: 575 km2 in MODIS, 512 km2 in EFFIS, mean 544 km2
    row = burned[burned.year == 2021].iloc[0]
    assert [round(row[c]) for c in ("modis_natural_km2", "effis_natural_km2", "burned_natural_km2")] == [575, 512, 544]


@pytest.mark.parametrize(
    "spoil, message",
    [
        (lambda t: pd.concat([t, t.iloc[:1]]), "repeated"),
        (lambda t: t.iloc[1:], "number of rows"),
        (lambda t: t.assign(burned_natural_km2=-1.0), "negative"),
        (lambda t: t.assign(burned_natural_km2=1e7), "larger than the region"),
        (lambda t: t.replace({"region_id": {"TR323": "XX000"}}), "region list"),
        (lambda t: t.assign(year=t.year + 1), "years"),
    ],
)
def test_table_check_finds_errors(data, spoil, message):
    table = spoil(data["burned_area_yearly"].copy())
    with pytest.raises(tables.TableError, match=message):
        tables.check_table(table, "burned", data["regions"], range(2016, 2027))


def test_yearly_table_keeps_gaps_empty(data):
    table = tables.yearly_table(data)
    assert len(table) == 1241 * 11
    assert table[table.year == 2016].tree_cover_loss_km2.isna().all()
    assert np.isfinite(table[table.year == 2020].tree_cover_loss_km2).all()
