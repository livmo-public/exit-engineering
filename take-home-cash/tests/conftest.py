import json
from pathlib import Path

import pytest

FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture
def simple_rules():
    """Hand-made rule set with round numbers for engine tests."""
    with open(FIXTURES / "rules_simple.json", encoding="utf-8") as handle:
        return json.load(handle)


@pytest.fixture
def rules():
    """The real tax rule set shipped with the skill."""
    path = Path(__file__).resolve().parent.parent / "skill" / "data" / "tax_rules.json"
    with open(path, encoding="utf-8") as handle:
        return json.load(handle)
