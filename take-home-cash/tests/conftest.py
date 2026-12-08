import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def simple_rules():
    """Hand-made rule set with round numbers for engine tests."""
    with open(FIXTURES / "rules_simple.json", encoding="utf-8") as handle:
        return json.load(handle)
