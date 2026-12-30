"""Rebuild region tables and map layers from source files.

python -m forest_on_paper.raw STEP --raw FOLDER --out FOLDER

Each step writes one table. "compare" then makes the map layers from all tables it finds in
the output folder and compares them with the published ones. docs/RAW_DATA.md lists the
source files and says which step makes which layer.
"""

import argparse
from pathlib import Path

import pandas as pd

from ..config import BURNED_YEARS, WEATHER_YEARS, find_root
from . import regions

# step: (table it writes, module, function). Called with the raw folder and the region codes.
SIMPLE = {
    "fire-weather": ("fire_weather_yearly.csv", "weather_grids", "build"),
    "danger-days": ("danger_days.csv", "fine_grid", "danger_days"),
    "long-drought": ("long_drought.csv", "fine_grid", "long_drought"),
    "soil-moisture": ("soil_moisture.csv", "fine_grid", "soil_moisture"),
    "pressure": ("pressure.csv", "fine_grid", "pressure_anomaly"),
    "forest-population": ("forest_population.csv", "population", "build"),
    "forest-jrc": ("forest_jrc.csv", "forest_tiles", "build"),
    "forest-type": ("forest_type.csv", "land_cover", "forest_type"),
    "tree-change": ("tree_change.csv", "land_cover", "tree_cover_change"),
    "active-fires": ("active_fires.csv", "active_fires", "build"),
    "land-cover": ("land_cover.csv", "worldcover", "build"),
    "population": ("population.csv", "equal_area", "population"),
    "urban": ("urban.csv", "equal_area", "urban_population"),
    "people-forest": ("people_forest.csv", "equal_area", "people_near_forest"),
    "modis-forest": ("modis_forest.csv", "equal_area", "modis_forest"),
}
# Region tables computed on Earth Engine: (table, product)
EARTH_ENGINE = {
    "modis-burned": ("modis_yearly.csv", "modis_burned"),
    "tree-cover-loss": ("forest_loss_yearly.csv", "tree_cover_loss"),
    "weather": ("weather_era5_land_yearly.csv", "weather"),
    "corine": ("corine.csv", "corine"),
    "dynamic-world": ("dynamic_world.csv", "dynamic_world"),
}
OTHER = [
    "download-weather", "download-forest", "download-hrl", "download-grids",
    "effis", "fire-details", "burned-area", "forest-grassland", "water", "osm",
]


def main():
    parser = argparse.ArgumentParser(
        prog="python -m forest_on_paper.raw", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter
    )
    parser.add_argument("step", choices=sorted([*SIMPLE, *EARTH_ENGINE, *OTHER]) + ["compare"])
    parser.add_argument("--raw", default="raw", help="folder with the source files (default: raw)")
    parser.add_argument("--out", default="rebuilt", help="folder for the new tables (default: rebuilt)")
    parser.add_argument("--root", help="repository folder")
    parser.add_argument("--project", help="your Google Cloud project, for the Earth Engine steps")
    parser.add_argument("--country", help="only regions whose code starts with this, for example PT or TR32")
    parser.add_argument("--input", help="GeoJSON text sequence of one country, for the step osm")
    args = parser.parse_args()
    root = find_root(args.root)
    ids = [i for i in regions.study_ids(root) if i.startswith(args.country or "")]
    if not ids:
        parser.error(f"no region code starts with {args.country}")
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)
    step = args.step

    def save(table, name):
        table.to_csv(out / name, index=False, lineterminator="\n")
        print(f"{out / name}: {len(table)} rows")

    if (step in EARTH_ENGINE or step == "download-grids") and not args.project:
        parser.error("this step needs --project")
    if step in SIMPLE:
        name, module, function = SIMPLE[step]
        save(getattr(_module(module), function)(args.raw, ids), name)
    elif step in EARTH_ENGINE:
        name, product = EARTH_ENGINE[step]
        save(_module("earth_engine").build(args.raw, ids, product, args.project), name)
    elif step == "download-weather":
        grids = _module("weather_grids")
        grids.download_fire_weather(args.raw, BURNED_YEARS)
        grids.download_drought(args.raw, BURNED_YEARS)
        grids.download_map_weather(args.raw)
    elif step == "download-forest":
        _module("tile_downloads").forest_tiles(args.raw, ids)
    elif step == "download-hrl":
        _module("tile_downloads").high_resolution_layers(args.raw)
    elif step == "download-grids":
        engine = _module("earth_engine")
        engine.soil_grids(args.raw, args.project)
        for name in ("modis_forest", "jrc_forest_share"):
            engine.tiles(args.raw, ids, name, args.project)
    elif step == "effis":
        save(_module("effis").build(args.raw, ids, BURNED_YEARS), "effis_yearly.csv")
    elif step == "fire-details":
        save(_module("effis").build_details(args.raw, ids, WEATHER_YEARS), "fire_details.csv")
    elif step == "burned-area":  # joins the two satellite tables made before
        table = pd.read_csv(out / "effis_yearly.csv").merge(
            pd.read_csv(out / "modis_yearly.csv"), on=["region_id", "year"], validate="1:1"
        )
        table["burned_natural_km2"] = (table.effis_natural_km2 + table.modis_natural_km2) / 2
        save(table.round(6), "burned_area_yearly.csv")
    elif step == "forest-grassland":
        area = pd.read_csv(root / "data/processed/regions.csv").set_index("region_id").area_km2
        save(_module("land_cover").build(args.raw, ids, area.loc[ids]), "forest_grassland.csv")
    elif step == "water":
        area = pd.read_csv(root / "data/processed/regions.csv").set_index("region_id").area_km2.loc[ids]
        if (out / "population.csv").exists():
            people = pd.read_csv(out / "population.csv", index_col="region_id").people.reindex(ids)
        else:  # less exact: the density on the map is rounded
            print("population.csv not found, run the step population first for exact values")
            density = pd.read_csv(root / "data/map/layers.csv", index_col="region_id").population_density__2020
            people = density.loc[ids] * area
        save(_module("water").build(args.raw, ids, people), "water.csv")
    elif step == "osm":
        if not (args.input and args.country):
            parser.error("osm needs --input and --country")
        osm, shapes = _module("osm_green"), regions.load(args.raw, ids)
        green = osm.green_shares(osm.read_sequence(args.input), shapes)
        save(green.merge(osm.buildings(args.input, shapes), on="region_id"), f"osm_{args.country}.csv")
    else:
        table = _module("layers").compare(root, out)
        table.to_csv(out / "comparison.csv", index=False, lineterminator="\n")
        print(table.to_string(index=False))


def _module(name):
    """Import a step only when it runs: each one needs other packages."""
    import importlib

    return importlib.import_module(f"{__package__}.{name}")


if __name__ == "__main__":
    main()
