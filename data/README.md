# Data dictionary

All tables are UTF-8 CSV files with a decimal point. `region_id` is the NUTS 2024 level 3 code. An empty cell means "no value", never zero. Licences: [LICENSES.md](LICENSES.md).

## processed/: one row per region, or per region and year

| File | Rows | Content |
|---|---|---|
| `regions.csv` | 1,246 | all NUTS-3 regions of the 27 EU countries and Turkey |
| `burned_area_yearly.csv` | 1,241 x 11 | burned natural land, 2016-2026 |
| `fire_weather_yearly.csv` | 1,241 x 11 | fire weather and dryness, 2016-2026 |
| `weather_yearly.csv` | 1,241 x 7 | weather measures of the single-measure models, 2019-2025 |
| `forest_loss_yearly.csv` | 1,241 x 7 | tree cover loss, 2019-2025 |
| `forest_grassland.csv` | 1,241 | forest and grassland from the Copernicus 10 m layers |
| `forest_population.csv` | 1,241 | people living near forest |
| `forest_area_jrc.csv` | 1,241 | forest share 2020 in the JRC map, for the comparison with records |
| `osm_green.csv` | 1,241 | mapped green land from OpenStreetMap (ODbL) |

**regions.csv**

| Column | Unit | Meaning |
|---|---|---|
| `country` | | country part of the code; Greece is EL |
| `name` | | name in Latin letters |
| `area_km2` | km2 | area from the 1:1 million boundaries in EPSG:3035 |
| `in_study` | 0/1 | 0 for the five French overseas regions (FRY), which the fire data do not cover |

**burned_area_yearly.csv** (2026 runs to October)

| Column | Unit | Meaning |
|---|---|---|
| `effis_natural_km2` | km2 | forest, shrub and other natural land inside EFFIS perimeters of 30 ha or more |
| `modis_natural_km2` | km2 | burned MODIS cells on natural land; land type from the year before the fire |
| `burned_natural_km2` | km2 | mean of the two |

**fire_weather_yearly.csv**

| Column | Unit | Meaning |
|---|---|---|
| `fwi_summer` | index | mean daily Fire Weather Index, June to August |
| `spei3_august` | index | August SPEI-3, reference 1991-2020; negative is drier than usual |

**weather_yearly.csv** (summer is June to August; MT002 has no ERA5-Land cell and is partly empty)

| Column | Unit | Meaning |
|---|---|---|
| `fwi_summer`, `spei3_august` | index | as above |
| `spei12_august` | index | August SPEI-12 |
| `tmax_summer_c` | °C | mean of the highest temperature of the three months |
| `temperature_summer_c` | °C | mean temperature |
| `humidity_summer_pct` | % | relative humidity from temperature and dew point |
| `wind_summer_ms` | m/s | from monthly mean wind components, lower than the real speed |
| `precipitation_annual_mm` | mm | sum of the year |
| `soil_moisture_summer` | m3/m3 | top soil layer |
| `pressure_anomaly_summer_hpa` | hPa | sea level pressure minus the 1991-2020 mean |

**Other tables**

| File | Column | Unit | Meaning |
|---|---|---|---|
| `forest_loss_yearly.csv` | `tree_cover_loss_km2` | km2 | tree cover lost in the year; felling is included |
| `forest_grassland.csv` | `forest_2018_km2`, `forest_2024_km2` | km2 | forest area |
| | `forest_2024_pct`, `grassland_2024_pct` | % | share of the region |
| `forest_area_jrc.csv` | `forest_2020_jrc_pct` | % | forest share of the region in 2020 |
| `forest_population.csv` | `population_near_forest` | people/km2 | mean density of the 5 x 5 km around forest cells, weighted by forest area |
| `osm_green.csv` | `osm_green_pct` | % | all mapped green land, overlaps counted once |
| | `osm_green_without_protected_pct` | % | the same without protected areas |
| | `osm_woodland_pct`, `osm_grass_pct`, `osm_parks_pct`, `osm_sports_pct`, `osm_orchards_pct`, `osm_cemeteries_pct`, `osm_wetland_pct`, `osm_protected_pct` | % | single groups; they can overlap |

## literature/: weights from published studies

`group_weights.csv` has the published weights of nine studies, summed per group (climate, vegetation, human, topography, past fire, other) and in the scale of each study. `past_fire_weights.csv` has the three studies that use past fire as a criterion. The code rescales them. Each row has the DOI of its study.

## reference/: reference output

The output of the program with the included tables. `forest-on-paper run` compares every new run with it.

| File | Column | Meaning |
|---|---|---|
| `decision_matrix.csv` | six criteria | 1,078 regions, units as in [METHOD.md](../docs/METHOD.md) |
| `priority.csv` | `priority_probability` | share of the 2,000 draws in the first 108 regions |
| | `mean_rank` | mean rank over the draws; empty if the score is zero |
| | `class` | definite (0.9 or more), probable (0.5), depends on weights (0.1), not a priority |
| | `topsis_probability` | the same share with TOPSIS |
| | `fixed_weight_score`, `fixed_weight_rank` | score and rank with one fixed set of weights |
| | `largest_year_share` | part of the 11-year burned area that burned in one year |
| `indices.csv` | seven indices | score 0-100 from the original map; empty where an index has no result. The green index is empty for Turkey, because the original uses an official register for protected areas there. |
| `weather_measures.csv` | `times`, `low`, `high`, `permutation_p` | effect of one standard deviation, 95 % interval, p value |

The rows of TRC33 (Şırnak) and TRB24 (Hakkari) are empty in `priority.csv`. The official fire record and the satellites disagree too strongly in these provinces for the result to be read. Their criteria stay in the decision matrix, because without them the scale and the ranks of the other regions would change.

## map/: layers of the map

`layers.csv` and `layers_osm.csv` have one column per layer and period, named `layer__period`, with the precision shown on the map. `mean` is the mean of all years. `layer_catalog.csv` has the title, unit, class limits, description, method, source and licence of each of the 56 layers. `layers_osm.csv` holds the layers with OpenStreetMap content.

Three tables define the indices: `indices.csv` (name, question, method, kind of limits), `index_weights.csv` (layers, weights, direction 1 or -1) and `index_limits.csv` (ends of the scale: `study` for the EU and Turkey, `world` for the regions of the whole world; `log` 1 for a logarithmic scale, `average` 1 if the years are averaged).

`protected_area` uses OpenStreetMap only. In Turkey some official sites are missing there.

## Region borders

Not in this folder. `forest-on-paper borders` downloads NUTS 2024 level 3 (1:10 million, EPSG:3035) from Eurostat GISCO, rounds it to 100 m and writes `map/borders.js`. The borders are for drawing only; areas and overlaps in the tables were computed with the 1:1 million file.
