from pathlib import Path

import pytest

from evals.datasets import load_suite

DATA = Path(__file__).resolve().parent.parent / "data"


@pytest.fixture(scope="session")
def suite():
    return load_suite(DATA)
