"""Mapped green land and buildings from OpenStreetMap.

Input: polygons of one country as GeoJSON text sequence, written by osmium-tool, for example

    osmium tags-filter europe-latest.osm.pbf -e docs/osm_filter.txt -o green.osm.pbf
    osmium extract -p PT.poly green.osm.pbf -o PT.osm.pbf
    osmium export PT.osm.pbf --geometry-types=polygon -f geojsonseq -o PT.geojsonseq
"""

import json

import geopandas as gpd
import numpy as np
import pandas as pd
import shapely

GROUPS = {
    "parks": {
        "leisure": {"park", "garden", "dog_park", "playground"},
        "landuse": {"village_green", "flowerbed"},
    },
    "sports": {
        "leisure": {"recreation_ground", "golf_course", "pitch", "common"},
        "landuse": {"recreation_ground"},
    },
    "protected": {"leisure": {"nature_reserve"}, "boundary": {"protected_area"}},
    "grass": {"landuse": {"grass", "meadow", "greenfield"}, "natural": {"grassland", "heath"}},
    "woodland": {"landuse": {"forest"}, "natural": {"wood", "scrub"}},
    "orchards": {"landuse": {"allotments", "orchard", "vineyard", "plant_nursery"}},
    "cemeteries": {"landuse": {"cemetery"}},
    "wetland": {"natural": {"wetland"}},
}


def groups_of(tags):
    """Green groups an OpenStreetMap object belongs to."""
    return [g for g, rule in GROUPS.items() if any(tags.get(k) in v for k, v in rule.items())]


def read_sequence(file):
    """Green polygons of a GeoJSON text sequence, projected to EPSG:3035, one row per group."""
    shapes, groups = [], []
    with open(file, encoding="utf-8") as lines:
        for line in lines:
            line = line.strip("\x1e \n")
            if not line:
                continue
            item = json.loads(line)
            for group in groups_of(item.get("properties") or {}):
                shapes.append(json.dumps(item["geometry"]))
                groups.append(group)
    geometry = shapely.from_geojson(shapes, on_invalid="ignore")
    frame = gpd.GeoDataFrame({"group": groups}, geometry=geometry, crs=4326)
    frame = frame[frame.geometry.notna()].to_crs(3035)
    frame["geometry"] = frame.make_valid()
    return frame


def green_shares(green, shapes):
    """Percent of each region per group, all groups together and all without protected areas.

    Polygons are cut at the region border and merged, so overlapping land counts once.
    """
    regions = shapes[["geometry"]].rename_axis("region_id").reset_index()
    pieces = gpd.overlay(green, regions, how="intersection", keep_geom_type=True)
    rows = {}
    for region, area in zip(regions.region_id, regions.area):
        own = pieces[pieces.region_id == region]
        merged = {g: shapely.union_all(own.geometry[own.group == g].values) for g in GROUPS}
        everything = shapely.union_all(list(merged.values()))
        unprotected = shapely.union_all([m for g, m in merged.items() if g != "protected"])
        rows[region] = {
            "osm_green_pct": everything.area / area * 100,
            "osm_green_without_protected_pct": unprotected.area / area * 100,
            **{f"osm_{g}_pct": merged[g].area / area * 100 for g in GROUPS},
        }
    return pd.DataFrame.from_dict(rows, orient="index").rename_axis("region_id").reset_index()


def _buildings(file, batch):
    """Building polygons in batches, projected to EPSG:3035."""
    shapes = []
    with open(file, encoding="utf-8") as lines:
        for line in lines:
            line = line.strip("\x1e \n")
            if not line:
                continue
            item = json.loads(line)
            if (item.get("properties") or {}).get("building", "no") != "no":
                shapes.append(json.dumps(item["geometry"]))
            if len(shapes) == batch:
                yield gpd.GeoSeries(shapely.from_geojson(shapes, on_invalid="ignore"), crs=4326).to_crs(3035)
                shapes = []
    if shapes:
        yield gpd.GeoSeries(shapely.from_geojson(shapes, on_invalid="ignore"), crs=4326).to_crs(3035)


def buildings(file, shapes, batch=200_000):
    """Buildings per km2 and percent of the ground they cover.

    A building belongs to the region that contains a point on its surface.
    """
    tree = shapely.STRtree(shapes.geometry.to_numpy())
    number, ground = np.zeros(len(shapes)), np.zeros(len(shapes))
    for part in _buildings(file, batch):
        part = part[part.notna()]
        building, region = tree.query(shapely.point_on_surface(part.to_numpy()), predicate="within")
        number += np.bincount(region, minlength=len(shapes))
        ground += np.bincount(region, shapely.area(part.to_numpy())[building], len(shapes))
    area = shapes.area.to_numpy()
    return pd.DataFrame({
        "region_id": shapes.index, "buildings_per_km2": number / (area / 1e6), "buildings_pct": ground / area * 100,
    })
