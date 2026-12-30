# Raw data

The repository contains the finished tables, not the source files, which take about 25 GB. You need this page only to rebuild a table or layer, or to update it when a source publishes a new version.

```
pip install ".[raw]"
python -m forest_on_paper.raw STEP --raw raw --out rebuilt
python -m forest_on_paper.raw compare --out rebuilt
```

Run `population` before `water`, which needs the number of inhabitants. Each step writes one table to `rebuilt/`. `compare` makes the map layers from the tables it finds there and compares them with the published layers in `data/map/`. With `--country PT` or `--country TR32` a step runs only for the regions whose code starts like that, which is a good first try.

## Accounts and keys

The repository contains no key and no project name. Some steps need your own free account:

| Needed for | Account | How the program gets it |
|---|---|---|
| `download-weather` | Copernicus [Climate Data Store](https://cds.climate.copernicus.eu/) and [Early Warning Data Store](https://ewds.climate.copernicus.eu/); accept the terms of each dataset once on its page | your key in `~/.cdsapirc`, as the stores describe |
| `download-hrl` | [Copernicus Data Space](https://dataspace.copernicus.eu/): create a pair of storage (S3) keys in your account | `aws_access_key_id` and `aws_secret_access_key` under `[default]` in `~/.cdse/credentials` |
| `modis-burned`, `tree-cover-loss`, `weather`, `corine`, `dynamic-world`, `download-grids` | [Google Earth Engine](https://earthengine.google.com/) with your own cloud project; sign in once with `earthengine authenticate` | `--project YOUR_PROJECT` |

`land-cover` reads the public storage of ESA WorldCover over the network, and `download-forest` fetches the JRC and Hansen tiles. Neither needs an account.

## Source files

Put the files in one folder, for example `raw/`:

| Folder in `raw/` | File | Where from |
|---|---|---|
| `boundaries/` | `NUTS_RG_01M_2024_3035_LEVL_3.geojson` and `NUTS_RG_10M_2024_4326_LEVL_3.geojson` | [GISCO](https://gisco-services.ec.europa.eu/distribution/v2/nuts/nuts-2024-files.html) |
| `boundaries/` | `geoBoundariesCGAZ_ADM0.gpkg` (162 MB), land of the neighbouring countries for `population` | [geoBoundaries CGAZ](https://www.geoboundaries.org/globalDownloads.html) |
| `effis/` | `modis.ba.poly.shp` with its side files (burnt area archive) | [EFFIS data and services](https://forest-fire.emergency.copernicus.eu/applications/data-and-services) |
| `firms/` | yearly MODIS file of all countries, `modis_2024_all_countries.zip` saved as `modis_2024.zip` and so on for 2019 to 2025 | [NASA FIRMS archive by country](https://firms.modaps.eosdis.nasa.gov/country/) |
| `fwi/`, `fwi_summer/`, `spei/`, `pressure/` | Fire Weather Index, SPEI-3, SPEI-12, sea level pressure | `download-weather` |
| `soil_moisture/`, `modis_forest/`, `jrc_forest_share/` | grids made on Earth Engine | `download-grids` |
| `jrc_forest_2020/`, `hansen/` | [JRC Global Forest Cover 2020](https://forobs.jrc.ec.europa.eu/GFC), version 4, and loss year of [Global Forest Change v1.13](https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html), 10 degree tiles named by their upper left corner, such as `N40_E20.tif` | `download-forest` (6 GB) |
| `hrl/` | Copernicus High Resolution Layers: Forest Type 10 m and 100 m, Grassland 10 m, Tree Cover Presence Change 20 m, tiles in EPSG:3035 | `download-hrl` (16 GB) |
| `ghsl/` | `GHS_POP_E2020_GLOBE_R2023A_54009_1000_V1_0.tif` and `GHS_SMOD_E2020_GLOBE_R2023A_54009_1000_V2_0.tif` | [GHSL](https://human-settlement.emergency.copernicus.eu/download.php) |
| `water/` | `sbtn_son_water_v2_adm1_shp.zip` | [SBTN water layers, version 2](https://zenodo.org/records/12702261) |
| `water/GDW_v1_0_shp/` | unpacked `GDW_v1_0_shp.zip` | [Global Dam Watch 1.0](https://doi.org/10.6084/m9.figshare.25988293) |
| `water/dynqual/MODEL/` | `discharge_*_ssp370_2005_2020.nc` and `discharge_*_ssp370_2041_2060.nc` (yearly mean) for each of the five models | [DynQual scenarios](https://zenodo.org/records/14677665) |

For the step `osm`, take a country file from [Geofabrik](https://download.geofabrik.de/) (the included tables use the state of 10 December 2026) and prepare it with [osmium-tool](https://osmcode.org/osmium-tool/):

```
osmium tags-filter portugal-latest.osm.pbf -e docs/osm_filter.txt -o PT.osm.pbf
osmium export PT.osm.pbf --geometry-types=polygon -f geojsonseq -o PT.geojsonseq
python -m forest_on_paper.raw osm --country PT --input PT.geojsonseq --raw raw --out rebuilt
```

## Which code makes which layer

All 56 layers of the map. The code is in `src/forest_on_paper/`. A step with a dot in its name is a function that works on the tables in `data/processed/`; `forest-on-paper run` uses it.

"Compared" says what was rebuilt from the source files on 30 December 2026 and compared with the published layer, at the precision of the map. Steps on Earth Engine, WorldCover and OpenStreetMap were tried on some regions only, because a full run takes a long time or a large download.

| Layer | Step | Code | Compared |
|---|---|---|---|
| `forest_area` | `forest-jrc` | `raw/forest_tiles.py` | all regions, 1,241 values: same |
| `forest_loss` | `forest-jrc` | `raw/forest_tiles.py` | all regions, 7,368 values: same |
| `forest_remaining` | `forest-jrc` | `raw/forest_tiles.py` | all regions, 6,140 values: same |
| `forest_area_hrl` | `forest-type` | `raw/land_cover.py` | all regions, 3,723 values: 1 differs, by at most 0.1 |
| `conifer_share` | `forest-type` | `raw/land_cover.py` | all regions, 3,711 values: same |
| `tree_cover_change` | `tree-change` | `raw/land_cover.py` | all regions, 2,482 values: same |
| `burned_area` | `burned-area` | `raw/effis.py, earth_engine.py` | 11 regions, 132 values: same |
| `burned_area_effis` | `effis` | `raw/effis.py` | all regions, 14,892 values: same |
| `burned_area_modis` | `modis-burned` | `raw/earth_engine.py` | 11 regions, 132 values: same |
| `active_fires` | `active-fires` | `raw/active_fires.py` | all regions, 8,687 values: same |
| `fire_count` | `fire-details` | `raw/effis.py` | all regions, 8,687 values: 4 differ, by at most 0.9 (Azores: the original download missed them) |
| `burned_forest_share` | `fire-details` | `raw/effis.py` | all regions, 506 values: same |
| `burned_natura_share` | `fire-details` | `raw/effis.py` | 1,160 regions, 435 values: same |
| `fire_weather_link` | `weather.fire_weather_link` | `weather.py` | computed again from the tables: same |
| `fire_weather` | `fire-weather` | `raw/weather_grids.py` | all regions, 14,892 values: same |
| `dryness` | `fire-weather` | `raw/weather_grids.py` | all regions, 14,892 values: 41 differ, by at most 0.01 |
| `summer_temperature` | `weather` | `raw/earth_engine.py` | 11 regions, 70 values: same |
| `maximum_temperature` | `weather` | `raw/earth_engine.py` | 11 regions, 70 values: same |
| `precipitation` | `weather` | `raw/earth_engine.py` | 11 regions, 70 values: same |
| `humidity` | `weather` | `raw/earth_engine.py` | 11 regions, 70 values: same |
| `wind` | `weather` | `raw/earth_engine.py` | 11 regions, 70 values: same |
| `danger_days` | `danger-days` | `raw/fine_grid.py` | all regions, 8,687 values: same |
| `long_drought` | `long-drought` | `raw/fine_grid.py` | all regions, 8,687 values: same |
| `soil_moisture` | `soil-moisture` | `raw/fine_grid.py` | all regions, 8,687 values: same |
| `pressure_anomaly` | `pressure` | `raw/fine_grid.py` | all regions, 8,687 values: 475 differ, by at most 0.12 (see below) |
| `water_scarcity` | `water` | `raw/water.py` | all regions, 1,240 values: 2 differ, by at most 0.1 |
| `nitrogen_pollution` | `water` | `raw/water.py` | all regions, 1,239 values: same |
| `reservoir_capacity` | `water` | `raw/water.py` | all regions, 1,241 values: 67 differ, by at most 259 (Turkey only, see below) |
| `river_flow_change` | `water` | `raw/water.py` | all regions, 772 values: 1 differs, by at most 0.7 |
| `cropland` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `tree_cover` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `grassland` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `shrubland` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `bare_land` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `built_up` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `water` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `wetland` | `land-cover` | `raw/worldcover.py` | 5 regions, 5 values: same |
| `trees_dynamic_world` | `dynamic-world` | `raw/earth_engine.py` | 4 regions, 28 values: same |
| `forest_corine` | `corine` | `raw/earth_engine.py` | 11 regions, 11 values: same |
| `forest_modis` | `modis-forest` | `raw/equal_area.py` | all regions, 7,446 values: same |
| `population_density` | `population` | `raw/equal_area.py` | all regions, 1,241 values: same |
| `people_near_forest` | `people-forest` | `raw/equal_area.py` | all regions, 1,229 values: same |
| `forest_near_settlement` | `people-forest` | `raw/equal_area.py` | all regions, 1,229 values: same |
| `urban_population` | `urban` | `raw/equal_area.py` | all regions, 1,241 values: same |
| `green_area` | `criteria.green_share` | `criteria.py` | computed again from the tables: same |
| `grassland_hrl` | `forest-grassland` | `raw/land_cover.py` | all regions, 1,241 values: same |
| `parks` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `cemeteries` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `sports_grounds` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `orchards_vineyards` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `mapped_grass` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `buildings` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `building_count` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `protected_area` | `osm` | `raw/osm_green.py` | 4 regions, 4 values: same |
| `priority` | `priority.rank_regions` | `priority.py` | computed again from the tables: same |
| `priority_topsis` | `topsis.scores` | `topsis.py` | computed again from the tables: same |

The download steps were checked too: the tile lists of `download-forest` and `download-hrl` equal those of the original files, one Hansen tile and the grids of `download-grids` around Malta are identical. The JRC server was closed for maintenance on that day, and the Copernicus stores were not asked again; their requests are those of the original downloads.

Small differences in the last digit (`forest_area_hrl`, `dryness`) are values that lie on the border between two rounded numbers.

## Tables of the ranking and the models

| Step | Makes in `data/processed/` | Compared |
|---|---|---|
| `fire-weather` | `fire_weather_yearly.csv` | all rows: FWI same, SPEI-3 by at most 0.00005 |
| `effis`, `modis-burned`, then `burned-area` | `burned_area_yearly.csv` | EFFIS all rows same; MODIS 11 regions same |
| `tree-cover-loss` | `forest_loss_yearly.csv` | 11 regions same |
| `weather` | ERA5-Land columns of `weather_yearly.csv` | 11 regions same |
| `forest-grassland` | `forest_grassland.csv` | all regions same |
| `forest-population` | `forest_population.csv` | all regions same |
| `forest-jrc` | `forest_area_jrc.csv` (forest divided by grid area) | all regions same |
| `osm` | `osm_green.csv` | see the layers above |

Two columns of `weather_yearly.csv` have no step of their own: `spei12_august` and `pressure_anomaly_summer_hpa` were made like SPEI-3 and the layer `pressure_anomaly`, but from August data and with the 1:10 million borders.

## Known differences

- **Pressure in 2024.** The published layer uses the first release of ERA5 for July and August 2024. ECMWF later [corrected ERA5 for July to November 2024](https://confluence.ecmwf.int/spaces/CKB/pages/462891857/ERA5T+issue+in+snow+depth+-+July-November+2024) because of wrong snow data in the Alps. A new download therefore gives values for 2024 that differ by up to 0.12 hPa in Alpine regions. The other years agree to 0.01 hPa.
- **Fires in the Azores.** The original download of the yearly fire files ended east of the Azores, so the published layer `fire_count` shows 0 there. The full archive has one or two fires a year in 2022 to 2025, all below 0.1 km2. The burned area layers are not affected.
- **Reservoir capacity in Turkey.** The published values divide the reservoir volume by a population counted with another drawing of the province borders, on which the area of a province differs by -4% to +7%. The step uses the same area as every other layer. The volume itself is the same.
- **Water scarcity and river flow.** Scarcity in Cyprus (0.03 points before rounding) and river flow in one Croatian region, HR025 (0.7 percentage points): the borders of neighbouring countries were drawn slightly differently.
- **New versions.** OpenStreetMap changes every day, and Earth Engine datasets are replaced by new versions. A later rebuild will not give exactly the same numbers.
