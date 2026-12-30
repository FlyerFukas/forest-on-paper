"""Downloads the region borders for the map from Eurostat GISCO and writes map/borders.js.

The borders are not part of this repository. GISCO gives everyone the right to use them for
non-commercial purposes, but not the right to pass them on. Every user therefore downloads
them from the official address. The calculations do not need them.
"""

import json
import urllib.request

import numpy as np

from .tables import study_regions

URL = (
    "https://gisco-services.ec.europa.eu/distribution/v2/nuts/geojson/"
    "NUTS_RG_10M_2024_3035_LEVL_3.geojson"
)
NOTICE = "© EuroGeographics for the administrative boundaries"
UNIT = 100  # metres per drawing unit


def download(url=URL):
    """Text of the official NUTS 2024 level 3 file, 1:10 million, EPSG:3035 (about 2 MB)."""
    request = urllib.request.Request(url, headers={"User-Agent": "wildfire-priority"})
    with urllib.request.urlopen(request, timeout=120) as answer:
        return answer.read().decode("utf-8")


def _rings(geometry):
    polygons = geometry["coordinates"]
    if geometry["type"] == "Polygon":
        polygons = [polygons]
    for polygon in polygons:
        for ring in polygon:
            points = np.rint(np.array(ring, float)[:, :2] / UNIT).astype(int) * [1, -1]  # y points down
            points = points[np.r_[True, (np.diff(points, axis=0) != 0).any(axis=1)]]
            if len(points) > 3:  # smaller islands vanish at 100 m
                yield points[:-1]


def simplify(text, ids):
    """{region: [drawing path, bounding box]} of the wanted regions, rounded to 100 m."""
    out = {}
    wanted = set(ids)
    for feature in json.loads(text)["features"]:
        region = feature["properties"]["NUTS_ID"]
        if region not in wanted:
            continue
        rings = list(_rings(feature["geometry"]))
        path = "".join(
            f"M{ring[0][0]} {ring[0][1]}l" + " ".join(f"{x} {y}" for x, y in np.diff(ring, axis=0)) + "z"
            for ring in rings
        )
        points = np.vstack(rings)
        out[region] = [path, [*points.min(axis=0).tolist(), *points.max(axis=0).tolist()]]
    missing = wanted - set(out)
    if missing:
        raise ValueError(f"the border file has no shape for {sorted(missing)[:5]} ({len(missing)} regions)")
    return out


def write(root, file=None):
    """Write map/borders.js from the official address, or from a file downloaded by hand."""
    text = file.read_text(encoding="utf-8") if file else download()
    shapes = simplify(text, study_regions(root).index)
    target = root / "map/borders.js"
    body = json.dumps(shapes, separators=(",", ":"))
    target.write_text(
        f"/* {NOTICE}. Source: Eurostat GISCO, NUTS 2024. Non-commercial use only. Do not redistribute. */\n"
        f"window.MAP_BORDERS={body};\n",
        encoding="utf-8", newline="\n",
    )
    return target
