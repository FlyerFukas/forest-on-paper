"""Command line: compute all results, compare them with the reference output, prepare the map."""

import argparse
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd

from . import __version__, borders, criteria, indices, map_data, priority, records, tables, weather, weights
from .config import DEFINITE, DRAWS, PROBABLE, SEED, WITHHELD, find_root


def compute(root):
    """All results, without writing anything."""
    data = tables.load_tables(root)
    matrix = criteria.decision_matrix(data)
    literature = weights.load_literature(root)
    fixed, ratio = weights.fixed_weights(literature)
    draws = weights.draw_weights(literature, DRAWS, SEED)
    return {
        "tables": data,
        "decision_matrix": matrix,
        "fixed_weights": fixed,
        "consistency_ratio": ratio,
        "ranking": priority.rank_regions(matrix, draws, fixed, data),
        "effective_shares": priority.effective_shares(matrix, fixed),
        "weather_effect": weather.main_effect(data),
        "weather_measures": weather.single_measures(data),
        "indices": indices.scores(root),
        "layers": len(indices.load_layers(root)[0]),
    }


def compare(root, results):
    """Largest difference from the reference output, as (what, difference, allowed)."""
    folder = root / "data/reference"
    rows = []

    def add(what, new, old, allowed):
        if list(new.index) != list(old.index):
            raise ValueError(f"{what}: the rows differ from the reference table")
        rows.append((what, float((new - old).abs().max()), allowed))

    old = pd.read_csv(folder / "decision_matrix.csv", index_col="region_id")
    new = results["decision_matrix"]
    for column in old:
        add(f"criterion {column}", new[column], old[column], 1e-8)
    old = pd.read_csv(folder / "priority.csv", index_col="region_id").sort_index()
    new = priority.publish(results["ranking"]).sort_index()
    for column, allowed in {
        "priority_probability": 1e-9, "topsis_probability": 1e-9, "mean_rank": 1e-6,
        "fixed_weight_score": 1e-6, "largest_year_share": 1e-6,
    }.items():
        add(column, new[column].astype(float), old[column], allowed)
    if not (new["class"].fillna("") == old["class"].fillna("")).all():
        rows.append(("class", 1.0, 0.0))
    old = pd.read_csv(folder / "indices.csv", index_col="region_id")
    for column in old:  # the reference has no green index for Turkey, see data/README.md
        add(f"{column} index", results["indices"][column].where(old[column].notna()), old[column], 1e-9)
    old = pd.read_csv(folder / "weather_measures.csv", index_col="measure")
    new = results["weather_measures"].set_index("measure")
    for column in ("times", "low", "high", "permutation_p"):
        add(f"weather measures, {column}", new[column], old[column], 1e-4)
    return rows


def summary(results):
    """Short report with the main numbers."""
    ranking = results["ranking"]
    chosen = ranking.priority_probability >= PROBABLE
    other = ranking.topsis_probability >= PROBABLE
    shown = priority.publish(ranking).query("withheld == 0")
    shares, regions = results["effective_shares"]
    effect = results["weather_effect"].iloc[0]
    by_country = ranking[chosen].country.value_counts()
    lines = [
        f"Map layers: {results['layers']}, ready-made indices: {results['indices'].shape[1]}",
        f"Study regions: {len(results['tables']['regions'])}, ranked: {len(ranking)}",
        (
            f"Priority regions (probability of {PROBABLE} or more): {chosen.sum()}, "
            f"of these definite ({DEFINITE} or more): {(ranking.priority_probability >= DEFINITE).sum()}"
        ),
        f"  (both counts include {len(WITHHELD)} provinces whose own result is withheld: {', '.join(WITHHELD.values())})",
        "By country: " + ", ".join(f"{c} {n}" for c, n in by_country.items()),
        f"TOPSIS selects {other.sum()} regions, {(chosen & other).sum()} of them also in the main list",
        "Fixed weights: " + ", ".join(f"{k} {v:.2f}" for k, v in results["fixed_weights"].items()),
        f"Share in the variance of the score ({regions} regions): "
        + ", ".join(f"{k} {v:.2f}" for k, v in shares.items()),
        (
            f"One standard deviation of worse fire weather multiplies the burned area by {effect.times:.2f} "
            f"(95 % interval {effect.low:.2f}-{effect.high:.2f}, permutation p = {effect.permutation_p:.3f})"
        ),
        "",
        "First ten regions by mean rank:",
        *(
            f"  {r['name']} ({r.country}): probability {r.priority_probability:.2f}, "
            f"TOPSIS {r.topsis_probability:.2f}, mean rank {r.mean_rank:.1f}"
            for _, r in shown.nsmallest(10, "mean_rank").iterrows()
        ),
    ]
    return "\n".join(lines)


def run(root, out):
    """Compute everything, write the tables to `out` and report the check. Returns success."""
    start = time.time()
    results = compute(root)
    out.mkdir(parents=True, exist_ok=True)

    def save(table, name, **options):
        table.to_csv(out / name, lineterminator="\n", **options)

    save(tables.yearly_table(results["tables"]), "yearly_table.csv", index=False)
    save(results["decision_matrix"], "decision_matrix.csv")
    save(priority.publish(results["ranking"]).round(6), "priority.csv")
    save(results["fixed_weights"].rename("weight").rename_axis("group"), "fixed_weights.csv")
    save(results["indices"], "indices.csv")
    save(results["weather_effect"].round(5), "weather_effect.csv", index=False)
    save(results["weather_measures"].round(5), "weather_measures.csv", index=False)
    text = summary(results)
    (out / "summary.txt").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    print("\nComparison with the reference output (data/reference):")
    good = True
    for what, difference, allowed in compare(root, results):
        ok = np.isfinite(difference) and difference <= allowed
        good &= ok
        print(f"  {'same' if ok else 'DIFFERENT'}  {what}: largest difference {difference:.1e}")
    print(f"\nTables written to {out} in {time.time() - start:.0f} seconds.")
    return good


def main(argv=None):
    parser = argparse.ArgumentParser(prog="forest-on-paper", description=__doc__)
    parser.add_argument("--version", action="version", version=__version__)
    parser.add_argument("--root", help="repository folder, if you run the command elsewhere")
    commands = parser.add_subparsers(dest="command", required=True)
    step = commands.add_parser("run", help="compute all results and compare them with the reference output")
    step.add_argument("--out", default="results", help="folder for the tables (default: results)")
    step = commands.add_parser("borders", help="download the region borders for the map from Eurostat GISCO")
    step.add_argument("--file", type=Path, help="use this file, downloaded by hand, instead of the network")
    step = commands.add_parser("records", help="compare official records with satellites and add them to the map")
    source = step.add_mutually_exclusive_group(required=True)
    source.add_argument("--ogm", type=Path, help="folder with the unpacked yearly statistics of the Turkish forest service")
    source.add_argument("--csv", type=Path, help="CSV file with region_id, year, forest_ha, burned_ha")
    step.add_argument("--out", type=Path, default=Path("results"), help="folder for the table (default: results)")
    commands.add_parser("map", help="write map/data.js from the tables in data/")
    args = parser.parse_args(argv)
    for stream in (sys.stdout, sys.stderr):  # region names need UTF-8, also on older Windows consoles
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    root = find_root(args.root)
    if args.command == "map":
        print(f"{map_data.write(root)} written. Open map/index.html in a browser.")
        return 0
    if args.command == "borders":
        try:
            target = borders.write(root, args.file)
        except OSError as error:
            print(f"The borders could not be read: {error}\nYou can download the file in a browser from\n"
                  f"  {borders.URL}\nand pass it with --file.")
            return 1
        print(f"{target} written. Open map/index.html in a browser.\n{borders.NOTICE}. Non-commercial use only.")
        return 0
    if args.command == "records":
        official = records.read_ogm(args.ogm) if args.ogm else records.read_csv(args.csv)
        table, yearly = records.compare(root, official)
        args.out.mkdir(parents=True, exist_ok=True)
        table.round(4).to_csv(args.out / "record_and_satellite.csv", lineterminator="\n")
        print(records.summary(table))
        print(f"\n{args.out / 'record_and_satellite.csv'} and {records.write_map(root, table, yearly)} written.\n"
              "Both contain official numbers whose terms of reuse are not known. Do not pass them on.")
        return 0
    return 0 if run(root, Path(args.out)) else 1
