# User guide

## Commands

Run them in the repository folder, or give the folder with `--root`, before the command name.

| Command | What it does |
|---|---|
| `forest-on-paper run` | computes everything, writes the tables, compares them with the reference output |
| `forest-on-paper run --out FOLDER` | the same, with another output folder |
| `forest-on-paper borders` | downloads the region borders for the map from Eurostat GISCO, needed once |
| `forest-on-paper borders --file FILE` | the same with a file you downloaded yourself |
| `forest-on-paper records --ogm FOLDER` | compares the record of the Turkish forest service with the satellites and adds four layers to the map |
| `forest-on-paper records --csv FILE` | the same with your own table: `region_id, year, forest_ha, burned_ha` |
| `forest-on-paper map` | writes `map/data.js` again from the tables in `data/` |
| `python examples/run_example.py` | the same as `run`, without installing the package |
| `python -m forest_on_paper.raw STEP --raw FOLDER` | rebuilds one table or group of map layers from source files, see [RAW_DATA.md](RAW_DATA.md) |
| `python -m forest_on_paper.raw compare` | compares the rebuilt map layers with the published ones |

`run` ends with exit code 0 if all numbers agree and 1 if one differs.

## Output of `run`

| File in `results/` | Content |
|---|---|
| `summary.txt` | the main numbers in words |
| `yearly_table.csv` | all yearly tables joined on region and year |
| `decision_matrix.csv` | the six criteria of the 1,078 ranked regions |
| `priority.csv` | probability, class, mean rank, TOPSIS probability and fixed-weight score |
| `indices.csv` | the seven indices of all 1,241 regions |
| `fixed_weights.csv` | AHP weights of the four groups |
| `weather_effect.csv` | effect of fire weather, with five checks |
| `weather_measures.csv` | effect of ten weather measures, one at a time |

Column meanings are in [data/README.md](../data/README.md). In `priority.csv` the column `withheld` is 1 for Şırnak and Hakkari, whose own result is left empty. `summary.txt` counts them.

## Change something

**Another threshold, number of draws or seed.** Edit `src/forest_on_paper/config.py`. If you installed the package, install it again or use `pip install -e .`. The comparison at the end of `run` will then report differences, as it should.

**Other weights.** Add a row to `data/literature/group_weights.csv`. The scale of the row does not matter. A study that uses past fire goes to `past_fire_weights.csv` too.

**Other regions or years.** Replace the tables in `data/processed/` and keep the columns. Every region needs one row per year. The years are set in `config.py`. `tables.check_table` stops with a message on repeated rows, missing regions, negative areas and similar errors.

**Another layer on the map.** Add its column (`name__period`) to `data/map/layers.csv` and its row to `data/map/layer_catalog.csv`, then run `forest-on-paper map`. To offer it in the index builder, add its limits to `data/map/index_limits.csv`.

**Another ready-made index.** Add a row to `data/map/indices.csv` and its layers to `data/map/index_weights.csv`, then run `forest-on-paper map`.

## Output of `records`

`results/record_and_satellite.csv` has one row per region: official and satellite forest share, their difference in points, official and satellite burned area in km2 for the same years, and a mark where the satellites show more than three times the record. The command also writes `map/records.js`; the group "Record and satellite" of the map then has four layers. Delete the file to remove them. Both files contain official numbers, so do not pass them on.

## The map

Run `forest-on-paper borders` once, then open `map/index.html`. The page loads only files from its own folder. Without the borders it shows the command in place of the map; everything else works.

- **Layers.** 56 layers in eight groups. A slider appears if a layer has several periods. "How was this computed?" gives method, source and terms.
- **Region.** Click a region or search by name or code. The panel lists all layers for it.
- **Table and file.** "Show as a table" lists all regions by value, "Download CSV" saves what the map shows.
- **Moving.** Mouse wheel or the buttons zoom, dragging moves. Azores, Madeira and the Canary Islands are drawn in boxes.

### Build an index

Start from one of the seven ready-made indices or from your own. You can add and remove layers, change weights, turn a layer around and choose between three ways to combine:

- *Multiplying* (weighted geometric mean): one very low value pulls the score to zero.
- *TOPSIS*: distance to the worst case, divided by the distances to the worst and the best case.
- *Weighted mean*: high values make up for low ones.

"Test the weights" changes every weight at random between half and double, 1,000 times, and counts how many of the highest fifth stay there.

The fire index is not the same as the layer "Priority". That layer draws the weights 2,000 times and uses the Copernicus forest map; the index has one set of weights and uses the JRC forest map for some of its layers.
