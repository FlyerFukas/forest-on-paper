# Forest on Paper, Forest from Space

![The map with its layer list, the forest layer and the values of one province](docs/map.png)

<sub>© EuroGeographics for the administrative boundaries. © OpenStreetMap contributors. Source of the borders: Eurostat GISCO, NUTS 2024.</sub>

What do satellites and open data show about forest, fire, climate, water, land and people in a region, and does the official record say the same? This software brings the answers together for the NUTS-3 regions of the European Union and Turkey (in Turkey the 81 provinces): tables, a map, indices, a comparison of records with satellites, and a wildfire priority ranking. **It works with CSV files: every table is a CSV file, and no database or server is needed.**

**What is in each CSV file?** See the [data dictionary](data/README.md).

## What it does

| Part | Content |
|---|---|
| **Map** | 56 layers in eight groups, most of them for several years. Region profile, search, table and CSV download. |
| **Indices** | Seven ready-made ones: forest, green, farming, heat and drought, water stress, fire, human pressure. Or build your own: choose layers, weights and the way to combine them, and test how stable the result is. |
| **Record and satellite** | Forest and burned area in official records against the view from space. Four more map layers and a table, made from official tables that you download. |
| **Wildfire priority** | Six criteria, 2,000 random weight sets from published studies, and TOPSIS for comparison. The result is a probability, not a single rank. |
| **Fire weather model** | How the burned area of a region changes with its summer weather: Poisson model with region fixed effects. |
| **Data checks** | Region tables are tested for repeated rows, gaps and impossible values before they are joined. |

The layer groups:

| Group | Layers |
|---|---|
| Forest (6) | area from two satellite sources, loss, what is left of the 2020 forest, coniferous share, change in tree cover |
| Fire (8) | burned area from EFFIS, MODIS and both, active fires, number of fires, burned forest, burned Natura 2000 sites, link to the weather |
| Weather (11) | fire weather, dryness, long drought, temperature, precipitation, humidity, wind, soil moisture, air pressure, days of very high danger |
| Water (4) | scarcity, nitrogen pollution, reservoir capacity, future river flow |
| Land cover (11) | cropland, trees, grass, shrubs, bare, built-up, water, wetland, and forest in three other maps |
| Population (4) | density, people near forest, forest near settlements, urban population |
| Green land (10) | green area, grassland, parks, cemeteries, sports grounds, orchards, mapped grass, buildings, protected area |
| Priority (2) | wildfire priority with two methods |

## Installation

You need Python 3.10 or newer. The map needs only a browser.

```
python -m venv .venv
```

Activate the environment: `.venv\Scripts\activate` on Windows, `source .venv/bin/activate` on Linux and macOS. Then, in the repository folder:

```
pip install .
```

## Run the example

```
forest-on-paper run
```

This takes about ten seconds. It computes the indices, the priority ranking and the fire weather model from the tables in `data/`, writes the output to `results/` and compares each number with the stored reference output in `data/reference/`. An installation that works prints:

```
Map layers: 56, ready-made indices: 7
Study regions: 1241, ranked: 1078
Priority regions (probability of 0.5 or more): 104, of these definite (0.9 or more): 80
  (both counts include 2 provinces whose own result is withheld: Şırnak, Hakkari)
...
  same  priority_probability: largest difference 0.0e+00
```

`python examples/run_example.py` does the same without installing the package. It needs `numpy` and `pandas`.

## Open the map

```
forest-on-paper borders
```

This downloads the region borders once (about 2 MB) from the official Eurostat GISCO address, simplifies them and writes `map/borders.js`. Then open `map/index.html` in a browser. From then on the map works from the disk, without a network connection.

Without the borders the page still opens: layers, search, table, CSV download and indices work, and the page shows the command in place of the map.

## Compare a record with the satellites

The official tables are not in the repository, because their terms of reuse are not known. For Turkey, download the yearly archives "Ormancılık İstatistikleri" for 2019 to 2024 from the [statistics page of the General Directorate of Forestry (OGM)](https://www.ogm.gov.tr/tr/e-kutuphane/resmi-istatistikler), unpack them into one folder and run:

```
pip install ".[records]"
forest-on-paper records --ogm FOLDER
```

The program finds the two province tables (forest area, forest fires) by the title inside the files. It prints a summary, writes `results/record_and_satellite.csv` and adds four layers to the map on your computer. For other regions, pass your own table with `--csv FILE`; its columns are `region_id, year, forest_ha, burned_ha`.

## Use it in Python

```python
from pathlib import Path
from forest_on_paper import criteria, indices, priority, tables, weights

root = Path(".")
print(indices.scores(root).loc["TR323"])  # the seven indices of one province

data = tables.load_tables(root)
matrix = criteria.decision_matrix(data)
literature = weights.load_literature(root)
fixed, consistency = weights.fixed_weights(literature)
draws = weights.draw_weights(literature, draws=500, seed=7)
result = priority.publish(priority.rank_regions(matrix, draws, fixed, data))
print(result[result.country == "PT"].head())
```

The [user guide](docs/USER_GUIDE.md) explains how to change weights, indices, regions and map layers.

## From the source files

The tables are ready to use, and the code that made them is included. Each of the 56 layers has a step that rebuilds it from the original satellite, climate and map files, and a command that compares the result with the published values. [Raw data](docs/RAW_DATA.md) lists the sources, the accounts some of them need, the step of every layer and what was checked.

## Reading the output

- An index score depends on the chosen layers, weights and limits. It is a way to compare regions, not a measurement.
- The priority probability describes the uncertainty of the weights. It is not the probability of a fire, and the ranking is not a forecast.
- A difference between record and satellite does not prove the record wrong. The two count different things, for example felled land that is still forest by law.

## What is not included

The complete system has 62 layers at this level. 56 are here; the other six are in the first four rows. Nothing in this list is missing by mistake.

| Not included | Reason |
|---|---|
| Layers "forest on paper", "paper minus space" and "burned area on paper" (Turkey) | They need the tables of the Turkish forest service, whose terms of reuse are not known. The calculation is included, see above. |
| Layer "burned area from space, 2019-2024" (Turkey) | Satellite data only, so its values are here: they are the years 2019 to 2024 of the layer "Burned area, two sources". It becomes a layer of its own together with the official record, because it serves only that comparison. |
| Layer "number of official protected sites" (Turkey) | Comes from an official register whose terms of reuse are not known. |
| Layer "world priority" | Ranks the regions against the whole world, so it needs data from outside the EU and Turkey. |
| Official protected sites of Turkey in the layer "protected area" | Same register. The layer uses OpenStreetMap only, also in Turkey. There the share is on average 1.5 points lower than with the register, and 8.4 points lower in the province with the largest difference (Manisa, TR332); the green index of a province differs by up to 1.6 points. The wildfire criteria are not affected. |
| Result of Şırnak (TRC33) and Hakkari (TRB24) in the priority layers and in indices with a fire layer | The official fire record and the satellites disagree too strongly there. Both provinces are calculated and are part of every count, but their probability, rank and score are left empty. |
| Five of the 1,246 NUTS-3 regions | The French overseas regions (FRY) are listed in `regions.csv`, but the fire data do not cover them. The other tables and the map have 1,241 regions. |
| Region borders | Their terms do not include passing them on. `forest-on-paper borders` gets them from Eurostat GISCO. |
| Other levels: countries, districts, municipalities, the rest of the world | This version covers NUTS-3 only. Layers that exist only for whole countries, such as the national forest statistics of the FAO, are therefore missing too. |
| Monthly updates | They would need a personal key for the Copernicus data stores. |
| Source files | About 25 GB. [docs/RAW_DATA.md](docs/RAW_DATA.md) says where to get them and which code makes each of the 56 layers from them. |

## Repository

| Folder | Content |
|---|---|
| `src/forest_on_paper/` | the package; `raw/` holds the steps from source files to the region tables and map layers |
| `data/` | all tables as CSV files: region tables, map layers, index definitions, literature weights, reference output; columns in [data/README.md](data/README.md) |
| `map/` | map and index builder; `borders.js` and `records.js` are added on your computer |
| `examples/` | the example in one script |
| `tests/` | automatic tests |
| `docs/` | [user guide](docs/USER_GUIDE.md), [method](docs/METHOD.md), [raw data](docs/RAW_DATA.md) |

## Tests

```
pip install ".[test]"
pytest
```

The tests check formulas by hand-made examples, the reference output, the table checks, and that the map shows exactly the values in the tables. Tests for `raw/` run if its packages are installed (`pip install ".[raw]"`), and one map test runs if Node.js is installed.

Tested on Windows 11 with Python 3.14 (NumPy 2.6, pandas 3.1) and Python 3.11 (NumPy 1.26, pandas 2.1). Not yet tested on Linux or macOS; the code uses nothing that is specific to Windows. The random draws use NumPy's PCG64 generator with a fixed seed. If a future NumPy version changes its Dirichlet sampling, the probabilities can move slightly and `run` will say so.

## Licences

**Code:** GNU General Public License, version 3 only (`GPL-3.0-only`), full text in [LICENSE.txt](LICENSE.txt).

**Data:** not covered by the code licence.

- Tables with OpenStreetMap content are available under the Open Database License (ODbL) 1.0.
- The region borders are not in the repository. The file you download from Eurostat GISCO is © EuroGeographics for the administrative boundaries. **It may not be used for commercial purposes**, and its terms do not include passing it on.
- The other tables contain data from EFFIS, Copernicus, NASA MODIS, Hansen Global Forest Change, GHS-POP, SBTN, Global Dam Watch, DynQual and others, each with its own attribution.

[data/LICENSES.md](data/LICENSES.md) lists the terms file by file and source by source.

## Support

Questions and error reports: 20231101071@ogr.msgsu.edu.tr, or open an issue in this repository.

## How to cite

See [CITATION.cff](CITATION.cff).
