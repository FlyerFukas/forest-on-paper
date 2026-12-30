"""Rebuild one region table: python -m forest_on_paper.raw STEP --raw FOLDER --out FOLDER"""

import argparse
from pathlib import Path

import pandas as pd

from ..config import BURNED_YEARS, find_root
from . import regions

STEPS = [
    "download-weather", "fire-weather", "effis", "modis-burned", "burned-area",
    "tree-cover-loss", "weather", "forest-grassland", "forest-population", "osm-green", "water",
]


def main():
    parser = argparse.ArgumentParser(prog="python -m forest_on_paper.raw", description=__doc__)
    parser.add_argument("step", choices=STEPS)
    parser.add_argument("--raw", required=True, help="folder with the source files (docs/RAW_DATA.md)")
    parser.add_argument("--out", default="rebuilt", help="folder for the new table (default: rebuilt)")
    parser.add_argument("--root", help="repository folder")
    parser.add_argument("--project", help="your Google Cloud project, for the Earth Engine steps")
    parser.add_argument("--input", help="GeoJSON text sequence of one country, for osm-green")
    parser.add_argument("--country", help="country code of the input file, for osm-green")
    args = parser.parse_args()
    root = find_root(args.root)
    ids = regions.study_ids(root)
    out = Path(args.out)
    out.mkdir(parents=True, exist_ok=True)

    def save(table, name):
        table.to_csv(out / name, index=False, lineterminator="\n")
        print(f"{out / name}: {len(table)} rows")

    if args.step in ("modis-burned", "tree-cover-loss", "weather") and not args.project:
        parser.error("this step needs --project")
    if args.step == "download-weather":
        from . import weather_grids

        weather_grids.download_fire_weather(args.raw, BURNED_YEARS)
        weather_grids.download_drought(args.raw, BURNED_YEARS)
    elif args.step == "fire-weather":
        from . import weather_grids

        save(weather_grids.build(args.raw, ids), "fire_weather_yearly.csv")
    elif args.step == "effis":
        from . import effis

        save(effis.build(args.raw, ids, BURNED_YEARS), "effis_yearly.csv")
    elif args.step in ("modis-burned", "tree-cover-loss", "weather"):
        from . import earth_engine

        name, file = {
            "modis-burned": ("modis_burned", "modis_yearly.csv"),
            "tree-cover-loss": ("tree_cover_loss", "forest_loss_yearly.csv"),
            "weather": ("weather", "weather_era5_land_yearly.csv"),
        }[args.step]
        save(earth_engine.build(args.raw, ids, name, args.project), file)
    elif args.step == "burned-area":  # joins the two satellite tables made before
        table = pd.read_csv(out / "effis_yearly.csv").merge(
            pd.read_csv(out / "modis_yearly.csv"), on=["region_id", "year"], validate="1:1"
        )
        table["burned_natural_km2"] = (table.effis_natural_km2 + table.modis_natural_km2) / 2
        save(table.round(6), "burned_area_yearly.csv")
    elif args.step == "forest-grassland":
        from . import land_cover

        area = pd.read_csv(root / "data/processed/regions.csv").set_index("region_id").area_km2
        save(land_cover.build(args.raw, ids, area.loc[ids]), "forest_grassland.csv")
    elif args.step == "forest-population":
        from . import population

        save(population.build(args.raw, ids), "forest_population.csv")
    elif args.step == "water":
        from . import water

        area = pd.read_csv(root / "data/processed/regions.csv").set_index("region_id").area_km2.loc[ids]
        density = pd.read_csv(root / "data/map/layers.csv", index_col="region_id").population_density__2020.loc[ids]
        save(water.build(args.raw, ids, density * area), "water.csv")
    elif args.step == "osm-green":
        from . import osm_green

        if not (args.input and args.country):
            parser.error("osm-green needs --input and --country")
        shapes = regions.load(args.raw, [i for i in ids if i.startswith(args.country)])
        save(osm_green.green_shares(osm_green.read_sequence(args.input), shapes), f"osm_green_{args.country}.csv")


if __name__ == "__main__":
    main()
