"""Forest on paper, forest from space: official records against satellites.

The official tables are not part of this repository, because their terms of reuse are not
known. You download them yourself and pass them to this module. For Turkey these are the
yearly statistics of the General Directorate of Forestry (OGM). A CSV file with the official
numbers of any other region works too.

Satellite side: forest area 2020 from the JRC map, burned natural land from EFFIS and MODIS.
"""

import json
import re

import numpy as np
import pandas as pd

from .map_data import layer_entry
from .tables import TableError, study_regions

OGM_PAGE = "https://www.ogm.gov.tr/tr/e-kutuphane/resmi-istatistikler"
FIRE_YEARS = range(2019, 2025)
FOREST_YEAR = 2020
COLUMNS = ["region_id", "year", "forest_ha", "burned_ha"]
LARGE = 3  # the satellite shows more than three times the record ...
LARGE_KM2 = 10  # ... and at least this much burned land

_TITLES = {  # first cell of the two OGM tables, the same in every year
    "forest_ha": re.compile(r"Orman alanının il düzeyinde dağılımı\D*(20\d\d)"),
    "burned_ha": re.compile(r"İllere göre orman yangınlarının dağılımı\D*(20\d\d)"),
}
_VALUE_COLUMN = {"forest_ha": 2, "burned_ha": 3}  # counted from the column with the code

GROUP = "Record and satellite"
CATALOGUE = [
    {
        "layer_id": "forest_area_official", "label": "Forest area on paper", "higher_means": "more forest",
        "unit": "%", "breaks": "5|20|40|60", "palette": "forest",
        "description": "Share of the land that is forest in the official record of 2020.",
        "method": "Official forest area divided by the region area.",
    },
    {
        "layer_id": "forest_area_difference", "label": "Forest on paper minus forest from space",
        "higher_means": "more forest on paper", "unit": "points", "breaks": "-10|-5|-2|2|5|10",
        "palette": "difference",
        "description": "Brown: more forest on paper. Blue: more forest from space. Both for 2020.",
        "method": "Official forest share minus the share in the JRC map.",
    },
    {
        "layer_id": "burned_area_official", "label": "Burned area on paper", "higher_means": "more burned land",
        "unit": "% per year", "breaks": "0.01|0.05|0.2|1", "palette": "fire",
        "description": "Share of the region that burned according to the official record.",
        "method": "Officially recorded burned area divided by the region area.",
    },
    {
        "layer_id": "burned_area_satellite", "label": "Burned area from space, same years",
        "higher_means": "more burned land", "unit": "% per year", "breaks": "0.01|0.05|0.2|1", "palette": "fire",
        "description": "Share of the region that burned according to the satellites, in the years of the record.",
        "method": "Mean of EFFIS and MODIS on natural land, divided by the region area.",
    },
]
NOTE = (
    "A difference does not prove the record wrong. The record counts felled land that is still forest by law; "
    "the satellite counts only land under trees. Fire records count forest, the satellites also shrub and grass."
)


def read_ogm(folder):
    """Official numbers from the unpacked yearly archives of the Turkish forest service.

    The folder may contain all tables of several years; the two that are needed are found by
    the title inside the file. Returns the columns region_id, year, forest_ha, burned_ha.
    """
    found = []
    for file in sorted(folder.rglob("*.xlsx")):
        try:
            head = pd.read_excel(file, header=None, nrows=4)
        except (ValueError, OSError, KeyError):
            continue  # not a readable workbook
        text = " ".join(str(v) for v in head.to_numpy().ravel())
        for column, title in _TITLES.items():
            match = title.search(re.sub(r"\s+", " ", text))
            if match:
                table = _read_provinces(pd.read_excel(file, header=None), _VALUE_COLUMN[column])
                found.append(pd.DataFrame({"year": int(match[1]), "item": column, "value": table}))
    if not found:
        raise TableError(f"no OGM province table found in {folder}")
    table = pd.concat(found).rename_axis("region_id").reset_index()
    table = table.drop_duplicates(["region_id", "year", "item"])
    wide = table.pivot(index=["region_id", "year"], columns="item", values="value")
    return wide.reindex(columns=COLUMNS[2:]).reset_index().rename_axis(columns=None)


def _read_provinces(sheet, offset):
    """Values of all provinces; the fire table has two blocks side by side. '-' means none."""
    values = {}
    for i in range(len(sheet)):
        for j in range(sheet.shape[1] - offset):
            code = str(sheet.iat[i, j]).strip()
            if re.fullmatch(r"TR[0-9A-C]\d\d", code):
                cell = sheet.iat[i, j + offset]
                values[code] = 0.0 if str(cell).strip() == "-" else pd.to_numeric(cell, errors="coerce")
    return pd.Series(values, dtype=float)


def read_csv(file):
    """Official numbers from a CSV file with the columns region_id, year, forest_ha, burned_ha."""
    table = pd.read_csv(file)
    if not {"region_id", "year"} <= set(table) or not {"forest_ha", "burned_ha"} & set(table):
        raise TableError(f"{file}: expected the columns {', '.join(COLUMNS)}")
    if table.duplicated(["region_id", "year"]).any():
        raise TableError(f"{file}: repeated rows")
    return table.reindex(columns=COLUMNS)


def compare(root, official):
    """Record and satellite side by side.

    Returns (one row per region, yearly official burned share in percent).
    """
    regions = study_regions(root)
    unknown = set(official.region_id) - set(regions.index)
    if unknown:
        raise TableError(f"unknown regions in the official table: {sorted(unknown)[:5]}")
    if (official[["forest_ha", "burned_ha"]] < 0).any().any():
        raise TableError("negative areas in the official table")
    ids = sorted(set(official.region_id))
    area = regions.area_km2[ids]
    forest = official[official.year == FOREST_YEAR].set_index("region_id").forest_ha.reindex(ids) / 100
    jrc = pd.read_csv(root / "data/processed/forest_area_jrc.csv", index_col="region_id").forest_2020_jrc_pct
    burned = official[official.year.isin(FIRE_YEARS)].pivot(index="region_id", columns="year", values="burned_ha")
    burned = burned.reindex(ids).dropna(axis=1, how="all") / 100
    satellite = pd.read_csv(root / "data/processed/burned_area_yearly.csv")
    satellite = satellite.pivot(index="region_id", columns="year", values="burned_natural_km2")
    satellite = satellite.loc[ids, burned.columns].where(burned.notna())  # the same years on both sides
    out = pd.DataFrame({
        "name": regions["name"][ids], "country": regions.country[ids],
        "forest_record_pct": forest / area * 100,
        "forest_satellite_pct": jrc[ids],
        "forest_difference_points": forest / area * 100 - jrc[ids],
        "fire_years": burned.notna().sum(axis=1),
        "burned_record_km2": burned.sum(axis=1, min_count=1),
        "burned_satellite_km2": satellite.sum(axis=1, min_count=1),
    })
    out["large_fire_difference"] = (
        (out.burned_satellite_km2 >= LARGE_KM2) & (out.burned_satellite_km2 > LARGE * out.burned_record_km2)
    ).astype(int)
    return out.rename_axis("region_id"), burned.div(area, axis=0) * 100


def summary(table):
    """The comparison in a few lines. Ranks use the average for ties."""
    lines = []
    forest = table.dropna(subset=["forest_difference_points"])
    if len(forest):
        area = forest.forest_record_pct, forest.forest_satellite_pct
        lines += [
            f"Forest area {FOREST_YEAR}, {len(forest)} regions:",
            (f"  mean absolute difference {forest.forest_difference_points.abs().mean():.1f} points, "
            f"rank correlation {area[0].rank().corr(area[1].rank()):.2f}"),
            (f"  more forest on paper in {(forest.forest_difference_points > 2).sum()} regions, "
            f"from space in {(forest.forest_difference_points < -2).sum()} (by more than 2 points)"),
        ]
    fire = table.dropna(subset=["burned_record_km2", "burned_satellite_km2"])
    if len(fire):
        lines += [
            f"Burned area, {len(fire)} regions, up to {fire.fire_years.max()} years:",
            (f"  record {fire.burned_record_km2.sum():.0f} km2, satellites {fire.burned_satellite_km2.sum():.0f} km2, "
            f"rank correlation {fire.burned_record_km2.rank().corr(fire.burned_satellite_km2.rank()):.2f}"),
            f"  satellites show more than {LARGE} times the record in {fire.large_fire_difference.sum()} regions: "
            + ", ".join(fire["name"][fire.large_fire_difference == 1]),
        ]
    return "\n".join(lines)


def _digits(value, decimals=None):
    """Precision of the map: fixed decimals, or three significant digits for small shares."""
    if not np.isfinite(value):
        return np.nan
    if decimals is None:
        return float(f"{value:.3g}") if abs(value) < 100 else round(value, 1)
    return round(value, decimals) or (float(f"{value:.1g}") if value else 0.0)


def write_map(root, table, yearly):
    """Write map/records.js: four more layers for the map on this computer."""
    regions = study_regions(root)
    area = regions.area_km2[table.index]
    values = {
        "forest_area_official": {str(FOREST_YEAR): table.forest_record_pct.map(lambda v: _digits(v, 1))},
        "forest_area_difference": {str(FOREST_YEAR): table.forest_difference_points.map(lambda v: _digits(v, 1))},
        "burned_area_official": {
            **{str(year): yearly[year].map(_digits) for year in yearly},
            "mean": yearly.mean(axis=1).map(_digits),
        },
        "burned_area_satellite": {
            "mean": (table.burned_satellite_km2 / table.fire_years / area * 100).map(_digits)
        },
    }
    source = "Official record passed by the user; JRC GFC2020, EFFIS and MODIS"
    entries = []
    for row in CATALOGUE:
        full = {**row, "group": GROUP, "source": source, "licence": "Terms of the official record apply",
                "note": NOTE, "empty_means": "No official number for this region."}
        named = next(pd.DataFrame([full]).itertuples())
        entries.append(layer_entry(named, values[row["layer_id"]], regions))
    target = root / "map/records.js"
    text = json.dumps({"layers": entries}, ensure_ascii=False, separators=(",", ":"))
    target.write_text(
        "/* Contains official records whose terms of reuse are not known. Do not redistribute. */\n"
        f"window.MAP_RECORDS={text};\n", encoding="utf-8", newline="\n",
    )
    return target
