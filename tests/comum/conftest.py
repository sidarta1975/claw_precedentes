import random

import pytest


@pytest.fixture
def aleatorio() -> random.Random:
    return random.Random(20261021)
