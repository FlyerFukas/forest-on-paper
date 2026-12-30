"""Downloads of the forest map tiles. Files that exist already are skipped."""

import configparser
import json
import urllib.request
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import shapely

from . import regions

JRC = "https://ies-ows.jrc.ec.europa.eu/iforce/gfc2020/download.py?type=tile&lat={}&lon={}"
HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/Hansen_GFC-2025-v1.13_lossyear_{}.tif"
CATALOGUE = "https://stac.dataspace.copernicus.eu/v1/collections/{}/items?limit=1000&datetime={}-01-01T00:00:00Z/{}-12-31T23:59:59Z"
STORAGE = "https://eodata.dataspace.copernicus.eu"
CREDENTIALS = "~/.cdse/credentials"  # aws_access_key_id and aws_secret_access_key under [default]
LAYERS = {
    "hrl/forest_10m": ("clms_vlcc_forest-type_europe_10m_3yearly_v1", (2018, 2021, 2024)),
    "hrl/forest_100m": ("clms_vlcc_forest-type_europe_100m_3yearly_v1", (2024,)),
    "hrl/grassland_10m": ("clms_vlcc_grassland_europe_10m_yearly_v1", (2024,)),
    "hrl/tree_change_20m": ("clms_vlcc_tree-cover-presence-change_europe_20m_3yearly_v1", (2019, 2023)),
}


def _fetch(url, target):
    part = target.with_suffix(".part")
    request = urllib.request.Request(url, headers={"User-Agent": "forest-on-paper"})
    with urllib.request.urlopen(request, timeout=120) as answer, open(part, "wb") as file:
        size = int(answer.headers.get("Content-Length") or 0)
        while block := answer.read(1 << 20):
            file.write(block)
    with open(part, "rb") as file:
        is_tiff = file.read(2) in (b"II", b"MM")
    if not is_tiff or (size and part.stat().st_size != size):
        part.unlink()
        raise OSError(f"{url}: no complete map file came back. The server may be closed for maintenance.")
    part.replace(target)


def tile_corners(raw, ids):
    """Upper left corners (latitude, longitude) of the 10 degree tiles that touch a region."""
    shapes = regions.load(raw, ids, regions.GENERAL).geometry.to_numpy()
    tree = shapely.STRtree(shapes)
    corners = [(lat, lon) for lat in range(30, 81, 10) for lon in range(-40, 50, 10)]
    return [(a, b) for a, b in corners if len(tree.query(shapely.box(b, a - 10, b + 10, a), "intersects"))]


def forest_tiles(raw, ids):
    """JRC forest 2020 and Hansen loss year (about 6 GB for all regions). No account needed."""
    raw, jobs = Path(raw), []
    for lat, lon in tile_corners(raw, ids):
        side = "W" if lon < 0 else "E"
        name = f"N{lat}_{side}{abs(lon)}.tif"
        jobs.append((JRC.format(f"N{lat}", f"{side}{abs(lon)}"), raw / "jrc_forest_2020" / name))
        if lon >= -20:  # there are no Hansen tiles around the Azores
            jobs.append((HANSEN.format(f"{lat}N_{abs(lon):03d}{side}"), raw / "hansen" / name))
    _all(jobs)


def _all(jobs):
    jobs = [(url, target) for url, target in jobs if not target.exists()]
    for _, target in jobs:
        target.parent.mkdir(parents=True, exist_ok=True)
    with ThreadPoolExecutor(4) as pool:
        list(pool.map(lambda job: _fetch(*job), jobs))
    print(f"{len(jobs)} files downloaded")


def copernicus_tiles(folder, year):
    """Storage addresses of the EPSG:3035 tiles of one layer and year, from the open catalogue."""
    url, found = CATALOGUE.format(LAYERS[folder][0], year, year), []
    while url:
        with urllib.request.urlopen(url, timeout=90) as answer:
            page = json.load(answer)
        for item in page["features"]:
            if item["properties"].get("proj:code") == "EPSG:3035":  # overseas tiles use other grids
                found.append(item["assets"]["data"]["href"])
        url = next((link["href"] for link in page.get("links", []) if link["rel"] == "next"), None)
    return found


def high_resolution_layers(raw):
    """All tiles of the Copernicus High Resolution Layers (about 16 GB). Needs storage keys.

    Create the keys in your Copernicus Data Space account and put them in ~/.cdse/credentials.
    """
    import boto3

    keys = configparser.ConfigParser()
    if not keys.read(Path(CREDENTIALS).expanduser()):
        raise FileNotFoundError(f"{CREDENTIALS} not found, see docs/RAW_DATA.md")
    storage = boto3.client(
        "s3", endpoint_url=STORAGE, region_name="default",
        aws_access_key_id=keys["default"]["aws_access_key_id"],
        aws_secret_access_key=keys["default"]["aws_secret_access_key"],
    )
    for folder, (_, years) in LAYERS.items():
        for year in years:
            target = Path(raw) / folder / str(year)
            target.mkdir(parents=True, exist_ok=True)
            for address in copernicus_tiles(folder, year):
                bucket, key = address.removeprefix("s3://").split("/", 1)
                file = target / Path(key).name
                if not file.exists():
                    storage.download_file(bucket, key, str(file.with_suffix(".part")))
                    file.with_suffix(".part").replace(file)
