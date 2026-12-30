"""Which step makes which map layer, and the check of a rebuilt layer against data/map.

SOURCES is the list behind the table in docs/RAW_DATA.md.
"""

from pathlib import Path

import numpy as np
import pandas as pd

from .. import criteria, tables, weather
from ..indices import load_layers
from ..map_data import digits

MIN_FOREST = 1  # km2; below this no percentage of forest is given
MIN_BURNED = 0.5  # km2 in seven years

# Decimals on the map. Layers that are not listed have three significant digits.
DECIMALS = {
    "forest_area": 1, "forest_area_hrl": 1, "forest_remaining": 2, "forest_loss": 2, "conifer_share": 1,
    "tree_cover_change": 2, "active_fires": 1, "fire_count": 1, "burned_forest_share": 0, "burned_natura_share": 0,
    "fire_weather_link": 0, "fire_weather": 1, "dryness": 2, "summer_temperature": 1, "maximum_temperature": 1,
    "precipitation": 0, "humidity": 0, "wind": 1, "danger_days": 1, "long_drought": 2, "soil_moisture": 1,
    "pressure_anomaly": 2, "water_scarcity": 1, "nitrogen_pollution": 1, "reservoir_capacity": 0,
    "river_flow_change": 1, "trees_dynamic_world": 1, "forest_corine": 1, "forest_modis": 1,
    "population_density": 1, "people_near_forest": 1, "forest_near_settlement": 0, "urban_population": 0,
    "building_count": 1, "priority": 2, "priority_topsis": 2,
}


def _yearly(table, values, mean=False):
    """Columns of a region-year table as {period: Series}."""
    wide = table.assign(value=values).pivot(index="region_id", columns="year", values="value")
    out = {str(year): wide[year] for year in wide}
    if mean:
        out["mean"] = wide.mean(axis=1)
    return out


def _burned(column):
    def layer(table, area):
        wide = table.pivot(index="region_id", columns="year", values=column)
        wide = wide.div(area.reindex(wide.index), axis=0) * 100
        return {**{str(year): wide[year] for year in wide}, "mean": wide.sum(axis=1) / wide.shape[1]}

    return layer


def _column(name, factor=1, mean=False):
    return lambda table, area: _yearly(table, table[name] * factor, mean)


def _forest(kind):
    def layer(table, area):
        t = table.set_index("region_id")
        forest = t.forest_2020_km2.where(t.forest_2020_km2 >= MIN_FOREST)
        loss = t[[c for c in t if c.startswith("loss_")]].rename(columns=lambda c: c[5:9])
        if kind == "area":
            return {"2020": t.forest_2020_km2 / t.grid_km2 * 100}
        if kind == "loss":
            share = loss.div(forest, axis=0) * 100
            return {**{y: share[y] for y in share}, "mean": loss.sum(axis=1, min_count=5) / 5 / forest * 100}
        left = (1 - loss.cumsum(axis=1).div(forest, axis=0)) * 100
        return {y: left[y] for y in left}

    return layer


def _forest_type(kind):
    def layer(table, area):
        forest = table.broadleaved_km2 + table.coniferous_km2
        if kind == "area":
            return _yearly(table, forest / table.grid_km2 * 100)
        return _yearly(table, table.coniferous_km2 / forest.where(forest >= MIN_FOREST) * 100)

    return layer


def _tree_change(table, area):
    share = (table.new_km2 - table.lost_km2) / table.grid_km2 * 100
    wide = table.assign(value=share).pivot(index="region_id", columns="period", values="value")
    return {period: wide[period] for period in wide}


def _fires(kind):
    def layer(table, area):
        if kind == "count":
            return _yearly(table, table.fires / table.region_id.map(area) * 1000)
        t = table.groupby("region_id").sum()
        if kind == "forest":
            whole = t.forest_km2 + t.shrub_km2 + t.other_natural_km2 + t.farmland_km2
            return {"2019-2025": t.forest_km2 / whole.where(whole >= MIN_BURNED) * 100}
        share = (t.natura_km2 / t.burned_km2.where(t.burned_km2 >= MIN_BURNED) * 100).clip(upper=100)
        return {"2019-2025": share[~share.index.str.startswith("TR")]}  # Turkey has no Natura 2000 sites

    return layer


def _land_cover(name):
    def layer(table, area):
        t = table.set_index("region_id")
        return {"2021": t[name] / t.sum(axis=1) * 100}

    return layer


def _of_area(column, year, factor=100):
    def layer(table, area):
        t = table.set_index("region_id")
        return {year: t[column] / area.reindex(t.index) * factor}

    return layer


def _single(column, year, factor=1):
    return lambda table, area: {year: table.set_index("region_id")[column] * factor}


def _near_forest(column, factor):
    def layer(table, area):
        t = table.set_index("region_id")
        return {"2020": t[column] / t.forest_km2.where(t.forest_km2 > MIN_FOREST) * factor}

    return layer


def _modis(table, area):
    t = table.set_index("region_id")
    return {c[7:11]: t[c] / t.area_km2 * 100 for c in t if c.startswith("forest_")}


def _reservoirs(table, area):
    return {"2020": table.set_index("region_id").reservoir_capacity_m3_per_person}


# layer: (step, table it writes, how the layer comes from the table)
SOURCES = {
    "forest_area": ("forest-jrc", "forest_jrc.csv", _forest("area")),
    "forest_loss": ("forest-jrc", "forest_jrc.csv", _forest("loss")),
    "forest_remaining": ("forest-jrc", "forest_jrc.csv", _forest("left")),
    "forest_area_hrl": ("forest-type", "forest_type.csv", _forest_type("area")),
    "conifer_share": ("forest-type", "forest_type.csv", _forest_type("conifer")),
    "tree_cover_change": ("tree-change", "tree_change.csv", _tree_change),
    "burned_area": ("burned-area", "burned_area_yearly.csv", _burned("burned_natural_km2")),
    "burned_area_effis": ("effis", "effis_yearly.csv", _burned("effis_natural_km2")),
    "burned_area_modis": ("modis-burned", "modis_yearly.csv", _burned("modis_natural_km2")),
    "active_fires": (
        "active-fires", "active_fires.csv",
        lambda t, area: _yearly(t, t.detections / t.region_id.map(area) * 1000),
    ),
    "fire_count": ("fire-details", "fire_details.csv", _fires("count")),
    "burned_forest_share": ("fire-details", "fire_details.csv", _fires("forest")),
    "burned_natura_share": ("fire-details", "fire_details.csv", _fires("natura")),
    "fire_weather": ("fire-weather", "fire_weather_yearly.csv", _column("fwi_summer", mean=True)),
    "dryness": ("fire-weather", "fire_weather_yearly.csv", _column("spei3_august", -1, mean=True)),
    "summer_temperature": ("weather", "weather_era5_land_yearly.csv", _column("temperature_summer_c")),
    "maximum_temperature": ("weather", "weather_era5_land_yearly.csv", _column("tmax_summer_c")),
    "precipitation": ("weather", "weather_era5_land_yearly.csv", _column("precipitation_annual_mm")),
    "humidity": ("weather", "weather_era5_land_yearly.csv", _column("humidity_summer_pct")),
    "wind": ("weather", "weather_era5_land_yearly.csv", _column("wind_summer_ms")),
    "danger_days": ("danger-days", "danger_days.csv", _column("danger_days")),
    "long_drought": ("long-drought", "long_drought.csv", _column("long_drought")),
    "soil_moisture": ("soil-moisture", "soil_moisture.csv", _column("soil_moisture", 100)),
    "pressure_anomaly": ("pressure", "pressure.csv", _column("pressure_anomaly")),
    "water_scarcity": ("water", "water.csv", _single("water_scarcity", "1971-2019")),
    "nitrogen_pollution": ("water", "water.csv", _single("nitrogen_pollution", "2006-2010")),
    "reservoir_capacity": ("water", "water.csv", _reservoirs),
    "river_flow_change": ("water", "water.csv", _single("river_flow_change_pct", "2041-2060")),
    **{
        name: ("land-cover", "land_cover.csv", _land_cover(name))
        for name in ("cropland", "tree_cover", "grassland", "shrubland", "bare_land", "built_up", "water", "wetland")
    },
    "trees_dynamic_world": (
        "dynamic-world", "dynamic_world.csv", lambda t, area: _yearly(t, t.trees_km2 / t.region_id.map(area) * 100),
    ),
    "forest_corine": ("corine", "corine.csv", _of_area("forest_corine_km2", "2018")),
    "forest_modis": ("modis-forest", "modis_forest.csv", _modis),
    "population_density": ("population", "population.csv", _of_area("people", "2020", 1)),
    "people_near_forest": ("people-forest", "people_forest.csv", _near_forest("forest_times_density", 1)),
    "forest_near_settlement": ("people-forest", "people_forest.csv", _near_forest("forest_near_settlement_km2", 100)),
    "urban_population": (
        "urban", "urban.csv",
        lambda t, area: {"2020": (t.people_in_cities / t.people.where(t.people > 0) * 100).set_axis(t.region_id)},
    ),
    "grassland_hrl": ("forest-grassland", "forest_grassland.csv", _single("grassland_2024_pct", "2024")),
    "parks": ("osm", "osm_*.csv", _single("osm_parks_pct", "2026")),
    "cemeteries": ("osm", "osm_*.csv", _single("osm_cemeteries_pct", "2026")),
    "sports_grounds": ("osm", "osm_*.csv", _single("osm_sports_pct", "2026")),
    "orchards_vineyards": ("osm", "osm_*.csv", _single("osm_orchards_pct", "2026")),
    "mapped_grass": ("osm", "osm_*.csv", _single("osm_grass_pct", "2026")),
    "buildings": ("osm", "osm_*.csv", _single("buildings_pct", "2026")),
    "building_count": ("osm", "osm_*.csv", _single("buildings_per_km2", "2026")),
    "protected_area": ("osm", "osm_*.csv", _single("osm_protected_pct", "2026")),
}

# These come from the region tables in data/processed, not directly from source files.
FROM_TABLES = {
    "green_area": "criteria.green_share", "fire_weather_link": "weather.fire_weather_link",
    "priority": "priority.rank_regions", "priority_topsis": "topsis.scores",
}


def from_tables(root):
    """Green area and the fire weather link, computed from the region tables."""
    data = tables.load_tables(root)
    forest = data["forest_grassland"]
    green = criteria.green_share(forest.forest_2024_pct, forest.grassland_2024_pct, data["osm_green"])
    return {"green_area": {"2024": green}, "fire_weather_link": {"2016-2026": weather.fire_weather_link(data)}}


def rebuild(root, out):
    """Every layer that can be made from the tables in `out`, with the precision of the map."""
    area = tables.study_regions(root).area_km2
    layers = from_tables(root)
    for layer, (_, pattern, make) in SOURCES.items():
        files = sorted(Path(out).glob(pattern))
        if files:
            layers[layer] = make(pd.concat(pd.read_csv(f) for f in files), area)
    return {
        layer: {period: _rounded(values, DECIMALS.get(layer)) for period, values in periods.items()}
        for layer, periods in layers.items()
    }


def _rounded(values, decimals):
    return values.map(lambda value: digits(value, decimals))


def compare(root, out):
    """Rebuilt layers against data/map: values compared, different ones, largest difference."""
    _, published = load_layers(root)
    rows = []
    for layer, periods in rebuild(root, out).items():
        count = different = 0
        largest = 0.0
        found = set()
        for period, new in periods.items():
            if period not in published[layer]:
                continue  # for example an extra year
            old = published[layer][period].reindex(new.index).astype(float)
            both = old.notna() & new.notna()
            count += int((old.notna() | new.notna()).sum())
            different += int((old[both] != new[both]).sum() + (old.notna() != new.notna()).sum())
            largest = max(largest, float((old - new).abs().max() if both.any() else 0))
            found.update(new.index)
        rows.append({
            "layer": layer, "regions": len(found), "values": count, "different": different,
            "largest_difference": np.round(largest, 4),
        })
    return pd.DataFrame(rows)
