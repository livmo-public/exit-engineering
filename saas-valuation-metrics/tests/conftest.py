import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
SCRIPTS = ROOT / "skill" / "scripts"
TOOLS = ROOT / "tools"

for _path in (SCRIPTS, TOOLS):
    if _path.is_dir() and str(_path) not in sys.path:
        sys.path.insert(0, str(_path))


DEFAULT_DENYLIST = Path(r"C:\Users\khale\Projects\exit-engineering-specs\denylist.txt")


def load_denylist() -> list[str]:
    """Read the naming denylist from outside the repo; return [] when the file is absent.

    The path comes from the QOE_DENYLIST environment variable, or the default above.
    One lowercase term per line; blank lines and lines starting with # are skipped.
    """
    path = Path(os.environ.get("QOE_DENYLIST", str(DEFAULT_DENYLIST)))
    if not path.is_file():
        return []
    lines = path.read_text(encoding="utf-8").splitlines()
    return [t.strip().lower() for t in lines if t.strip() and not t.lstrip().startswith("#")]


@pytest.fixture
def denylist():
    return load_denylist()


@pytest.fixture
def svm_root():
    return ROOT


@pytest.fixture
def repo_root():
    return ROOT.parent


@pytest.fixture
def data_dir():
    return ROOT / "skill" / "data"


@pytest.fixture
def scripts_dir():
    return SCRIPTS


@pytest.fixture
def fixtures():
    return ROOT / "tests" / "fixtures"
