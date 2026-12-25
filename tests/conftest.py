from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import pytest

from dvi.idea import load

ROOT = Path(__file__).parents[1]


def fils(x) -> str:
    """Rounded to AED 0.01, as the specification compares results."""
    return str(Decimal(x).quantize(Decimal("0.01"), ROUND_HALF_UP))


@pytest.fixture
def shop():
    return load(ROOT / "examples" / "online-shop.toml")
