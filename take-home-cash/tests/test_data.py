import json
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "skill" / "data"
SAAS_COMPS = ROOT.parent / "saas-valuation-metrics" / "skill" / "data" / "comps.json"
DENYLIST = Path(r"C:\Users\khale\Projects\exit-engineering-specs\denylist.txt")

# comps.json must stay a byte copy, so it cannot hold a "checked" key.
# Its top-level "source" satisfies the source rule; the "checked" rule skips it.
CHECKED_EXEMPT = {"comps.json"}


def _data_files():
    return sorted(DATA.glob("*.json"))


def test_comps_match_saas_copy():
    assert (DATA / "comps.json").read_bytes() == SAAS_COMPS.read_bytes()


def test_structure_sums_to_one():
    s = json.loads((DATA / "structure.json").read_text(encoding="utf-8"))
    assert round(s["cash_pct"] + s["holdback_pct"] + s["earnout_pct"], 10) == 1.0


def _has_number(obj):
    return any(
        isinstance(v, (int, float)) and not isinstance(v, bool) for v in obj.values()
    )


def _walk_objects(node):
    if isinstance(node, dict):
        yield node
        for v in node.values():
            yield from _walk_objects(v)
    elif isinstance(node, list):
        for v in node:
            yield from _walk_objects(v)


def test_every_default_has_source():
    checked_files = 0
    for path in _data_files():
        doc = json.loads(path.read_text(encoding="utf-8"))
        if path.name == "tax_rules.json":
            continue  # Task 3A creates this file and its own checks.
        checked_files += 1
        if path.name in CHECKED_EXEMPT:
            assert "source" in doc or "source_url" in doc, path.name
            continue
        for obj in _walk_objects(doc):
            if _has_number(obj):
                assert "source" in obj or "source_url" in obj, (path.name, obj)
                assert "checked" in obj, (path.name, obj)
                assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", obj["checked"]), path.name
    assert checked_files >= 4


def test_no_denylist_names():
    if not DENYLIST.exists():
        return
    names = [
        line.strip().lower()
        for line in DENYLIST.read_text(encoding="utf-8").splitlines()
        if line.strip() and not line.strip().startswith("#")
    ]
    patterns = [re.compile(r"\b" + re.escape(n) + r"\b") for n in names]
    for path in ROOT.rglob("*"):
        if not path.is_file() or "__pycache__" in path.parts or ".pytest_cache" in path.parts:
            continue
        text = (path.name + "\n" + path.read_bytes().decode("utf-8", "ignore")).lower()
        for name, pat in zip(names, patterns):
            assert not pat.search(text), (str(path), name)
