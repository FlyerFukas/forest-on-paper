# Data licences

The GNU General Public License, version 3 only (`GPL-3.0-only`, text in `LICENSE.txt`), covers the code (`src/`, `map/*.js`, `map/*.html`, `map/*.css`, `tests/`, `examples/`). It does not cover the data. If you pass the data on, keep the notices below.

The terms were read on the providers' own pages on 30 December 2026, except where a line says otherwise.

## By file

| File | Terms |
|---|---|
| `processed/osm_green.csv`, `map/layers_osm.csv`, `reference/decision_matrix.csv`, `reference/priority.csv` | **Open Database License (ODbL) 1.0**. They contain or derive from OpenStreetMap data. © OpenStreetMap contributors. |
| `processed/` (other files), `map/layers.csv`, `map/layer_catalog.csv`, `reference/weather_measures.csv` | Creative Commons Attribution 4.0 (CC BY 4.0) for our own work, together with the attributions of the sources below. |
| `reference/indices.csv` | The column `green` and the column `fire` derive from OpenStreetMap: ODbL 1.0. The others: CC BY 4.0 with the attributions below. |
| `map/indices.csv`, `map/index_weights.csv`, `map/index_limits.csv` | CC BY 4.0. |
| `literature/` | Published weights, with the DOI of each study. |
| `../map/data.js` | A collection of the layers above for the map. Each part keeps its own terms: the OpenStreetMap layers are ODbL. |
| `../docs/map.png` | Picture of the map. © EuroGeographics for the administrative boundaries, © OpenStreetMap contributors. |

## Official records

`forest-on-paper records` reads tables that you download from the Turkish General Directorate of Forestry or from another authority. They are not part of this repository, because no terms of reuse were found on the pages of the authority. The files made from them, `results/record_and_satellite.csv` and `map/records.js`, contain official numbers and stay on your computer.

## Region borders

The borders are not part of this repository. `forest-on-paper borders` downloads them from Eurostat GISCO to your computer as `map/borders.js`. For that file the [GISCO terms](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units) apply to you:

- no commercial use; for that, ask EuroGeographics for a licence,
- the notice "© EuroGeographics for the administrative boundaries" has to be visible in the legend of the map and in every publication,
- the right of use is not transferable, so do not add `map/borders.js` to a repository or pass it on.

## By source

| Source | Terms | Attribution |
|---|---|---|
| EFFIS burnt areas | CC BY 4.0 ([data licence page](https://forest-fire.emergency.copernicus.eu/about-effis/data-license)) | © European Union, European Forest Fire Information System (EFFIS), Copernicus Emergency Management Service. Changed: farmland and fires under 30 ha removed, summed per region. |
| MODIS MCD64A1 v6.1 and MCD12Q1 v6.1 | No restrictions on use, sale or redistribution (NASA LP DAAC, as quoted in the [Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/MODIS_061_MCD64A1); the LP DAAC site did not answer on the day of the check) | NASA LP DAAC, [10.5067/MODIS/MCD64A1.061](https://doi.org/10.5067/MODIS/MCD64A1.061) and [10.5067/MODIS/MCD12Q1.061](https://doi.org/10.5067/MODIS/MCD12Q1.061) |
| FIRMS active fires | Full and open sharing under the NASA data policy (as quoted in the [Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/FIRMS)) | We acknowledge the use of data from NASA's Fire Information for Resource Management System (FIRMS). |
| Fire Weather Index, CEMS | CC BY 4.0 | [10.24381/cds.0e89c522](https://doi.org/10.24381/cds.0e89c522). Contains modified Copernicus Emergency Management Service information 2026. |
| ERA5-Drought | CC BY 4.0 | [10.24381/9bea5e16](https://doi.org/10.24381/9bea5e16) |
| ERA5-Land monthly | CC BY 4.0 | [10.24381/cds.68d2bb30](https://doi.org/10.24381/cds.68d2bb30). Contains modified Copernicus Climate Change Service information 2026. |
| ERA5 | CC BY 4.0 (read 21 December 2026) | Contains modified Copernicus Climate Change Service information 2026. |
| Hansen Global Forest Change v1.13 | CC BY 4.0 ([download page](https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html)) | Source: Hansen/UMD/Google/USGS/NASA. Hansen et al. 2013, [10.1126/science.1244693](https://doi.org/10.1126/science.1244693) |
| Copernicus HRL Forest Type, Grassland, Tree Cover Change; CORINE 2018 | Full, open and free access ([data policy](https://land.copernicus.eu/en/data-policy)) | Generated using European Union's Copernicus Land Monitoring Service information. |
| JRC Global Forest Cover 2020 | Free use, attribution requested (as quoted in the [Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/JRC_GFC2020_V3); the JRC site was closed on the day of the check) | Bourgoin et al., European Commission, Joint Research Centre |
| GHS-POP and GHS-SMOD R2023A | CC BY 4.0 (read 21 December 2026) | Pesaresi et al. 2024, [10.1080/17538947.2024.2390454](https://doi.org/10.1080/17538947.2024.2390454); GHS-POP: [10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE](https://doi.org/10.2905/2FF68A52-5B5B-4A22-8F40-C41DA8332CFE) |
| ESA WorldCover 2021 | CC BY 4.0 (as quoted in the [Earth Engine catalogue](https://developers.google.com/earth-engine/datasets/catalog/ESA_WorldCover_v200)) | © ESA WorldCover project 2021, contains modified Copernicus Sentinel data processed by the ESA WorldCover consortium. [10.5281/zenodo.7254221](https://doi.org/10.5281/zenodo.7254221) |
| Google Dynamic World | CC BY 4.0 | This dataset is produced for the Dynamic World Project by Google in partnership with National Geographic Society and the World Resources Institute. |
| SBTN State of Nature water layers, version 2 | CC BY 4.0 ([Zenodo record](https://zenodo.org/records/12702261)) | Camargo et al. 2024, State of Nature layers for Water Availability and Water Pollution, [10.5281/zenodo.12702261](https://doi.org/10.5281/zenodo.12702261). Changed: averaged over regions. |
| Global Dam Watch 1.0 | CC BY 4.0 ([technical documentation](https://www.globaldamwatch.org/database)); the authors ask not to pass on the database as a whole, and it is not included here | Lehner et al. 2024, [10.6084/m9.figshare.25988293](https://doi.org/10.6084/m9.figshare.25988293). Changed: reservoir volume summed per region. |
| DynQual, scenarios 2005-2100 | CC BY 4.0 ([Zenodo record](https://zenodo.org/records/14677665)) | Jones et al. 2023, [10.5281/zenodo.14677665](https://doi.org/10.5281/zenodo.14677665). Changed: change of river flow per region, middle of five models. |
| OpenStreetMap, Geofabrik extract of 10 December 2026 | [ODbL 1.0](https://opendatacommons.org/licenses/odbl/1-0/) | © [OpenStreetMap contributors](https://www.openstreetmap.org/copyright) |
| GISCO NUTS 2024 (used for the calculation, not included) | Not for commercial purposes, not transferable, source to be acknowledged ([GISCO statistical units](https://ec.europa.eu/eurostat/web/gisco/geodata/statistical-units)) | © EuroGeographics for the administrative boundaries. Turkey: based on information from TurkStat. |
| geoBoundaries CGAZ (land of neighbouring countries, used for the calculation, not included) | CC BY 4.0 / ODbL ([repository](https://github.com/wmgeolab/geoBoundaries), read 30 December 2026) | Runfola et al. 2020, [10.1371/journal.pone.0231866](https://doi.org/10.1371/journal.pone.0231866) |

The providers are not responsible for any use of these tables.
