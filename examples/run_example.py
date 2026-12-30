"""Runs everything with one command, without installing the package:

    python examples/run_example.py

It needs numpy and pandas only. The tables go to results/ and are compared with the
reference output in data/reference/. The exit code is 0 if everything matches.

    python examples/run_example.py borders

downloads the region borders for the map.
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wildfire_priority.cli import main

arguments = sys.argv[1:] or ["run", "--out", str(ROOT / "results")]
raise SystemExit(main(["--root", str(ROOT), *arguments]))
