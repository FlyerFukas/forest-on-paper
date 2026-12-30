"""The six criteria of the ranking, one value per region."""

import numpy as np
import pandas as pd

from .config import BURNED_YEARS, CRITERIA, LOSS_YEARS, MIN_FOREST_KM2, MIN_FOREST_PCT


def green_share(forest_pct, grassland_pct, osm):
    """Share of green land in percent (Equation 3 in docs/METHOD.md).

    Forest and grassland come from the satellite. OpenStreetMap adds what the satellite
    cannot tell apart (parks, orchards, cemeteries, sports grounds, wetlands) and the
    protected areas. The overlap was not measured, so the three shares are treated as
    independent: 1 - (1 - satellite) (1 - other) (1 - protected).
    """
    satellite = (forest_pct + grassland_pct).clip(upper=100) / 100
    unprotected = osm.osm_green_without_protected_pct
    other = (unprotected - osm.osm_woodland_pct - osm.osm_grass_pct).clip(lower=0) / 100
    protected = (osm.osm_green_pct - unprotected).clip(lower=0) / 100
    return 100 * (1 - (1 - satellite) * (1 - other) * (1 - protected))


def all_regions(tables):
    """Criteria for every study region, before the forest threshold.

    burned_area         burned natural land, mean of EFFIS and MODIS, % of the region per year
    fire_weather        mean Fire Weather Index of June to August, 2016-2026
    dryness             August SPEI-3 with the sign turned, mean of 2016-2026
    forest_loss         yearly tree cover loss 2019-2025, % of the 2018 forest area
    green_area          green share of the region, %
    people_near_forest  log10(1 + people per km2 within about 2.5 km of forest)
    """
    regions = tables["regions"]
    forest = tables["forest_grassland"]
    burned = tables["burned_area_yearly"]
    burned_total = burned.groupby("region_id").burned_natural_km2.sum()
    weather = tables["fire_weather_yearly"].groupby("region_id")
    loss = tables["forest_loss_yearly"].groupby("region_id").tree_cover_loss_km2.sum()
    with np.errstate(divide="ignore", invalid="ignore"):
        table = pd.DataFrame(
            {
                "burned_area": burned_total / len(BURNED_YEARS) / regions.area_km2 * 100,
                "fire_weather": weather.fwi_summer.mean(),
                "dryness": -weather.spei3_august.mean(),
                "forest_loss": loss / len(LOSS_YEARS) / forest.forest_2018_km2 * 100,
                "green_area": green_share(
                    forest.forest_2024_pct, forest.grassland_2024_pct, tables["osm_green"]
                ),
                "people_near_forest": np.log10(
                    1 + tables["forest_population"].population_near_forest
                ),
            }
        )
    return table.reindex(regions.index)[CRITERIA]


def decision_matrix(tables):
    """Criteria of the regions with enough forest: at least 5 % of the region and 50 km2."""
    forest = tables["forest_grassland"]
    enough = (forest.forest_2024_pct >= MIN_FOREST_PCT) & (forest.forest_2024_km2 >= MIN_FOREST_KM2)
    matrix = all_regions(tables)[enough]
    if not np.isfinite(matrix.to_numpy()).all():
        empty = matrix.index[~np.isfinite(matrix).all(axis=1)].tolist()
        raise ValueError(f"criteria are missing for {empty}")
    return matrix.round(10)
