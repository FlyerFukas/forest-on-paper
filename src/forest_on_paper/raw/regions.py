"""Region boundaries: Eurostat GISCO NUTS 2024, level 3."""

from pathlib import Path

import geopandas as gpd
import pandas as pd

DETAILED = "NUTS_RG_01M_2024_3035_LEVL_3.geojson"  # 1:1 million, used for areas and overlaps
GENERAL = "NUTS_RG_10M_2024_4326_LEVL_3.geojson"  # 1:10 million, used to paint coarse grids


def study_ids(root):
    """Codes of the 1,241 study regions in table order."""
    table = pd.read_csv(Path(root) / "data/processed/regions.csv")
    return table.region_id[table.in_study == 1].tolist()


def load(raw, ids, file=DETAILED, crs=None):
    """Geometry of the study regions, in the order of `ids`."""
    frame = gpd.read_file(Path(raw) / "boundaries" / file).set_index("NUTS_ID").loc[ids]
    return frame.to_crs(crs) if crs else frame
