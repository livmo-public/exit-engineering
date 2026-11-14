"""Build the empty template: the same 4 tabs and labels as the output sheet, with no values."""
from __future__ import annotations

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "skill" / "scripts"))

import build_sheet  # noqa: E402

TEMPLATE = ROOT / "templates" / "saas-valuation-metrics-template.xlsx"


def make_template(out: Path = TEMPLATE) -> Path:
    """Write the empty template and return its path."""
    return build_sheet.write_workbook(build_sheet.empty_tables(build_sheet._load(None)), Path(out))


def main() -> int:
    print(make_template())
    return 0


if __name__ == "__main__":
    sys.exit(main())
