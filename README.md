# Wildfire Priority

![The map with the priority layer](docs/map.png)

<sub>© EuroGeographics for the administrative boundaries. © OpenStreetMap contributors. Source of the borders: Eurostat GISCO, NUTS 2024.</sub>

Software that ranks regions for wildfire prevention when the weights of the criteria are uncertain. It combines region tables into six criteria, draws the weights many times from published studies and reports how often each region comes out among the first. A map with an index builder shows the inputs and the result.

The repository comes with ready-made tables for the NUTS-3 regions of the European Union and Turkey (in Turkey the 81 provinces), so the calculation runs right after installation. Only the region borders of the map are downloaded separately, with one command.

*Türkçe özet: [README.tr.md](README.tr.md)*

## What it does

- **Checks and joins tables.** Region and year tables in CSV format are tested for repeated rows, gaps, unit errors and impossible values, then joined.
- **Computes six criteria:** burned area, fire weather, dryness, forest loss, green area, people near forest.
- **Draws weights from the literature.** 2,000 random mixtures of the weights in published AHP studies, instead of one set chosen by the user.
- **Ranks by multiplication.** A weighted geometric mean of four groups. The output is a probability: the share of draws in which a region is among the first 10 %.
- **Compares with TOPSIS** under the same weight draws.
- **Models fire weather.** A Poisson model with region fixed effects estimates how the burned area of a region changes with its summer weather.
- **Shows it on a map** with 52 layers, where users build their own index and test its weights in the browser.

It uses CSV files only. There is no database, no server and no account.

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
wildfire-priority run
```

This takes about ten seconds. It computes everything from the tables in `data/`, writes the output to `results/` and compares each number with the stored reference output in `data/reference/`. An installation that works prints:

```
Study regions: 1241, ranked: 1078
Priority regions (probability of 0.5 or more): 104, of these definite (0.9 or more): 80
  (both counts include 2 provinces whose own result is withheld: Şırnak, Hakkari)
...
  same  priority_probability: largest difference 0.0e+00
```

`python examples/run_example.py` does the same without installing the package. It needs `numpy` and `pandas`.

## Open the map

```
wildfire-priority borders
```

This downloads the region borders once (about 2 MB) from the official Eurostat GISCO address, simplifies them and writes `map/borders.js`. Then open `map/index.html` in a browser. From then on the map works from the disk, without a network connection. Choose a layer, click a region, or switch to "Build an index" and change the weights.

Without the borders the page still opens: layers, search, table, CSV download and index builder work, and the page shows the command in place of the map.

## Use it in Python

```python
from pathlib import Path
from wildfire_priority import criteria, priority, tables, weights

root = Path(".")
data = tables.load_tables(root)
matrix = criteria.decision_matrix(data)
literature = weights.load_literature(root)
fixed, consistency = weights.fixed_weights(literature)
draws = weights.draw_weights(literature, draws=500, seed=7)
result = priority.publish(priority.rank_regions(matrix, draws, fixed, data))
print(result[result.country == "PT"].head())
```

The [user guide](docs/USER_GUIDE.md) explains how to change the weights, the thresholds, the regions and the map layers.

## Reading the output

The probability describes the uncertainty of the weights. It is not the probability of a fire, and the ranking is not a forecast. The score depends on the set of regions, because every criterion is scaled between its smallest and largest value.

## What is not included

Nothing in this list is missing by mistake.

| Not included | Reason |
|---|---|
| Result of Şırnak (TRC33) and Hakkari (TRB24) | The official fire record and the satellites disagree too strongly there. Both provinces are calculated and are part of every count, but their probability, rank and score are left empty and marked in all output files and on the map. |
| Five of the 1,246 NUTS-3 regions | The French overseas regions (FRY) are listed in `regions.csv`, but the fire data do not cover them. The other tables and the map have 1,241 regions. |
| Region borders | Their terms do not include passing them on. `wildfire-priority borders` gets them from Eurostat GISCO. |
| Protected area share of Turkey on the map | It would need an official register whose terms of reuse are not known. The criterion `green_area` is not affected: it uses OpenStreetMap only. |
| Official fire and forest records of the Turkish forest service | Terms of reuse are not known. |
| Other levels: countries, districts, municipalities, the rest of the world | This version covers NUTS-3 only. |
| Ready-made indices other than the fire index | The map has the fire index and a builder for your own index. |
| Monthly updates | They would need a personal key for the Copernicus data stores. |
| Source files | Too large. [docs/RAW_DATA.md](docs/RAW_DATA.md) says where to get them and how each table is rebuilt. |

## Repository

| Folder | Content |
|---|---|
| `src/wildfire_priority/` | the package; `raw/` holds the steps from source files to region tables |
| `data/` | region tables, literature weights, map layers, reference output; columns in [data/README.md](data/README.md) |
| `map/` | map and index builder; `borders.js` is added by the download |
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
- The other tables contain data from EFFIS, Copernicus, NASA MODIS, Hansen Global Forest Change, GHS-POP and others, each with its own attribution.

[data/LICENSES.md](data/LICENSES.md) lists the terms file by file and source by source.

## Support

Questions and error reports: 20231101071@ogr.msgsu.edu.tr, or open an issue in this repository.

## How to cite

See [CITATION.cff](CITATION.cff).
