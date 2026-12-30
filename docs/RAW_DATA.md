# Raw data

The repository contains the region tables, not the source files, which take about 17 GB for the steps below. You need this page only to rebuild a table or to update it when a source publishes a new version.

```
pip install ".[raw]"
```

Put the files in one folder, for example `raw/`:

| Folder in `raw/` | File | Where from | Account |
|---|---|---|---|
| `boundaries/` | `NUTS_RG_01M_2024_3035_LEVL_3.geojson` and `NUTS_RG_10M_2024_4326_LEVL_3.geojson` | [GISCO](https://gisco-services.ec.europa.eu/distribution/v2/nuts/nuts-2024-files.html) | no |
| `effis/` | `modis.ba.poly.shp` with its side files (burnt area archive) | [EFFIS data and services](https://forest-fire.emergency.copernicus.eu/applications/data-and-services) | no |
| `fwi/` | `fwi_YEAR.nc`, daily Fire Weather Index, version 4.1, 0.25 degrees | [CEMS Early Warning Data Store](https://ewds.climate.copernicus.eu/datasets/cems-fire-historical-v1) | free |
| `spei/` | `spei3_08.zip`, SPEI-3 of August | [ERA5-Drought](https://cds.climate.copernicus.eu/datasets/derived-drought-historical-monthly) | free |
| `hrl/forest_10m/2018`, `hrl/forest_10m/2024` | Forest Type 10 m tiles, EPSG:3035 | [Copernicus Data Space](https://dataspace.copernicus.eu/), collection `clms_vlcc_forest-type_europe_10m_3yearly_v1` | free |
| `hrl/grassland_10m/2024` | Grassland 10 m tiles | same, `clms_vlcc_grassland_europe_10m_yearly_v1` | free |
| `hrl/forest_100m/2024` | Forest Type 100 m tiles | same, `clms_vlcc_forest-type_europe_100m_3yearly_v1` | free |
| `water/` | `sbtn_son_water_v2_adm1_shp.zip` | [SBTN water layers, version 2](https://zenodo.org/records/12702261) | no |
| `water/GDW_v1_0_shp/` | unpacked `GDW_v1_0_shp.zip` | [Global Dam Watch 1.0](https://doi.org/10.6084/m9.figshare.25988293) | no |
| `water/dynqual/MODEL/` | `discharge_*_ssp370_2005_2020.nc` and `discharge_*_ssp370_2041_2060.nc` (yearly mean) for each of the five models | [DynQual scenarios](https://zenodo.org/records/14677665) | no |
| `ghsl/` | `GHS_POP_E2020_GLOBE_R2023A_54009_1000_V1_0.tif` | [GHSL](https://human-settlement.emergency.copernicus.eu/download.php?ds=pop) | no |

MODIS burned area, tree cover loss and ERA5-Land are summed on Google Earth Engine, so no raster is downloaded. This needs an [Earth Engine](https://earthengine.google.com/) account and the name of your own cloud project. OpenStreetMap comes from [Geofabrik](https://download.geofabrik.de/); the included tables use the Europe file of 10 December 2026.

Accounts and keys stay on your computer, in the files the providers describe (for example `~/.cdsapirc`). The repository contains none.

## Steps

```
python -m forest_on_paper.raw STEP --raw raw --out rebuilt
```

| Step | Makes | Notes |
|---|---|---|
| `download-weather` | files in `fwi/` and `spei/` | Copernicus key needed |
| `fire-weather` | `fire_weather_yearly.csv` | |
| `effis` | `effis_yearly.csv` | farmland and fires under 30 ha (whole perimeter) are left out |
| `modis-burned` | `modis_yearly.csv` | `--project` needed |
| `burned-area` | `burned_area_yearly.csv` | joins the two tables above |
| `tree-cover-loss` | `forest_loss_yearly.csv` | `--project` needed |
| `weather` | `weather_era5_land_yearly.csv` | `--project` needed; the ERA5-Land columns of `weather_yearly.csv` |
| `forest-grassland` | `forest_grassland.csv` | reads about 2,700 tiles |
| `forest-population` | `forest_population.csv` | |
| `water` | `water.csv` | the four water layers before rounding |
| `osm-green` | `osm_green_XX.csv` | one country: `--country XX --input FILE` |

For `osm-green`, prepare the input with [osmium-tool](https://osmcode.org/osmium-tool/):

```
osmium tags-filter europe-latest.osm.pbf -e docs/osm_filter.txt -o green.osm.pbf
osmium extract -p PT.poly green.osm.pbf -o PT.osm.pbf
osmium export PT.osm.pbf --geometry-types=polygon -f geojsonseq -o PT.geojsonseq
```

## What was checked

On 30 December 2026 the steps were run on the source files of the included tables and compared with the tables in `data/processed/`:

| Step | Compared | Largest difference |
|---|---|---|
| `fire-weather` | all 13,651 rows | FWI 0, SPEI-3 0.00005 (rounding) |
| `effis` | all 13,651 rows | 0 |
| `forest-population` | all 1,241 regions | 0 |
| `forest-grassland` | 6 regions in Portugal, Turkey, Malta and Cyprus | below 0.00000001 |
| `modis-burned`, `tree-cover-loss`, `weather` | 4 regions, all years | 0 |
| `water` | all 1,241 regions | no difference above rounding, except scarcity in Cyprus (0.03 points) and river flow in one Croatian region, HR025 (0.7 percentage points): the borders of neighbouring countries were drawn slightly differently |
| `osm-green` | a small made-up example (`tests/test_raw.py`) | not run on the full OpenStreetMap file |

SPEI-12, the pressure anomaly and the map layers on land cover, population, active fires and forest type have no rebuild step here. Their sources are in `data/map/layer_catalog.csv`.

A new version of a source, above all of OpenStreetMap, gives slightly different values.
