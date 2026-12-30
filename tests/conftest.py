import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from wildfire_priority import cli, tables


@pytest.fixture(scope="session")
def root():
    return ROOT


@pytest.fixture(scope="session")
def data(root):
    return tables.load_tables(root)


@pytest.fixture(scope="session")
def results(root):
    return cli.compute(root)
