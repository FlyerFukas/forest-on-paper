"""Study settings that every module shares. Change a value here, not in the modules."""

from pathlib import Path

BURNED_YEARS = range(2016, 2027)  # 2026 is incomplete: burned area runs to October
WEATHER_YEARS = range(2019, 2026)
LOSS_YEARS = range(2019, 2026)

# Criteria in the order used by every matrix, and the group each one belongs to.
GROUPS = {
    "past_fire": ["burned_area"],
    "climate": ["fire_weather", "dryness"],
    "vegetation": ["forest_loss", "green_area"],
    "human": ["people_near_forest"],
}
CRITERIA = [c for members in GROUPS.values() for c in members]

# A region is ranked only if it has enough forest for the forest criteria to mean something.
MIN_FOREST_PCT = 5.0
MIN_FOREST_KM2 = 50.0

DRAWS = 2000
SEED = 1
TOP_SHARE = 0.10  # "priority" means being in the first 10 % of the ranking
PROBABLE = 0.5
DEFINITE = 0.9

# The official fire record and the satellites disagree so strongly in these two Turkish
# provinces that their priority result is not published. They stay in the calculation,
# because leaving them out would shift the scale and the ranks of the other regions.
WITHHELD = {"TRC33": "Şırnak", "TRB24": "Hakkari"}
WITHHELD_REASON = (
    "withheld: official fire record and satellite burned area disagree in this province"
)


def find_root(start=None):
    """Return the folder that holds data/processed: the given one, the current one or the repository."""
    options = [Path(start)] if start else [Path.cwd(), Path(__file__).resolve().parents[2]]
    for folder in options:
        if (folder / "data" / "processed" / "regions.csv").is_file():
            return folder.resolve()
    raise FileNotFoundError(
        "data/processed/regions.csv not found. Run the command inside the repository "
        "or pass its folder with --root."
    )
